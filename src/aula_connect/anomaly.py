"""What Aula sent that a client does not know or could not read, said without Aula's data: of
what Aula sent, only an enumeration's raw value is kept."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class AnomalyKind(StrEnum):
    """The kinds of what a client met that it does not know or could not read.

    A later minor version may add a kind, so a caller handles one it does not know; a kind is
    never renamed or removed, and its value stays the same.
    """

    UNKNOWN_NOTIFICATION_AREA = "unknown_notification_area"
    """A notification whose area is missing or no name; the detail is "<missing>" where Aula sent
    none, or "<unrecognised>" where it sent something an unknown value keeps only by the name of its
    type. Any other area not known, such as "Calendar2" or 7, is an UNKNOWN_VALUE alone."""
    UNREADABLE_RESPONSE = "unreadable_response"
    """An answer that could not be read; the detail is what was read, in words, such as
    "notifications" or "weekly plans"."""
    API_VERSION_CHANGED = "api_version_changed"
    """Aula's API at a version the client was not made for; the detail is that version."""
    UNKNOWN_SHAPE = "unknown_shape"
    """An answer in a shape other than the one known; the detail is the request, a place in the
    answer and its type, such as "GET calendar.getEventById: data.newField (str)"; or, for an
    enumeration Aula sent none of where one is wanted, the method and the key, such as
    "calendar.getEventById type (null)"."""
    UNKNOWN_VALUE = "unknown_value"
    """A value of an enumeration that names none of its members; the detail and the field are the
    method and the key Aula sent it under, such as "presence.getDailyOverview status", and the
    value is the value."""


@dataclass(frozen=True)
class Anomaly:
    """One kind of thing the client met, with what it was, and when it was last met."""

    kind: AnomalyKind
    detail: str
    """What was met: an area, a read or a version, never any of Aula's data."""
    last_seen: datetime
    """When it was last met, in UTC."""
    field: str | None = None
    """For an UNKNOWN_VALUE, the method and the key Aula sent the value under; None for any other kind."""
    value: str | int | float | bool | None = None
    """For an UNKNOWN_VALUE, Aula's raw value, or the name of its type where it is no number, truth
    value or name, such as "dict"; None for any other kind."""
