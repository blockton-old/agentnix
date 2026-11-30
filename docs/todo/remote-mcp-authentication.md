# Remote MCP authentication

**Goal**

Let users declare an authenticated Streamable HTTP MCP server once and use it from supported agents, with the credential resolved at launch.

Added 2026-11-30.

**Status (2026-11-30)**

Bearer authentication for Codex and OpenCode is implemented. Custom header support remains open for discussion.

## What's already in the repo

- [MCP configuration](../integrations/mcp.md) supports remote Streamable HTTP and delegates OAuth to the agent. Use `environment` for local stdio servers and `auth.bearerToken` for remote bearer authentication.
- [Runtime credential references](../configuration.md#native-settings-and-credentials) support environment variables and files, resolved by the managed launcher.
- [Bearer setup](../integrations/mcp.md#zai-web-search-prime) documents Z.AI Web Search Prime. A user-configured server is available across projects, and the launchers resolve environment or file references at runtime.
- The pinned Codex and OpenCode clients delivered a test bearer token to a local MCP fixture.

## Follow-up for discussion

- Decide whether to support custom header names such as `X-API-Key`.
