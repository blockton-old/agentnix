from agentnix.agents.base import Agent

AGENT = Agent(
    **{
        "id": "qwen",
        "package": "qwen-code",
        "executable": "qwen",
        "globalConfig": ".qwen/settings.json",
        "projectConfig": ".qwen/settings.json",
        "format": "json",
        "repository": "QwenLM/qwen-code",
        "tagPrefix": "v",
        "mcpKey": "mcpServers",
        "skillsPath": ".qwen/skills",
        "promptsPath": None,
        "experimental": False,
    }
)
