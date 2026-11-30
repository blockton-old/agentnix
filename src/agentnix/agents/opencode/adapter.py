from agentnix.agents.base import Agent

AGENT = Agent(
    **{
        "id": "opencode",
        "package": "opencode",
        "executable": "opencode",
        "globalConfig": ".config/opencode/opencode.json",
        "projectConfig": "opencode.json",
        "format": "json",
        "repository": "anomalyco/opencode",
        "tagPrefix": "v",
        "mcpKey": "mcp",
        "skillsPath": ".config/opencode/skills",
        "promptsPath": ".config/opencode/commands",
        "experimental": False,
    }
)
