"""Real-scenario wire test: raw JSON-RPC over stdio against a live `kb serve` subprocess.

SDK-independent on purpose — speaks the newline-delimited JSON-RPC wire format
directly, so it exercises the exact bytes a real MCP host would send/receive.

Checks: initialize handshake + serverInfo.version, tools/list count,
kb_get error path (isError + mapped JSON payload reaches the model),
graceful exit on stdin EOF.
"""

import json
import os
import subprocess
import sys
import tempfile

KB_MCP_HOME = tempfile.mkdtemp(prefix="stdio-scenario-")
ENV = {**os.environ, "KB_MCP_HOME": KB_MCP_HOME, "PYTHONPATH": "src"}
PROC = [sys.executable, "-m", "kb_mcp_lite.mcp_server"]

sys.path.insert(0, "src")
from kb_mcp_lite import __version__  # noqa: E402  (after env setup intent)

proc = subprocess.Popen(
    PROC,
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    stderr=subprocess.DEVNULL,
    text=True,
    env=ENV,
)


def send(obj: dict) -> None:
    proc.stdin.write(json.dumps(obj) + "\n")
    proc.stdin.flush()


def recv_until(want_id: int) -> dict:
    while True:
        line = proc.stdout.readline()
        if not line:
            raise RuntimeError(f"process closed stdout while waiting for id={want_id}")
        msg = json.loads(line)
        if msg.get("id") == want_id:
            return msg


failures: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" — {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(name)


# 1. initialize handshake
send(
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "wire-spike", "version": "0"},
        },
    }
)
init = recv_until(1)["result"]
server_info = init.get("serverInfo", {})
check("initialize handshake", init.get("protocolVersion") is not None)
check("serverInfo.name == kb-mcp", server_info.get("name") == "kb-mcp", str(server_info))
check(
    f"serverInfo.version == {__version__}",
    server_info.get("version") == __version__,
    str(server_info),
)

send({"jsonrpc": "2.0", "method": "notifications/initialized"})

# 2. tools/list — 27 tools
send({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
tools = recv_until(2)["result"]["tools"]
check("tools/list returns 27 tools", len(tools) == 27, f"got {len(tools)}")
check("kb_get present", any(t["name"] == "kb_get" for t in tools))

# 3. tools/call error path — payload must reach the model
send(
    {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {"name": "kb_get", "arguments": {"id": "wire/missing"}},
    }
)
call = recv_until(3)["result"]
content = json.dumps(call.get("content", []), ensure_ascii=False)
check("error call isError=true", call.get("isError") is True, content[:150])
check("mapped code -32004 visible in text", "-32004" in content, content[:200])

# 4. tools/call happy path — kb_list on the (empty) scenario vault
send(
    {
        "jsonrpc": "2.0",
        "id": 4,
        "method": "tools/call",
        "params": {"name": "kb_list", "arguments": {}},
    }
)
call4 = recv_until(4)["result"]
check("kb_list call succeeds", call4.get("isError") is not True)

# 5. graceful exit on stdin EOF
proc.stdin.close()
try:
    rc = proc.wait(timeout=15)
    check("graceful exit on stdin EOF", rc == 0, f"returncode={rc}")
except subprocess.TimeoutExpired:
    proc.kill()
    check("graceful exit on stdin EOF", False, "process hung after EOF")

print(f"\nRESULT: {'ALL PASS' if not failures else 'FAILURES: ' + ', '.join(failures)}")
sys.exit(0 if not failures else 1)
