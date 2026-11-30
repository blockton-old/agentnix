from copy import deepcopy


def merge(base: dict, override: dict) -> dict:
    result = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and (
            key == "credential"
            or set(value) in ({"env"}, {"file"})
            or (
                key == "source"
                and "type" in value
                and value["type"] != result.get(key, {}).get("type")
            )
        ):
            result[key] = deepcopy(value)
        elif isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge(result[key], value)
        else:
            result[key] = deepcopy(value)
    return result
