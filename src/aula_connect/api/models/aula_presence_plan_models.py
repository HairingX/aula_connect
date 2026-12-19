"""A child's planned coming and going in Aula's presence module, its tab of times, and who may fetch it."""

from dataclasses import dataclass
from datetime import date, time
from enum import StrEnum
from typing import List

from ..unknown import AulaUnknown
from .aula_presence_models import AulaPresenceActivityType, AulaPresenceConfiguration, AulaPresenceModuleType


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
    """A child's plan for one day, as Aula's portal shows it in its tab of times."""
    id: int | None
    """The id of the plan the day is part of, which a repeat is deleted by; None where Aula tells none."""
    child_id: int
    """The child's institution profile id."""
    day: date
    activity_type: AulaPresenceActivityType | AulaUnknown | None
    """How the child goes home; None where no way is planned."""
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
    repeat_pattern: AulaRepeatPattern | AulaUnknown | None
    """How the plan repeats; None where Aula tells none."""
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
        """Whether the day is part of a plan that repeats by a pattern known."""
        return self.repeat_pattern in (AulaRepeatPattern.WEEKLY, AulaRepeatPattern.EVERY_2_WEEKS)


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

    def entry_sent(self, configuration: AulaPresenceConfiguration) -> time | None:
        """The entry time saving the change sends: none with no way home, nor where the guardian
        may not change it, as the institution sets it then."""
        if self.activity_type is None or not configuration.editable(AulaPresenceModuleType.DROP_OFF_TIME):
            return None
        return self.entry_time

    def exit_sent(self, configuration: AulaPresenceConfiguration) -> time | None:
        """The exit time saving the change sends: none with no way home, for a child that decides
        itself, nor where the guardian may not change it, as the institution sets it then."""
        if self.activity_type in (None, AulaPresenceActivityType.SELF_DECIDER):
            return None
        return self.exit_time if configuration.editable(AulaPresenceModuleType.PICKUP_TIMES) else None

    def saved_in(self, plan: AulaPresencePlan, configuration: AulaPresenceConfiguration) -> bool:
        """Whether `plan` holds what saving the change sends, by `configuration`: each part it
        sends, and nothing of what it does not, such as a time the institution sets. Texts are
        compared by their words, as Aula may trim them."""
        kind = self.activity_type
        sent: list[tuple[object, object]] = [
            (_words(plan.comment), _words(self.comment)),
            (plan.repeat_pattern or AulaRepeatPattern.NEVER, self.repeat_pattern),
        ]
        if self.repeat_pattern is not AulaRepeatPattern.NEVER:
            sent.append((plan.repeat_to, self.repeat_to))
        if kind is not None:
            sent.append((plan.activity_type, kind))
        for found, given in ((plan.entry_time, self.entry_sent(configuration)), (plan.exit_time, self.exit_sent(configuration))):
            if given is not None:
                sent.append((found, given))
        if kind in (AulaPresenceActivityType.PICKED_UP_BY, AulaPresenceActivityType.GO_HOME_WITH):
            sent.append((_words(plan.exit_with), _words(self.exit_with)))
        if kind is AulaPresenceActivityType.SELF_DECIDER:
            sent.append(((plan.self_decider_start, plan.self_decider_end), (self.self_decider_start, self.self_decider_end)))
        spare, found_spare = self.spare_time_activity, plan.spare_time_activity
        if spare is not None:
            sent.append((
                None if found_spare is None else (found_spare.start_time, found_spare.end_time, _words(found_spare.comment)),
                (spare.start_time, spare.end_time, _words(spare.comment)),
            ))
        return all(found == given for found, given in sent)


def _words(text: str | None) -> str:
    """A text by its words, one space between each; none for none."""
    return " ".join((text or "").split())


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
