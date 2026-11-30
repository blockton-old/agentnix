from pathlib import Path
from importlib.resources import files


def data_path(name: str) -> Path:
    packaged = Path(str(files("agentnix"))) / "data" / name
    return packaged if packaged.exists() else Path(__file__).resolve().parents[2] / name
