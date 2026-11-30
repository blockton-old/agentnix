"""Relay authenticated HTTP MCP through a child process with a fixed endpoint."""

import logging

import anyio
import httpx2
from mcp import types
from mcp.client.streamable_http import streamable_http_client
from mcp.server.stdio import stdio_server
from mcp.shared.inbound import MCP_PROTOCOL_VERSION_HEADER
from mcp.shared.message import ClientMessageMetadata

from agentnix.errors import StackError


def run(url: str, token: str) -> None:
    if not token or any(char.isspace() for char in token):
        raise StackError("MCP bearer credential is empty or invalid")
    # Transport exceptions can include remote-controlled URLs or response data.
    transport_log = logging.getLogger("mcp")
    transport_log.addHandler(logging.NullHandler())
    transport_log.propagate = False
    try:
        anyio.run(_relay, url, token)
    except Exception:
        raise StackError("Authenticated MCP transport failed") from None


async def _relay(url: str, token: str) -> None:
    endpoint = httpx2.URL(url)

    async def check_endpoint(request):
        if request.url != endpoint:
            raise httpx2.RequestError("Authenticated MCP endpoint changed", request=request)

    async with (
        httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {token}"},
            event_hooks={"request": [check_endpoint]},
            timeout=httpx2.Timeout(30, read=120),
        ) as client,
        stdio_server() as (local_input, local_output),
        streamable_http_client(url, http_client=client) as (remote_input, remote_output),
        anyio.create_task_group() as tasks,
    ):
        initialize_id = None
        protocol_version = None

        async def forward_to_http():
            nonlocal initialize_id, protocol_version
            async for message in local_input:
                if isinstance(message, Exception):
                    raise StackError("Invalid MCP transport message")
                packet = message.message
                if isinstance(packet, types.JSONRPCRequest) and packet.method == "initialize":
                    initialize_id, protocol_version = packet.id, None
                elif protocol_version:
                    message.metadata = ClientMessageMetadata(
                        headers={MCP_PROTOCOL_VERSION_HEADER: protocol_version}
                    )
                await remote_output.send(message)
            tasks.cancel_scope.cancel()

        async def forward_to_stdio():
            nonlocal initialize_id, protocol_version
            async for message in remote_input:
                if isinstance(message, Exception):
                    raise StackError("Invalid MCP transport message")
                packet = message.message
                if isinstance(packet, types.JSONRPCResponse) and packet.id == initialize_id:
                    version = packet.result.get("protocolVersion")
                    if isinstance(version, str):
                        protocol_version = version
                    initialize_id = None
                await local_output.send(message)
            tasks.cancel_scope.cancel()

        tasks.start_soon(forward_to_http)
        tasks.start_soon(forward_to_stdio)
