"""The events of Aula's calendar."""

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any, List, Optional

from ..unknown import AulaUnknown
from .aula_parser import local_day
from .constants import AulaCalendarEventType


class AulaEventResponse(StrEnum):
    """An invitation's answer, as Aula names it."""
    WAITING = "waiting"
    """Not answered."""
    ACCEPTED = "accepted"
    DECLINED = "declined"
    TENTATIVE = "tentative"
    """Maybe, which Aula's portal offers only to an employee."""
    BLOCKED = "blocked"


class AulaLessonStatus(StrEnum):
    """A lesson's status, as Aula names it; Aula's portal draws only a cancelled one as no lesson."""
    NORMAL = "normal"
    SUBSTITUTE = "substitute"
    """Held by a substitute teacher."""
    CANCELLED = "cancelled"
    ABSENT = "absent"
    TO_BE_DELETED = "to_be_deleted"
    WILL_BE_UPDATED = "will_be_updated"

@dataclass
class AulaCalendarEventTimeSlotEntryIndex:
    """One time a guardian can choose in a time slot."""
    end_datetime: datetime
    start_datetime: datetime

@dataclass
class AulaCalendarEventTimeSlotEntryAnswer:
    """The time a guardian chose in a time slot."""
    concerning_profile_id: int
    id: int
    inst_profile_id: int
    selected_time_slot_index: int

@dataclass
class AulaCalendarEventTimeSlotEntry:
    """A time slot of an event, with its times and the answers given."""
    answers: List[AulaCalendarEventTimeSlotEntryAnswer]
    end_date: datetime
    id: int
    start_date: datetime
    time_slot_indexes: List[AulaCalendarEventTimeSlotEntryIndex]

@dataclass
class AulaCalendarEventTimeSlot:
    """The time slots of an event guardians book a time in, such as a parents' meeting."""
    # Aula's childRequired is left out: its website reads belongs_to_profiles instead.
    time_slots: List[AulaCalendarEventTimeSlotEntry]

@dataclass
class AulaCalendarEventLessonParticipant:
    """A teacher/lecturer participating in a lesson.

    participant_role: Role in the lesson. Known values:
        - "primaryTeacher": The assigned teacher for this lesson
        - "substituteTeacher": A substitute teacher
    teacher_id: Unique teacher ID in Aula
    teacher_initials: Short initials (e.g. "JD")
    teacher_name: Full display name
    """
    participant_role: str
    teacher_id: int
    teacher_initials: str
    teacher_name: str

@dataclass
class AulaCalendarEventLesson:
    """Lesson metadata attached to a calendar event.

    lesson_id: Unique lesson identifier
    lesson_status: Status of the lesson, one of Aula's six; None where Aula sends none
    participants: List of teachers/lecturers for this lesson
    """
    lesson_id: str
    lesson_status: AulaLessonStatus | AulaUnknown | None
    participants: List[AulaCalendarEventLessonParticipant]

@dataclass
class AulaCalendarEventResource:
    """A resource assigned to an event.

    id: Resource ID in Aula
    name: Name of the room, area, or other location
    """
    id: int
    name: str

@dataclass
class AulaCalendarEvent:
    """A calendar event from the Aula API.

    all_day: Whether this is an all-day event
    belongs_to_profiles: Institution profile IDs this event applies to
    belongs_to_resources: Resources associated with the event. Always observed as empty array — purpose unknown.
    created_datetime: When the event was created
    end_datetime: Event end time
    has_attachments: Whether the event has file attachments
    id: Unique event ID
    requires_new_answer: Whether a new response is needed (for bookable meetings)
    repeating: Whether the event repeats, as Aula's portal tells it: by Aula's `repeating` being
        non-null. Each event listed is one occurrence, which starts on its own day.
    response_required: Whether a response is required from the guardian
    response_status: The guardian's answer to the event's invitation, one of Aula's answers to an
        invitation (`AulaEventResponse`); None where Aula sends none
    start_datetime: Event start time
    title: Event title/subject name
    type: Event type, such as a lesson (with lesson data), an event (a theme day, a trip, no
        lesson data) or a registered vacation (`presence_holiday`)
    """
    all_day: bool
    belongs_to_profiles: List[int]
    belongs_to_resources: List[Any]
    created_datetime: datetime
    end_datetime: datetime
    has_attachments: bool
    id: int
    requires_new_answer: bool
    response_required: bool
    start_datetime: datetime
    title: str
    type: AulaCalendarEventType | AulaUnknown
    lesson: Optional[AulaCalendarEventLesson|None] = None
    primary_resource: Optional[AulaCalendarEventResource|None] = None
    repeating: bool = False
    response_deadline: Optional[datetime|None] = None
    response_status: AulaEventResponse | AulaUnknown | None = None
    time_slot: Optional[AulaCalendarEventTimeSlot|None] = None

    @property
    def occurrence(self) -> date | None:
        """The occurrence the event is, where it repeats: the day it starts in the institution's
        time zone, by which Aula's portal reads and answers it; None where it does not repeat."""
        return local_day(self.start_datetime) if self.repeating else None