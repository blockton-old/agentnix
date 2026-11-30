from agentnix.errors import StackError
from agentnix.state.ownership import Document


def render(agent, settings: dict, config: dict, home, project):
    name = settings.get("provider")
    model = settings.get("model")
    if not name:
        if not model:
            return []
        if agent.id in {"gemini", "qwen"}:
            return [Document(agent.config_path(home, project), {"model": {"name": model}})]
        if agent.id in {"omp", "zcode", "deepseek-harness"}:
            raise StackError(f"Use documented native settings to select a model for {agent.id}")
        key = {"pi": "defaultModel", "kimi": "default_model"}.get(agent.id, "model")
        return [Document(agent.config_path(home, project), {key: model}, agent.format)]
    if not agent.capabilities()["provider"]:
        raise StackError(
            f"Custom provider mapping is not supported for {agent.id}; use its native login"
        )
    if name not in config["providers"] or not model:
        raise StackError(f"{agent.id} needs a defined provider and an explicit model")
    provider = config["providers"][name]
    credential = provider["credential"]
    variable = credential.get("env", f"AGENTNIX_{name.upper().replace('-', '_')}_KEY")
    protocol = provider["protocol"]
    if agent.id == "codex":
        if protocol != "responses":
            raise StackError("Codex custom providers require the Responses protocol")
        value = {
            "model": model,
            "model_provider": name,
            "model_providers": {
                name: {
                    "name": name,
                    "base_url": provider["baseUrl"],
                    "env_key": variable,
                    "wire_api": "responses",
                }
            },
        }
    elif agent.id == "claude-code":
        if protocol != "anthropic":
            raise StackError("Claude Code custom providers require the Anthropic protocol")
        value = {"model": model, "env": {"ANTHROPIC_BASE_URL": provider["baseUrl"]}}
    elif agent.id == "kimi":
        if "contextWindow" not in settings:
            raise StackError("Kimi custom models require an explicit contextWindow")
        kind = {
            "responses": "openai_responses",
            "chat-completions": "openai",
            "anthropic": "anthropic",
        }[protocol]
        alias = name + "/" + model
        value = {
            "default_model": alias,
            "providers": {
                name: {"type": kind, "base_url": provider["baseUrl"], "api_key_env": variable}
            },
            "models": {
                alias: {
                    "provider": name,
                    "model": model,
                    "max_context_size": settings["contextWindow"],
                }
            },
        }
    elif agent.id == "qwen":
        kind = "anthropic" if protocol == "anthropic" else "openai"
        entry = {"id": model, "name": model, "baseUrl": provider["baseUrl"], "envKey": variable}
        if kind == "openai":
            entry["wireApi"] = protocol
        value = {
            "model": {"name": model},
            "security": {"auth": {"selectedType": name}},
            "providerProtocol": {name: kind},
            "modelProviders": {name: [entry]},
        }
    elif agent.id in ("opencode", "mimo"):
        npm = {
            "responses": "@ai-sdk/openai",
            "chat-completions": "@ai-sdk/openai-compatible",
            "anthropic": "@ai-sdk/anthropic",
        }[protocol]
        value = {
            "model": f"{name}/{model}",
            "provider": {
                name: {
                    "npm": npm,
                    "name": name,
                    "options": {"baseURL": provider["baseUrl"], "apiKey": "{env:" + variable + "}"},
                    "models": {model: {"name": model}},
                }
            },
        }
    else:
        api = {
            "responses": "openai-responses",
            "chat-completions": "openai-completions",
            "anthropic": "anthropic-messages",
        }[protocol]
        models_path = (project / ".pi/models.json") if project else home / ".pi/agent/models.json"
        if project:
            raise StackError(
                "Pi custom models are user-scoped; project provider mapping is unsupported"
            )
        return [
            Document(
                models_path,
                {
                    "providers": {
                        name: {
                            "baseUrl": provider["baseUrl"],
                            "api": api,
                            "apiKey": variable,
                            "models": [{"id": model}],
                        }
                    }
                },
            ),
            Document(
                agent.config_path(home, project), {"defaultProvider": name, "defaultModel": model}
            ),
        ]
    return [Document(agent.config_path(home, project), value, agent.format)]
