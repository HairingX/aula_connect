"""A calendar event as Aula tells it alone: its description, organisers, invitations and answers."""

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import List

from ..unknown import AulaUnknown
from .aula_calendar_models import AulaCalendarEventTimeSlotEntryIndex
from .aula_parser import local_day
from .constants import AulaCalendarEventType

EVENT_ANSWERS = ("accepted", "declined")
"""The answers a guardian gives an invitation, as Aula's portal offers them: no "tentative"."""

PARTICIPANTS_MAX = 20
"""The most adults, and the most children, Aula's portal lets a guardian say come."""


class AulaEventResponse(StrEnum):
    """An invitation's answer, as Aula names it."""
    WAITING = "waiting"
    """Not answered."""
    ACCEPTED = "accepted"
    DECLINED = "declined"
    TENTATIVE = "tentative"
    """Maybe, which Aula's portal offers only to an employee."""
    BLOCKED = "blocked"
    """A time the organiser blocked."""


@dataclass
class AulaEventInvitation:
    """One invitation to an event and its answer, by the institution profile invited, not by name."""
    institution_profile_id: int
    response: AulaEventResponse | AulaUnknown
    answered_at: datetime | None
    role: str = ""
    """The role of the one invited, such as "guardian", "child" or "employee"."""
    adults: int | None = None
    """How many adults the answer says come, where the event asks; None where it tells none."""
    children: int | None = None
    """How many children the answer says come, where the event asks; None where it tells none."""


@dataclass
class AulaEventBooking:
    """A time booked in an event's time slots, by whom and for whom."""
    concerning_profile_id: int
    """The institution profile of the child the time is for."""
    institution_profile_id: int | None
    """The institution profile of whoever booked it; None where Aula tells none, as for a time blocked."""
    time: AulaCalendarEventTimeSlotEntryIndex
    location: str | None


@dataclass
class AulaEventTime:
    """One time to choose in a time slot, and how much room it has left."""
    index: int
    """Its place among the slot's times, counted from 0, as a booking names it."""
    start_datetime: datetime
    end_datetime: datetime
    free: int
    """How many more can book it: the room for each time, less those booked and blocked."""
    blocked: bool
    """Whether the organiser has blocked some of it."""
    booked_for: List[int] = field(default_factory=list[int])
    """The institution profiles of the children it is booked for."""


@dataclass
class AulaEventTimeSlot:
    """A slot of a meeting's times, such as one afternoon, at one place."""
    id: int
    times: List[AulaEventTime]
    location: str | None
    """The place, by the name Aula's portal shows; None where it tells none."""

    def time(self, index: int) -> AulaEventTime | None:
        """The time at `index`; None where the slot has none."""
        return next((found for found in self.times if found.index == index), None)


@dataclass
class AulaEventDetail:
    """A calendar event as Aula tells it alone.

    The invitations are kept without the names of those invited, and the bookings and times
    without the names of those they are for.
    """
    id: int
    title: str
    type: AulaCalendarEventType | AulaUnknown
    all_day: bool
    start_datetime: datetime
    end_datetime: datetime
    description_html: str
    institution_name: str
    location: str | None
    creator_name: str
    creator_role: str
    """The creator's role at the institution, such as "teacher"."""
    co_organizer_names: List[str]
    invited_group_names: List[str]
    invitations: List[AulaEventInvitation]
    response_required: bool
    response_deadline: datetime | None
    deadline_exceeded: bool
    attachment_count: int
    private: bool
    deleted: bool
    bookings: List[AulaEventBooking]
    has_time_slots: bool = False
    """Whether it is a meeting, whose times are booked one for each child, not answered."""
    time_slots: List[AulaEventTimeSlot] = field(default_factory=list[AulaEventTimeSlot])
    participants_per_time: int = 1
    """How many can book each time of a meeting."""
    asks_participants: bool = False
    """Whether an answer says how many adults and children come."""
    max_participants: int | None = None
    """How many may come in all; None for no limit."""
    actual_participants: int | None = None
    """How many the answers say come; None where Aula tells none."""
    can_answer_for_series: bool = False
    """Whether a repeating event's invitation may be answered for every occurrence at once."""
    repeating: bool = False
    occurrence_date: date | None = None
    """The day of the occurrence Aula tells of, where it tells one."""

    @property
    def occurrence(self) -> date | None:
        """The occurrence the event is, where it repeats: the day it starts in the institution's
        time zone, by which Aula's portal reads and answers it; None where it does not repeat."""
        return local_day(self.start_datetime) if self.repeating else None

    def invitation_of(self, institution_profile_ids: List[int]) -> AulaEventInvitation | None:
        """The invitation of one of the institution profiles; None where none is invited."""
        return next((invitation for invitation in self.invitations if invitation.institution_profile_id in institution_profile_ids), None)

    def booking_for(self, child_institution_profile_id: int) -> AulaEventBooking | None:
        """The time booked for the child; None where none is."""
        return next((booking for booking in self.bookings if booking.concerning_profile_id == child_institution_profile_id), None)

    def time_slot(self, slot_id: int) -> AulaEventTimeSlot | None:
        """The time slot `slot_id`; None where the event has none by that id."""
        return next((slot for slot in self.time_slots if slot.id == slot_id), None)

    def booked_time(self, child_institution_profile_id: int) -> tuple[AulaEventTimeSlot, AulaEventTime] | None:
        """The slot and the time booked for the child; None where none is."""
        return next(
            ((slot, booked) for slot in self.time_slots for booked in slot.times if child_institution_profile_id in booked.booked_for),
            None,
        )
