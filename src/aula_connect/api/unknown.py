"""A value Aula sent for an enumeration that names none of its members, kept apart from none."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass
from typing import cast

_NAME = re.compile(r"[A-Za-z0-9_-]{0,64}")

NONE_SENT = type(None).__name__
"""The value of an unknown value where Aula sent none, or null, under a key that must have one."""


@dataclass(frozen=True)
class AulaUnknown:
    """A value Aula sent where an enumeration is read, that none of its members has.

    It is never None. A value Aula leaves out, or sends as null, is None where a field may be none,
    and unknown with the value `NONE_SENT` where it may not.
    """

    field: str
    """The method and the key Aula sent the value under, such as "presence.getDailyOverview status"."""
    value: str | int | float | bool
    """Aula's raw value; the name of its type where it is no number, truth value or name, so that
    nothing else Aula sends is kept, such as "dict" for an object or "str" for a text with spaces."""


def raw_value(value: object) -> str | int | float | bool:
    """`value` as an unknown value keeps it: as it is where it is a number, a truth value or a
    name of up to 64 letters, digits, "_" and "-"; else the name of its type."""
    if isinstance(value, bool | int | float):
        return value
    if isinstance(value, str) and _NAME.fullmatch(value):
        return value
    return type(value).__name__


def unknown_values(model: object) -> list[AulaUnknown]:
    """Every unknown value in `model`, a parsed answer: in its dataclasses, lists, tuples and the
    values of its dicts, in the order they are held."""
    found: list[AulaUnknown] = []

    def walk(item: object) -> None:
        if isinstance(item, AulaUnknown):
            found.append(item)
        elif is_dataclass(item) and not isinstance(item, type):
            for held in fields(item):
                walk(getattr(item, held.name))
        elif isinstance(item, list | tuple):
            for inner in cast(list[object], item):
                walk(inner)
        elif isinstance(item, Mapping):
            for inner in cast(Mapping[object, object], item).values():
                walk(inner)

    walk(model)
    return found
