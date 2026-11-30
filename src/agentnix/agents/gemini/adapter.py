from agentnix.agents.base import Agent

AGENT = Agent(
    **{
        "id": "gemini",
        "package": "gemini-cli",
        "executable": "gemini",
        "globalConfig": ".gemini/settings.json",
        "projectConfig": ".gemini/settings.json",
        "format": "json",
        "repository": "google-gemini/gemini-cli",
        "tagPrefix": "v",
        "mcpKey": "mcpServers",
        "skillsPath": ".gemini/skills",
        "promptsPath": None,
        "experimental": False,
    }
)
