import json
import re
from pathlib import Path
from agentnix.config.validation import validate
from agentnix.integrations.skills import validate as validate_skill
from agentnix.resources import data_path


def test_catalog_and_examples_match_versioned_schemas():
    catalog = data_path("catalog")
    for path in catalog.rglob("*.json"):
        validate(json.loads(path.read_text()), "catalog")
    for path in (catalog.parent / "examples").glob("*.json"):
        validate(json.loads(path.read_text()))
    for directory in (catalog / "skills").iterdir():
        assert validate_skill(directory) == directory.name


def test_catalog_sources_are_exactly_pinned():
    catalog = data_path("catalog")
    for path in (catalog / "mcp").glob("*.json"):
        record = json.loads(path.read_text())
        assert re.search(r"/[a-f0-9]{40}$", record["source"]["flake"])
    for kind in ["recipes", "plugins"]:
        for path in (catalog / kind).glob("*.json"):
            source = json.loads(path.read_text())["source"]
            assert re.fullmatch(r"[a-f0-9]{40}", source["rev"])
            assert source["narHash"].startswith("sha256-")


def test_catalog_pins_agree_with_flake_inputs():
    repository = Path(__file__).parents[2]
    lock = json.loads((repository / "flake.lock").read_text())
    nodes = lock["nodes"]
    inputs = nodes[lock["root"]]["inputs"]
    for folder, filename, input_name in [
        ("recipes", "llm-agents", "llm-agents"),
        ("plugins", "superpowers", "superpowers"),
    ]:
        source = json.loads((repository / "catalog" / folder / (filename + ".json")).read_text())[
            "source"
        ]
        assert source["rev"] == nodes[inputs[input_name]]["locked"]["rev"]
        assert source["narHash"] == nodes[inputs[input_name]]["locked"]["narHash"]
