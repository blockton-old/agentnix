from agentnix.agents.base import Agent

AGENT = Agent(
    **{
        "id": "omp",
        "package": "omp",
        "executable": "omp",
        "globalConfig": ".omp/agent/config.yml",
        "projectConfig": ".omp/config.yml",
        "format": "yaml",
        "repository": "can1357/oh-my-pi",
        "tagPrefix": "v",
        "mcpKey": None,
        "skillsPath": ".omp/agent/skills",
        "promptsPath": ".omp/agent/prompts",
        "experimental": False,
    }
)
