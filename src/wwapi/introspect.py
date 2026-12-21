# wwapi/introspect.py

"""Read WWProject's operations from its methods: their names, kinds, parameters and docstrings.

The MCP server makes a tool of each one with a JSON Schema built from this, and the CLI makes a command of each one,
so a new operation only has to be written once, as a method.
"""

import inspect
import json
import re
from collections.abc import Callable
import types
import typing
from dataclasses import dataclass
from typing import Any, Literal, Union, get_args, get_origin

_MISSING = inspect.Parameter.empty

@dataclass(frozen=True)
class Param:
    """One parameter of an operation."""
    name: str
    hint: Any
    default: Any
    description: str

    @property
    def required(self) -> bool:
        return self.default is _MISSING

@dataclass(frozen=True)
class Operation:
    """One API operation: a WWProject method marked with `operation` or `mutation`."""
    name: str
    kind: str
    description: str
    params: tuple[Param, ...]

def docstring_parts(doc: str | None) -> tuple[str, dict[str, str]]:
    """Split a docstring into its description, and the text of each `:param name:` line (with the lines that continue it)."""
    doc = inspect.cleandoc(doc or "")
    description: list[str] = []
    params: dict[str, str] = {}
    current: str | None = None
    in_fields = False
    for line in doc.splitlines():
        field = re.match(r":(\w+)(?:\s+(\w+))?:\s*(.*)", line.strip())
        if field:
            in_fields = True
            current = field.group(2) if field.group(1) == "param" else None
            if current is not None:
                params[current] = field.group(3)
        elif in_fields:
            if current is not None and line.strip():
                params[current] += " " + line.strip()
        else:
            description.append(line)
    return "\n".join(description).strip(), params

def operations(cls: type) -> list[Operation]:
    """Every operation on a class, in the order they're defined, from the base class out."""
    found: list[Operation] = []
    seen: set[str] = set()
    for klass in reversed(cls.__mro__):
        for name, member in vars(klass).items():
            kind = getattr(member, "_ww_operation", None)
            if kind is None or name in seen:
                continue
            seen.add(name)
            method = getattr(cls, name)
            description, param_docs = docstring_parts(method.__doc__)
            hints = typing.get_type_hints(method)
            params = tuple(Param(p.name, hints.get(p.name, Any), p.default, param_docs.get(p.name, ""))
                           for p in inspect.signature(method).parameters.values() if p.name != "self")
            found.append(Operation(name, kind, description, params))
    return found

def is_optional(hint: Any) -> bool:
    return type(None) in _union_args(hint)

def _union_args(hint: Any) -> tuple:
    if get_origin(hint) in (Union, types.UnionType):
        return get_args(hint)
    return (hint,)

_SIMPLE = {bool: "boolean", int: "integer", float: "number", str: "string"}

def json_schema(hint: Any) -> dict:
    """The JSON Schema for values of a type hint, as far as the API's parameters use them."""
    if hint is Any:
        return {}
    args = [arg for arg in _union_args(hint) if arg is not type(None)]
    nullable = is_optional(hint)
    if len(args) > 1:
        schemas = [json_schema(arg) for arg in args]
        if all(set(schema) == {"type"} and isinstance(schema["type"], str) for schema in schemas):
            schema: dict = {"type": [s["type"] for s in schemas] + (["null"] if nullable else [])}
            return schema
        return {"anyOf": schemas + ([{"type": "null"}] if nullable else [])}
    hint = args[0]
    schema = _one(hint)
    if nullable:
        if isinstance(schema.get("type"), str) and "enum" not in schema:
            schema["type"] = [schema["type"], "null"]
        else:
            schema = {"anyOf": [schema, {"type": "null"}]}
    return schema

_JSON_TYPES: dict[str, Callable[[Any], bool]] = {
    "string": lambda v: isinstance(v, str),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "boolean": lambda v: isinstance(v, bool),
    "array": lambda v: isinstance(v, list),
    "object": lambda v: isinstance(v, dict),
    "null": lambda v: v is None,
}

def schema_problem(schema: dict, value: Any) -> str | None:
    """What's wrong with a value for a schema json_schema made, or None if it fits. Only the parts json_schema writes are checked."""
    if "anyOf" in schema:
        return None if any(schema_problem(s, value) is None for s in schema["anyOf"]) else f"{json.dumps(value)} isn't any of the allowed kinds"
    types = schema.get("type")
    if types is not None:
        allowed = [types] if isinstance(types, str) else list(types)
        if not any(_JSON_TYPES[t](value) for t in allowed if t in _JSON_TYPES):
            return f"{json.dumps(value)} isn't {' or '.join(allowed)}"
    if "enum" in schema and value not in schema["enum"]:
        return f"{json.dumps(value)} isn't one of {', '.join(json.dumps(v) for v in schema['enum'])}"
    if isinstance(value, list) and "items" in schema:
        for number, item in enumerate(value):
            problem = schema_problem(schema["items"], item)
            if problem is not None:
                return f"item {number}: {problem}"
    return None

def _one(hint: Any) -> dict:
    if hint in _SIMPLE:
        return {"type": _SIMPLE[hint]}
    origin = get_origin(hint)
    if origin is Literal:
        values = list(get_args(hint))
        return {"type": "string", "enum": values} if all(isinstance(v, str) for v in values) else {"enum": values}
    if origin in (list, tuple) or hint in (list, tuple):
        args = get_args(hint)
        return {"type": "array", "items": json_schema(args[0])} if args else {"type": "array"}
    if origin is dict or hint is dict:
        return {"type": "object"}
    return {}

def input_schema(operation: Operation) -> dict:
    """The JSON Schema for an operation's arguments, with each parameter's description from the docstring."""
    properties: dict[str, dict] = {}
    for param in operation.params:
        schema = json_schema(param.hint)
        if not param.required and param.default is not None:
            schema["default"] = param.default
        if param.description:
            schema["description"] = param.description
        properties[param.name] = schema
    schema = {"type": "object", "properties": properties, "additionalProperties": False}
    required = [param.name for param in operation.params if param.required]
    if required:
        schema["required"] = required
    return schema
