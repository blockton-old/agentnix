import os
from dataclasses import dataclass
from pathlib import Path
from agentnix.errors import StackError


def native_config_home(home: Path) -> Path:
    if home == Path.home():
        return Path(os.environ.get("XDG_CONFIG_HOME", home / ".config"))
    return home / ".config"


def check_project_parent(path: Path, project: Path | None) -> None:
    if (
        project
        and path.is_relative_to(project)
        and not path.parent.resolve().is_relative_to(project)
    ):
        raise StackError(f"Managed path escapes the selected project: {path}")


@dataclass(frozen=True)
class Paths:
    home: Path
    config: Path
    state: Path
    project: Path | None = None

    @classmethod
    def discover(cls, project: Path | None = None):
        home = Path.home()
        config = native_config_home(home) / "agentnix/config.json"
        state = Path(os.environ.get("XDG_STATE_HOME", home / ".local/state")) / "agentnix"
        if project:
            project = project.resolve()
            state = project / ".agentnix/state"
            if not state.resolve().is_relative_to(project):
                raise StackError("Project state path escapes the selected project")
        return cls(home, config, state, project)

    def lockfile(self, config: dict) -> Path:
        if config.get("lockFile"):
            value = Path(config["lockFile"]).expanduser()
            return value if value.is_absolute() else (self.project or self.config.parent) / value
        return (self.project / ".agentnix" if self.project else self.state) / "agentnix.lock.json"
