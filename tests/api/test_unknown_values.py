"""Tests of the values Aula sends for an enumeration: each read as one of its members, or kept as
unknown apart from none, and named once as an anomaly."""

from __future__ import annotations

import ast
import asyncio
from collections.abc import Callable
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, cast

import aiohttp
import pytest

from aula_connect import AnomalyKind, AulaUnknown, known_value, unknown_values
from aula_connect.api import aula_proxy_client
from aula_connect.api.aula_proxy_client import AulaProxyClient
from aula_connect.api.models.aula_calendar_parser import AulaCalendarParser
from aula_connect.api.models.aula_event_detail_parser import AulaEventDetailParser
from aula_connect.api.models.aula_message_thread_parser import AulaMessageThreadParser
from aula_connect.api.models import aula_notification_parser, aula_open_enums
from aula_connect.api.models.aula_notification_parser import AulaNotificationParser
from aula_connect.api.models.aula_open_enums import OPEN_ENUMS, OpenEnum
from aula_connect.api.models.aula_post_parser import AulaPostParser
from aula_connect.api.models.aula_presence_parser import AulaPresenceParser
from aula_connect.api.models.aula_presence_plan_parser import AulaPresencePlanParser
from aula_connect.api.models.aula_profile_parser import AulaProfileParser
from aula_connect.api.models.aula_weekly_plan_parser import AulaWeeklyPlanParser
from aula_connect.api.models.module import (
    AulaMediaType,
    AulaCalendarEventType,
    AulaEventResponse,
    AulaLessonStatus,
    AulaMessageType,
    AulaNotification,
    AulaOpeningHoursType,
    AulaPresenceActivityType,
    AulaPresenceModuleType,
    AulaPresenceStatus,
    AulaRepeatPattern,
    AulaWeeklyPlanTaskType,
    NotificationArea,
    NotificationEventType,
    NotificationType,
    parse_person_label,
)
from aula_connect.testing import SimulatedAulaApi

CHILD: dict[str, object] = {"id": 11, "institutionCode": "S1", "institutionName": "School"}


def _overview(**fields: object) -> Any:
    return {"id": 1, "institutionProfile": CHILD, **fields}


def _overviews(*overviews: Any) -> tuple[list[Any], AulaProxyClient]:
    async def run() -> tuple[list[Any], AulaProxyClient]:
        async with SimulatedAulaApi() as aula, aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as session:
            aula.daily_overviews = list(overviews)
            client = aula.point(AulaProxyClient(session, aula.access_token))
            login = await client.login()
            return list(await client.get_daily_overviews(login.profiles)), client

    return asyncio.run(run())


def test_daily_overview_status_is_typed_and_an_unknown_number_is_unknown_not_none() -> None:
    known = AulaProfileParser.parse_daily_overview(_overview(status=3))
    unknown = AulaProfileParser.parse_daily_overview(_overview(status=25))
    text = AulaProfileParser.parse_daily_overview(_overview(status="3"))
    assert known is not None and known.status is AulaPresenceStatus.PRESENT
    assert unknown is not None and unknown.status == AulaUnknown("presence.getDailyOverview status", 25)
    assert text is not None and text.status == AulaUnknown("presence.getDailyOverview status", "3")


def test_overview_without_status_is_not_status_zero() -> None:
    missing = AulaProfileParser.parse_daily_overview(_overview())
    null = AulaProfileParser.parse_daily_overview(_overview(status=None))
    assert missing is not None and missing.status is None
    assert null is not None and null.status is None

    [overview], client = _overviews(_overview())
    assert overview.status is None
    assert [(anomaly.kind, anomaly.detail) for anomaly in client.anomalies()] == [
        (AnomalyKind.UNKNOWN_SHAPE, "GET presence.getDailyOverview: data[].status (null)")
    ]


def _opening_day(kind: object) -> Any:
    answer = {"data": {"openingHoursOverviewDto": [{"institutionCode": "S1", "openingHoursDto": [{"date": "2026-12-18", "type": kind}]}]}}
    [day] = AulaPostParser.parse_opening_hours_response(cast(Any, answer))
    return day


def test_opening_day_kind_names_aulas_four_types_and_keeps_an_unknown_one() -> None:
    names = ["general_opening_hours", "specific_opening_hours", "default_opening_hours", "closed_day"]
    days = [_opening_day(name) for name in names]
    assert [day.kind for day in days] == list(AulaOpeningHoursType)
    assert [day.closed for day in days] == [False, False, False, True]
    unknown = _opening_day("holiday_hours")
    assert unknown.kind == AulaUnknown("presence.getOpeningHoursByInstitutionCodes type", "holiday_hours")
    assert not unknown.closed
    assert _opening_day(None).kind == AulaUnknown("presence.getOpeningHoursByInstitutionCodes type", "NoneType")


def _lesson(**fields: object) -> Any:
    return AulaCalendarParser.parse_calendar_event_lesson(cast(Any, {"lessonId": "1", "participants": [], **fields}))


def test_lesson_status_names_aulas_six_statuses_and_keeps_an_unknown_one() -> None:
    names = ["normal", "substitute", "cancelled", "absent", "to_be_deleted", "will_be_updated"]
    assert [_lesson(lessonStatus=name).lesson_status for name in names] == list(AulaLessonStatus)
    assert _lesson(lessonStatus="moved").lesson_status == AulaUnknown("calendar.getEventsByProfileIdsAndResourceIds lessonStatus", "moved")
    assert _lesson().lesson_status is None


def _plan(**fields: object) -> Any:
    return AulaPresencePlanParser.parse_plan(11, cast(Any, {"byDate": "2026-12-14", **fields}))


def test_activity_type_and_repeat_pattern_keep_an_unknown_value_apart_from_none() -> None:
    known = _plan(activityType=0, repeatPattern="every_2_weeks")
    unknown = _plan(activityType=7, repeatPattern="monthly")
    text = _plan(activityType="0")
    none = _plan(activityType=None, repeatPattern=None)
    assert (known.activity_type, known.repeat_pattern) == (AulaPresenceActivityType.PICKED_UP_BY, AulaRepeatPattern.EVERY_2_WEEKS)
    assert (unknown.activity_type, unknown.repeat_pattern) == (
        AulaUnknown("presence.getPresenceTemplates activityType", 7),
        AulaUnknown("presence.getPresenceTemplates repeatPattern", "monthly"),
    )
    assert text.activity_type == AulaUnknown("presence.getPresenceTemplates activityType", "0")
    assert (none.activity_type, none.repeat_pattern) == (None, None)
    assert (_plan().activity_type, _plan().repeat_pattern, _plan(repeatPattern="").repeat_pattern) == (None, None, None)


def test_calendar_event_type_keeps_an_unknown_value() -> None:
    def event(kind: object) -> Any:
        return AulaCalendarParser.parse_calendar_event(cast(Any, {"id": 1, "type": kind}))

    assert event("lesson").type is AulaCalendarEventType.LESSON
    assert event("other").type is AulaCalendarEventType.OTHER
    assert event("concert").type == AulaUnknown("calendar.getEventsByProfileIdsAndResourceIds type", "concert")


def test_calendar_event_response_status_keeps_an_unknown_value_apart_from_none() -> None:
    def event(**fields: object) -> Any:
        return AulaCalendarParser.parse_calendar_event(cast(Any, {"id": 1, "type": "event", **fields}))

    names = ["waiting", "accepted", "declined", "tentative", "blocked"]
    assert [event(responseStatus=name).response_status for name in names] == list(AulaEventResponse)
    assert event(responseStatus="maybe").response_status == AulaUnknown("calendar.getEventsByProfileIdsAndResourceIds responseStatus", "maybe")
    assert event(responseStatus=None).response_status is None
    assert event().response_status is None


def test_event_detail_type_keeps_an_unknown_value() -> None:
    def event(kind: object) -> Any:
        return AulaEventDetailParser.parse_event(cast(Any, {"id": 1, "type": kind}))

    assert event("parental_meeting").type is AulaCalendarEventType.PARENTAL_MEETING
    assert event("concert").type == AulaUnknown("calendar.getEventById type", "concert")


def test_weekly_plan_task_type_keeps_an_unknown_value() -> None:
    def task(kind: object) -> Any:
        return AulaWeeklyPlanParser.parse_daily_plan_task(cast(Any, {"id": 1, "type": kind}))

    assert task("comment").type is AulaWeeklyPlanTaskType.COMMENT
    assert task("quiz").type == AulaUnknown("/aulaapi/relatedweekplan/all type", "quiz")


def test_message_type_keeps_an_unknown_value() -> None:
    def message(kind: object) -> Any:
        sender = {"answerDirectlyName": "Teacher", "fullName": "Teacher Example", "metadata": "School"}
        return AulaMessageThreadParser.parse_message(cast(Any, {"id": "m1", "messageType": kind, "sender": sender}))

    assert message("AutoReply").message_type is AulaMessageType.AUTO_REPLY
    assert message("Poll").message_type == AulaUnknown("messaging.getMessagesForThread messageType", "Poll")


@pytest.mark.parametrize("field", ["messaging.getMessagesForThread mediaType", "posts.getAllPosts mediaType"], ids=["message", "post"])
def test_what_a_medium_attached_is_names_aulas_four_and_keeps_an_unknown_one(field: str) -> None:
    read = READERS[field]
    assert [read(name) for name in ("image", "video", "sound", "link")] == list(AulaMediaType)
    assert read("hologram") == AulaUnknown(field, "hologram")
    assert read(None) is None


def test_event_response_names_aulas_five_answers_and_keeps_an_unknown_one() -> None:
    def response(answer: object) -> Any:
        invitee = {"instProfile": {"id": 5, "role": "guardian"}, "responseType": answer}
        return AulaEventDetailParser.parse_event(cast(Any, {"id": 1, "type": "event", "invitees": [invitee]})).invitations[0].response

    names = ["waiting", "accepted", "declined", "tentative", "blocked"]
    assert [response(name) for name in names] == list(AulaEventResponse)
    assert response("maybe") == AulaUnknown("calendar.getEventById responseType", "maybe")


def _notification(**fields: object) -> AulaNotification:
    notification = AulaNotificationParser.parse_notification(cast(Any, {"notificationId": "Event:1:Badge", **fields}))
    assert notification is not None
    return notification


def test_notification_event_type_keeps_an_unknown_value_apart_from_none() -> None:
    known = _notification(notificationArea="Calendar", notificationEventType="InvitedToEventResponseRequired")
    unknown = _notification(notificationArea="Calendar", notificationEventType="Rescheduled")
    assert known.event_type is NotificationEventType.INVITED_TO_EVENT_RESPONSE_REQUIRED
    assert unknown.event_type == unknown.notification_event_type == AulaUnknown(
        "notifications.getNotificationsForActiveProfile notificationEventType", "Rescheduled"
    )
    assert _notification(notificationArea="Calendar").event_type is None


def test_notification_type_keeps_an_unknown_value_apart_from_none() -> None:
    assert _notification(notificationType="Badge").notification_type is NotificationType.BADGE
    assert _notification(notificationType="Banner").notification_type == AulaUnknown(
        "notifications.getNotificationsForActiveProfile notificationType", "Banner"
    )
    assert _notification().notification_type is None


def test_notification_area_keeps_an_unknown_value_and_the_base_model() -> None:
    unknown = _notification(notificationArea="Homework", notificationEventType="New")
    assert type(unknown) is AulaNotification
    assert unknown.area == unknown.notification_area == AulaUnknown("notifications.getNotificationsForActiveProfile notificationArea", "Homework")
    assert _notification(notificationArea="Calendar").area is NotificationArea.CALENDAR
    assert _notification().area is None


def test_presence_permission_keeps_an_unknown_value_and_is_not_editable() -> None:
    configuration = AulaPresenceParser.parse_configuration(
        cast(
            Any,
            {
                "uniStudentId": 11,
                "presenceConfiguration": {
                    "dashboardModuleSettings": [
                        {"presenceDashboardContext": "guardian_dashboard", "presenceModules": [{"moduleType": "report_sick", "permission": "approvable"}]},
                    ]
                },
            },
        )
    )
    unknown = AulaUnknown("presence.getPresenceConfigurationByChildIds permission", "approvable")
    assert configuration.modules == {"report_sick": unknown}
    assert configuration.permission(AulaPresenceModuleType.REPORT_SICK) == unknown
    assert not configuration.editable(AulaPresenceModuleType.REPORT_SICK)


def test_an_anomaly_value_of_a_dict_is_its_type_name() -> None:
    [overview], client = _overviews(_overview(status={"code": 3}))
    assert overview.status == AulaUnknown("presence.getDailyOverview status", "dict")
    assert [(anomaly.field, anomaly.value) for anomaly in client.anomalies() if anomaly.kind is AnomalyKind.UNKNOWN_VALUE] == [
        ("presence.getDailyOverview status", "dict")
    ]


def _calendar_event(data: dict[str, object]) -> Any:
    event = AulaCalendarParser.parse_calendar_event(cast(Any, data))
    assert event is not None
    return event


def _invitation_response(value: object) -> Any:
    invitee = {"instProfile": {"id": 5, "role": "guardian"}, "responseType": value}
    return AulaEventDetailParser.parse_event(cast(Any, {"id": 1, "type": "event", "invitees": [invitee]})).invitations[0].response


def _permission(value: object) -> Any:
    modules = [{"moduleType": "report_sick", "permission": value}]
    settings = {"dashboardModuleSettings": [{"presenceDashboardContext": "guardian_dashboard", "presenceModules": modules}]}
    return AulaPresenceParser.parse_configuration(cast(Any, {"uniStudentId": 11, "presenceConfiguration": settings})).modules["report_sick"]


def _calendar_type(value: object) -> object:
    return _calendar_event({"id": 1, "type": value}).type


def _calendar_response(value: object) -> object:
    return _calendar_event({"id": 1, "type": "event", "responseStatus": value}).response_status


def _event_type(value: object) -> object:
    return AulaEventDetailParser.parse_event(cast(Any, {"id": 1, "type": value})).type


def _opening_day_kind(value: object) -> object:
    return _opening_day(value).kind


def _task_type(value: object) -> object:
    return AulaWeeklyPlanParser.parse_daily_plan_task(cast(Any, {"id": 1, "type": value})).type


def _message_type(value: object) -> object:
    sender = {"answerDirectlyName": "Teacher", "fullName": "Teacher Example", "metadata": "School"}
    message = AulaMessageThreadParser.parse_message(cast(Any, {"id": "m1", "messageType": value, "sender": sender}))
    assert message is not None
    return message.message_type


def _message_media_type(value: object) -> object:
    attachment = AulaMessageThreadParser.parse_attachment(cast(Any, {"name": "Tur", "status": "available", "media": {"mediaType": value}}))
    assert attachment is not None
    return attachment.media_type


def _post_media_type(value: object) -> object:
    [attachment] = AulaPostParser.parse_post(cast(Any, {"id": 1, "attachments": [{"name": "Tur", "media": {"mediaType": value}}]})).attachments
    return attachment.media_type


def _notification_type(value: object) -> object:
    return _notification(notificationType=value).notification_type


READERS: dict[str, Callable[[object], object]] = {
    "calendar.getEventsByProfileIdsAndResourceIds type": _calendar_type,
    "calendar.getEventsByProfileIdsAndResourceIds responseStatus": _calendar_response,
    "calendar.getEventById type": _event_type,
    "calendar.getEventById responseType": _invitation_response,
    "presence.getOpeningHoursByInstitutionCodes type": _opening_day_kind,
    "/aulaapi/relatedweekplan/all type": _task_type,
    "messaging.getMessagesForThread messageType": _message_type,
    "messaging.getMessagesForThread mediaType": _message_media_type,
    "posts.getAllPosts mediaType": _post_media_type,
    "presence.getPresenceConfigurationByChildIds permission": _permission,
    "notifications.getNotificationsForActiveProfile notificationType": _notification_type,
}
"""A reader of one field of each parser, from the value Aula sends under its key."""


@pytest.mark.parametrize("field", sorted(READERS))
@pytest.mark.parametrize(("value", "kept"), [({"code": 3}, "dict"), ([1], "list"), (5, 5), (True, True)], ids=["dict", "list", "number", "truth value"])
def test_a_value_of_another_type_reaches_the_table_as_aula_sent_it(field: str, value: object, kept: object) -> None:
    found = READERS[field](value)
    assert isinstance(found, AulaUnknown)
    assert found == AulaUnknown(field, cast(Any, kept))
    assert type(found.value) is type(kept)


def test_an_enumeration_aula_sends_none_of_where_one_is_wanted_is_noted_as_a_shape_not_a_value() -> None:
    async def run() -> tuple[list[Any], AulaProxyClient]:
        async with SimulatedAulaApi() as aula, aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as session:
            aula.events = [{"id": 7, "title": "Event"}]
            client = aula.point(AulaProxyClient(session, aula.access_token))
            login = await client.login()
            start, end = datetime(2026, 12, 28, tzinfo=timezone.utc), datetime(2027, 1, 4, tzinfo=timezone.utc)
            return list(await client.get_calendar_events(login.profiles[0].institution_profiles, start, end)), client

    [event], client = asyncio.run(run())
    assert event.type == AulaUnknown("calendar.getEventsByProfileIdsAndResourceIds type", "NoneType")
    assert [(anomaly.kind, anomaly.detail) for anomaly in client.anomalies()] == [
        (AnomalyKind.UNKNOWN_SHAPE, "calendar.getEventsByProfileIdsAndResourceIds type (null)")
    ]


def test_a_text_that_is_no_name_is_kept_as_its_type_name() -> None:
    assert _lesson(lessonStatus="Alma Jensen 12.3.2015").lesson_status == AulaUnknown(
        "calendar.getEventsByProfileIdsAndResourceIds lessonStatus", "str"
    )


def test_unknown_value_anomaly_names_field_and_value() -> None:
    _, client = _overviews(_overview(status=25))
    [anomaly] = [anomaly for anomaly in client.anomalies() if anomaly.kind is AnomalyKind.UNKNOWN_VALUE]
    assert (anomaly.detail, anomaly.field, anomaly.value) == ("presence.getDailyOverview status", "presence.getDailyOverview status", 25)


def test_unknown_values_are_collected_from_a_parsed_answer() -> None:
    answer: dict[str, Any] = {
        "data": [
            {"id": 1, "type": "concert", "lesson": {"lessonId": "1", "lessonStatus": "moved", "participants": []}},
            {"id": 2, "type": "lesson", "lesson": {"lessonId": "2", "lessonStatus": "normal", "participants": []}},
        ]
    }
    events = AulaCalendarParser.parse_calendar_event_response(cast(Any, answer))
    assert unknown_values(events) == [
        AulaUnknown("calendar.getEventsByProfileIdsAndResourceIds type", "concert"),
        AulaUnknown("calendar.getEventsByProfileIdsAndResourceIds lessonStatus", "moved"),
    ]
    held = {"modules": {"a": AulaUnknown("x", 1)}, "pair": (AulaUnknown("y", True), None), "type": AulaCalendarEventType}
    assert unknown_values(held) == [AulaUnknown("x", 1), AulaUnknown("y", True)]
    assert unknown_values(None) == []


def _parsing(node: ast.AST, parents: dict[ast.AST, ast.AST]) -> bool:
    """Whether `node` lies in a call that parses through the walk: `self._parse` or `self._get`."""
    while node in parents:
        node = parents[node]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("_parse", "_get"):
            return isinstance(node.func.value, ast.Name) and node.func.value.id == "self"
    return False


def test_every_read_method_passes_through_the_unknown_value_walk() -> None:
    """A parser named anywhere but in a call of `_parse` or `_get`, or held by a name only such a call takes, escapes the walk."""
    tree = ast.parse(Path(aula_proxy_client.__file__).read_text(encoding="utf-8"))
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    escaping: list[int] = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id.endswith("Parser")):
            continue
        holder = parents[node]
        if isinstance(holder, ast.Call) and holder.func is node:
            escaping.append(node.lineno)
        elif isinstance(holder, ast.AnnAssign) and isinstance(holder.target, ast.Name):
            name = holder.target.id
            function = holder
            while not isinstance(function, ast.AsyncFunctionDef | ast.FunctionDef):
                function = parents[function]
            uses = [found for found in ast.walk(function) if isinstance(found, ast.Name) and found.id == name and isinstance(found.ctx, ast.Load)]
            if not uses or not all(_parsing(use, parents) for use in uses):
                escaping.append(node.lineno)
        elif not _parsing(node, parents):
            escaping.append(node.lineno)
    assert escaping == []


def test_a_parsed_answer_is_walked_for_unknown_values(monkeypatch: pytest.MonkeyPatch) -> None:
    walked: list[object] = []
    walk = aula_proxy_client.unknown_values

    def spy(model: object) -> list[AulaUnknown]:
        walked.append(model)
        return walk(model)

    monkeypatch.setattr(aula_proxy_client, "unknown_values", spy)
    [overview], _ = _overviews(_overview(status=3))
    assert [overview] in walked


def test_known_value_follows_the_walks_table() -> None:
    assert OPEN_ENUMS
    for field, kind in OPEN_ENUMS.items():
        assert kind.field == field
        for member in cast(type[Enum], kind.kind):
            assert known_value(field, member.value)
            assert kind.read(member.value) is member
        for value in ("not-a-value", 99, 1.5, True, None):
            assert not known_value(field, value)
            assert kind.read(value) == AulaUnknown(field, "NoneType" if value is None else value)
    with pytest.raises(KeyError):
        known_value("presence.getDailyOverview colour", 1)
    declared = [cast(OpenEnum[Any], value) for value in vars(aula_open_enums).values() if isinstance(value, OpenEnum)]
    read = list(cast(dict[str, OpenEnum[Any]], getattr(aula_notification_parser, "_ENUMS")).values())
    assert [kind for kind in [*declared, *read] if kind not in OPEN_ENUMS.values()] == []


def test_two_unknown_values_of_one_field_are_two_anomalies() -> None:
    _, client = _overviews(_overview(status=25), {**_overview(status=26), "id": 2, "institutionProfile": {**CHILD, "id": 12}}, _overview(status=25))
    found = sorted((anomaly.field, anomaly.value) for anomaly in client.anomalies() if anomaly.kind is AnomalyKind.UNKNOWN_VALUE)
    assert found == [("presence.getDailyOverview status", 25), ("presence.getDailyOverview status", 26)]


def test_equal_numbers_of_two_types_are_two_anomalies() -> None:
    _, client = _overviews(_overview(status=25), {**_overview(status=25.0), "id": 2, "institutionProfile": {**CHILD, "id": 12}})
    found = [anomaly.value for anomaly in client.anomalies() if anomaly.kind is AnomalyKind.UNKNOWN_VALUE]
    assert sorted(type(value).__name__ for value in found) == ["float", "int"]


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("Mette Hansen (Mor)", ("Mette Hansen", "Mor")),
        ("Oskar Hansen (3.B)", ("Oskar Hansen", "3.B")),
        ("  Mette Hansen  ", ("Mette Hansen", None)),
        ("Mette (Hansen) (Mor)", ("Mette (Hansen)", "Mor")),
        ("Mette Hansen ()", ("Mette Hansen ()", None)),
        ("(Mor)", ("(Mor)", None)),
        ("", ("", None)),
    ],
)
def test_person_label_parses_the_name_and_the_text_in_parentheses(text: str, label: tuple[str, str | None]) -> None:
    assert parse_person_label(text) == label

