"""A child's vacations a guardian registered, and the institution's requests to say whether a child comes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, time
from typing import List


@dataclass
class AulaVacation:
    """A vacation or time off a guardian registered for a child ("Ferie/fri"), whole days."""
    id: int
    """The id of the calendar event Aula keeps it as."""
    child_id: int
    """The child's institution profile id."""
    start_date: date
    end_date: date
    """The last day."""
    description: str | None
    is_editable: bool


@dataclass
class AulaVacationRequest:
    """A request from the institution to say whether a child comes on the days of a period ("Ferieanmodning")."""
    id: int | None
    response_id: int
    """The id the request is read and answered by."""
    child_id: int
    """The child's institution profile id."""
    title: str
    start_date: date
    end_date: date
    response_deadline: date | None
    """The last day it can be answered; None where it has none."""
    note_to_guardian: str | None
    missing_answer: bool
    """Whether it has not been answered yet."""
    is_editable: bool
    is_presence_times_required: bool | None

    def answerable(self, today: date) -> bool:
        """Whether it can be answered on `today`: editable, and its deadline not past."""
        return self.is_editable and (self.response_deadline is None or self.response_deadline >= today)


@dataclass
class AulaVacationDay:
    """Whether a child comes on one day of a vacation request, and its times where they are asked for."""
    day: date
    is_coming: bool | None
    """None where the day has not been answered."""
    entry_time: time | None = None
    exit_time: time | None = None

    def sends_times(self, request: AulaVacationRequestDetail) -> bool:
        """Whether answering `request` with this day sends its entry and exit times: where the
        child comes and the request asks for them."""
        return bool(self.is_coming) and request.is_presence_times_required

    def answered_in(self, request: AulaVacationRequestDetail) -> bool:
        """Whether `request`'s answer holds this day as answering it with the day sends it: whether
        the child comes, and its entry and exit times to the minute where they are sent."""
        found = next((day for day in request.days if day.day == self.day), None)
        if found is None or found.is_coming != self.is_coming:
            return False
        if not self.sends_times(request):
            return True
        return (_minute(found.entry_time), _minute(found.exit_time)) == (_minute(self.entry_time), _minute(self.exit_time))


@dataclass
class AulaVacationRequestDetail:
    """A vacation request, with its answer as it stands."""
    response_id: int
    child_id: int
    """The child's institution profile id."""
    start_date: date
    end_date: date
    response_deadline: date | None
    is_presence_times_required: bool
    """Whether a day the child comes is answered with its entry and exit times."""
    missing_answer: bool
    comment: str | None
    days: List[AulaVacationDay]
    """The days as answered, as Aula lists them."""


def _minute(value: time | None) -> time | None:
    return None if value is None else value.replace(second=0, microsecond=0)
