# Superpowers

[Superpowers](https://github.com/obra/superpowers) is a collection of skills and development workflows distributed through host-specific plugins, extensions, or packages. It is a first-class optional plugin here, not a single copied SKILL.md.

The initial catalog locks release **7.0.2**, commit `22f0b463e7a5e579904dd6211a520321035526f7`, NAR hash `sha256-rP5YsyGuPd9YSW/Fj3aukrq1bLuV+nwwQMK4JaZQgkI=`. The complete artifact retains skills, scripts, resources, integration files, and its MIT license. Application and plugin updates have independent lock entries.

```nix
programs.agentnix.plugins.superpowers = {
  enable = true;
  agents = [ "codex" "claude-code" "pi" "opencode" ];
};
```

The base configuration is opt-in. `init --preset development` includes Superpowers for selected native-compatible applications. Explicit host selection is always required in ordinary configuration.

| Host | Registration and bootstrap |
| --- | --- |
| Codex | Local pinned marketplace, enabled plugin, owned native cache resources. The pinned Codex manifest exposes skills and intentionally declares empty hooks; no extra startup hook is invented. |
| Claude Code | Local pinned marketplace, native installation record/cache, enabled plugin. Upstream SessionStart hooks are preserved. |
| Pi | Local package in `packages`; upstream `pi.skills` and `.pi/extensions/superpowers.ts` load skills and the startup/compaction extension. |
| OpenCode | Local plugin directory; V1 `plugin`, V2 `plugins`. V2 below 2.0.4 is rejected. Upstream entry points register skills/bootstrap. |
| Gemini | Local extension artifact with its upstream manifest and `GEMINI.md` bootstrap context. |
| Qwen | Local extension overlay retaining the upstream artifact and hooks, with a Qwen manifest matching its Claude-plugin import shape. |
| Kimi | Local native plugin registry record using the pinned `.kimi-plugin` manifest and its `sessionStart.skill`. |

Codex, Claude Code, Gemini, Qwen, and Kimi full-plugin installation is currently user-scoped in this implementation. Project requests fail rather than writing a global registration unexpectedly. Pi and OpenCode support their configured project scopes.

omp, MiMo, ZCode, and DeepSeek Harness are not claimed to have native Superpowers support. `mode: "skills-only"` is explicitly partial and is allowed only where an implemented skill path exists; it carries no runtime bootstrap guarantee. DeepSeek Harness has no implemented skills-only mapping.

## Lifecycle

`update --plugins superpowers` resolves an exact upstream tag to a commit, fetches and hashes that artifact, validates host entry points, and stages registration. It never executes an unpinned remote installer. Local-source registrations avoid delegating revision selection to native marketplace updaters.

Registration is idempotent. Other plugins and hooks are retained. Existing skill installations and foreign plugin registrations are checked for duplicates; conflicting ownership requires deliberate migration, not a force overwrite. Disabling removes owned links and restores previous fields. Plugin artifacts and registration changes participate in export and rollback.

After any change, restart the host or start a new session. Run `agentnix doctor`. Native trust and hook approvals remain host-controlled; installation does not grant them. The local verification record distinguishes native discovery, syntax checks, and live model behavior.

See the pinned [upstream installation instructions](https://github.com/obra/superpowers/tree/22f0b463e7a5e579904dd6211a520321035526f7) and [OpenCode version guidance](https://github.com/obra/superpowers/blob/22f0b463e7a5e579904dd6211a520321035526f7/.opencode/INSTALL.md).
