from agentnix.agents.base import Agent

AGENT = Agent(
    **{
        "id": "zcode",
        "package": "zcode-cli",
        "executable": "zcode-cli",
        "legacyExecutable": "zcode",
        "globalConfig": ".zcode/cli/config.json",
        "projectConfig": ".zcode/config.json",
        "format": "json",
        "repository": "zai-org/ZCode",
        "tagPrefix": "v",
        "mcpKey": "mcpServers",
        "skillsPath": ".zcode/skills",
        "promptsPath": None,
        "experimental": False,
    }
)
