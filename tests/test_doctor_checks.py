"""Tests for the doctor lock-mode and sqlite-driver checks, plus the CLI exit code.

Real SQLite temp file; no mocks. The driver check is tested by writing a
forged ``db_meta`` marker directly (the opposite of whatever library this
process actually loaded), so the tests are environment-independent.
"""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from click.testing import CliRunner

from kb_mcp_lite.cli import EXIT_INTERNAL, cli
from kb_mcp_lite.store.connection import current_sqlite_driver
from kb_mcp_lite.store.sqlite import SqliteStore


@pytest.fixture()
def store(tmp_path: Path) -> Generator[SqliteStore, None, None]:
    db = tmp_path / "kb.db"
    s = SqliteStore(db)
    yield s
    s.close()


def _check(report, name: str):  # type: ignore[no-untyped-def]
    """Return the named check from a DoctorReport (fails the test if absent)."""
    found = [c for c in report.checks if c.name == name]
    assert len(found) == 1, f"expected exactly one {name!r} check, got {found}"
    return found[0]


# ---------------------------------------------------------------------------
# write_lock_mode (informational, never fails)
# ---------------------------------------------------------------------------


def test_lock_mode_advisory_default(store: SqliteStore) -> None:
    check = _check(store.doctor(), "write_lock_mode")
    assert check.ok is True
    assert "advisory mode" in check.detail


def test_lock_mode_strict(tmp_path: Path) -> None:
    db = tmp_path / "kb.db"
    s = SqliteStore(db, strict_lock=True, lock_timeout=1.0)
    try:
        check = _check(s.doctor(), "write_lock_mode")
        assert check.ok is True
        assert "strict mode" in check.detail
    finally:
        s.close()


def test_lock_mode_flags_sidecar_without_strict(tmp_path: Path) -> None:
    """A stale sidecar lock file with advisory mode is worth calling out."""
    db = tmp_path / "kb.db"
    s = SqliteStore(db)
    try:
        (tmp_path / "kb.db.lock").touch()
        check = _check(s.doctor(), "write_lock_mode")
        assert check.ok is True
        assert "sidecar lock file exists" in check.detail
    finally:
        s.close()


# ---------------------------------------------------------------------------
# sqlite_driver consistency
# ---------------------------------------------------------------------------


def test_driver_first_observation_stamps_marker(store: SqliteStore) -> None:
    driver = current_sqlite_driver()
    check = _check(store.doctor(), "sqlite_driver")
    assert check.ok is True
    assert f"first observation: {driver}" in check.detail

    row = store._conn.execute("SELECT value FROM db_meta WHERE key = 'sqlite_driver'").fetchone()
    assert tuple(row) == (driver,)  # pysqlite3 Rows don't compare as tuples


def test_driver_consistent_on_second_run(store: SqliteStore) -> None:
    driver = current_sqlite_driver()
    store.doctor()  # stamps the marker
    check = _check(store.doctor(), "sqlite_driver")
    assert check.ok is True
    assert f"consistent: {driver}" in check.detail


def test_driver_mismatch_fails(store: SqliteStore) -> None:
    """A forged marker naming the *other* library must fail the check."""
    other = "pysqlite3" if current_sqlite_driver() == "sqlite3" else "sqlite3"
    store._conn.execute(
        "INSERT INTO db_meta(key, value) VALUES ('sqlite_driver', ?)",
        (other,),
    )
    store._conn.commit()

    report = store.doctor()
    check = _check(report, "sqlite_driver")
    assert check.ok is False
    assert other in check.detail
    assert report.ok is False
    # The truthful marker must NOT be overwritten by the mismatching driver.
    row = store._conn.execute("SELECT value FROM db_meta WHERE key = 'sqlite_driver'").fetchone()
    assert tuple(row) == (other,)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def test_cli_doctor_ok_exit_zero(tmp_path: Path) -> None:
    db = tmp_path / "kb.db"
    s = SqliteStore(db)
    try:
        result = CliRunner().invoke(cli, ["doctor"], obj={"store": s})
        assert result.exit_code == 0
        assert "kb doctor: OK" in result.output
        assert "write_lock_mode" in result.output
        assert "sqlite_driver" in result.output
    finally:
        s.close()


def test_cli_doctor_fail_exit_internal(tmp_path: Path) -> None:
    db = tmp_path / "kb.db"
    s = SqliteStore(db)
    try:
        other = "pysqlite3" if current_sqlite_driver() == "sqlite3" else "sqlite3"
        s._conn.execute(
            "INSERT INTO db_meta(key, value) VALUES ('sqlite_driver', ?)",
            (other,),
        )
        s._conn.commit()
        result = CliRunner().invoke(cli, ["doctor"], obj={"store": s})
        assert result.exit_code == EXIT_INTERNAL
        assert "kb doctor: FAIL" in result.output
        assert "sqlite_driver" in result.output
    finally:
        s.close()


def test_cli_doctor_json_structure(tmp_path: Path) -> None:
    import json

    db = tmp_path / "kb.db"
    s = SqliteStore(db)
    try:
        result = CliRunner().invoke(cli, ["doctor", "--json"], obj={"store": s})
        payload = json.loads(result.output)
        names = {c["name"] for c in payload["checks"]}
        assert {"write_lock_mode", "sqlite_driver"} <= names
        assert payload["ok"] is True
    finally:
        s.close()
