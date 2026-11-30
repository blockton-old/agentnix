"""A bounded, opt-in local MCP handshake without invoking any tools."""

import json
import os
import selectors
import subprocess
import time
from agentnix.errors import StackError


def stdio(command, *, timeout=10, env=None):
    process = subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env=env,
        start_new_session=True,
    )
    selector = selectors.DefaultSelector()
    selector.register(process.stdout, selectors.EVENT_READ)
    buffer = b""

    def send(message):
        process.stdin.write(json.dumps({"jsonrpc": "2.0", **message}).encode() + b"\n")
        process.stdin.flush()

    def response(identifier):
        nonlocal buffer
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if b"\n" not in buffer:
                if not selector.select(max(0, deadline - time.monotonic())):
                    break
                data = os.read(process.stdout.fileno(), 65536)
                if not data:
                    raise StackError("MCP server exited before completing the handshake")
                buffer += data
            if len(buffer) > 1048576:
                raise StackError("MCP response exceeded the diagnostic size limit")
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                try:
                    value = json.loads(line)
                except ValueError as exc:
                    raise StackError("MCP server emitted invalid JSON on stdout") from exc
                if not isinstance(value, dict) or value.get("jsonrpc") != "2.0":
                    raise StackError("MCP server emitted an invalid JSON-RPC object")
                if value.get("id") == identifier:
                    if "error" in value:
                        raise StackError("MCP server rejected a diagnostic request")
                    result = value.get("result")
                    if not isinstance(result, dict):
                        raise StackError("MCP response result must be an object")
                    return result
        raise StackError("MCP handshake timed out")

    try:
        send(
            {
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "agentnix-doctor", "version": "0.1.0"},
                },
            }
        )
        initialize = response(1)
        if "protocolVersion" not in initialize or "serverInfo" not in initialize:
            raise StackError("MCP initialization response is missing required fields")
        send({"method": "notifications/initialized"})
        count = None
        if "tools" in initialize.get("capabilities", {}):
            send({"id": 2, "method": "tools/list", "params": {}})
            count = len(response(2).get("tools", []))
        return {"protocolVersion": initialize["protocolVersion"], "tools": count}
    finally:
        selector.close()
        import signal

        try:
            os.killpg(process.pid, signal.SIGTERM)
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        except ProcessLookupError:
            pass
        process.stdin.close()
        process.stdout.close()
