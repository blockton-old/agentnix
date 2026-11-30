from agentnix.agents.base import Agent

AGENT = Agent(
    **{
        "id": "codex",
        "package": "codex",
        "executable": "codex",
        "globalConfig": ".codex/config.toml",
        "projectConfig": ".codex/config.toml",
        "format": "toml",
        "repository": "openai/codex",
        "tagPrefix": "rust-v",
        "mcpKey": "mcp_servers",
        "skillsPath": ".agents/skills",
        "promptsPath": ".codex/prompts",
        "experimental": False,
    }
)
