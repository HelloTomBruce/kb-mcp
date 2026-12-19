"""Tests for the OpenAI-compatible embedder (Phase D of v0.2).

Covers:
* ``NullEmbedder`` is the default when no config is found.
* ``HttpEmbedder`` posts the right body to ``{base_url}/v1/embeddings``
  and parses the OpenAI-shaped response.
* ``load_embedding_config`` honours the priority order
  ``KB_MCP_EMBEDDING_CONFIG`` → ``~/.hermes/shared/kb_mcp_lite.yaml`` →
  ``~/.hermes/config.yaml``.
* The ``Embedder`` is best-effort on errors: a 5xx response raises
  :class:`EmbeddingError`, but the call site in SqliteStore catches
  it (tested separately).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from kb_mcp_lite.embedder import (
    EmbeddingConfig,
    EmbeddingError,
    HttpEmbedder,
    NullEmbedder,
    load_embedding_config,
)

# ---------------------------------------------------------------------------
# NullEmbedder
# ---------------------------------------------------------------------------


def test_null_embedder_is_disabled() -> None:
    e = NullEmbedder()
    assert e.enabled is False
    assert e.dim == 0
    with pytest.raises(EmbeddingError):
        e.embed("anything")


# ---------------------------------------------------------------------------
# HttpEmbedder happy path (uses httpx.MockTransport)
# ---------------------------------------------------------------------------


def test_http_embedder_calls_embeddings_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify URL path, body shape, and response parsing."""
    import json as _json

    import httpx

    captured: dict[str, Any] = {}

    def fake_post(url: str, *, headers: dict, content: str, timeout: float) -> httpx.Response:
        captured["url"] = url
        captured["body"] = _json.loads(content)
        captured["headers"] = headers
        captured["timeout"] = timeout
        return httpx.Response(200, json={"data": [{"embedding": [0.1, 0.2, 0.3] * 512}]})

    monkeypatch.setattr(httpx, "post", fake_post)

    cfg = EmbeddingConfig(
        base_url="https://api.example.com/v1",
        model="test-embed",
        api_key="sk-test",
    )
    emb = HttpEmbedder(cfg)
    vec = emb.embed("hello world")
    assert len(vec) == 1536
    assert emb.dim == 1536
    assert captured["url"] == "https://api.example.com/v1/embeddings"
    assert "Bearer sk-test" in captured["headers"].get("Authorization", "")
    assert captured["body"]["model"] == "test-embed"
    assert captured["body"]["input"] == "hello world"


def test_http_embedder_handles_missing_v1_suffix(monkeypatch: pytest.MonkeyPatch) -> None:
    """base_url without trailing /v1 should still hit /v1/embeddings."""
    import httpx

    captured: dict[str, Any] = {}

    def fake_post(url: str, **kwargs: Any) -> httpx.Response:
        captured["url"] = url
        return httpx.Response(200, json={"data": [{"embedding": [0.0] * 4}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    cfg = EmbeddingConfig(base_url="https://api.example.com", model="x", api_key="k")
    emb = HttpEmbedder(cfg)
    emb.embed("x")
    assert captured["url"] == "https://api.example.com/v1/embeddings"


def test_http_embedder_raises_on_5xx(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    monkeypatch.setattr(httpx, "post", lambda *a, **kw: httpx.Response(500, text="oops"))
    cfg = EmbeddingConfig(base_url="https://api.example.com", model="x", api_key="k")
    emb = HttpEmbedder(cfg)
    with pytest.raises(EmbeddingError) as exc:
        emb.embed("x")
    assert "500" in str(exc.value)


def test_http_embedder_401_includes_key_fingerprint(monkeypatch: pytest.MonkeyPatch) -> None:
    """Auth failures surface which key value was used, without leaking it."""
    import httpx

    monkeypatch.setattr(
        httpx,
        "post",
        lambda *a, **kw: httpx.Response(401, json={"code": 30014, "message": "Token is invalid."}),
    )
    cfg = EmbeddingConfig(
        base_url="https://api.example.com", model="x", api_key="pk-ub1234567890dsdp"
    )
    emb = HttpEmbedder(cfg)
    with pytest.raises(EmbeddingError) as exc:
        emb.embed("x")
    msg = str(exc.value)
    assert "401" in msg
    assert "key used: pk-u...dsdp, len=19" in msg
    # The full secret must never appear in the message.
    assert "pk-ub1234567890dsdp" not in msg.replace("pk-u...dsdp", "")


def test_http_embedder_raises_on_malformed_response(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    monkeypatch.setattr(httpx, "post", lambda *a, **kw: httpx.Response(200, json={"data": []}))
    cfg = EmbeddingConfig(base_url="https://api.example.com", model="x", api_key="k")
    emb = HttpEmbedder(cfg)
    with pytest.raises(EmbeddingError):
        emb.embed("x")


def test_http_embedder_raises_on_dimension_mismatch(monkeypatch: pytest.MonkeyPatch) -> None:
    """Once a dim is established, a different-length vector is an error."""
    import httpx

    responses = iter(
        [
            httpx.Response(200, json={"data": [{"embedding": [0.0] * 4}]}),
            httpx.Response(200, json={"data": [{"embedding": [0.0] * 8}]}),
        ]
    )
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: next(responses))
    cfg = EmbeddingConfig(base_url="https://api.example.com", model="x", api_key="k")
    emb = HttpEmbedder(cfg)
    emb.embed("first")
    with pytest.raises(EmbeddingError) as exc:
        emb.embed("second")
    assert "dimension" in str(exc.value).lower()


# ---------------------------------------------------------------------------
# Config loading
# ---------------------------------------------------------------------------


def test_load_embedding_config_returns_none_when_no_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Point HOME at an empty dir so neither default config exists.
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("KB_MCP_EMBEDDING_CONFIG", raising=False)
    assert load_embedding_config() is None


def test_load_embedding_config_reads_hermes_config_yaml(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("KB_MCP_EMBEDDING_CONFIG", raising=False)
    (tmp_path / ".hermes").mkdir()
    (tmp_path / ".hermes" / "config.yaml").write_text(
        "auxiliary:\n"
        "  embedding:\n"
        "    base_url: https://api.example.com/v1\n"
        "    model: text-embed-3-small\n"
        "    api_key: sk-xyz\n",
        encoding="utf-8",
    )
    cfg = load_embedding_config()
    assert cfg is not None
    assert cfg.base_url == "https://api.example.com/v1"
    assert cfg.model == "text-embed-3-small"
    assert cfg.api_key == "sk-xyz"


def test_load_embedding_config_shared_overrides_hermes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The shared override file wins over ~/.hermes/config.yaml."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("KB_MCP_EMBEDDING_CONFIG", raising=False)
    (tmp_path / ".hermes").mkdir()
    (tmp_path / ".hermes" / "config.yaml").write_text(
        "auxiliary:\n  embedding:\n    base_url: https://api.A.com\n    model: model-A\n",
        encoding="utf-8",
    )
    (tmp_path / ".hermes" / "shared").mkdir()
    (tmp_path / ".hermes" / "shared" / "kb_mcp_lite.yaml").write_text(
        "auxiliary:\n  embedding:\n    base_url: https://api.B.com\n    model: model-B\n",
        encoding="utf-8",
    )
    cfg = load_embedding_config()
    assert cfg is not None
    assert cfg.base_url == "https://api.B.com"
    assert cfg.model == "model-B"


def test_load_embedding_config_env_var_takes_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    custom = tmp_path / "custom.yaml"
    custom.write_text(
        "auxiliary:\n  embedding:\n    base_url: https://override.com\n    model: m",
        encoding="utf-8",
    )
    monkeypatch.setenv("KB_MCP_EMBEDDING_CONFIG", str(custom))
    monkeypatch.setenv("HOME", str(tmp_path))  # no .hermes dir
    cfg = load_embedding_config()
    assert cfg is not None
    assert cfg.base_url == "https://override.com"
    assert cfg.model == "m"


# ---------------------------------------------------------------------------
# API-key / Authorization resolution
# ---------------------------------------------------------------------------


def _clean_embedding_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "KB_MCP_EMBEDDING_CONFIG",
        "KB_MCP_EMBEDDING_URL",
        "KB_MCP_EMBEDDING_BASE_URL",
        "KB_MCP_EMBEDDING_MODEL",
        "KB_MCP_EMBEDDING_API_KEY",
        "SILICONFLOW_API_KEY",
        "OPENAI_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)


def test_load_embedding_config_resolves_key_from_zshrc(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """${SILICONFLOW_API_KEY} must resolve even when the launcher didn't source ~/.zshrc."""
    _clean_embedding_env(monkeypatch)
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".zshrc").write_text('export SILICONFLOW_API_KEY="sk-zsh"\n', encoding="utf-8")
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        "embedding:\n"
        "  url: https://api.siliconflow.cn/v1\n"
        "  model: BAAI/bge-m3\n"
        "  api_key: ${SILICONFLOW_API_KEY}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("KB_MCP_CONFIG", str(cfg_path))
    cfg = load_embedding_config()
    assert cfg is not None
    assert cfg.api_key == "sk-zsh"


def test_load_embedding_config_provider_env_key_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clean_embedding_env(monkeypatch)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("SILICONFLOW_API_KEY", "sk-provider")
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        "embedding:\n  url: https://api.siliconflow.cn/v1\n  model: BAAI/bge-m3\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("KB_MCP_CONFIG", str(cfg_path))
    cfg = load_embedding_config()
    assert cfg is not None
    assert cfg.api_key == "sk-provider"


def test_load_embedding_config_unresolved_key_is_not_sent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clean_embedding_env(monkeypatch)
    monkeypatch.setenv("HOME", str(tmp_path))
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        "embedding:\n"
        "  url: http://localhost:11434/v1\n"
        "  model: bge-m3\n"
        "  api_key: ${NOT_DEFINED_ANYWHERE}\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("KB_MCP_CONFIG", str(cfg_path))
    cfg = load_embedding_config()
    assert cfg is not None
    assert cfg.api_key == ""


def test_load_embedding_config_env_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clean_embedding_env(monkeypatch)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("KB_MCP_EMBEDDING_URL", "https://api.siliconflow.cn/v1")
    monkeypatch.setenv("KB_MCP_EMBEDDING_MODEL", "BAAI/bge-m3")
    monkeypatch.setenv("KB_MCP_EMBEDDING_API_KEY", "sk-env")
    cfg = load_embedding_config()
    assert cfg is not None
    assert cfg.base_url == "https://api.siliconflow.cn/v1"
    assert cfg.model == "BAAI/bge-m3"
    assert cfg.api_key == "sk-env"


def test_http_embedder_sends_bearer_header_from_env_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import httpx

    _clean_embedding_env(monkeypatch)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("KB_MCP_EMBEDDING_URL", "https://api.siliconflow.cn/v1")
    monkeypatch.setenv("KB_MCP_EMBEDDING_MODEL", "BAAI/bge-m3")
    monkeypatch.setenv("KB_MCP_EMBEDDING_API_KEY", "sk-env")

    captured: dict[str, Any] = {}

    def fake_post(url: str, *, headers: dict, content: str, timeout: float) -> httpx.Response:
        captured["headers"] = headers
        captured["url"] = url
        return httpx.Response(200, json={"data": [{"embedding": [0.0] * 4}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    cfg = load_embedding_config()
    assert cfg is not None
    HttpEmbedder(cfg).embed("hello")
    assert captured["url"] == "https://api.siliconflow.cn/v1/embeddings"
    assert captured["headers"]["Authorization"] == "Bearer sk-env"
