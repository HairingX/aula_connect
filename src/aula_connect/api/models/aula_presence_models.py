"""Aula's presence module, its coming and going: a child's status, what a guardian may do, and how a child is reported sick."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from enum import IntEnum, StrEnum
from typing import TYPE_CHECKING

from ..unknown import AulaUnknown

if TYPE_CHECKING:
    from .aula_profile_models import AulaChildProfile


class AulaPresenceStatus(IntEnum):
    """A child's presence status, as Aula numbers it."""
    NOT_PRESENT = 0
    SICK = 1
    REPORTED_ABSENT = 2
    PRESENT = 3
    FIELDTRIP = 4
    SLEEPING = 5
    SPARE_TIME_ACTIVITY = 6
    PHYSICAL_PLACEMENT = 7
    CHECKED_OUT = 8


class AulaPresenceModuleType(StrEnum):
    """A part of the presence module an institution switches on or off, by Aula's name."""
    PICKUP_TIMES = "pickup_times"
    DROP_OFF_TIME = "drop_off_time"
    DAILY_MESSAGE = "daily_message"
    REPORT_SICK = "report_sick"
    VACATION = "vacation"
    FIELD_TRIP = "field_trip"
    SPARE_TIME_ACTIVITY = "spare_time_activity"
    LOCATION = "location"
    SLEEP = "sleep"
    PICKUP_TYPE = "pickup_type"


class AulaPresenceActivityType(IntEnum):
    """How a child goes home on a day, as Aula numbers it."""
    PICKED_UP_BY = 0
    """Fetched by someone, named in the plan."""
    SELF_DECIDER = 1
    """Goes when it decides, within an interval."""
    SEND_HOME = 2
    """Sent home at a time."""
    GO_HOME_WITH = 3
    """Goes home with another child, named in the plan."""


class AulaPresencePermission(StrEnum):
    """What a guardian may do with a part of the presence module."""
    DEACTIVATED = "deactivated"
    READABLE = "readable"
    EDITABLE = "editable"


@dataclass
class AulaPresenceConfiguration:
    """What a child's guardian may see and do in the presence module, on the guardian's dashboard."""
    child_id: int
    """The child's institution profile id."""
    modules: dict[str, AulaPresencePermission | AulaUnknown] = field(default_factory=lambda: {})
    """The permission of each part, by Aula's name of it; a part Aula does not name is deactivated."""
    pickup: bool = False
    """Whether the child may be fetched by someone named."""
    go_home_with: bool = False
    """Whether the child may go home with another child."""
    self_decider: bool = False
    """Whether the child may go when it decides, within an interval."""
    send_home: bool = False
    """Whether the child may be sent home at a time."""

    def activity_types(self) -> list[AulaPresenceActivityType]:
        """The ways the child may go home, in the order Aula's portal offers them."""
        offered = (
            (self.pickup, AulaPresenceActivityType.PICKED_UP_BY),
            (self.self_decider, AulaPresenceActivityType.SELF_DECIDER),
            (self.send_home, AulaPresenceActivityType.SEND_HOME),
            (self.go_home_with, AulaPresenceActivityType.GO_HOME_WITH),
        )
        return [kind for on, kind in offered if on]

    def permission(self, module: str) -> AulaPresencePermission | AulaUnknown:
        """The permission of the part `module`, such as `AulaPresenceModuleType.REPORT_SICK`."""
        return self.modules.get(module, AulaPresencePermission.DEACTIVATED)

    def editable(self, module: str) -> bool:
        """Whether the guardian may change the part `module`; not where its permission is unknown."""
        return self.permission(module) is AulaPresencePermission.EDITABLE


class AulaSickReportRoute(StrEnum):
    """Where a child is reported sick."""
    AULA = "aula"
    """Aula's own presence module."""
    TABULEX = "tabulex"
    """IST's Tabulex, through its widget in Aula."""
    NONE = "none"
    """Nowhere this library knows of."""


def sick_route_of(configurations: Iterable[AulaPresenceConfiguration], child: AulaChildProfile, has_tabulex: bool) -> AulaSickReportRoute:
    """Where `child` is reported sick, by its presence configurations and whether the login has
    IST's widget into Tabulex: in Aula's presence module where the guardian's dashboard may change
    the part `report_sick`; else through Tabulex, where the login has its widget; else nowhere known."""
    if any(found.child_id == child.id and found.editable(AulaPresenceModuleType.REPORT_SICK) for found in configurations):
        return AulaSickReportRoute.AULA
    return AulaSickReportRoute.TABULEX if has_tabulex else AulaSickReportRoute.NONE


@dataclass(frozen=True)
class AulaSickReportCheck:
    """What reporting a child sick would do, found without sending anything."""
    route: AulaSickReportRoute
    found: bool
    """Whether the child is found where it would be reported: in Aula always; in Tabulex by its name, at
    the institution Aula has it at."""
    sick_today: bool | None
    """Whether it is reported sick there today already; None where that cannot be told."""
    request: str | None
    """The request a report would send, by its method and endpoint; None where none would be sent."""
    same_institution: bool | None = None
    """Whether the child is at the institution Aula has it at: by Aula itself always; in Tabulex,
    True where it is found there, False where a child of its name is only at another institution,
    None where Tabulex has no child of its name."""
