"""A child's planned coming and going in Aula's presence module ("Komme/gå", its "Tider"), and who may fetch it."""

from dataclasses import dataclass
from datetime import date, time
from enum import StrEnum
from typing import List

from .aula_presence_models import AulaPresenceActivityType


class AulaRepeatPattern(StrEnum):
    """How often a plan repeats, by Aula's name."""
    NEVER = "never"
    WEEKLY = "weekly"
    EVERY_2_WEEKS = "every_2_weeks"
    """Every other week: the weeks of the same parity, by ISO week number, as the plan's first day."""


@dataclass(frozen=True)
class AulaSpareTimeActivity:
    """When a child goes to a spare time activity on a day."""
    start_time: time | None
    end_time: time | None
    comment: str | None = None


@dataclass
class AulaPresencePlan:
    """A child's plan for one day, as Aula's portal shows it in "Tider"."""
    id: int | None
    """The id of the plan the day is part of, which a repeat is deleted by; None where Aula tells none."""
    child_id: int
    """The child's institution profile id."""
    day: date
    activity_type: AulaPresenceActivityType | None
    """How the child goes home; None where no way is planned, or Aula tells one this library does not know."""
    entry_time: time | None
    """When the child comes."""
    exit_time: time | None
    """When the child goes, or is fetched or sent home."""
    exit_with: str | None
    """Who fetches the child, or the child it goes home with, as the guardian chose it."""
    self_decider_start: time | None
    self_decider_end: time | None
    """The interval within which a child that decides itself goes."""
    comment: str | None
    spare_time_activity: AulaSpareTimeActivity | None
    repeat_pattern: AulaRepeatPattern | None
    """How the plan repeats; None where Aula tells a pattern this library does not know."""
    repeat_from: date | None
    """The first day of the plan the day is part of."""
    repeat_to: date | None
    """The last day of a repeating plan; None where it repeats with no end."""
    on_vacation: bool
    """Whether the child is registered on vacation that day."""
    default_entry_time: bool
    """Whether the entry time is the one the institution sets, not one planned."""
    default_exit_time: bool
    """Whether the exit time is the one the institution sets, not one planned."""
    outside_opening_hours: bool
    """Whether a time planned is outside the institution's opening hours."""

    @property
    def repeats(self) -> bool:
        """Whether the day is part of a plan that repeats."""
        return self.repeat_pattern not in (None, AulaRepeatPattern.NEVER)


@dataclass(frozen=True)
class AulaPresencePlanChange:
    """A child's plan for a day as a guardian saves it, from that day on where it repeats."""
    day: date
    activity_type: AulaPresenceActivityType | None
    """How the child goes home; None where the institution offers no way to choose."""
    entry_time: time | None = None
    exit_time: time | None = None
    exit_with: str | None = None
    """Who fetches the child, or the child it goes home with as Aula's list names it."""
    self_decider_start: time | None = None
    self_decider_end: time | None = None
    comment: str | None = None
    spare_time_activity: AulaSpareTimeActivity | None = None
    repeat_pattern: AulaRepeatPattern = AulaRepeatPattern.NEVER
    repeat_to: date | None = None
    """The last day it repeats on; None for no end. Aula's portal sends a repeating plan's end
    with a day of it changed alone too."""


@dataclass(frozen=True)
class AulaPresencePlanOverlap:
    """The period of plans saved before that a repeating plan would overlap, and overwrite."""
    start: date
    end: date | None
    """None where the period has no end."""


@dataclass(frozen=True)
class AulaRelatedPerson:
    """A person Aula relates to a child, such as a parent, who may fetch it."""
    name: str
    relation: str | None
    institution_profile_id: int | None


@dataclass(frozen=True)
class AulaPickupSuggestion:
    """A name a guardian saved as one who may fetch a child."""
    id: int
    """The id it is deleted by."""
    name: str
    child_id: int


@dataclass
class AulaPickupResponsibles:
    """Who may fetch a child: the people Aula relates to it, and the names saved for it."""
    child_id: int
    related_persons: List[AulaRelatedPerson]
    suggestions: List[AulaPickupSuggestion]


@dataclass(frozen=True)
class AulaGoHomeWithChild:
    """A child another child may go home with."""
    name: str
    main_group: str | None

    @property
    def exit_with(self) -> str:
        """The child as a plan names it, "name (main group)" as Aula's portal does, the name alone without a group."""
        return f"{self.name} ({self.main_group})" if self.main_group else self.name
