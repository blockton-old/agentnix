from agentnix.agents.base import Agent

AGENT = Agent(
    **{
        "id": "kimi",
        "package": "kimi-code",
        "executable": "kimi",
        "globalConfig": ".kimi-code/config.toml",
        "projectConfig": ".kimi-code/local.toml",
        "format": "toml",
        "repository": "MoonshotAI/kimi-code",
        "tagPrefix": "@moonshot-ai/kimi-code@",
        "mcpKey": "mcpServers",
        "skillsPath": ".agents/skills",
        "promptsPath": None,
        "experimental": False,
    }
)
