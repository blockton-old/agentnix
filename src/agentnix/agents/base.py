from dataclasses import dataclass
from pathlib import Path
from agentnix.errors import StackError
from agentnix.state.paths import native_config_home


@dataclass(frozen=True)
class Agent:
    id: str
    package: str
    executable: str
    globalConfig: str
    projectConfig: str | None
    format: str
    repository: str
    tagPrefix: str
    mcpKey: str | None
    skillsPath: str | None
    promptsPath: str | None
    experimental: bool = False
    legacyExecutable: str | None = None

    def command_path(self, output: Path) -> Path:
        command = output / "bin" / self.executable
        if self.legacyExecutable and not command.is_file():
            legacy = output / "bin" / self.legacyExecutable
            if legacy.is_file():
                return legacy
        return command

    def config_path(self, home: Path, project: Path | None) -> Path:
        if project and not self.projectConfig:
            raise StackError(f"{self.id} does not support managed project configuration")
        if project:
            return project / self.projectConfig
        return self._user_path(home, self.globalConfig)

    def _user_path(self, home: Path, path: str) -> Path:
        if path.startswith(".config/"):
            return native_config_home(home) / path.removeprefix(".config/")
        return home / path

    def content_path(self, kind: str, home: Path, project: Path | None) -> Path:
        path = self.skillsPath if kind == "skills" else self.promptsPath
        if not path:
            raise StackError(f"{self.id} does not support managed {kind}")
        if project:
            path = path.replace(".config/", ".").replace("/agent/", "/")
            return project / path
        return self._user_path(home, path)

    def capabilities(self) -> dict:
        native = self.id in {"codex", "claude-code", "pi", "opencode", "gemini", "qwen", "kimi"}
        return {
            "installationModes": ["declarative", "managed"],
            "configurationScopes": ["user", "project"] if self.projectConfig else ["user"],
            "plugins": ["superpowers"] if native else [],
            "nativePluginScopes": (
                ["user", "project"] if self.id in {"pi", "opencode"} else ["user"]
            )
            if native
            else [],
            "global": True,
            "project": bool(self.projectConfig),
            "mcp": ["stdio", "http"] if self.mcpKey else [],
            "skills": bool(self.skillsPath),
            "prompts": bool(self.promptsPath),
            "provider": self.id
            in ("codex", "claude-code", "opencode", "mimo", "pi", "qwen", "kimi"),
            "experimental": self.experimental,
            "verification": "configuration-fixtures",
        }
