"""Turns a Pydantic model into the JSON-schema subset that all three providers accept.

Limits such as 0-100 are described in words, because Claude rejects `minimum` and `maximum`.
The Pydantic model still enforces them when the answer arrives.
"""
from pydantic import BaseModel

_KEEP = {"type", "enum", "const", "description", "anyOf"}


def output_schema(model: type[BaseModel]) -> dict:
    full = model.model_json_schema()
    definitions = full.get("$defs", {})

    def convert(node: dict) -> dict:
        if "$ref" in node:
            return convert(definitions[node["$ref"].rsplit("/", 1)[-1]])
        result = {k: v for k, v in node.items() if k in _KEEP}
        if "anyOf" in result:
            result["anyOf"] = [convert(option) for option in result["anyOf"]]
        if "const" in result:  # a Literal with one value
            result["enum"] = [result.pop("const")]
        if "items" in node:
            result["items"] = convert(node["items"])
        if "properties" in node:
            result["properties"] = {name: convert(child) for name, child in node["properties"].items()}
            result["required"] = list(node["properties"])
            result["additionalProperties"] = False
        return result

    return convert(full)
