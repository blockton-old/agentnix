from agentnix.agents.base import Agent

AGENT = Agent(
    **{
        "id": "deepseek-harness",
        "package": "dsh",
        "executable": "dsh",
        "globalConfig": ".dsh/profiles/web/cordis.patch.yml",
        "projectConfig": None,
        "format": "yaml",
        "repository": "deepseek-ai/deepseek-harness",
        "tagPrefix": "v",
        "mcpKey": None,
        "skillsPath": None,
        "promptsPath": None,
        "experimental": True,
    }
)
