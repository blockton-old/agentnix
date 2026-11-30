# MCP servers

Optional catalog names are `github`, `context7`, `playwright`, `fetch`, `git`, and `filesystem`. Definitions use exact upstream flake revisions. GitHub uses the pinned nixpkgs `github-mcp-server`; the other package definitions come from mcp-servers-nix.

```json
{
  "mcp": {
    "project-files": {
      "catalog": "filesystem",
      "agents": ["codex", "pi"],
      "args": ["/absolute/allowed/project"]
    },
    "github": {
      "catalog": "github",
      "agents": ["claude-code"],
      "environment": { "GITHUB_PERSONAL_ACCESS_TOKEN": { "env": "GITHUB_TOKEN" } }
    }
  }
}
```

Filesystem servers require explicit allowed directories. The catalog never grants unrestricted home-directory access by default. Playwright's browser dependencies can be large; the server package's native browser/runtime requirements still apply.

Custom servers accept an executable plus an argument array for `stdio`, or `transport: "http"` with a URL for Streamable HTTP. Arguments are not shell fragments. Local servers are launched through credential-resolving wrappers. Remote servers support host-controlled OAuth and, on Codex and OpenCode, bearer authentication.

## Z.AI Web Search Prime

Add this example to your user manifest so the managed Codex and OpenCode launchers can use Z.AI Search from any project. For Home Manager, supply the same `agents` and `mcp` entries under `programs.agentnix`.

```json
{
  "agents": {
    "codex": { "enable": true },
    "opencode": { "enable": true }
  },
  "mcp": {
    "zai-search": {
      "transport": "http",
      "url": "https://api.z.ai/api/mcp/web_search_prime/mcp",
      "agents": ["codex", "opencode"],
      "auth": { "bearerToken": { "env": "ZAI_API_KEY" } }
    }
  }
}
```

The [Z.AI service](https://docs.z.ai/devpack/mcp/search-mcp-server) uses a GLM Coding Plan key. Supply it through `ZAI_API_KEY` in the environment that launches the agent, or replace the reference with `{"file":"/runtime/path/to/zai-key"}`. Apply your user configuration. Codex and OpenCode start a local stdio bridge which reads the credential and relays MCP to the configured HTTP URL. A new session reads the latest value. `agentnix doctor` checks credential availability locally.

Bearer authentication uses the user scope. Project manifests inherit the server through the agent's user configuration, and project exports rely on the receiving user's own server configuration. Bearer URLs use HTTPS, with plain HTTP available on loopback for local testing. The bridge sends the credential only to its configured endpoint and rejects redirects to a different URL. Native agent settings contain the bridge command. Locks and user exports retain credential references. If you previously configured Bearer support, reapply the user configuration to replace the old direct HTTP registration, and reapply any project environments that used the old launchers.

Current native mappings cover Codex, Claude Code, Pi, ZCode, MiMo, OpenCode, Gemini, Qwen, and Kimi. Unsupported combinations fail explicitly. Pi uses its documented `~/.pi/agent/mcp.json` and `.pi/mcp.json` formats. The capability matrix is about this project's adapter coverage, not a claim that other applications can never support MCP.

`doctor --probe-mcp` starts enabled local servers, performs `initialize`, sends `notifications/initialized`, and lists tools when advertised. It never invokes a tool. The probe has time and response-size limits and terminates the server process group. It does not probe remote servers, bypass OAuth, or approve host trust prompts.

CI tests the protocol with a deterministic local fixture. Networked server services, browser sessions, GitHub permissions, and remote OAuth require their own operational checks.


A resolved catalog package is retained in `agentnix.lock.json`. Advanced manifests and exports may specify `package` plus `source.flake`, using an exact `github:owner/repository/<40-character-commit>` reference. Changing a catalog selection or its settings resolves a new definition; merely upgrading the CLI preserves the existing locked definition.
