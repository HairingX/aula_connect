"""Reading Aula's notifications into the models."""

from collections.abc import Mapping
from dataclasses import fields
from typing import Any, List, cast
import logging

from ..responses.get_notifications_response import AulaGetNotificationsResponse, AulaNotificationData

from .aula_notification_models import (
    AulaAlbumNotification,
    AulaCalendarEventNotification,
    AulaGalleryNotification,
    AulaMessageNotification,
    AulaNotification,
    AulaPostNotification,
    AulaPresenceNotification,
    notification_model,
)
from .aula_open_enums import NOTIFICATION_AREA, NOTIFICATION_EVENT_TYPE, NOTIFICATION_TYPE, OpenEnum
from .aula_parser import AulaParser

_LOGGER = logging.getLogger(__name__)

_ENUMS: Mapping[str, OpenEnum[Any]] = {
    "notificationArea": NOTIFICATION_AREA,
    "notificationEventType": NOTIFICATION_EVENT_TYPE,
    "notificationType": NOTIFICATION_TYPE,
}
"""The enumeration each key of a notification read as one is read from."""


def _at(data: Mapping[str, Any], path: str) -> Any:
    """What `data` holds at `path`, such as "content.html"; None where any part is missing."""
    found: Any = data
    for name in path.split("."):
        found = cast(Mapping[str, Any], found).get(name) if isinstance(found, Mapping) else None
    return found


class AulaNotificationParser(AulaParser):
    """Reads Aula's notifications."""

    @staticmethod
    def parse_as[T: AulaNotification](model: type[T], data: Mapping[str, Any]) -> T:
        """`data` read into `model`, each field from where Aula sends it.

        Raises:
            ValueError: The notification has no id.
        """
        values = {item.name: AulaNotificationParser._read(item.metadata["read"], item.metadata["aula"], _at(data, item.metadata["aula"])) for item in fields(model)}
        return model(**values)

    @staticmethod
    def _read(kind: str, key: str, value: Any) -> Any:
        """`value`, sent under `key`, read as a field of `kind`: None where Aula sent none, or a value
        of another kind but for an enumeration, where it is unknown."""
        match kind:
            case "enum":
                return _ENUMS[key].read_nullable(value)
            case "id":
                if not isinstance(value, str) or not value:
                    raise ValueError("A notification has no id")
                return value
            case "int":
                return value if isinstance(value, int) and not isinstance(value, bool) else None
            case "str":
                return value if isinstance(value, str) else None
            case "bool":
                return value if isinstance(value, bool) else None
            case "datetime":
                try:
                    return AulaParser._parse_nullable_datetime(value, fix_timezone=True) if isinstance(value, str) else None
                except ValueError:
                    return None
            case "ints":
                items = cast(List[Any], value) if isinstance(value, list) else None
                return None if items is None else [item for item in items if isinstance(item, int) and not isinstance(item, bool)]
            case _:
                items = cast(List[Any], value) if isinstance(value, list) else None
                return None if items is None else [item for item in items if isinstance(item, bool)]

    @staticmethod
    def parse_calendar_event(data: AulaNotificationData | None) -> AulaCalendarEventNotification | None:
        """A notification as the calendar's model, None for no data."""
        return AulaNotificationParser.parse_as(AulaCalendarEventNotification, data) if data else None

    @staticmethod
    def parse_message(data: AulaNotificationData | None) -> AulaMessageNotification | None:
        """A notification as the messages' model, None for no data."""
        return AulaNotificationParser.parse_as(AulaMessageNotification, data) if data else None

    @staticmethod
    def parse_post(data: AulaNotificationData | None) -> AulaPostNotification | None:
        """A notification as the posts' model, None for no data."""
        return AulaNotificationParser.parse_as(AulaPostNotification, data) if data else None

    @staticmethod
    def parse_presence(data: AulaNotificationData | None) -> AulaPresenceNotification | None:
        """A notification as the presence's model, None for no data."""
        return AulaNotificationParser.parse_as(AulaPresenceNotification, data) if data else None

    @staticmethod
    def parse_album(data: AulaNotificationData | None) -> AulaAlbumNotification | None:
        """A notification as the albums' model, None for no data."""
        return AulaNotificationParser.parse_as(AulaAlbumNotification, data) if data else None

    @staticmethod
    def parse_gallery(data: AulaNotificationData | None) -> AulaGalleryNotification | None:
        """A notification as the gallery's model, None for no data."""
        return AulaNotificationParser.parse_as(AulaGalleryNotification, data) if data else None

    @staticmethod
    def parse_notification(data: AulaNotificationData | None) -> AulaNotification | None:
        """A notification as the model of its event type where that is known, else of its area
        where that is known, else as what every notification has; None for no data.

        Raises:
            ValueError: The notification has no id.
        """
        if not data: return None
        model = notification_model(data.get("notificationArea"), data.get("notificationEventType"))
        if model is AulaNotification:
            _LOGGER.debug("Notification '%s' (%s) is not known", data.get("notificationArea"), data.get("notificationEventType"))
        return AulaNotificationParser.parse_as(model, data)

    @staticmethod
    def parse_notifications(data: List[AulaNotificationData] | None) -> List[AulaNotification]:
        """The notifications, leaving out those that cannot be read: those with no id."""
        if data is None: return []
        results: List[AulaNotification] = []
        for item in data:
            try:
                notification = AulaNotificationParser.parse_notification(item)
            except Exception as ex:
                _LOGGER.warning("Failed to parse a notification, skipping it: %s", type(ex).__name__)
                continue
            if notification is not None:
                results.append(notification)
        return results

    @staticmethod
    def parse_notification_response(data: AulaGetNotificationsResponse | None) -> List[AulaNotification]:
        """The notifications of Aula's answer to notifications.getNotificationsForActiveProfile."""
        if data is None: return []
        return AulaNotificationParser.parse_notifications(data["data"])
