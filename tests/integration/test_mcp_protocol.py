import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import pytest
from agentnix.integrations.probe import stdio
from agentnix.errors import StackError


def test_local_initialize_and_tool_listing():
    fixture = Path(__file__).parents[1] / "fixtures/mcp_server.py"
    assert stdio([sys.executable, str(fixture)], env={"PATH": os.environ["PATH"]}) == {
        "protocolVersion": "2025-03-26",
        "tools": 1,
    }


def test_protocol_failure_does_not_invoke_tools():
    with pytest.raises(StackError, match="invalid JSON"):
        stdio([sys.executable, "-u", "-c", "print('not-json'); input()"])


def test_unresponsive_mcp_is_terminated():
    with pytest.raises(StackError, match="timed out"):
        stdio([sys.executable, "-c", "import time; time.sleep(60)"], timeout=0.1)


def test_invalid_jsonrpc_shape_is_reported_cleanly():
    with pytest.raises(StackError, match="invalid JSON-RPC"):
        stdio([sys.executable, "-u", "-c", "input(); print('[]'); input()"])


def test_buffered_response_is_consumed_before_waiting_for_more_bytes():
    script = """
import json
input()
print(json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2025-03-26", "serverInfo": {"name": "fixture"}, "capabilities": {"tools": {}}}}) + "\\n" + json.dumps({"jsonrpc": "2.0", "id": 2, "result": {"tools": []}}), flush=True)
input()
input()
import time; time.sleep(2)
"""
    assert stdio([sys.executable, "-u", "-c", script], timeout=0.5)["tools"] == 0


def test_bearer_bridge_authenticates_only_to_the_bound_endpoint(tmp_path):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_error(405)

        def do_POST(self):
            request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append((self.path, request["method"], self.headers.get("Authorization")))
            if self.path == "/redirect":
                self.send_response(307)
                self.send_header("Location", "/other")
                self.end_headers()
                return
            if (
                request["method"] != "initialize"
                and self.headers.get("MCP-Protocol-Version") != "2025-03-26"
            ):
                self.send_error(400)
                return
            if "id" not in request:
                self.send_response(202)
                self.end_headers()
                return
            if request["method"] == "initialize":
                result = {
                    "protocolVersion": "2025-03-26",
                    "serverInfo": {"name": "fixture", "version": "1"},
                    "capabilities": {"tools": {}},
                }
            else:
                result = {"tools": []}
            response = json.dumps(
                {"jsonrpc": "2.0", "id": request["id"], "result": result}
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

    try:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    except PermissionError:
        pytest.skip("Loopback socket binding is disabled in this test sandbox")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        credential = tmp_path / "key"
        credential.write_text("fixture-token\n")
        spec = tmp_path / "server.json"
        command = [sys.executable, "-m", "agentnix", "_exec", str(spec)]
        env = {"PATH": os.environ["PATH"], "PYTHONPATH": os.pathsep.join(sys.path)}
        binding = {
            "transport": "http",
            "url": f"http://127.0.0.1:{server.server_port}/mcp",
            "auth": {"bearerToken": {"file": str(credential)}},
        }
        spec.write_text(json.dumps({"remoteMcp": binding}))
        # A cold Python process loads the HTTP bridge and SDK before the handshake.
        assert stdio(command, env=env, timeout=15)["tools"] == 0
        assert ("/mcp", "initialize", "Bearer fixture-token") in requests

        binding["url"] = f"http://127.0.0.1:{server.server_port}/redirect"
        spec.write_text(json.dumps({"remoteMcp": binding}))
        with pytest.raises(StackError):
            stdio(command, env=env, timeout=15)
        assert ("/redirect", "initialize", "Bearer fixture-token") in requests
        assert all(path != "/other" for path, _, _ in requests)
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
