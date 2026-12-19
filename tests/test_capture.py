"""Tests of keeping Aula's answers and handing them out with who someone is replaced, against the
simulated Aula."""

from __future__ import annotations

import asyncio
import json
import re
import time
from datetime import datetime, timedelta, timezone
from collections.abc import Awaitable, Callable
from typing import Any, cast

import aiohttp
import pytest
from aiohttp import web
from multidict import CIMultiDict, CIMultiDictProxy

from aula_connect import Anomaly, AnomalyKind, AulaClient, AulaLoginClient
from aula_connect import read_marks
from aula_connect.api.aula_errors import AulaCredentialError, MethodRefusedError, ParseError
from aula_connect.api.aula_proxy_client import AulaProxyClient
from aula_connect.capture import Recorder
from aula_connect.http import HttpResponse, SentRequest
from aula_connect.methods import known
from aula_connect.shapes import KNOWN
from aula_connect.catalog_read import NO_VALUES
from aula_connect.testing import SimulatedAulaApi, SimulatedAulaLogin

START = datetime(2026, 12, 28, tzinfo=timezone.utc)
END = datetime(2027, 1, 4, tzinfo=timezone.utc)
KEY = b"a key for the tests"

# Every value that tells who someone is, as the account below has it.
PERSONAL = [
    "Pernille",
    "Østergaard",
    "pern4821",
    "Alma",
    "alma9921",
    "Kildebakkens",
    "280917",
    "Birgitte",
    "Holm",
    "birgitte.holm@example.org",
    "23 45 67 89",
    "Farmor Inge",
    "2048193",
    "2048194",
    "3301845",
    "3301846",
    "771234",
    "m88123",
    "sig=Zm9vYmFy",
]


def _account(aula: SimulatedAulaApi) -> None:
    institution = {"id": 3301845, "institutionCode": "280917", "institutionName": "Kildebakkens Skole"}
    aula.guardian = {"profileId": 2048193, "displayName": "Pernille Østergaard", "userId": "pern4821"}
    aula.institution = institution
    aula.child = {
        "id": 3301846,
        "institutionCode": "280917",
        "institutionProfile": institution,
        "name": "Alma Østergaard",
        "profileId": 2048194,
        "shortName": "AØ",
        "userId": "alma9921",
    }
    aula.vacation_requests = [
        {"responseId": 7701, "childId": 3301846, "title": "Juleferie", "startDate": "2026-12-21", "endDate": "2026-12-23"}
    ]
    aula.daily_overviews = [
        {
            "id": 99001,
            "institutionProfile": {**institution, "id": 3301846},
            "status": 3,
            "checkInTime": "08:05:00",
            "exitWith": "Farmor Inge",
        }
    ]
    teacher = {"answerDirectlyName": "Birgitte Holm", "fullName": "Birgitte Holm", "metadata": "Lærer for Alma"}
    text = {
        "html": '<p>Hej Alma, ring på 23 45 67 89 eller skriv til birgitte.holm@example.org.</p>'
        '<img src="https://files.example.org/3301846/foto.jpg?sig=Zm9vYmFy&amp;exp=1">'
    }
    thread: dict[str, object] = {
        "creator": teacher,
        "id": 771234,
        "latestMessage": {"id": "m88123", "sendDateTime": "2026-12-28T08:00:00+00:00", "text": text},
        "regardingChildren": [],
        "read": True,
        "recipients": [],
        "sensitive": False,
        "subject": "Tur for Alma",
    }
    aula.threads = [
        thread,
        {**thread, "id": 771235, "sensitive": True},
        {**thread, "id": 771236},
        {**thread, "id": 771237, "read": False},
    ]
    aula.messages = {
        771234: [{"id": "m88123", "messageType": "Message", "sendDateTime": "2026-12-28T08:00:00+00:00", "sender": teacher, "text": text}],
        771235: [{"id": "m88124", "text": {"html": "<p>Fortroligt</p>"}}],
    }
    aula.birthdays = [
        {"institutionProfileId": 3301846, "birthday": "2017-01-03", "institutionCode": "280917", "name": "Alma Østergaard", "mainGroupName": "3A"}
    ]
    aula.events = [
        {
            "allDay": False,
            "belongsToProfiles": [3301846],
            "createdDateTime": "2026-12-01T08:00:00+00:00",
            "startDateTime": "2026-12-29T08:00:00+00:00",
            "endDateTime": "2026-12-29T09:00:00+00:00",
            "id": 5512345,
            "title": "Dansk",
            "type": "lesson",
        },
        {
            "allDay": False,
            "belongsToProfiles": [3301846],
            "createdDateTime": "2026-12-01T08:00:00+00:00",
            "startDateTime": "2026-12-29T15:00:00+00:00",
            "endDateTime": "2026-12-29T16:00:00+00:00",
            "id": 5512346,
            "title": "Skole-hjem-samtale",
            "type": "school_home_meeting",
        },
    ]
    aula.weekly_plans = [
        {
            "id": 1,
            "name": "Alma Østergaard",
            "unilogin": "alma9921",
            "weekPlan": [
                {"date": "2026-12-29", "tasks": [{"id": 4, "type": "task", "group": "3A", "pill": "Dansk", "content": "Læs s. 12"}]}
            ],
        }
    ]
    aula.easyiq_events = [
        {"start": "2026/12/29 08:00", "end": "2026/12/29 09:00", "itemType": "5", "title": "Idræt", "ownername": "Birgitte Holm", "description": ""}
    ]
    aula.newsletters = [{"navn": "Alma Østergaard", "institutioner": [{"institution": "Kildebakkens Skole", "ugebreve": [{"indhold": "<p>Alma har fri</p>"}]}]}]


def _read_everything(
    key: bytes = KEY, answers: dict[str, Any] | None = None, seen: bool = False, notifications: list[dict[str, object]] | None = None
) -> tuple[list[str], dict[str, Any], AulaClient, SimulatedAulaApi, list[Any]]:
    """What reading everything failed to read, the answers it gave, the client and the simulated
    Aula, and what the client's recorder held after reading, before it gave its answers."""

    async def run() -> tuple[list[str], dict[str, Any], AulaClient, SimulatedAulaApi, list[Any]]:
        async with (
            SimulatedAulaLogin() as login,
            SimulatedAulaApi(login=login) as aula,
            aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as session,
        ):
            login_client = login.point(AulaLoginClient(session, "parent"))
            tokens = (await login_client.authenticate())["tokens"]
            _account(aula)
            aula.answers.update(answers or {})
            aula.reading_posts_sees_them = seen
            aula.notifications = notifications if notifications is not None else []
            client = AulaClient(
                session,
                access_token=tokens["access_token"],
                refresh_token=tokens["refresh_token"],
                expires_at=time.time() + 3600,
                mitid_username="parent",
                login_client=login_client,
            )
            aula.point(client.api)
            failed = await client.read_everything(START, END)
            raw = [exchange.response for exchange in client.api.recorder.exchanges()]
            return failed, client.responses(key), client, aula, raw

    return asyncio.run(run())


def _strings(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [text for name, item in cast(dict[str, Any], value).items() for text in [name, *_strings(item)]]
    if isinstance(value, list):
        return [text for item in cast(list[Any], value) for text in _strings(item)]
    return [str(value)] if value is not None else []


def _same_shape(original: Any, replaced: Any) -> None:
    """Every value is of its type and, as text, of its length, at its place."""
    if isinstance(original, dict):
        mapping = cast(dict[str, Any], original)
        assert isinstance(replaced, dict) and len(cast(dict[str, Any], replaced)) == len(mapping)
        for (name, item), (other, inner) in zip(mapping.items(), cast(dict[str, Any], replaced).items()):
            assert len(other) == len(name)
            _same_shape(item, inner)
    elif isinstance(original, list):
        items = cast(list[Any], original)
        assert isinstance(replaced, list) and len(cast(list[Any], replaced)) == len(items)
        for item, inner in zip(items, cast(list[Any], replaced)):
            _same_shape(item, inner)
    else:
        assert type(replaced) is type(original)
        assert len(str(replaced)) == len(str(original)), (original, replaced)


def test_reading_everything_reads_each_kind_once_each_event_but_a_lesson_by_its_id_the_next_birthday_too_and_no_sensitive_thread() -> None:
    failed, _, client, aula, _ = _read_everything()
    assert [line for line in failed if ": not asked, as " not in line] == []
    assert "search.findGroups: not asked, as it searches for a text" in failed
    birthdays = [exchange.url for exchange in client.api.recorder.exchanges() if "getBirthdayEvents" in exchange.url]
    assert any(f"start={START:%Y-%m-%d}" in url and f"end={(START + timedelta(days=28)):%Y-%m-%d}" in url for url in birthdays)
    assert aula.requests == [
        "profiles.getProfilesByLogin",
        "profiles.getProfileContext",
        "profiles.getProfileMasterData",
        "presence.getDailyOverview",
        "messaging.getThreads",
        "messaging.getMessagesForThread",
        "messaging.getMessagesForThread",
        "notifications.getNotificationsForActiveProfile",
        "calendar.getEventsByProfileIdsAndResourceIds",
        "calendar.getEventById",
        "calendar.getBirthdayEventsForInstitutions",
        "calendar.getBirthdayEventsForInstitutions",
        "aulaToken.getAulaToken",
        "meebook",
        "aulaToken.getAulaToken",
        "easyiq",
        "aulaToken.getAulaToken",
        "minuddannelse",
        "groups.getGroupsByContext",
        *CATALOG,
        "posts.getAllPosts",
        "messaging.getThreads",
        "notifications.getNotificationsForActiveProfile",
    ]


CATALOG = [
    "calendar.getDailyAggregatedEvents",
    "calendar.getEventTypes",
    "calendar.getImportantDates",
    "commonFiles.getCommonFiles",
    "consents.getConsentResponses",
    "gallery.getAlbums",
    "gallery.getMedia",
    "gallery.getMediaById",
    "CalendarFeed.getFeedConfigurations",
    "CalendarFeed.getPolicyAnswer",
    "messaging.getCommonInboxes",
    "messaging.getFolders",
    "Notifications.getNotificationSettingsForActiveProfile",
    "posts.getAllPosts",
    "comments.getComments",
    "presence.getClosedDays",
    "presence.getGeneralOpeningHours",
    "presence.getOpeningHoursByInstitutionCodes",
    "presence.getPickupResponsibles",
    "presence.getPresenceConfigurationByChildIds",
    "presence.getPresenceStates",
    "presence.getPresenceTemplates",
    "presence.getSpecificOpeningHourOverview",
    "presence.getVacationAnnouncementsByChildren",
    "presence.getVacationRegistrationsByChildren",
    "presence.getVacationRegistrationResponse",
    "presence.getGoHomeWithList",
    "presence.getOverlappingPresenceTemplates",
    "calendar.getBirthdayEventsForGroup",
    "calendar.getDailyEventCountForGroup",
    "calendar.geteventsbygroupid",
    "groups.getGroupById",
    "groups.getMembershipsLight",
    "profiles.getContactlist",
    "profiles.getContactlist",
    "profiles.getContactlist",
]
"""Every method of the catalog that only reads and is not read for a model, nor for staff, each
asked once, the items of a list after it; never a post by its id."""


def test_reading_everything_never_reads_a_post_alone_as_that_may_tell_aula_it_was_read() -> None:
    notification: dict[str, object] = {"notificationId": "PostSharedWithMe:4001:Badge", "notificationArea": "Posts", "notificationEventType": "PostSharedWithMe", "postId": 501}
    failed, _, _, aula, _ = _read_everything(notifications=[notification])
    assert "posts.getById" not in aula.requests
    assert "posts.getById: not asked, as reading a post alone may tell Aula the post was read, and it is not asked until it is known that it does not" in failed


def test_reading_everything_asks_every_method_that_only_reads_with_the_account_s_own_ids() -> None:
    _, _, client, aula, _ = _read_everything()
    urls = {exchange.endpoint: exchange.url for exchange in client.api.recorder.exchanges()}
    posts = urls["posts.getAllPosts"]
    assert "parent=profile" in posts
    assert f"institutionProfileIds%5B%5D={aula.child['id']}" in posts
    assert f"institutionProfileIds%5B%5D={aula.institution['id']}" in posts
    assert "posts.getById" not in urls
    assert "albumId=701" in urls["gallery.getMedia"] and "id=801" in urls["gallery.getMediaById"]
    assert "groupId=1" in urls["groups.getGroupById"]


def test_reading_everything_says_what_aula_answered_a_method_of_the_catalog_with_an_error() -> None:
    async def gone(_request: Any) -> Any:
        return web.json_response({"status": {"code": 40, "message": "Bad parameters"}, "data": None}, status=400)

    failed, _, _, _, _ = _read_everything(answers={"posts.getAllPosts": gone})
    assert "posts.getAllPosts: Aula answered code 40: Bad parameters" in failed
    assert "comments.getComments: not asked, as there was nothing to ask it about" in failed


def test_the_made_up_answers_have_every_shape_aula_was_seen_to_send_and_no_other() -> None:
    _, export, client, _, _ = _read_everything()
    asked = {f"{exchange['method']} {exchange['endpoint']}" for exchange in export["exchanges"]}
    assert {request for request in KNOWN if request.split(" ", 1)[1] not in NO_VALUES} <= asked
    assert [anomaly.detail for anomaly in client.anomalies() if anomaly.kind is AnomalyKind.UNKNOWN_SHAPE] == []


def test_every_method_this_library_asks_is_one_the_catalog_knows_asked_with_its_verb() -> None:
    _, _, client, _, _ = _read_everything()
    asked = {(exchange.endpoint, exchange.method) for exchange in client.api.recorder.exchanges() if "." in exchange.endpoint}
    assert asked and all((found := known(name)) is not None and found.verb == verb for name, verb in asked), asked


def test_the_answers_handed_out_hold_no_one_s_name_id_or_contact_and_no_token() -> None:
    _, export, client, _, raw = _read_everything()
    text = json.dumps(export, ensure_ascii=False)
    for value in PERSONAL:
        assert value not in text, value
    assert "access_token" not in text
    assert "eyJ" not in text
    assert '"parent"' not in text and "=parent" not in text
    for token in client.api.secrets():
        assert token not in text
    assert "Fortroligt" not in text
    assert any(value in json.dumps(raw, ensure_ascii=False) for value in PERSONAL)


def test_reading_everything_asks_the_calendar_once_for_the_children_and_the_guardian_as_aula_s_portal_does() -> None:
    """The answer to each method is kept once, so one request must hold every profile."""
    _, _, _, aula, _ = _read_everything()
    [body] = aula.bodies["calendar.getEventsByProfileIdsAndResourceIds"]
    assert sorted(cast(dict[str, list[int]], body)["instProfileIds"]) == [3301845, 3301846]


def test_the_answers_handed_out_keep_every_value_s_type_and_length() -> None:
    _, export, _, _, raw = _read_everything()
    for original, exchange in zip(raw, export["exchanges"]):
        _same_shape(original, exchange["response"])


def test_a_value_is_replaced_by_the_same_one_wherever_it_is() -> None:
    _, export, _, _, _ = _read_everything()
    exchanges = {exchange["endpoint"]: exchange for exchange in export["exchanges"]}
    [profile] = exchanges["profiles.getProfilesByLogin"]["response"]["data"]["profiles"]
    [child] = profile["children"]
    [event, _] = exchanges["calendar.getEventsByProfileIdsAndResourceIds"]["response"]["data"]
    [birthday] = exchanges["calendar.getBirthdayEventsForInstitutions"]["response"]["data"]
    [thread] = exchanges["messaging.getThreads"]["response"]["data"]["threads"][:1]
    first = child["name"].split()[0]
    assert event["belongsToProfiles"] == [child["id"]]
    assert birthday["institutionProfileId"] == child["id"]
    assert birthday["name"] == child["name"]
    assert re.fullmatch(rf"[A-Z][a-z]{{2}} [a-z]{{3}} {first}", thread["subject"])
    assert re.search(rf"[A-Z][a-z]{{2}} {first},", thread["latestMessage"]["text"]["html"])
    urls = [exchange["url"] for exchange in export["exchanges"] if exchange["endpoint"] == "messaging.getMessagesForThread"]
    assert any(f"threadId={thread['id']}&" in url for url in urls)
    assert event["title"] != "Dansk" and re.fullmatch(r"[A-Z][a-z]{4}", event["title"])
    assert event["startDateTime"] == "2026-12-29T08:00:00+00:00"


def test_one_key_gives_the_same_answers_and_another_key_others() -> None:
    _, first, _, _, _ = _read_everything()
    _, again, _, _, _ = _read_everything()
    _, other, _, _, _ = _read_everything(b"another key")
    def answers(export: dict[str, Any]) -> list[Any]:
        return [(re.sub(r"//[^/]+", "", exchange["url"]), exchange["response"]) for exchange in export["exchanges"]]

    assert answers(first) == answers(again)
    assert answers(first) != answers(other)


def test_the_answers_handed_out_say_the_api_version_and_the_type_at_each_place() -> None:
    _, export, _, _, _ = _read_everything()
    assert export["aula_api_version"] == SimulatedAulaApi.VERSION
    shapes = export["shapes"]["GET presence.getDailyOverview"]
    assert shapes["data[].exitWith"] == ["str"]
    assert shapes["data[].id"] == ["int"]
    assert shapes["data"] == ["list"]


def test_reading_everything_names_what_it_could_not_read_and_reads_the_rest() -> None:
    async def run() -> list[str]:
        async with (
            SimulatedAulaLogin() as login,
            SimulatedAulaApi(login=login) as aula,
            aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as session,
        ):
            login_client = login.point(AulaLoginClient(session, "parent"))
            tokens = (await login_client.authenticate())["tokens"]
            aula.widgets = []

            async def broken(request: web.Request) -> web.Response:
                return web.json_response({"status": {"code": 500, "message": "Down"}}, status=500)

            aula.answers["presence.getDailyOverview"] = broken
            client = AulaClient(session, tokens["access_token"], tokens["refresh_token"], time.time() + 3600, "parent", login_client)
            aula.point(client.api)
            failed = await client.read_everything(START, END)
            assert "calendar.getBirthdayEventsForInstitutions" in aula.requests
            assert "meebook" not in aula.requests
            return failed

    [failure] = [line for line in asyncio.run(run()) if ": not asked, as " not in line]
    assert failure.startswith("daily overviews: ")


def test_reading_everything_stops_where_the_login_fails() -> None:
    async def run() -> tuple[list[str], list[str]]:
        async with (
            SimulatedAulaLogin() as login,
            SimulatedAulaApi(login=login) as aula,
            aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as session,
        ):
            login_client = login.point(AulaLoginClient(session, "parent"))
            tokens = (await login_client.authenticate())["tokens"]

            async def broken(request: web.Request) -> web.Response:
                return web.json_response({"status": {"code": 500, "message": "Down"}}, status=500)

            aula.answers["profiles.getProfilesByLogin"] = broken
            client = AulaClient(session, tokens["access_token"], tokens["refresh_token"], time.time() + 3600, "parent", login_client)
            aula.point(client.api)
            return await client.read_everything(START, END), aula.requests

    failed, requests = asyncio.run(run())
    assert [failure.split(":")[0] for failure in failed] == ["profiles"]
    assert requests == []


def _response(body: bytes, status: int = 200) -> HttpResponse:
    return HttpResponse(status, "OK", "https://aula.example/api", CIMultiDictProxy(CIMultiDict()), body, "utf-8", SentRequest("GET", "https://aula.example/api"))


def test_a_recorder_keeps_the_newest_answer_to_each_request_and_forgets_the_oldest() -> None:
    recorder = Recorder(limit=2)
    recorder.record("GET", "https://aula.example/api?method=a", None, None, _response(b'{"n": 1}'))
    recorder.record("GET", "https://aula.example/api?method=b", None, None, _response(b'{"n": 2}'))
    recorder.record("GET", "https://aula.example/api?method=a", None, None, _response(b'{"n": 3}'))
    recorder.record("GET", "https://aula.example/api?method=c", None, None, _response(b"<html>", 500))
    assert [(exchange.endpoint, exchange.status, exchange.response) for exchange in recorder.exchanges()] == [
        ("a", 200, {"n": 3}),
        ("c", 500, "<html>"),
    ]
    recorder.clear()
    assert recorder.exchanges() == []


def test_a_recorder_keeps_a_request_for_a_token_too_and_the_query_it_was_sent_with() -> None:
    recorder = Recorder()
    recorder.record("GET", "https://aula.example/api?method=aulaToken.getAulaToken", None, None, _response(b'"t"'))
    recorder.record("POST", "https://aula.example/widget/read", {"week": "2026-W53"}, {"id": 1}, _response(b"[]"))
    token, widget = recorder.exchanges()
    assert token.endpoint == "aulaToken.getAulaToken"
    assert (widget.endpoint, widget.url, widget.request) == ("/widget/read", "https://aula.example/widget/read?week=2026-W53", {"id": 1})


def test_a_recorder_keeps_a_failure_after_the_request_succeeds_and_an_error_in_place_of_an_answer() -> None:
    recorder = Recorder(failures=2)
    recorder.record("GET", "https://aula.example/api?method=a", None, None, _response(b'{"down": true}', 503))
    recorder.record("GET", "https://aula.example/api?method=a", None, None, _response(b'{"n": 1}'))
    recorder.record_error("GET", "https://aula.example/api?method=b&access_token=s3cr3t", None, None, TimeoutError("slow"))
    first, second, third = recorder.exchanges()
    assert (first.endpoint, first.status, first.failed) == ("a", 503, True)
    assert (second.endpoint, second.status, second.failed) == ("a", 200, False)
    assert (third.endpoint, third.status, third.error, third.failed) == ("b", 0, "TimeoutError: slow", True)
    recorder.record_error("GET", "https://aula.example/api?method=c", None, None, ConnectionError("gone"))
    assert [exchange.endpoint for exchange in recorder.exchanges() if exchange.failed] == ["b", "c"]


def test_a_recorder_joins_the_headers_of_one_name() -> None:
    recorder = Recorder()
    headers: CIMultiDict[str] = CIMultiDict([("Set-Cookie", "a=1"), ("Set-Cookie", "b=2"), ("Server", "x")])
    response = _response(b"{}")
    response.headers = CIMultiDictProxy(headers)
    recorder.record("GET", "https://aula.example/api?method=a", None, None, response)
    [exchange] = recorder.exchanges()
    assert exchange.headers == {"Set-Cookie": "a=1, b=2", "Server": "x"}


def test_a_request_that_gets_no_answer_is_kept_as_its_error_and_handed_out() -> None:
    async def run() -> dict[str, Any]:
        async with (
            SimulatedAulaLogin() as login,
            SimulatedAulaApi(login=login) as aula,
            aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as session,
        ):
            login_client = login.point(AulaLoginClient(session, "parent"))
            tokens = (await login_client.authenticate())["tokens"]

            async def dropped(request: web.Request) -> web.StreamResponse:
                assert request.transport is not None
                request.transport.close()
                return web.Response()

            aula.answers["presence.getDailyOverview"] = dropped
            client = AulaClient(session, tokens["access_token"], tokens["refresh_token"], time.time() + 3600, "parent", login_client)
            aula.point(client.api)
            await client.read_everything(START, END)
            return client.responses(KEY)

    export = asyncio.run(run())
    [failure] = [exchange for exchange in export["exchanges"] if exchange["endpoint"] == "presence.getDailyOverview"]
    assert failure["status"] == 0 and failure["response"] is None
    assert failure["error"].startswith(("ServerDisconnectedError", "ClientOSError", "ClientPayloadError"))


def test_reading_everything_gives_up_where_only_a_new_login_helps(monkeypatch: pytest.MonkeyPatch) -> None:
    async def run() -> None:
        async with (
            SimulatedAulaLogin() as login,
            SimulatedAulaApi(login=login) as aula,
            aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as session,
        ):
            login_client = login.point(AulaLoginClient(session, "parent"))
            tokens = (await login_client.authenticate())["tokens"]
            client = AulaClient(session, tokens["access_token"], tokens["refresh_token"], time.time() + 3600, "parent", login_client)
            aula.point(client.api)

            async def refused(*args: object) -> None:
                raise AulaCredentialError("refused")

            monkeypatch.setattr(client, "get_daily_overviews", refused)
            await client.read_everything(START, END)

    with pytest.raises(AulaCredentialError):
        asyncio.run(run())


def test_reading_everything_reads_the_messages_of_every_thread_already_read_and_not_marked_sensitive() -> None:
    _, _, client, aula, _ = _read_everything()
    asked = [exchange.url for exchange in client.api.recorder.exchanges() if exchange.endpoint == "messaging.getMessagesForThread"]
    assert aula.requests.count("messaging.getMessagesForThread") == 2
    assert [url for url in asked if "threadId=771234" in url] and [url for url in asked if "threadId=771236" in url]


def test_reading_everything_never_asks_the_messages_of_a_thread_unread() -> None:
    _, _, client, _, _ = _read_everything()
    asked = [exchange.url for exchange in client.api.recorder.exchanges() if exchange.endpoint == "messaging.getMessagesForThread"]
    assert asked and not [url for url in asked if "threadId=771237" in url]


def test_reading_everything_asks_the_contact_list_of_every_group_of_the_children() -> None:
    _, export, _, _, _ = _read_everything()
    asked = [exchange["url"] for exchange in export["exchanges"] if exchange["endpoint"] == "profiles.getContactlist"]
    assert len(asked) == 3


def _client_run[T](act: Callable[[AulaClient, SimulatedAulaApi], Awaitable[T]]) -> T:
    async def run() -> T:
        async with (
            SimulatedAulaLogin() as login,
            SimulatedAulaApi(login=login) as aula,
            aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as session,
        ):
            login_client = login.point(AulaLoginClient(session, "parent"))
            tokens = (await login_client.authenticate())["tokens"]
            client = AulaClient(session, tokens["access_token"], tokens["refresh_token"], time.time() + 3600, "parent", login_client)
            aula.point(client.api)
            return await act(client, aula)

    return asyncio.run(run())


def test_a_client_names_what_it_does_not_know_once_the_latest_first_and_a_new_api_version() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[tuple[Anomaly, ...], ...]:
        before = client.anomalies()
        aula.version = SimulatedAulaApi.VERSION + 1
        aula.notifications = [{"notificationId": "New:1:Badge", "notificationArea": "Homework", "notificationEventType": "New", "messageText": "Alma"}]
        login = await client.login()
        children = AulaProxyClient.flatten_children(login.profiles)
        await client.get_notifications(children)
        middle = datetime.now(timezone.utc)
        await client.get_notifications(children)
        return before, client.anomalies(), client.anomalies(since=middle)

    before, after, recent = _client_run(act)
    area = ("notifications.getNotificationsForActiveProfile notificationArea", "Homework")
    event_type = ("notifications.getNotificationsForActiveProfile notificationEventType", "New")
    assert before == ()
    assert sorted((anomaly.kind, anomaly.field or "", anomaly.value or "") for anomaly in after[:2]) == [
        (AnomalyKind.UNKNOWN_VALUE, *area),
        (AnomalyKind.UNKNOWN_VALUE, *event_type),
    ]
    assert [(anomaly.kind, anomaly.detail, anomaly.field) for anomaly in after[2:]] == [
        (AnomalyKind.API_VERSION_CHANGED, str(SimulatedAulaApi.VERSION + 1), None),
    ]
    assert after[0].last_seen >= after[2].last_seen and after[0].last_seen.tzinfo is timezone.utc
    assert sorted((anomaly.field or "", anomaly.value or "") for anomaly in recent) == [area, event_type]
    assert "Alma" not in repr(after)


def test_an_anomaly_cannot_be_changed() -> None:
    anomaly = Anomaly(AnomalyKind.UNREADABLE_RESPONSE, "notifications", datetime.now(timezone.utc))
    with pytest.raises(AttributeError):
        setattr(anomaly, "detail", "other")


def test_a_client_names_an_answer_it_could_not_read() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[Anomaly, ...]:
        async def broken(request: web.Request) -> web.Response:
            return web.json_response({"status": {"code": 0}, "data": {"profiles": "none"}})

        aula.answers["profiles.getProfilesByLogin"] = broken
        with pytest.raises(ParseError):
            await client.login()
        return client.anomalies()

    assert [(anomaly.kind, anomaly.detail) for anomaly in _client_run(act) if anomaly.kind is not AnomalyKind.UNKNOWN_SHAPE] == [
        (AnomalyKind.UNREADABLE_RESPONSE, "profiles")
    ]


def test_reading_a_method_gives_its_answer_with_who_someone_is_replaced() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> dict[str, Any]:
        _account(aula)
        await client.login()
        return await client.read("profiles.getProfileContext", {"portalrole": "guardian"}, KEY)

    answer = _client_run(act)
    assert answer["endpoint"] == "profiles.getProfileContext"
    assert "portalrole=guardian" in answer["url"]
    text = json.dumps(answer, ensure_ascii=False)
    assert "alma9921" not in text and "pern4821" not in text and "3301846" not in text


def test_reading_a_method_can_reveal_the_keys_asked_for_or_all_but_never_a_token() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[dict[str, Any], dict[str, Any]]:
        _account(aula)
        await client.login()
        some = await client.read("profiles.getProfilesByLogin", {}, KEY, reveal=["displayName"])
        every = await client.read("profiles.getProfilesByLogin", {}, KEY, reveal=True)
        return some, every

    some, every = _client_run(act)
    some_text, every_text = json.dumps(some, ensure_ascii=False), json.dumps(every, ensure_ascii=False)
    assert "Pernille Østergaard" in some_text and "Alma Østergaard" not in some_text and "2048193" not in some_text
    assert "Pernille Østergaard" in every_text and "Alma Østergaard" in every_text and "2048193" in every_text
    assert set(every["headers"]["Set-Cookie"]) == {"x"}


def test_reading_a_method_with_a_body_posts_it_as_aula_asks_some_methods_that_get() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> dict[str, Any]:
        _account(aula)
        await client.login()
        body = {"instProfileIds": [3301846], "resourceIds": [], "start": "2026-12-28 00:00:00.0000+01:00", "end": "2027-01-04 00:00:00.0000+01:00"}
        return await client.read("calendar.getEventsByProfileIdsAndResourceIds", {}, KEY, reveal=["id"], body=body)

    answer = _client_run(act)
    assert answer["method"] == "POST"
    assert answer["request"]["resourceIds"] == []
    assert [event["id"] for event in answer["response"]["data"]] == [5512345, 5512346]


@pytest.mark.parametrize(
    "method",
    ["messaging.deleteThread", "messaging.getMessagesForThread", "messaging.getMessagesforthread", "documents.getSecureDocuments", "get", "x.get"],
)
def test_reading_refuses_a_method_that_does_not_only_get(method: str) -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> None:
        await client.read(method, {}, KEY)

    with pytest.raises(MethodRefusedError):
        _client_run(act)


@pytest.mark.parametrize(
    ("method", "body", "says"),
    [
        ("messaging.getMessagesforthread", None, "the text of messages"),
        ("presence.updateStatusByInstitutionProfileIds", {"status": 1}, "it changes Aula"),
        ("profiles.keepAlive", None, "it changes Aula"),
        ("aulaToken.getAulaToken", None, "which is a credential"),
        ("messaging.getThreads", None, "the text of messages"),
        ("search.findMessage", {"text": "x"}, "the text of messages"),
        ("documents.getSecureDocuments", {"index": 0}, "secure documents"),
        ("calendar.getEventsByProfileIdsAndResourceIds", None, "asked with POST, with a body"),
        ("presence.getDailyOverview", {"childIds": [1]}, "asked with GET, without a body"),
        ("calendar.getEventsForInstitutions", None, "for the institution's staff"),
        ("profiles.getAdditionalDataResponsesForOwner", None, "answers about a person"),
        ("profiles.markOnboardingCompleted", None, "it changes Aula"),
        ("messaging.getUnknownThing", None, "is not known"),
        ("calendar.updateSomething", None, "is not known"),
        ("calendar.getSomethingNew", {"from": "x"}, "asked only with GET, without a body"),
    ],
)
def test_reading_refuses_what_the_catalog_says_is_not_asked_so_and_asks_aula_nothing(method: str, body: dict[str, Any] | None, says: str) -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> list[str]:
        await client.login()
        asked = list(aula.requests)
        with pytest.raises(MethodRefusedError, match=re.escape(says)):
            await client.read(method, {}, KEY, body=body)
        return aula.requests[len(asked):]

    assert _client_run(act) == []


def test_reading_asks_a_method_the_catalog_does_not_know_where_it_is_named_as_one_that_gets() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[dict[str, Any], list[str]]:
        await client.login()
        return await client.read("calendar.getSomethingNew", {}, KEY), aula.requests

    answer, asked = _client_run(act)
    assert answer["status"] == 404 and asked[-1] == "calendar.getSomethingNew"


@pytest.mark.parametrize("name", ["method", "Method", "access_token"])
def test_reading_refuses_params_that_name_another_method_or_a_token(name: str) -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> None:
        await client.read("profiles.getProfilesByLogin", {name: "messaging.getMessagesForThread"}, KEY)

    with pytest.raises(MethodRefusedError):
        _client_run(act)


@pytest.mark.parametrize("name", ["method", "access_token"])
def test_reading_refuses_a_body_that_names_another_method_or_a_token(name: str) -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> None:
        await client.read("calendar.getEventsByProfileIdsAndResourceIds", {}, KEY, body={name: "x"})

    with pytest.raises(MethodRefusedError):
        _client_run(act)


def test_a_new_api_version_is_met_again_at_each_login_while_it_lasts() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[datetime, datetime]:
        aula.version = SimulatedAulaApi.VERSION + 1
        await client.login()
        [first] = client.anomalies()
        await client.login()
        [again] = client.anomalies()
        return first.last_seen, again.last_seen

    first, again = _client_run(act)
    assert again > first


def test_anomalies_since_a_time_without_a_zone_are_refused() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> None:
        client.anomalies(since=datetime(2026, 12, 28))

    with pytest.raises(ValueError):
        _client_run(act)


def test_an_area_that_is_no_name_is_named_by_what_stands_in_for_it() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> list[str]:
        aula.notifications = [
            {"notificationEventType": "New"},
            {"notificationArea": "Alma Jensen 12.3.2015", "notificationEventType": "New"},
            {"notificationArea": 7, "notificationEventType": "New"},
        ]
        login = await client.login()
        await client.get_notifications(AulaProxyClient.flatten_children(login.profiles))
        return sorted(anomaly.detail for anomaly in client.anomalies() if anomaly.kind is AnomalyKind.UNKNOWN_NOTIFICATION_AREA)

    assert _client_run(act) == ["<missing>", "<unrecognised>"]


def test_an_area_the_unknown_value_keeps_as_aula_sent_it_is_only_an_unknown_value() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> list[tuple[AnomalyKind, str | int | float | bool | None]]:
        aula.notifications = [
            {"notificationId": "New:1:Badge", "notificationArea": "Calendar2", "notificationEventType": "New"},
            {"notificationId": "New:2:Badge", "notificationArea": 7, "notificationEventType": "New"},
        ]
        login = await client.login()
        await client.get_notifications(AulaProxyClient.flatten_children(login.profiles))
        kinds = (AnomalyKind.UNKNOWN_VALUE, AnomalyKind.UNKNOWN_NOTIFICATION_AREA)
        found = [
            (anomaly.kind, anomaly.value)
            for anomaly in client.anomalies()
            if anomaly.kind in kinds and anomaly.field != "notifications.getNotificationsForActiveProfile notificationEventType"
        ]
        return sorted(found, key=str)

    assert _client_run(act) == [(AnomalyKind.UNKNOWN_VALUE, "Calendar2"), (AnomalyKind.UNKNOWN_VALUE, 7)]


def test_a_login_at_the_version_known_and_notifications_of_known_areas_name_nothing() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[Anomaly, ...]:
        aula.notifications = [{"notificationArea": "Messages", "notificationEventType": "NewMessagePrivateInbox"}]
        login = await client.login()
        await client.get_notifications(AulaProxyClient.flatten_children(login.profiles))
        return client.anomalies()

    assert _client_run(act) == ()


def test_anomalies_since_the_moment_one_was_last_met_include_it() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[Anomaly, ...]:
        aula.version = SimulatedAulaApi.VERSION + 1
        await client.login()
        [anomaly] = client.anomalies()
        return client.anomalies(since=anomaly.last_seen)

    assert len(_client_run(act)) == 1


@pytest.mark.parametrize(("found_in", "asked"), [(3, 3), (None, 15)])
def test_reading_everything_looks_for_the_next_birthday_four_weeks_at_a_time_a_year_at_most(found_in: int | None, asked: int) -> None:
    """The first request is the birthdays from start to end; the rest look for the next one."""
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> int:
        _account(aula)
        periods = 0

        async def birthdays(request: web.Request) -> web.Response:
            nonlocal periods
            periods += 1
            found = [{"institutionProfileId": 3301846, "birthday": "2017-12-01", "institutionCode": "280917", "name": "Alma"}]
            return web.json_response({"status": {"code": 0, "message": "OK"}, "data": found if periods == found_in else [], "version": 25})

        aula.answers["calendar.getBirthdayEventsForInstitutions"] = birthdays
        await client.read_everything(START, END)
        return periods

    assert _client_run(act) == asked


def test_reading_everything_reads_the_marks_of_what_was_seen_again_and_tells_that_none_moved() -> None:
    _, responses, _, _, _ = _read_everything()
    marks = {mark["method"]: mark for mark in responses["read_marks"]}
    assert list(marks) == ["posts.getAllPosts", "messaging.getThreads", "notifications.getNotificationsForActiveProfile"]
    assert all(mark["moved"] == 0 for mark in marks.values())
    assert marks["posts.getAllPosts"]["before"] == marks["posts.getAllPosts"]["after"] == "2026-11-20T08:00:00+00:00"


def test_reading_everything_tells_when_reading_the_feed_moved_when_the_posts_were_last_seen() -> None:
    _, responses, _, _, _ = _read_everything(seen=True)
    [feed] = [mark for mark in responses["read_marks"] if mark["method"] == "posts.getAllPosts"]
    assert feed["moved"] == 1 and feed["before"] != feed["after"] and feed["seconds"] >= 0


def test_the_marks_of_what_was_seen_are_read_again_no_sooner_than_their_time_after_the_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(read_marks, "RECHECK_AFTER", timedelta(seconds=0.5))
    _, responses, _, _, _ = _read_everything()
    assert all(mark["seconds"] >= 0.5 for mark in responses["read_marks"])
