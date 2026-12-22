"""Each enumeration read from Aula's answers, by the method and the key Aula sends it under.

An enumeration is open: a value Aula sends that names none of its members is read as unknown,
apart from none.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from typing import Any

from ..unknown import AulaUnknown, raw_value
from .aula_calendar_models import AulaEventResponse, AulaLessonStatus
from .aula_message_thread_models import AulaMessageType
from .aula_notification_models import NotificationArea, NotificationEventType, NotificationType
from .aula_post_models import AulaMediaType, AulaOpeningHoursType
from .aula_presence_models import AulaPresenceActivityType, AulaPresencePermission, AulaPresenceStatus
from .aula_presence_plan_models import AulaRepeatPattern
from .constants import AulaCalendarEventType, AulaWeeklyPlanTaskType


@dataclass(frozen=True)
class OpenEnum[E: Enum]:
    """An enumeration read from the key `field` names."""

    field: str
    """The method and the key Aula sends the value under, such as "presence.getDailyOverview status"."""
    kind: type[E]

    def member(self, value: object) -> E | None:
        """The member whose value is `value`, of the same type: 1.0 and True are no member of 1."""
        return next((member for member in self.kind if type(member.value) is type(value) and member.value == value), None)

    def read(self, value: object) -> E | AulaUnknown:
        """The member whose value is `value`; unknown where none is."""
        found = self.member(value)
        return AulaUnknown(self.field, raw_value(value)) if found is None else found

    def read_nullable(self, value: object) -> E | AulaUnknown | None:
        """The member whose value is `value`; None for None, and unknown where no member is."""
        return None if value is None else self.read(value)


DAILY_OVERVIEW_STATUS = OpenEnum("presence.getDailyOverview status", AulaPresenceStatus)
OPENING_HOURS_TYPE = OpenEnum("presence.getOpeningHoursByInstitutionCodes type", AulaOpeningHoursType)
CALENDAR_EVENT_TYPE = OpenEnum("calendar.getEventsByProfileIdsAndResourceIds type", AulaCalendarEventType)
EVENT_RESPONSE_STATUS = OpenEnum("calendar.getEventsByProfileIdsAndResourceIds responseStatus", AulaEventResponse)
LESSON_STATUS = OpenEnum("calendar.getEventsByProfileIdsAndResourceIds lessonStatus", AulaLessonStatus)
EVENT_TYPE = OpenEnum("calendar.getEventById type", AulaCalendarEventType)
EVENT_RESPONSE = OpenEnum("calendar.getEventById responseType", AulaEventResponse)
PLAN_ACTIVITY_TYPE = OpenEnum("presence.getPresenceTemplates activityType", AulaPresenceActivityType)
PLAN_REPEAT_PATTERN = OpenEnum("presence.getPresenceTemplates repeatPattern", AulaRepeatPattern)
PRESENCE_PERMISSION = OpenEnum("presence.getPresenceConfigurationByChildIds permission", AulaPresencePermission)
WEEKLY_PLAN_TASK_TYPE = OpenEnum("/aulaapi/relatedweekplan/all type", AulaWeeklyPlanTaskType)
MESSAGE_TYPE = OpenEnum("messaging.getMessagesForThread messageType", AulaMessageType)
MESSAGE_MEDIA_TYPE = OpenEnum("messaging.getMessagesForThread mediaType", AulaMediaType)
POST_MEDIA_TYPE = OpenEnum("posts.getAllPosts mediaType", AulaMediaType)
NOTIFICATION_AREA = OpenEnum("notifications.getNotificationsForActiveProfile notificationArea", NotificationArea)
NOTIFICATION_EVENT_TYPE = OpenEnum("notifications.getNotificationsForActiveProfile notificationEventType", NotificationEventType)
NOTIFICATION_TYPE = OpenEnum("notifications.getNotificationsForActiveProfile notificationType", NotificationType)

OPEN_ENUMS: Mapping[str, OpenEnum[Any]] = {
    kind.field: kind
    for kind in (
        DAILY_OVERVIEW_STATUS,
        OPENING_HOURS_TYPE,
        CALENDAR_EVENT_TYPE,
        EVENT_RESPONSE_STATUS,
        LESSON_STATUS,
        EVENT_TYPE,
        EVENT_RESPONSE,
        PLAN_ACTIVITY_TYPE,
        PLAN_REPEAT_PATTERN,
        PRESENCE_PERMISSION,
        WEEKLY_PLAN_TASK_TYPE,
        MESSAGE_TYPE,
        MESSAGE_MEDIA_TYPE,
        POST_MEDIA_TYPE,
        NOTIFICATION_AREA,
        NOTIFICATION_EVENT_TYPE,
        NOTIFICATION_TYPE,
    )
}
"""Every enumeration read from Aula, by its field; each unknown value a parsed answer holds is of one of them."""


def known_value(field: str, value: object) -> bool:
    """Whether `value` is one of the members of the enumeration read from `field`.

    Raises:
        KeyError: No enumeration is read from `field`.
    """
    return OPEN_ENUMS[field].member(value) is not None
