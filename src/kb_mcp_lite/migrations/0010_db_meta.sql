-- Key/value metadata table for store-level diagnostics.
--
-- Used by ``SqliteStore.doctor()`` to persist observability markers, e.g.
-- ``sqlite_driver`` records which sqlite3 library (stdlib vs pysqlite3)
-- last ran a doctor pass against this database. Mixing the two libraries
-- against one WAL-mode database can corrupt it ("database disk image is
-- malformed"), so a persisted marker lets a later doctor run detect the
-- switch.

CREATE TABLE IF NOT EXISTS db_meta (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
