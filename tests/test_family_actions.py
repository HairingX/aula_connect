"""Tests of what a guardian does in Aula - reporting sick, vacations, vacation requests, replies -
and of the child's picture, against the simulated Aula."""

from __future__ import annotations

import asyncio
import dataclasses
import json
import time
from collections.abc import Awaitable, Callable
from datetime import date, time as clock, timedelta
from typing import Any
from unittest.mock import patch

import aiohttp
import pytest
from aiohttp import web

from aula_connect import AulaClient, AulaLoginClient, AulaUnknown
from aula_connect.api.aula_errors import (
    AulaApiError,
    MethodRefusedError,
    NoSickReportRouteError,
    SickReportRouteNotSupportedError,
    WriteUnconfirmedError,
)
from aula_connect.api.aula_proxy_client import MESSAGE_MAX_LENGTH, _one_year_after
from aula_connect.api.models.aula_message_thread_parser import AulaMessageThreadParser
from aula_connect.api.models.aula_presence_parser import AulaPresenceParser
from aula_connect.api.module import (
    AulaChildProfile,
    AulaPresenceModuleType,
    AulaPresencePermission,
    AulaPresenceStatus,
    AulaSickReportRoute,
    AulaVacationDay,
    AulaVacationRequestDetail,
    sick_route_of,
)
from aula_connect.api.responses.get_message_threads_response import AulaThreadRecipientData
from aula_connect.api.responses.get_presence_configuration_by_child_ids_response import AulaGetPresenceConfigurationByChildIdsResponse
from aula_connect.api.responses.get_vacation_announcements_by_children_response import AulaGetVacationAnnouncementsByChildrenResponse
from aula_connect.api.responses.get_vacation_registration_response_response import AulaGetVacationRegistrationResponseResponse
from aula_connect.api.responses.get_vacation_registrations_by_children_response import AulaGetVacationRegistrationsByChildrenResponse
from aula_connect.http import HttpSession
from aula_connect.testing import SimulatedAulaApi

from response_types import mismatches

TODAY = date.today()
MONDAY = TODAY + timedelta(days=7 - TODAY.weekday())
"""The Monday of next week."""
KEY = b"a key for the tests"
TABULEX: dict[str, object] = {"widgetSupplier": "IST", "url": "https://tabulex.example/TabulexAulaLogin?school=1"}

Act = Callable[[AulaClient, AulaChildProfile], Awaitable[Any]]


def _run(arrange: Callable[[SimulatedAulaApi], None], act: Act) -> tuple[Any, SimulatedAulaApi, AulaClient]:
    async def run() -> tuple[Any, SimulatedAulaApi, AulaClient]:
        async with SimulatedAulaApi() as aula, aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as session:
            arrange(aula)
            client = AulaClient(
                session,
                access_token=aula.access_token,
                refresh_token="refresh",
                expires_at=time.time() + 3600,
                mitid_username="parent",
                login_client=AulaLoginClient(session, "parent"),
            )
            aula.point(client.api)
            [child] = (await client.login()).profiles[0].children
            return await act(client, child), aula, client

    return asyncio.run(run())


def _nothing(aula: SimulatedAulaApi) -> None:
    return None


def _overview(status: int) -> Callable[[SimulatedAulaApi], None]:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.daily_overviews = [{"id": 1, "institutionProfile": {"id": 11, "institutionCode": "S1", "institutionName": "School"}, "status": status}]

    return arrange


WRITES = {
    "messaging.setLastReadMessage",
    "presence.updateStatusByInstitutionProfileIds",
    "calendar.addVacation",
    "calendar.deleteEvent",
    "calendar.respondToVacationRegistrationRequest",
    "messaging.reply",
    "messaging.updateSubscriptionStatus",
}


def _written(aula: SimulatedAulaApi) -> list[str]:
    return [method for method in aula.requests if method in WRITES]


# Reporting sick


def test_a_child_aulas_presence_module_lets_the_guardian_report_sick_is_reported_and_taken_back() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        [configuration] = await client.get_presence_configurations([child])
        route = await client.get_sick_report_route(child)
        assert await client.report_sick(child) is AulaSickReportRoute.AULA
        [sick] = await client.get_daily_overviews((await client.login()).profiles)
        await client.undo_sick(child)
        [well] = await client.get_daily_overviews((await client.login()).profiles)
        return configuration, route, sick.status, well.status

    (configuration, route, sick, well), aula, _ = _run(_overview(AulaPresenceStatus.NOT_PRESENT), act)
    assert configuration.child_id == 11
    assert configuration.permission(AulaPresenceModuleType.REPORT_SICK) is AulaPresencePermission.EDITABLE
    assert configuration.permission(AulaPresenceModuleType.SLEEP) is AulaPresencePermission.DEACTIVATED
    assert (route, sick, well) == (AulaSickReportRoute.AULA, AulaPresenceStatus.SICK, AulaPresenceStatus.NOT_PRESENT)
    assert _written(aula) == ["presence.updateStatusByInstitutionProfileIds"] * 2


@pytest.mark.parametrize("does_it", [True, False], ids=["after doing it", "without doing it"])
def test_a_write_the_simulated_aula_is_told_to_fail_is_answered_with_a_server_error(does_it: bool) -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        _overview(AulaPresenceStatus.NOT_PRESENT)(aula)
        aula.failing_writes["presence.updateStatusByInstitutionProfileIds"] = does_it

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        with pytest.raises(AulaApiError):
            await client.report_sick(child)

    _, aula, _ = _run(arrange, act)
    assert _written(aula) == ["presence.updateStatusByInstitutionProfileIds"]
    assert (aula.presence_statuses.get(11) == AulaPresenceStatus.SICK.value) is does_it


def test_a_write_the_simulated_aula_refuses_is_refused_though_it_is_told_to_fail_after_doing_it() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.failing_writes["calendar.deleteEvent"] = True

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return await client.api.custom_api_call("?method=calendar.deleteEvent", "{}")

    answer, _, _ = _run(arrange, act)
    assert answer["status"]["code"] == 40


def test_taking_back_a_report_of_a_child_aula_does_not_tell_as_sick_sends_nothing() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match="not reported sick"):
            await client.undo_sick(child)

    _, aula, _ = _run(_overview(AulaPresenceStatus.PRESENT), act)
    assert _written(aula) == []


def test_the_api_client_alone_routes_a_child_to_tabulex_and_refuses_to_report_it_sick_there() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_modules = {"report_sick": "readable"}
        aula.widgets.append("0101")
        aula.widget_fields["0101"] = TABULEX

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        route = await client.get_sick_report_route(child)
        with pytest.raises(SickReportRouteNotSupportedError) as raised:
            await client.api.report_sick(child)
        return route, raised.value.route

    (route, refused), aula, _ = _run(arrange, act)
    assert (route, refused) == (AulaSickReportRoute.TABULEX, "IST Tabulex")
    assert _written(aula) == []


@pytest.mark.parametrize(
    "widget",
    [{}, {"widgetSupplier": "IST", "url": "https://ist.example/other"}, {"widgetSupplier": "Other", "url": TABULEX["url"]}],
    ids=["no widget", "another IST widget", "another supplier"],
)
def test_a_child_with_no_route_known_cannot_be_reported_sick(widget: dict[str, object]) -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_modules = {}
        aula.widgets.append("0101")
        aula.widget_fields["0101"] = widget

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        route = await client.get_sick_report_route(child)
        with pytest.raises(NoSickReportRouteError):
            await client.report_sick(child)
        return route

    route, aula, _ = _run(arrange, act)
    assert route is AulaSickReportRoute.NONE
    assert _written(aula) == []


@pytest.mark.parametrize(
    ("modules", "widget", "expected"),
    [
        ({"report_sick": "editable"}, TABULEX, AulaSickReportRoute.AULA),
        ({"report_sick": "readable"}, TABULEX, AulaSickReportRoute.TABULEX),
        ({"report_sick": "approvable"}, TABULEX, AulaSickReportRoute.TABULEX),
        ({}, {}, AulaSickReportRoute.NONE),
    ],
    ids=["aula", "tabulex", "an unknown permission", "none"],
)
def test_sick_route_of_is_the_route_get_sick_report_route_gives(modules: dict[str, str], widget: dict[str, object], expected: AulaSickReportRoute) -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_modules = modules
        aula.widgets.append("0101")
        aula.widget_fields["0101"] = widget

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        configurations = await client.api.get_presence_configurations([child])
        return sick_route_of(configurations, child, client.api.has_tabulex()), await client.get_sick_report_route(child)

    (pure, read), _, _ = _run(arrange, act)
    assert pure is read is expected


@pytest.mark.parametrize("status", [{}, {"status": 25}], ids=["none", "an unknown status"])
def test_a_sick_check_cannot_tell_a_child_sick_or_well_by_a_status_aula_does_not_tell(status: dict[str, object]) -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.daily_overviews = [{"id": 1, "institutionProfile": {"id": 11, "institutionCode": "S1", "institutionName": "School"}, **status}]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return await client.check_sick_report(child)

    check, _, _ = _run(arrange, act)
    assert (check.route, check.sick_today) == (AulaSickReportRoute.AULA, None)


def test_only_the_guardian_dashboard_counts_and_a_permission_aula_names_otherwise_is_unknown() -> None:
    configuration = AulaPresenceParser.parse_configuration(
        {
            "uniStudentId": 11,
            "presenceConfiguration": {
                "dashboardModuleSettings": [
                    {"presenceDashboardContext": "employee_dashboard", "presenceModules": [{"moduleType": "vacation", "permission": "editable"}]},
                    {"presenceDashboardContext": "guardian_dashboard", "presenceModules": [{"moduleType": "report_sick", "permission": "writable"}]},
                ]
            },
        }
    )
    assert configuration.modules == {"report_sick": AulaUnknown("presence.getPresenceConfigurationByChildIds permission", "writable")}
    assert configuration.permission(AulaPresenceModuleType.VACATION) is AulaPresencePermission.DEACTIVATED
    assert not configuration.editable(AulaPresenceModuleType.VACATION)
    assert AulaPresenceParser.parse_configuration({"uniStudentId": 11}).modules == {}


# Vacations


def test_a_vacation_added_is_listed_and_deleted() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        await client.add_vacation([child, child], MONDAY, MONDAY + timedelta(days=4), "Hos mormor")
        listed = await client.get_vacations([child])
        await client.delete_vacation(listed[0].id)
        return listed, await client.get_vacations([child])

    ([vacation], after), aula, _ = _run(_nothing, act)
    assert (vacation.child_id, vacation.start_date, vacation.end_date, vacation.description, vacation.is_editable) == (
        11, MONDAY, MONDAY + timedelta(days=4), "Hos mormor", True,
    )
    assert after == []
    assert _written(aula) == ["calendar.addVacation", "calendar.deleteEvent"]


def test_a_vacation_of_one_day_a_year_long_and_from_today_is_taken() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        await client.add_vacation([child], TODAY, TODAY)
        await client.add_vacation([child], MONDAY, _one_year_after(MONDAY), "x" * 250)
        return [(vacation.start_date, vacation.end_date, vacation.description) for vacation in await client.get_vacations([child])]

    vacations, _, _ = _run(_nothing, act)
    assert vacations == [(TODAY, TODAY, None), (MONDAY, _one_year_after(MONDAY), "x" * 250)]


def test_a_year_after_the_29th_of_february_is_the_28th() -> None:
    assert _one_year_after(date(2028, 2, 29)) == date(2029, 2, 28)


@pytest.mark.parametrize(
    ("children", "start", "end", "comment", "message"),
    [
        (False, MONDAY, MONDAY, "", "No child"),
        (True, TODAY - timedelta(days=1), TODAY, "", "before today"),
        (True, MONDAY, MONDAY - timedelta(days=1), "", "ends before it starts"),
        (True, MONDAY, _one_year_after(MONDAY) + timedelta(days=1), "", "more than a year"),
        (True, MONDAY, MONDAY, "x" * 251, "longer than 250"),
    ],
    ids=["no child", "start in the past", "end before start", "more than a year", "comment too long"],
)
def test_a_vacation_the_portal_would_not_take_is_refused_and_nothing_sent(children: bool, start: date, end: date, comment: str, message: str) -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match=message):
            await client.add_vacation([child] if children else [], start, end, comment)

    _, aula, _ = _run(_nothing, act)
    assert _written(aula) == []


@pytest.mark.parametrize(("editable", "message"), [(None, "No vacation"), (False, "cannot be changed")])
def test_a_vacation_not_the_childrens_or_not_editable_is_not_deleted(editable: bool | None, message: str) -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        if editable is not None:
            aula.vacations = [{"vacationId": 4, "startDate": "2026-12-28", "endDate": "2026-12-28", "isEditable": editable, "childIds": [11]}]

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match=message):
            await client.delete_vacation(4)

    _, aula, _ = _run(arrange, act)
    assert _written(aula) == []


# Vacation requests

REQUEST: dict[str, object] = {
    "responseId": 501,
    "vacationRegistrationId": 50,
    "childId": 11,
    "title": "Juleferie",
    "startDate": MONDAY.isoformat(),
    "endDate": (MONDAY + timedelta(days=6)).isoformat(),
    "responseDeadline": (MONDAY - timedelta(days=1)).isoformat(),
    "noteToGuardian": "Sig til senest søndag",
    "isEditable": True,
    "isPresenceTimesRequired": True,
}


def _request(**fields: object) -> Callable[[SimulatedAulaApi], None]:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.vacation_requests = [{**REQUEST, **fields}]

    return arrange


def test_a_vacation_request_is_listed_read_and_answered() -> None:
    days = [
        AulaVacationDay(MONDAY + timedelta(days=1), False, clock(8), clock(15)),
        AulaVacationDay(MONDAY, True, clock(8), clock(15, 30)),
    ]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        [before] = await client.get_vacation_requests([child])
        unanswered = await client.get_vacation_request(before.response_id)
        await client.answer_vacation_request(before.response_id, days, "Vi holder fri tirsdag")
        [after] = await client.get_vacation_requests([child])
        return before, unanswered, after, await client.get_vacation_request(before.response_id)

    (before, unanswered, after, answered), aula, _ = _run(_request(), act)
    assert (before.id, before.response_id, before.child_id, before.title, before.note_to_guardian) == (50, 501, 11, "Juleferie", "Sig til senest søndag")
    assert (before.start_date, before.end_date, before.response_deadline) == (MONDAY, MONDAY + timedelta(days=6), MONDAY - timedelta(days=1))
    assert before.missing_answer and before.answerable(TODAY) and before.is_presence_times_required
    assert not before.answerable(MONDAY)
    assert (unanswered.missing_answer, unanswered.days, unanswered.comment) == (True, [], None)
    assert not after.missing_answer
    assert (answered.response_id, answered.child_id, answered.comment, answered.missing_answer) == (501, 11, "Vi holder fri tirsdag", False)
    assert answered.days == [
        AulaVacationDay(MONDAY, True, clock(8), clock(15, 30)),
        AulaVacationDay(MONDAY + timedelta(days=1), False, None, None),
    ]
    assert aula.vacation_answers[501]["days"] == [
        {"date": MONDAY.isoformat(), "isComing": True, "entryTime": "08:00", "exitTime": "15:30"},
        {"date": (MONDAY + timedelta(days=1)).isoformat(), "isComing": False, "entryTime": "", "exitTime": ""},
    ]


def test_a_request_that_asks_for_no_times_is_answered_without_them() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        await client.answer_vacation_request(501, [AulaVacationDay(MONDAY, True, clock(8), clock(15))])

    _, aula, _ = _run(_request(isPresenceTimesRequired=False, responseDeadline=None), act)
    assert aula.vacation_answers[501]["days"] == [{"date": MONDAY.isoformat(), "isComing": True, "entryTime": "", "exitTime": ""}]


PAST_PERIOD = {"startDate": (TODAY - timedelta(days=14)).isoformat(), "responseDeadline": None}


@pytest.mark.parametrize(
    ("fields", "days", "message"),
    [
        ({"responseDeadline": (TODAY - timedelta(days=1)).isoformat()}, [AulaVacationDay(MONDAY, False)], "deadline"),
        ({}, [], "No day"),
        ({}, [AulaVacationDay(MONDAY, False), AulaVacationDay(MONDAY, True, clock(8), clock(9))], "twice"),
        ({}, [AulaVacationDay(MONDAY + timedelta(days=7), False)], "not in the request's period"),
        ({}, [AulaVacationDay(MONDAY + timedelta(days=5), False)], "no weekday"),
        (PAST_PERIOD, [AulaVacationDay(TODAY - timedelta(days=7 + TODAY.weekday()), False)], "has passed"),
        ({}, [AulaVacationDay(MONDAY, None)], "not answered"),
        ({}, [AulaVacationDay(MONDAY, True, clock(8))], "entry and exit"),
        ({}, [AulaVacationDay(MONDAY, True, clock(15), clock(8))], "entry time after"),
    ],
    ids=["deadline passed", "no day", "a day twice", "outside the period", "weekend", "past day", "unanswered", "no times", "entry after exit"],
)
def test_an_answer_the_portal_would_not_send_is_refused_and_nothing_sent(fields: dict[str, object], days: list[AulaVacationDay], message: str) -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match=message):
            await client.answer_vacation_request(501, days)

    _, aula, _ = _run(_request(**fields), act)
    assert _written(aula) == []


@pytest.mark.parametrize(
    ("times_required", "sent", "found", "answered"),
    [
        (True, AulaVacationDay(MONDAY, True, clock(8), clock(15)), AulaVacationDay(MONDAY, True, clock(8, 0, 30), clock(15)), True),
        (True, AulaVacationDay(MONDAY, True, clock(8), clock(15)), AulaVacationDay(MONDAY, True, clock(9), clock(15)), False),
        (False, AulaVacationDay(MONDAY, True, clock(8), clock(15)), AulaVacationDay(MONDAY, True, None, None), True),
        (True, AulaVacationDay(MONDAY, False, clock(8), clock(15)), AulaVacationDay(MONDAY, False, None, None), True),
        (True, AulaVacationDay(MONDAY, False), AulaVacationDay(MONDAY, True, clock(8), clock(15)), False),
        (True, AulaVacationDay(MONDAY + timedelta(days=1), False), AulaVacationDay(MONDAY, False), False),
    ],
    ids=["times_to_the_minute", "another_time", "times_not_asked", "not_coming", "another_answer", "another_day"],
)
def test_a_day_is_answered_in_a_request_by_what_answering_it_sends(
    times_required: bool, sent: AulaVacationDay, found: AulaVacationDay, answered: bool
) -> None:
    request = AulaVacationRequestDetail(501, 11, MONDAY, MONDAY + timedelta(days=4), None, times_required, False, None, [found])
    assert sent.answered_in(request) is answered


def test_a_vacation_request_aula_tells_nothing_of_is_not_answered() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        async def no_content(request: web.Request) -> web.Response:
            return web.Response(status=204)

        aula.answers["presence.getVacationRegistrationResponse"] = no_content

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match="tells nothing"):
            await client.answer_vacation_request(501, [AulaVacationDay(MONDAY, False)])

    _, aula, _ = _run(arrange, act)
    assert _written(aula) == []


def test_a_vacation_request_aula_does_not_know_is_its_error() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(AulaApiError, match="Aula code 40"):
            await client.get_vacation_request(999)

    _run(_nothing, act)


def test_a_read_for_no_child_asks_aula_nothing() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return await client.get_presence_configurations([]), await client.get_vacations([]), await client.get_vacation_requests([])

    found, aula, _ = _run(_nothing, act)
    assert found == ([], [], [])
    assert not [method for method in aula.requests if method.startswith("presence.")]


# Messages


def _thread(thread_id: int, children: list[int], latest: str) -> dict[str, object]:
    return {
        "id": thread_id,
        "creator": {"answerDirectlyName": "Lærer", "fullName": "Lærer", "metadata": "Skole"},
        "subject": f"Tråd {thread_id}",
        "regardingChildren": [{"displayName": "Alma", "profileId": profile_id, "shortName": "AE"} for profile_id in children],
        "recipients": [],
        "latestMessage": {"id": f"m{thread_id}", "sendDateTime": latest, "text": {"html": "<p>Hej</p>"}},
    }


def test_the_threads_about_a_child_are_those_regarding_it_in_aula_s_order() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads = [
            _thread(1, [101], "2026-12-01T08:00:00+00:00"),
            _thread(2, [102], "2026-12-09T08:00:00+00:00"),
            _thread(3, [102, 101], "2026-12-05T08:00:00+00:00"),
            _thread(4, [101], "2026-12-03"),
            _thread(5, [], "2026-12-10T08:00:00+00:00"),
        ]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return [thread.id for thread in await client.threads_about(child)]

    found, _, _ = _run(arrange, act)
    assert found == [1, 3, 4]


def test_a_reply_is_sent_as_escaped_paragraphs_and_neither_marks_the_thread_read_nor_is_kept() -> None:
    text = "  Mille er syg <i>i dag</i> & i morgen.\n \n\nHilsen\n  Pat  \n"

    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads = [_thread(7, [101], "2026-12-01T08:00:00+00:00")]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        await client.reply(7, text)
        [thread] = await client.threads_about(child)
        return thread

    thread, aula, client = _run(arrange, act)
    html = "<p>Mille er syg &lt;i&gt;i dag&lt;/i&gt; &amp; i morgen.</p><p>Hilsen<br>Pat</p>"
    assert aula.messages[7][-1]["text"] == {"html": html}
    assert thread.latest_message is not None and thread.latest_message.text is not None and thread.latest_message.text.html == html
    assert "messaging.setLastReadMessage" not in aula.requests
    assert [exchange for exchange in client.api.recorder.exchanges() if exchange.endpoint == "messaging.reply"] == []
    assert "Mille" not in json.dumps(client.responses(KEY), ensure_ascii=False)


def test_a_reply_is_read_back_as_the_guardian_s_own_message() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads = [_thread(7, [101], "2026-12-01T08:00:00+00:00")]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        await client.reply(7, "Tak")
        [thread] = await client.threads_about(child)
        return await client.get_messages(thread)

    [message], _, _ = _run(arrange, act)
    assert message.sender is not None and (message.sender.institution_profile_id, message.sender.role) == (21, "guardian")


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (" \n\n \n", "empty"),
        ("&" * (MESSAGE_MAX_LENGTH // 5 + 1), "longer"),
        ("a\n" * 2000, "longer"),
    ],
    ids=["empty", "too long once escaped", "too much HTML"],
)
def test_a_reply_the_portal_would_not_send_is_refused_and_nothing_sent(text: str, message: str) -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads = [_thread(7, [101], "2026-12-01T08:00:00+00:00")]

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match=message):
            await client.reply(7, text)

    _, aula, _ = _run(arrange, act)
    assert _written(aula) == []


def test_a_thread_is_found_by_its_id_a_page_at_a_time_as_far_as_asked() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads_per_page = 2
        aula.threads = [_thread(n, [101], "2026-12-01T08:00:00+00:00") for n in range(1, 6)]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        third_page = await client.find_thread(5)
        too_far = await client.find_thread(5, pages=2)
        missing = await client.find_thread(9)
        return third_page, too_far, missing

    (third_page, too_far, missing), aula, _ = _run(arrange, act)
    assert third_page is not None and third_page.id == 5
    assert [child.profile_id for child in third_page.regarding_children] == [101]
    assert too_far is None and missing is None
    assert aula.requests.count("messaging.getThreads") == 3 + 2 + 3
    assert "messaging.getMessagesForThread" not in aula.requests


def test_threads_are_found_by_their_ids_in_one_pass_from_the_newest_page_until_all_are_found() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads_per_page = 2
        aula.threads = [_thread(n, [101], "2026-12-01T08:00:00+00:00") for n in range(1, 8)]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return await client.find_threads([2]), await client.find_threads([5, 1, 9]), await client.find_threads([])

    (newest, further, none), aula, _ = _run(arrange, act)
    assert {thread_id: thread.id for thread_id, thread in newest.items()} == {2: 2}
    assert sorted(further) == [1, 5]
    assert none == {}
    assert aula.requests.count("messaging.getThreads") == 1 + 4
    assert "messaging.getMessagesForThread" not in aula.requests


def test_the_threads_about_a_child_and_those_wanted_from_further_back_read_the_newest_page_once() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads_per_page = 2
        aula.threads = [
            _thread(1, [101], "2026-12-01T08:00:00+00:00"),
            _thread(2, [101], "2026-12-02T08:00:00+00:00"),
            _thread(3, [102], "2026-12-03T08:00:00+00:00"),
            _thread(4, [101], "2026-12-04T08:00:00+00:00"),
            _thread(5, [101], "2026-12-05T08:00:00+00:00"),
        ]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return [thread.id for thread in await client.threads_about(child, [5, 3, 1])]

    found, aula, client = _run(arrange, act)
    assert found == [1, 2, 5]
    pages = [exchange.url for exchange in client.api.recorder.exchanges() if exchange.endpoint == "messaging.getThreads"]
    assert aula.requests.count("messaging.getThreads") == 3
    assert any("page=0" in url for url in pages)


def test_a_newest_page_already_read_is_not_read_again_to_find_threads() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads_per_page = 2
        aula.threads = [_thread(n, [101], "2026-12-01T08:00:00+00:00") for n in range(1, 6)]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        first = await client.get_message_thread_page(0)
        return await client.find_threads([1, 3], first=first)

    found, aula, _ = _run(arrange, act)
    assert sorted(found) == [1, 3]
    assert aula.requests.count("messaging.getThreads") == 2


def test_the_threads_are_read_a_page_at_a_time_by_its_number_each_saying_whether_more_follow() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads_per_page = 2
        aula.threads = [_thread(n, [101], "2026-12-01T08:00:00+00:00") for n in range(1, 6)]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return [await client.get_message_thread_page(page) for page in range(4)]

    pages, aula, _ = _run(arrange, act)
    assert [([thread.id for thread in page.threads], page.more) for page in pages] == [
        ([1, 2], True),
        ([3, 4], True),
        ([5], False),
        ([], False),
    ]
    assert [child.profile_id for child in pages[1].threads[0].regarding_children] == [101]
    assert aula.requests.count("messaging.getThreads") == 4
    assert _written(aula) == []


def _sender(name: str, role: str, profile: int) -> dict[str, object]:
    return {"answerDirectlyName": name, "fullName": name, "metadata": "", "mailBoxOwner": {"id": profile, "portalRole": role}}


def test_a_thread_is_marked_read_to_its_newest_message_as_aula_s_portal_does() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads = [{**_thread(7, [101], "2026-12-01T08:00:00+00:00"), "read": False}]
        aula.messages = {
            7: [
                {"id": "m3", "messageType": "RecipientsAdded", "sendDateTime": "2026-12-01T09:00:00+00:00", "sender": _sender("Lærer", "employee", 31)},
                {"id": "m2", "messageType": "Message", "sendDateTime": "2026-12-01T08:00:00+00:00", "sender": _sender("Lærer", "employee", 31), "text": {"html": "<p>Hej</p>"}},
                {"id": "m1", "messageType": "Message", "sendDateTime": "2026-11-30T08:00:00+00:00", "sender": _sender("Pat", "guardian", 21), "text": {"html": "<p>Godt</p>"}},
            ]
        }

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        [thread] = await client.get_message_threads()
        messages = await client.get_messages(thread)
        marked = await client.mark_thread_read(thread)
        [after] = await client.get_message_threads()
        return thread, messages, marked, after

    (thread, messages, marked, after), aula, _ = _run(arrange, act)
    assert not thread.read and after.read
    assert marked == "m2"
    assert [(message.sender.role, message.sender.institution_profile_id) for message in messages if message.sender] == [
        ("employee", 31),
        ("employee", 31),
        ("guardian", 21),
    ]
    assert _written(aula) == ["messaging.setLastReadMessage"]


def test_who_wrote_a_message_has_their_picture_where_aula_has_one() -> None:
    parse = AulaMessageThreadParser.parse_message_contact
    contact: AulaThreadRecipientData = {"answerDirectlyName": "Lærer", "fullName": "Lærer", "metadata": ""}
    assert parse({**contact, "profilePicture": {"url": "https://media.example/larer.jpg"}}).picture_url == "https://media.example/larer.jpg"
    assert parse({**contact, "profilePicture": None}).picture_url is None


def test_a_thread_with_nothing_to_read_is_not_marked_and_a_sensitive_one_is_not_read() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads = [_thread(7, [101], "2026-12-01T08:00:00+00:00"), {**_thread(8, [101], "2026-12-01T08:00:00+00:00"), "sensitive": True}]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        empty, sensitive = await client.get_message_threads()
        assert await client.mark_thread_read(empty) is None
        with pytest.raises(PermissionError):
            await client.mark_thread_read(sensitive)

    _, aula, _ = _run(arrange, act)
    assert _written(aula) == []


def test_a_thread_is_marked_unread_by_its_subscription_as_aula_s_portal_does() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads = [
            {**_thread(7, [101], "2026-12-01T08:00:00+00:00"), "read": True, "subscriptionId": 70},
            {**_thread(8, [101], "2026-12-01T08:00:00+00:00"), "read": True},
            {**_thread(9, [101], "2026-12-01T08:00:00+00:00"), "sensitive": True, "subscriptionId": 90},
        ]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        thread, unsubscribed, sensitive = await client.get_message_threads()
        marked = await client.mark_thread_unread(thread)
        nothing = await client.mark_thread_unread(unsubscribed)
        with pytest.raises(PermissionError):
            await client.mark_thread_unread(sensitive)
        after, _, _ = await client.get_message_threads()
        return thread, marked, nothing, after

    (thread, marked, nothing, after), aula, _ = _run(arrange, act)
    assert (thread.subscription_id, thread.read, marked, nothing, after.read) == (70, True, True, False, False)
    assert _written(aula) == ["messaging.updateSubscriptionStatus"]


def test_a_reply_tells_the_id_of_the_message_sent_and_the_thread_is_marked_read_to_it() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads = [{**_thread(7, [101], "2026-12-01T08:00:00+00:00"), "read": False}]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        sent = await client.reply(7, "Tak")
        assert sent is not None
        await client.mark_read_to(7, sent)
        [after] = await client.get_message_threads()
        return sent, after

    (sent, after), aula, _ = _run(arrange, act)
    assert sent == aula.messages[7][-1]["id"]
    assert after.read
    assert _written(aula) == ["messaging.reply", "messaging.setLastReadMessage"]


_NO_MESSAGE: list[object] = [{"status": {"code": 0, "message": "OK"}}, {"data": [{}]}, {"data": [{"id": ""}]}, {"data": []}, {"data": {}}, ["no"]]


@pytest.mark.parametrize(
    "answer",
    _NO_MESSAGE,
    ids=["no data", "no id", "empty id", "no message", "not a list", "not an object"],
)
def test_a_reply_aula_tells_no_message_of_is_sent_and_tells_no_id(answer: Any) -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        async def answered(request: web.Request) -> web.Response:
            return web.json_response(answer)

        aula.answers["messaging.reply"] = answered

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return await client.reply(7, "Hej")

    sent, _, _ = _run(arrange, act)
    assert sent is None


def test_a_reply_aula_answers_with_no_json_is_sent_and_tells_no_id() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        async def answered(request: web.Request) -> web.Response:
            return web.Response(text="")

        aula.answers["messaging.reply"] = answered

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return await client.reply(7, "Hej")

    sent, _, _ = _run(arrange, act)
    assert sent is None


def test_a_reply_of_the_longest_length_is_sent() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.threads = [_thread(7, [101], "2026-12-01T08:00:00+00:00")]

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        await client.reply(7, "&" * (MESSAGE_MAX_LENGTH // 5))

    _, aula, _ = _run(arrange, act)
    assert len(aula.messages[7]) == 1


def test_a_write_aula_fails_is_sent_once_and_its_error_raised() -> None:
    sent: list[str] = []

    def arrange(aula: SimulatedAulaApi) -> None:
        async def failing(request: web.Request) -> web.Response:
            sent.append(request.query["method"])
            return web.json_response({"status": {"code": 500, "message": "Server error"}}, status=500)

        aula.answers["messaging.reply"] = failing

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(AulaApiError, match="HTTP 500"):
            await client.reply(7, "Hej")

    _run(arrange, act)
    assert sent == ["messaging.reply"]


async def _dropped(request: web.Request) -> web.StreamResponse:
    """Drop the connection without an answer, as a failing network does."""
    assert request.transport is not None
    request.transport.close()
    return web.Response()


async def _server_error(request: web.Request) -> web.StreamResponse:
    return web.json_response({"status": {"code": 500, "message": "Server error"}}, status=500)


async def _refusal(request: web.Request) -> web.StreamResponse:
    return web.json_response({"status": {"code": 40, "message": "Bad request"}}, status=400)


@pytest.mark.parametrize(("answer", "unconfirmed"), [(_dropped, True), (_server_error, True), (_refusal, False)], ids=["dropped", "server error", "refused"])
def test_a_write_that_went_out_without_a_good_answer_is_unconfirmed_but_one_aula_refused(answer: Callable[[web.Request], Awaitable[web.StreamResponse]], unconfirmed: bool) -> None:
    sent: list[str] = []

    def arrange(aula: SimulatedAulaApi) -> None:
        async def counted(request: web.Request) -> web.StreamResponse:
            sent.append(request.query["method"])
            return await answer(request)

        aula.answers["messaging.reply"] = counted

    async def act(client: AulaClient, child: AulaChildProfile) -> Exception:
        with pytest.raises(AulaApiError) as raised:
            await client.reply(7, "Hej")
        return raised.value

    error, _, _ = _run(arrange, act)
    assert isinstance(error, WriteUnconfirmedError) is unconfirmed
    assert sent == ["messaging.reply"]


def test_a_write_that_cannot_reach_aula_is_not_unconfirmed() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> Exception:
        client.api._apiurl = "http://127.0.0.1:1/api/v23/"
        with pytest.raises(aiohttp.ClientConnectorError) as raised:
            await client.reply(7, "Hej")
        return raised.value

    error, aula, _ = _run(_nothing, act)
    assert not isinstance(error, WriteUnconfirmedError) and _written(aula) == []


def test_a_write_whose_connection_times_out_is_not_unconfirmed() -> None:
    send = HttpSession._send

    async def timing_out(self: HttpSession, method: str, url: str, *args: Any) -> Any:
        if "messaging.reply" in url:
            raise aiohttp.ConnectionTimeoutError("Connection timeout to host")
        return await send(self, method, url, *args)

    async def act(client: AulaClient, child: AulaChildProfile) -> Exception:
        with patch.object(HttpSession, "_send", timing_out), pytest.raises(aiohttp.ConnectionTimeoutError) as raised:
            await client.reply(7, "Hej")
        return raised.value

    error, aula, _ = _run(_nothing, act)
    assert not isinstance(error, WriteUnconfirmedError) and _written(aula) == []


@pytest.mark.parametrize("method", sorted(WRITES))
def test_reading_a_write_is_refused(method: str) -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(MethodRefusedError):
            await client.read(method, {}, KEY, body={})

    _run(_nothing, act)


# The child's picture


def test_the_childs_picture_is_read_anew_each_time() -> None:
    picture = {"id": 3, "url": "https://files.example/p.jpg?Expires=1", "scanningStatus": "available", "key": "k", "bucket": "b"}

    def arrange(aula: SimulatedAulaApi) -> None:
        aula.child["profilePicture"] = picture

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        first = await client.get_profile_picture(child)
        picture["url"] = "https://files.example/p.jpg?Expires=2"
        second = await client.get_profile_picture(child)
        other = dataclasses.replace(child, id=12)
        return first, second, await client.get_profile_picture(other)

    (first, second, other), _, _ = _run(arrange, act)
    assert first is not None and (first.url, first.scanning_status) == ("https://files.example/p.jpg?Expires=1", "available")
    assert second is not None and second.url == "https://files.example/p.jpg?Expires=2"
    assert other is None


def test_a_widgets_supplier_and_address_are_read() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.widget_fields["0001"] = TABULEX

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return (await client.login()).widgets[0]

    widget, _, _ = _run(arrange, act)
    assert (widget.widget_supplier, widget.url) == ("IST", TABULEX["url"])


# The simulated answers


def test_the_simulated_answers_are_in_the_types_the_library_declares() -> None:
    declared = {
        "presence.getPresenceConfigurationByChildIds": AulaGetPresenceConfigurationByChildIdsResponse,
        "presence.getVacationAnnouncementsByChildren": AulaGetVacationAnnouncementsByChildrenResponse,
        "presence.getVacationRegistrationsByChildren": AulaGetVacationRegistrationsByChildrenResponse,
        "presence.getVacationRegistrationResponse": AulaGetVacationRegistrationResponseResponse,
    }

    def arrange(aula: SimulatedAulaApi) -> None:
        _request()(aula)
        aula.vacations = [{"vacationId": 4, "startDate": "2026-12-28", "endDate": "2026-12-28", "description": "", "isEditable": True, "childIds": [11]}]

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        await client.get_presence_configurations([child])
        await client.get_vacations([child])
        await client.get_vacation_requests([child])
        await client.answer_vacation_request(501, [AulaVacationDay(MONDAY, False)])
        await client.get_vacation_request(501)

    _, _, client = _run(arrange, act)
    exchanges = [exchange for exchange in client.api.recorder.exchanges() if exchange.endpoint in declared]
    assert {exchange.endpoint for exchange in exchanges} == set(declared)
    for exchange in exchanges:
        assert mismatches(declared[exchange.endpoint], exchange.response) == [], exchange.endpoint


def test_a_vacation_dated_with_a_time_is_read_on_its_day() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.vacations = [
            {"vacationId": 4, "startDate": "2026-12-28T00:00:00+00:00", "endDate": "2026-12-30T00:00:00+00:00", "isEditable": False, "childIds": [11]}
        ]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return await client.get_vacations([child])

    [vacation], _, _ = _run(arrange, act)
    assert (vacation.start_date, vacation.end_date, vacation.description) == (date(2026, 12, 28), date(2026, 12, 30), None)

