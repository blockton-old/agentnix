# Application capability matrix

Both installation modes are available for every package on the two target Linux architectures. This matrix describes implemented adapters, not complete upstream application behavior. All applications remain optional.

| Application | Config scopes | MCP | Skills | Prompts | Generic providers | Native Superpowers |
| --- | --- | --- | --- | --- | --- | --- |
| `codex` | User, project | stdio, HTTP | Yes | Yes | Yes | Yes |
| `claude-code` | User, project | stdio, HTTP | Yes | Yes | Yes | Yes |
| `pi` | User, project | stdio, HTTP | Yes | Yes | Yes | Yes |
| `omp` | User, project | Unsupported | Yes | Yes | Unsupported | Unsupported |
| `zcode-cli` | User, project | stdio, HTTP | Yes | Unsupported | Unsupported | Unsupported |
| `mimo` | User, project | stdio, HTTP | Yes | Unsupported | Yes | Unsupported |
| `deepseek-harness` (experimental) | User | Unsupported | Unsupported | Unsupported | Unsupported | Unsupported |
| `opencode` | User, project | stdio, HTTP | Yes | Yes | Yes | Yes |
| `gemini` | User, project | stdio, HTTP | Yes | Unsupported | Unsupported | Yes |
| `qwen` | User, project | stdio, HTTP | Yes | Unsupported | Yes | Yes |
| `kimi` | User, project | stdio, HTTP | Yes | Unsupported | Yes | Yes |

HTTP means Streamable HTTP; legacy SSE is not advertised. Generic provider protocol details are in [providers.md](../providers.md). Skill and prompt paths are tested with configuration/ownership fixtures; live model invocation is separate.

Full-plugin project scope is currently implemented for Pi and OpenCode only. Other native Superpowers hosts require user scope. DeepSeek Harness has no generic skills or plugin mapping. Unsupported options produce errors.

Native non-model configuration checks run for Codex, Claude Code, Pi, ZCode, MiMo, OpenCode, Gemini, Qwen, and Kimi. omp and DeepSeek Harness receive syntax/startup checks. `agentnix list --json` exposes the same capability information for tooling.

The upstream Pi package at the initial pin includes native MCP support; its separate `mcp.json` mapping is implemented. Updates to older host releases may remove capabilities and should be checked against the host-specific diagnostic and release notes.
