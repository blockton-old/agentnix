from agentnix.agents.base import Agent

AGENT = Agent(
    **{
        "id": "claude-code",
        "package": "claude-code",
        "executable": "claude",
        "globalConfig": ".claude/settings.json",
        "projectConfig": ".claude/settings.json",
        "format": "json",
        "repository": "anthropics/claude-code",
        "tagPrefix": "v",
        "mcpKey": "mcpServers",
        "skillsPath": ".claude/skills",
        "promptsPath": ".claude/commands",
        "experimental": False,
    }
)
