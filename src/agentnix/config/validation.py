import json
from jsonschema import Draft202012Validator
from agentnix.errors import StackError
from agentnix.resources import data_path


def validate(value: dict, name: str = "config", *, partial=False) -> None:
    schema = json.loads((data_path("schemas") / f"{name}.schema.json").read_text())
    if partial and name == "config":
        for entry in ("content", "plugin", "provider", "mcp"):
            schema["$defs"][entry] = schema["$defs"][entry + "Overlay"]
    errors = sorted(Draft202012Validator(schema).iter_errors(value), key=lambda e: str(e.path))
    if errors:
        error = errors[0]
        # Do not echo invalid values: native settings may contain credentials.
        location = ".".join(map(str, error.absolute_path)) or "root"
        raise StackError(f"Invalid {name} at {location}: violates {error.validator} constraint")
