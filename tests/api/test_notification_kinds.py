"""Tests of reading every kind of Aula's notifications into its model, with made-up notifications."""

from __future__ import annotations

from dataclasses import fields
from pathlib import Path
from typing import Any, cast

import pytest

from aula_connect import AulaUnknown
from aula_connect.api.models.aula_notification_models import (
    AREA_MODELS,
    AULA_NOTIFICATION_TYPES,
    MODULE_AREAS,
    NOTIFICATION_MODELS,
    AulaAlbumNotification,
    AulaGalleryNotification,
    AulaInvitedToRepeatingEventNotification,
    AulaMessageNotification,
    AulaNewMediaNotification,
    AulaNotification,
    AulaNotificationBase,
    AulaPostNotification,
    AulaTaggedInMediaNotification,
    AulaVacationResponseRequiredNotification,
    AulaWidgetNotification,
    NotificationArea,
    NotificationEventType,
    NotificationModule,
    NotificationType,
    notification_model,
    opened_album,
    shown_media,
    shown_media_id,
    tagged_media_id,
    twin_key,
)
from aula_connect.api.models.aula_notification_parser import AulaNotificationParser
from aula_connect.api.models.aula_parser import AulaParser

WHEN = "2027-01-05T08:00:00+00:00"
FILLED: dict[str, object] = {"int": 123456, "str": "Tekst", "bool": True, "datetime": WHEN, "ints": [7, 8], "bools": [True, False]}
"""A value Aula could send for each kind of field."""


def _put(data: dict[str, Any], path: str, value: object) -> None:
    *within, name = path.split(".")
    for part in within:
        data = data.setdefault(part, {})
    data[name] = value


def _expected(kind: str, value: object) -> object:
    return AulaParser._parse_nullable_datetime(value, fix_timezone=True) if kind == "datetime" else value


def _area_of(model: type[AulaNotification]) -> str:
    return model.NOTIFICATION_AREA or "Calendar"


def test_every_event_type_and_area_aula_knows_has_a_model() -> None:
    assert len(NotificationEventType) == 62
    assert set(NOTIFICATION_MODELS) == set(NotificationEventType)
    assert len(NotificationArea) == 10
    assert set(AREA_MODELS) == set(NotificationArea)
    assert all(model.NOTIFICATION_AREA is area for area, model in AREA_MODELS.items())
    assert all(model.NOTIFICATION_EVENT_TYPE is kind for kind, model in NOTIFICATION_MODELS.items())


@pytest.mark.parametrize("event_type", list(NotificationEventType), ids=str)
def test_a_notification_is_read_into_its_kinds_model_with_every_field_from_where_aula_sends_it(event_type: NotificationEventType) -> None:
    model = NOTIFICATION_MODELS[event_type]
    data: dict[str, Any] = {}
    for item in fields(model):
        _put(data, item.metadata["aula"], FILLED.get(item.metadata["read"], f"{event_type}:1:Badge"))
    data |= {"notificationArea": _area_of(model), "notificationEventType": str(event_type)}
    parsed = AulaNotificationParser.parse_notification(cast(Any, data))
    assert type(parsed) is model
    for item in fields(model):
        if item.metadata["read"] in FILLED and item.name not in ("notification_area", "notification_event_type"):
            assert getattr(parsed, item.name) == _expected(item.metadata["read"], FILLED[item.metadata["read"]]), item.name


@pytest.mark.parametrize("event_type", list(NotificationEventType), ids=str)
def test_every_field_aula_leaves_out_is_none_never_a_value_standing_in_for_it(event_type: NotificationEventType) -> None:
    model = NOTIFICATION_MODELS[event_type]
    data = {"notificationId": "x", "notificationArea": _area_of(model), "notificationEventType": str(event_type)}
    parsed = AulaNotificationParser.parse_notification(cast(Any, data))
    assert parsed is not None
    left_out = {item.name for item in fields(model)} - {"notification_id", "notification_area", "notification_event_type"}
    assert {name: getattr(parsed, name) for name in left_out} == dict.fromkeys(left_out)


def test_a_field_aula_sends_of_another_kind_is_none_but_an_enumeration_which_is_unknown() -> None:
    data = {
        "notificationId": "x",
        "notificationArea": ["Calendar"],
        "notificationType": True,
        "notificationEventType": "InvitedToRepeatingEvent",
        "eventId": {"id": 1},
        "title": {"text": "x"},
        "isAllDayEvent": "yes",
        "startTime": "not a time",
        "endTime": 20270105,
        "weekdayMask": "Monday",
        "dayInMonth": True,
    }
    parsed = AulaNotificationParser.parse_as(AulaInvitedToRepeatingEventNotification, data)
    assert (parsed.notification_area, parsed.notification_type, parsed.event_id, parsed.title) == (
        AulaUnknown("notifications.getNotificationsForActiveProfile notificationArea", "list"),
        AulaUnknown("notifications.getNotificationsForActiveProfile notificationType", True),
        None,
        None,
    )
    assert (parsed.is_all_day_event, parsed.start_datetime, parsed.end_datetime) == (None, None, None)
    media = AulaNotificationParser.parse_as(AulaGalleryNotification, {"notificationId": "x", "mediaIds": [1, "2", None, True]})
    assert media.media_ids == [1]
    assert AulaNotificationParser.parse_as(AulaGalleryNotification, {"notificationId": "x", "mediaIds": "1"}).media_ids is None
    days = {"notificationId": "x", "weekdayMask": [True, 1, None]}
    assert AulaNotificationParser.parse_as(AulaInvitedToRepeatingEventNotification, days).weekday_mask == [True]


def test_a_number_aula_sends_as_text_or_a_text_as_a_number_is_none_never_converted() -> None:
    data = {"notificationId": "x", "threadId": "42", "folderId": 3.7, "institutionCode": 123, "senderName": 1.5}
    parsed = AulaNotificationParser.parse_as(AulaMessageNotification, data)
    assert (parsed.thread_id, parsed.folder_id, parsed.institution_code, parsed.sender_name) == (None, None, None, None)


def test_a_known_event_type_is_read_into_its_model_whatever_area_aula_sends_it_from() -> None:
    data = {"notificationId": "x", "notificationArea": "Gallery", "notificationEventType": "NewMedia", "albumId": 3, "mediaId": 4}
    parsed = AulaNotificationParser.parse_notification(cast(Any, data))
    assert type(parsed) is AulaNewMediaNotification and parsed.media_id == 4 and parsed.notification_area == "Gallery"
    calendar = {"notificationId": "y", "notificationArea": "Calendar", "notificationEventType": "VacationResponseRequired"}
    assert type(AulaNotificationParser.parse_notification(cast(Any, calendar))) is AulaVacationResponseRequiredNotification


def test_an_event_type_not_known_is_unknown_in_its_areas_model() -> None:
    data = {"notificationId": "x", "notificationArea": "Posts", "notificationEventType": "PostWasLiked", "postId": 5}
    parsed = AulaNotificationParser.parse_notification(cast(Any, data))
    assert type(parsed) is AulaPostNotification and parsed.post_id == 5
    assert (parsed.event_type, parsed.area) == (AulaUnknown("notifications.getNotificationsForActiveProfile notificationEventType", "PostWasLiked"), NotificationArea.POSTS)


def test_an_area_not_known_is_unknown_with_what_every_notification_has() -> None:
    data = {"notificationId": "x", "notificationArea": "Homework", "notificationEventType": "HomeworkGiven", "institutionProfileId": 21}
    parsed = AulaNotificationParser.parse_notification(cast(Any, data))
    assert type(parsed) is AulaNotification
    assert (parsed.notification_area, parsed.notification_event_type, parsed.institution_profile_id) == (
        AulaUnknown("notifications.getNotificationsForActiveProfile notificationArea", "Homework"), AulaUnknown("notifications.getNotificationsForActiveProfile notificationEventType", "HomeworkGiven"), 21
    )
    assert notification_model(None, None) is AulaNotification


def test_an_event_type_tied_to_no_area_is_read_into_its_model_from_any_area() -> None:
    data = {"notificationId": "x", "notificationArea": "Calendar", "notificationEventType": "WidgetNotification", "widgetId": "0029"}
    parsed = AulaNotificationParser.parse_notification(cast(Any, data))
    assert isinstance(parsed, AulaWidgetNotification) and parsed.widget_id == "0029"
    assert notification_model(None, "WidgetNotification") is AulaWidgetNotification


def test_a_picture_a_child_is_tagged_in_is_named_only_in_the_notifications_id() -> None:
    assert tagged_media_id("TaggedInMedia:1234-5678:Badge") == 5678
    assert tagged_media_id("TaggedInMedia:1234-5678abc") == 5678
    assert tagged_media_id("TaggedInMedia:1234-abc:Badge") is None
    assert tagged_media_id("TaggedInMedia:1234:Badge") is None
    assert tagged_media_id("TaggedInMedia") is None
    tagged = AulaTaggedInMediaNotification(notification_id="TaggedInMedia:1234-5678:Badge")
    assert tagged.tagged_media_id == 5678


def test_twins_share_the_first_two_parts_of_their_ids() -> None:
    assert twin_key("NewMedia:123:Badge") == twin_key("NewMedia:123:Alert") == "NewMedia:123"
    assert twin_key("NewMedia") == "NewMedia"
    assert AulaNotification(notification_id="PostSharedWithMe:9:Alert").twin_key == "PostSharedWithMe:9"


def test_the_names_the_models_had_still_name_them() -> None:
    assert AulaNotificationBase is AulaNotification is AULA_NOTIFICATION_TYPES
    assert NotificationEventType.MEDIA_NEW is NotificationEventType.NEW_MEDIA_IN_ALBUM
    assert NotificationEventType.MESSAGE_NEW_PRIVATE_INBOX is NotificationEventType.NEW_MESSAGE_PRIVATE_INBOX
    assert NotificationEventType.POSTS_SHARED_WITH_ME is NotificationEventType.POST_SHARED_WITH_ME
    assert NotificationEventType.CALENDAR_INVITED_TO_EVENT_RESPONSE_REQUIRED is NotificationEventType.INVITED_TO_EVENT_RESPONSE_REQUIRED
    assert AulaAlbumNotification.NOTIFICATION_AREA is NotificationArea.ALBUM


def test_each_part_of_aula_the_portal_clears_counts_known_areas() -> None:
    assert set(MODULE_AREAS) == set(NotificationModule)
    assert MODULE_AREAS[NotificationModule.OVERVIEW] == (NotificationArea.POSTS, NotificationArea.FILE_SCANNING)


def _media(event_type: str, notification_id: str, shown_as: str = "Badge", **values: Any) -> AulaNotification:
    data = {"notificationId": notification_id, "notificationEventType": event_type, "notificationType": shown_as, **values}
    model = notification_model(values.pop("notificationArea", "Album" if event_type == "NewMedia" else "Gallery"), event_type)
    return AulaNotificationParser.parse_as(model, data)


def test_opening_an_album_takes_the_notifications_that_it_was_shared_or_had_pictures_added() -> None:
    shared = _media("AlbumShared", "AlbumShared:1:Badge", albumId=7)
    added = _media("MediaAddedToAlbum", "MediaAddedToAlbum:2:Alert", "Alert", albumId=7)
    added_in_album = _media("MediaAddedToAlbum", "MediaAddedToAlbum:5:Badge", albumId=7, notificationArea="Album")
    other_album = _media("AlbumShared", "AlbumShared:3:Badge", albumId=8)
    new = _media("NewMedia", "NewMedia:4:Badge", albumId=7, mediaId=40)
    message = AulaMessageNotification(notification_id="m", notification_event_type=NotificationEventType.ALBUM_SHARED)
    found = opened_album([shared, added, added_in_album, other_album, new, message], 7)
    assert found == [shared, added, added_in_album]


def test_showing_pictures_takes_the_badges_of_those_new_and_those_tagged() -> None:
    new = _media("NewMedia", "NewMedia:1:Badge", albumId=7, mediaId=40)
    new_alert = _media("NewMedia", "NewMedia:1:Alert", "Alert", albumId=7, mediaId=40)
    tagged = _media("TaggedInMedia", "TaggedInMedia:2-41:Badge")
    tagged_in_album = _media("TaggedInMedia", "TaggedInMedia:3-41:Badge", notificationArea="Album")
    not_shown = _media("NewMedia", "NewMedia:4:Badge", albumId=7, mediaId=99)
    added = _media("MediaAddedToAlbum", "MediaAddedToAlbum:5:Badge", albumId=7, mediaIds=[40])
    assert isinstance(new, AulaNewMediaNotification) and shown_media_id(new) == 40
    assert shown_media_id(tagged) == 41 and shown_media_id(added) is None
    found = shown_media([new, new_alert, tagged, tagged_in_album, not_shown, added], [40, 41])
    assert found == [new, tagged, tagged_in_album]
    assert all(item.notification_type == NotificationType.BADGE for item in found)


def test_a_notification_read_needs_only_its_id() -> None:
    parsed = AulaNotificationParser.parse_as(AulaNotification, {"notificationId": "x"})
    assert parsed == AulaNotification(notification_id="x")
    with pytest.raises(ValueError):
        AulaNotificationParser.parse_as(AulaNotification, {"notificationId": ""})


def _own_fields(model: type[AulaNotification]) -> str:
    base = AREA_MODELS[model.NOTIFICATION_AREA] if model.NOTIFICATION_AREA and model.NOTIFICATION_EVENT_TYPE else AulaNotification
    inherited = {item.name for item in fields(base)}
    return ", ".join(f"`{item.metadata['aula']}`" for item in fields(model) if item.name not in inherited) or "-"


def test_the_documented_event_types_and_areas_are_those_of_the_models() -> None:
    text = (Path(__file__).parents[2] / "docs" / "aula-notifications.md").read_text(encoding="utf-8")
    rows = [[cell.strip() for cell in line.split("|")[1:-1]] for line in text.splitlines() if line.startswith("| ") and "---" not in line]
    types = {row[0].strip("`"): (row[1], row[3], row[4]) for row in rows if len(row) == 5 and row[0] != "Event type"}
    areas = {row[0]: (row[1], row[2]) for row in rows if len(row) == 3 and row[0] != "Area"}
    assert types == {
        str(kind): (model.NOTIFICATION_AREA or "-", f"`{model.__name__}`", _own_fields(model)) for kind, model in NOTIFICATION_MODELS.items()
    }
    assert areas == {str(area): (f"`{model.__name__}`", _own_fields(model)) for area, model in AREA_MODELS.items()}
