import json
import tomlkit
import yaml
from agentnix.errors import StackError


def parse(text: str, format: str):
    try:
        value = (
            tomlkit.parse(text)
            if format == "toml"
            else (yaml.safe_load(text) if format == "yaml" else json.loads(text))
        )
    except Exception as exc:
        raise StackError(
            f"Cannot parse existing {format} configuration; file was not modified"
        ) from exc
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise StackError("Application configuration must contain an object")
    return value


def serialize(value: dict, format: str) -> str:
    if format == "toml":
        return tomlkit.dumps(value)
    if format == "yaml":
        return yaml.safe_dump(value, sort_keys=False)
    return json.dumps(value, indent=2, ensure_ascii=False) + "\n"


def leaves(value: dict, path: tuple = ()) -> dict:
    result = {}
    for key, item in value.items():
        here = (*path, key)
        if isinstance(item, dict) and item:
            result.update(leaves(item, here))
        else:
            result[here] = item
    return result


def lookup(value: dict, path: tuple) -> dict:
    for key in path:
        if not isinstance(value, dict) or key not in value:
            return {"present": False}
        value = value[key]
    # Convert format-specific scalar wrappers into JSON values.
    return {"present": True, "value": json.loads(json.dumps(value))}


def assign(value: dict, path: tuple, item: dict):
    parent = value
    for key in path[:-1]:
        if key not in parent:
            if not item["present"]:
                return
            parent[key] = {}
        if not isinstance(parent[key], dict):
            raise StackError("Managed configuration path conflicts with an existing scalar")
        parent = parent[key]
    if item["present"]:
        parent[path[-1]] = item["value"]
    else:
        parent.pop(path[-1], None)
