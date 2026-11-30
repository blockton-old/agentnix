from agentnix.agents.base import Agent

AGENT = Agent(
    **{
        "id": "pi",
        "package": "pi",
        "executable": "pi",
        "globalConfig": ".pi/agent/settings.json",
        "projectConfig": ".pi/settings.json",
        "format": "json",
        "repository": "earendil-works/pi",
        "tagPrefix": "v",
        "mcpKey": "mcpServers",
        "skillsPath": ".pi/agent/skills",
        "promptsPath": ".pi/agent/prompts",
        "experimental": False,
    }
)
