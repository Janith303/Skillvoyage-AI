"""Tool definition and argument-parsing helpers shared by every agent."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Any

from skillvoyage.domain.models import SpeakingLevel
from skillvoyage.errors import ValidationError
from skillvoyage.llm.base import ToolSpec

ToolHandler = Callable[[dict[str, Any]], Any]


@dataclass(frozen=True, slots=True)
class Tool:
    """A capability an agent can use: a schema for the model plus the code that runs it."""

    name: str
    description: str
    parameters: dict[str, Any]
    handler: ToolHandler

    def spec(self) -> ToolSpec:
        """Return the model-facing description of this tool."""
        return ToolSpec(self.name, self.description, self.parameters)


def object_schema(
    properties: Mapping[str, Mapping[str, Any]], required: Sequence[str] = ()
) -> dict[str, Any]:
    """Build a JSON Schema ``object`` for a tool's parameters."""
    return {
        "type": "object",
        "properties": {name: dict(prop) for name, prop in properties.items()},
        "required": list(required),
    }


def arg_int(args: Mapping[str, Any], key: str) -> int:
    """Read a required integer argument."""
    value = args.get(key)
    if isinstance(value, bool) or value is None:
        msg = f"Argument {key!r} must be an integer"
        raise ValidationError(msg)
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        msg = f"Argument {key!r} must be an integer"
        raise ValidationError(msg) from exc


def arg_str(args: Mapping[str, Any], key: str) -> str:
    """Read a required, non-empty string argument."""
    value = args.get(key)
    if not isinstance(value, str) or not value.strip():
        msg = f"Argument {key!r} must be a non-empty string"
        raise ValidationError(msg)
    return value.strip()


def arg_optional_str(args: Mapping[str, Any], key: str) -> str | None:
    """Read an optional string argument."""
    value = args.get(key)
    if value is None or value == "":
        return None
    return arg_str(args, key)


def arg_str_list(args: Mapping[str, Any], key: str) -> list[str]:
    """Read a required list of non-empty strings."""
    value = args.get(key)
    if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
        msg = f"Argument {key!r} must be a list of non-empty strings"
        raise ValidationError(msg)
    return [v.strip() for v in value]


def arg_enum[E: Enum](args: Mapping[str, Any], key: str, enum_type: type[E]) -> E:
    """Read an argument that must be one of an enum's values."""
    raw = args.get(key)
    try:
        return enum_type(raw)
    except ValueError as exc:
        allowed = ", ".join(str(member.value) for member in enum_type)
        msg = f"Argument {key!r} must be one of: {allowed}"
        raise ValidationError(msg) from exc


def arg_level(args: Mapping[str, Any], key: str = "level") -> SpeakingLevel:
    """Read a speaking level (1, 2 or 3)."""
    number = arg_int(args, key)
    try:
        return SpeakingLevel(number)
    except ValueError as exc:
        msg = f"Argument {key!r} must be 1, 2 or 3"
        raise ValidationError(msg) from exc


def arg_float_map(args: Mapping[str, Any], key: str) -> dict[str, float]:
    """Read an object whose values are all numbers."""
    value = args.get(key)
    if not isinstance(value, dict):
        msg = f"Argument {key!r} must be an object of numbers"
        raise ValidationError(msg)
    result: dict[str, float] = {}
    for name, number in value.items():
        if isinstance(number, bool) or not isinstance(number, int | float):
            msg = f"Value for {name!r} in {key!r} must be a number"
            raise ValidationError(msg)
        result[str(name)] = float(number)
    return result
