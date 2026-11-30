# Providers and model selection

Applications and model providers are separate. MiMo and DeepSeek can refer to a native CLI or an API endpoint; choose the application identifier and provider definition independently.

A provider has `baseUrl`, `protocol`, a credential reference, and an optional model-name list. Supported generic protocols are `responses`, `chat-completions`, and `anthropic`. The selected application's entry must also name a model. The adapter rejects incompatible protocols rather than switching endpoints silently.

| Application | Custom provider mapping |
| --- | --- |
| Codex | Responses API; native `env_key` reference |
| Claude Code | Anthropic API; runtime `ANTHROPIC_API_KEY`, native base URL |
| Pi | Responses, Chat Completions, Anthropic; user-scoped models.json |
| OpenCode / MiMo | Those three protocols through the appropriate AI SDK provider |
| Qwen | Those three protocols; provider protocol and `envKey` mapping |
| Kimi | Those three protocols; `api_key_env`; requires explicit `contextWindow` |
| Gemini, omp, ZCode, DeepSeek Harness | Native login/environment/settings; no generic custom-endpoint adapter yet |

```json
{
  "providers": {
    "compatible": {
      "baseUrl": "https://provider.example/v1",
      "protocol": "chat-completions",
      "credential": { "env": "PROVIDER_API_KEY" }
    }
  },
  "agents": {
    "opencode": { "enable": true, "provider": "compatible", "model": "your-model-id" }
  }
}
```

Examples of provider families worth configuring are OpenAI, Anthropic, Google, Xiaomi MiMo, DeepSeek, Alibaba Qwen/DashScope, Moonshot Kimi, OpenRouter, and a compatible local gateway. Availability, model identifiers, protocols, and pricing belong to those services; this catalog does not invent a universal compatibility guarantee. Use the endpoint/protocol/model from your provider's documentation.

For hosts without a generic adapter, `agents.<id>.environment` can reference their documented credential variables, and `settings` can express supported non-secret native settings. Generic `model` is deliberately rejected for omp, ZCode, and DeepSeek Harness until a tested mapping is available. Native authentication remains a first-class option for every application.

No live provider calls are made in ordinary CI. Configuration tests validate references and mappings; they do not prove a provider accepts a particular model or account.
