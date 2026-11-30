from agentnix.agents.base import Agent

AGENT = Agent(
    **{
        "id": "mimo",
        "package": "mimo-code",
        "executable": "mimo",
        "globalConfig": ".config/mimocode/mimocode.json",
        "projectConfig": ".mimocode/mimocode.json",
        "format": "json",
        "repository": "XiaomiMiMo/MiMo-Code",
        "tagPrefix": "v",
        "mcpKey": "mcp",
        "skillsPath": ".config/mimocode/skills",
        "promptsPath": None,
        "experimental": False,
    }
)
