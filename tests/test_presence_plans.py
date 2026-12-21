"""Tests of a guardian's planned coming and going and of who may fetch a child, against the simulated Aula."""

from __future__ import annotations

import asyncio
import dataclasses
import time
from collections.abc import Awaitable, Callable
from datetime import date, time as clock, timedelta
from typing import Any

import aiohttp
import pytest
from aiohttp import web

from aula_connect import AulaClient, AulaLoginClient, AulaUnknown
from aula_connect.api.aula_errors import AulaApiError, MethodRefusedError
from aula_connect.api.aula_proxy_client import _one_year_after
from aula_connect.api.models.aula_presence_parser import AulaPresenceParser
from aula_connect.api.models.aula_presence_plan_parser import AulaPresencePlanParser
from aula_connect.api.module import (
    AulaChildProfile,
    AulaGoHomeWithChild,
    AulaPresenceActivityType,
    AulaPresenceConfiguration,
    AulaPresenceModuleType,
    AulaPresencePermission,
    AulaPresencePlan,
    AulaPresencePlanChange,
    AulaPresencePlanOverlap,
    AulaRepeatPattern,
    AulaSpareTimeActivity,
)
from aula_connect.api.responses.get_pickup_responsibles_response import AulaGetGoHomeWithListResponse, AulaGetPickupResponsiblesResponse
from aula_connect.api.responses.get_presence_configuration_by_child_ids_response import AulaGetPresenceConfigurationByChildIdsResponse
from aula_connect.api.responses.get_presence_templates_response import (
    AulaGetOverlappingPresenceTemplatesResponse,
    AulaGetPresenceTemplatesResponse,
)
from aula_connect.testing import SimulatedAulaApi

from response_types import mismatches

TODAY = date.today()
MONDAY = TODAY + timedelta(days=7 - TODAY.weekday())
"""The Monday of next week."""
FRIDAY = MONDAY + timedelta(days=4)
TIMES = {"pickup_times": "editable", "drop_off_time": "editable", "spare_time_activity": "editable"}
WRITES = {
    "presence.updatePresenceTemplate",
    "presence.deleteRepeatingPresenceTemplate",
    "presence.savePickupNames",
    "presence.deletePickupResponsible",
}

Act = Callable[[AulaClient, AulaChildProfile], Awaitable[Any]]


def _run(arrange: Callable[[SimulatedAulaApi], None], act: Act) -> tuple[Any, SimulatedAulaApi, AulaClient]:
    async def run() -> tuple[Any, SimulatedAulaApi, AulaClient]:
        async with SimulatedAulaApi() as aula, aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar(unsafe=True)) as session:
            aula.presence_modules = dict(TIMES)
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


def _written(aula: SimulatedAulaApi) -> list[str]:
    return [method for method in aula.requests if method in WRITES]


def _change(**fields: Any) -> AulaPresencePlanChange:
    plan = AulaPresencePlanChange(
        MONDAY, AulaPresenceActivityType.PICKED_UP_BY, entry_time=clock(8), exit_time=clock(15, 30), exit_with="Mor (Mor)"
    )
    return dataclasses.replace(plan, **fields)


def _plan(**fields: object) -> dict[str, object]:
    return {
        "id": 801,
        "byDate": MONDAY.isoformat(),
        "activityType": 2,
        "entryTime": "08:00:00",
        "exitTime": "14:00:00",
        "exitWith": None,
        "selfDeciderStartTime": None,
        "selfDeciderEndTime": None,
        "comment": None,
        "spareTimeActivity": None,
        "repeatPattern": "weekly",
        "repeatToDate": None,
        **fields,
    }


# The child's configuration and custody


def test_the_ways_home_a_child_is_offered_are_read_in_the_order_aula_s_portal_offers_them() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_ways = {"pickup": True, "goHomeWith": True, "selfDecider": False, "sendHome": True}

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return child, await client.get_presence_configurations([child])

    (child, [configuration]), _, _ = _run(arrange, act)
    assert child.has_custody_or_extended_access is True
    assert (configuration.pickup, configuration.go_home_with, configuration.self_decider, configuration.send_home) == (True, True, False, True)
    assert configuration.activity_types() == [
        AulaPresenceActivityType.PICKED_UP_BY, AulaPresenceActivityType.SEND_HOME, AulaPresenceActivityType.GO_HOME_WITH,
    ]


def test_a_configuration_that_tells_no_way_home_offers_none() -> None:
    configuration = AulaPresenceParser.parse_configuration({"uniStudentId": 11})
    assert configuration.activity_types() == []
    assert not configuration.pickup


def test_custody_is_read_from_the_profile_context_where_the_profiles_by_login_say_false() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.child["hasCustodyOrExtendedAccess"] = False
        aula.custody = True

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return child.has_custody_or_extended_access

    custody, _, _ = _run(arrange, act)
    assert custody is True


def test_a_child_whose_custody_aula_does_not_tell_has_none_known() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.custody = None

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return child.has_custody_or_extended_access

    custody, _, _ = _run(arrange, act)
    assert custody is None


# Reading and saving plans


def test_a_plan_saved_is_read_back_on_its_day_and_a_weekly_one_on_the_weeks_after() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        await client.save_presence_plan(child, _change(comment="Hentes af mor", repeat_pattern=AulaRepeatPattern.WEEKLY))
        return await client.get_presence_plans([child], MONDAY - timedelta(days=3), MONDAY + timedelta(days=14))

    plans, aula, _ = _run(_nothing, act)
    assert [plan.day for plan in plans] == [MONDAY, MONDAY + timedelta(days=7), MONDAY + timedelta(days=14)]
    first = plans[0]
    assert first.id is not None and first.child_id == 11
    assert (first.activity_type, first.entry_time, first.exit_time, first.exit_with) == (
        AulaPresenceActivityType.PICKED_UP_BY, clock(8), clock(15, 30), "Mor (Mor)",
    )
    assert (first.comment, first.repeat_pattern, first.repeat_from, first.repeat_to, first.repeats) == (
        "Hentes af mor", AulaRepeatPattern.WEEKLY, MONDAY, None, True,
    )
    assert (first.on_vacation, first.default_entry_time, first.default_exit_time, first.outside_opening_hours) == (False, False, False, False)
    assert (first.self_decider_start, first.self_decider_end, first.spare_time_activity) == (None, None, None)
    assert _written(aula) == ["presence.updatePresenceTemplate"]
    assert aula.requests.count("presence.getPresenceTemplates") == 4


def test_the_plans_are_asked_a_week_at_a_time_from_its_monday_to_its_sunday() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        await client.get_presence_plans([child, child], MONDAY + timedelta(days=2), MONDAY + timedelta(days=9))
        return [exchange.url for exchange in client.api.recorder.exchanges() if exchange.endpoint == "presence.getPresenceTemplates"]

    urls, _, _ = _run(_nothing, act)
    assert len(urls) == 2
    for url, monday in zip(urls, (MONDAY, MONDAY + timedelta(days=7))):
        assert f"fromDate={monday.isoformat()}&toDate={(monday + timedelta(days=6)).isoformat()}" in url
        assert url.count("filterInstitutionProfileIds%5B%5D=11") + url.count("filterInstitutionProfileIds[]=11") == 1


def test_a_plan_every_other_week_falls_on_the_weeks_of_its_first_week_s_parity() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        await client.save_presence_plan(child, _change(repeat_pattern=AulaRepeatPattern.EVERY_2_WEEKS, repeat_to=MONDAY + timedelta(days=21)))
        return await client.get_presence_plans([child], MONDAY, MONDAY + timedelta(days=27))

    plans, _, _ = _run(_nothing, act)
    mondays = [MONDAY + timedelta(days=7 * week) for week in range(4)]
    parity = MONDAY.isocalendar().week % 2
    assert [plan.day for plan in plans] == [day for day in mondays if day.isocalendar().week % 2 == parity]
    assert plans[0].repeat_to == MONDAY + timedelta(days=21)


def test_a_day_changed_alone_in_a_series_is_saved_with_never_and_the_series_end_as_aula_s_portal_sends_it() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_plans = [_plan(repeatToDate=(MONDAY + timedelta(days=21)).isoformat())]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        day = MONDAY + timedelta(days=7)
        await client.save_presence_plan(child, _change(day=day, repeat_to=MONDAY + timedelta(days=21)))
        return await client.get_presence_plans([child], MONDAY, MONDAY + timedelta(days=14))

    plans, aula, _ = _run(arrange, act)
    assert [(plan.day, plan.activity_type, plan.repeat_pattern) for plan in plans] == [
        (MONDAY, AulaPresenceActivityType.SEND_HOME, AulaRepeatPattern.WEEKLY),
        (MONDAY + timedelta(days=7), AulaPresenceActivityType.PICKED_UP_BY, AulaRepeatPattern.NEVER),
        (MONDAY + timedelta(days=14), AulaPresenceActivityType.SEND_HOME, AulaRepeatPattern.WEEKLY),
    ]
    assert aula.presence_plans[-1]["repeatToDate"] == (MONDAY + timedelta(days=21)).isoformat()


def _saved_body(arrange: Callable[[SimulatedAulaApi], None], change: AulaPresencePlanChange) -> dict[str, Any]:
    sent: list[dict[str, Any]] = []

    def recording(aula: SimulatedAulaApi) -> None:
        arrange(aula)

        async def record(request: web.Request) -> web.Response:
            sent.append(await request.json())
            return web.json_response({"status": {"code": 0, "message": "OK"}, "data": None})

        aula.answers["presence.updatePresenceTemplate"] = record

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        await client.save_presence_plan(child, change)

    _run(recording, act)
    [body] = sent
    return body


def test_a_plan_is_sent_with_the_body_aula_s_portal_builds() -> None:
    spare = AulaSpareTimeActivity(clock(13), clock(14), "Svømning")
    body = _saved_body(_nothing, _change(comment="Mor henter", spare_time_activity=spare, repeat_pattern=AulaRepeatPattern.WEEKLY, repeat_to=FRIDAY + timedelta(days=7)))
    assert body == {
        "institutionProfileId": 11,
        "byDate": MONDAY.isoformat(),
        "presenceActivity": {"activityType": 0, "pickup": {"entryTime": "08:00", "exitTime": "15:30", "exitWith": "Mor (Mor)"}},
        "comment": "Mor henter",
        "repeatPattern": "weekly",
        "expiresAt": (FRIDAY + timedelta(days=7)).isoformat(),
        "spareTimeActivity": {"startDate": "13:00", "endDate": "14:00", "comment": "Svømning"},
    }


@pytest.mark.parametrize(
    ("change", "activity"),
    [
        (
            _change(activity_type=AulaPresenceActivityType.SELF_DECIDER, self_decider_start=clock(15), self_decider_end=clock(16)),
            {"activityType": 1, "selfDecider": {"entryTime": "08:00", "exitStartTime": "15:00", "exitEndTime": "16:00"}},
        ),
        (
            _change(activity_type=AulaPresenceActivityType.SEND_HOME),
            {"activityType": 2, "sendHome": {"entryTime": "08:00", "exitTime": "15:30"}},
        ),
        (
            _change(activity_type=AulaPresenceActivityType.GO_HOME_WITH, exit_with="Bo Sample (3A)"),
            {"activityType": 3, "goHomeWith": {"entryTime": "08:00", "exitTime": "15:30", "exitWith": "Bo Sample (3A)"}},
        ),
        (_change(activity_type=None), {}),
    ],
    ids=["self decider", "send home", "go home with", "no way home"],
)
def test_each_way_home_is_sent_as_aula_s_portal_sends_it(change: AulaPresencePlanChange, activity: dict[str, object]) -> None:
    body = _saved_body(_nothing, change)
    assert body["presenceActivity"] == activity
    assert (body["comment"], body["repeatPattern"], body["expiresAt"]) == (None, "never", None)
    assert "spareTimeActivity" not in body


def test_a_time_the_guardian_may_not_change_is_sent_as_none() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_modules = {"pickup_times": "readable", "drop_off_time": "readable"}

    body = _saved_body(arrange, _change(activity_type=AulaPresenceActivityType.SEND_HOME))
    assert body["presenceActivity"] == {"activityType": 2, "sendHome": {"entryTime": None, "exitTime": None}}


def test_a_spare_time_activity_and_every_way_home_are_read() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_plans = [
            _plan(id=802, activityType=1, exitTime=None, selfDeciderStartTime="15:00:00", selfDeciderEndTime="16:00:00", repeatPattern="never",
                  spareTimeActivity={"startTime": "13:00:00", "endTime": "14:00:00", "comment": ""}),
            _plan(id=803, byDate=(MONDAY + timedelta(days=1)).isoformat(), activityType=7, repeatPattern="monthly", comment=""),
        ]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return await client.get_presence_plans([child], MONDAY, FRIDAY)

    [decider, unknown], _, _ = _run(arrange, act)
    assert (decider.activity_type, decider.self_decider_start, decider.self_decider_end) == (AulaPresenceActivityType.SELF_DECIDER, clock(15), clock(16))
    assert decider.spare_time_activity == AulaSpareTimeActivity(clock(13), clock(14), None)
    assert not decider.repeats
    assert (unknown.activity_type, unknown.repeat_pattern, unknown.repeats, unknown.comment) == (
        AulaUnknown("presence.getPresenceTemplates activityType", 7), AulaUnknown("presence.getPresenceTemplates repeatPattern", "monthly"), False, None
    )


def test_a_week_aula_tells_nothing_of_has_no_plans_and_a_day_of_values_not_known_keeps_them_unknown() -> None:
    assert AulaPresencePlanParser.parse_plans_response({"data": None, "status": {"code": 0, "message": "OK"}}) == []
    day: Any = {"byDate": "2026-12-07T00:00:00", "activityType": "x", "entryTime": ""}
    [plan] = AulaPresencePlanParser.parse_plans_response(
        {"data": {"presenceWeekTemplates": [{"dayTemplates": [day]}]}, "status": {"code": 0, "message": "OK"}}
    )
    assert (plan.child_id, plan.day, plan.id, plan.entry_time, plan.on_vacation) == (-1, date(2026, 12, 7), None, None, False)
    assert plan.activity_type == AulaUnknown("presence.getPresenceTemplates activityType", "x")


def test_a_read_of_no_child_asks_aula_nothing_and_a_period_backwards_is_refused() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        with pytest.raises(ValueError, match="ends before it starts"):
            await client.get_presence_plans([child], MONDAY, MONDAY - timedelta(days=1))
        return await client.get_presence_plans([], MONDAY, FRIDAY), await client.get_pickup_responsibles([])

    found, aula, _ = _run(_nothing, act)
    assert found == ([], [])
    assert not [method for method in aula.requests if method in ("presence.getPresenceTemplates", "presence.getPickupResponsibles")]


SPARE = AulaSpareTimeActivity(clock(13), clock(14))


@pytest.mark.parametrize(
    ("arrange_fields", "change", "message"),
    [
        ({"custody": False}, _change(), "no custody"),
        ({}, _change(day=MONDAY + timedelta(days=5)), "no weekday"),
        ({}, _change(day=MONDAY - timedelta(days=14)), "has passed"),
        ({}, _change(day=_one_year_after(TODAY) + timedelta(days=7 - _one_year_after(TODAY).weekday())), "more than a year"),
        ({}, _change(repeat_pattern=AulaRepeatPattern.WEEKLY, repeat_to=MONDAY - timedelta(days=1)), "repeat ends before"),
        ({}, _change(comment="x" * 251), "longer than 250"),
        ({}, _change(spare_time_activity=AulaSpareTimeActivity(clock(13), clock(14), "x" * 251)), "longer than 250"),
        ({"configuration": False}, _change(), "tells nothing"),
        ({"ways": {"pickup": False}}, _change(), "not offered PICKED_UP_BY"),
        ({}, _change(entry_time=None), "entry time"),
        ({}, _change(exit_with=" "), "who fetches"),
        ({}, _change(activity_type=AulaPresenceActivityType.GO_HOME_WITH, exit_with=None), "who fetches"),
        ({}, _change(activity_type=AulaPresenceActivityType.SELF_DECIDER, self_decider_start=clock(15)), "interval the child"),
        ({}, _change(activity_type=AulaPresenceActivityType.SELF_DECIDER, self_decider_start=clock(15), self_decider_end=clock(15)), "interval ends"),
        ({}, _change(activity_type=AulaPresenceActivityType.SELF_DECIDER, entry_time=clock(15, 30), self_decider_start=clock(15), self_decider_end=clock(16)), "comes after"),
        ({}, _change(exit_time=None), "exit time"),
        ({}, _change(activity_type=AulaPresenceActivityType.SEND_HOME, entry_time=clock(15, 30)), "not before the exit"),
        ({"modules": {"pickup_times": "editable", "drop_off_time": "editable"}}, _change(spare_time_activity=SPARE), "no spare time"),
        ({}, _change(spare_time_activity=AulaSpareTimeActivity(clock(14), clock(13))), "start before its end"),
        ({}, _change(spare_time_activity=AulaSpareTimeActivity(None, clock(13))), "start before its end"),
    ],
    ids=[
        "no custody", "weekend", "past day", "over a year ahead", "repeat ends before the day", "comment too long",
        "spare comment too long", "no configuration", "way not offered", "no entry", "nobody fetches", "nobody to go with",
        "no interval", "empty interval", "comes after the interval", "no exit", "entry after exit", "no spare time activity",
        "spare time backwards", "spare time without start",
    ],
)
def test_a_plan_the_portal_would_not_save_is_refused_and_nothing_sent(arrange_fields: dict[str, Any], change: AulaPresencePlanChange, message: str) -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        if arrange_fields.get("custody") is False:
            aula.custody = False
        if "modules" in arrange_fields:
            aula.presence_modules = arrange_fields["modules"]
        aula.presence_ways.update(arrange_fields.get("ways", {}))
        if arrange_fields.get("configuration") is False:
            async def none(request: web.Request) -> web.Response:
                return web.json_response({"status": {"code": 0, "message": "OK"}, "data": []})

            aula.answers["presence.getPresenceConfigurationByChildIds"] = none

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match=message):
            await client.save_presence_plan(child, change)

    _, aula, _ = _run(arrange, act)
    assert _written(aula) == []


def test_a_plan_from_today_and_a_year_ahead_is_taken() -> None:
    weekday = TODAY if TODAY.weekday() < 5 else MONDAY
    last = _one_year_after(TODAY)
    last -= timedelta(days=max(0, last.weekday() - 4))

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        await client.save_presence_plan(child, _change(day=weekday))
        await client.save_presence_plan(child, _change(day=last, comment="x" * 250))
        return [(plan.day, plan.comment) for plan in await client.get_presence_plans([child], weekday, last)]

    plans, _, _ = _run(_nothing, act)
    assert plans == [(weekday, None), (last, "x" * 250)]


def test_a_plan_aula_fails_to_save_is_sent_once_and_its_error_raised() -> None:
    sent: list[str] = []

    def arrange(aula: SimulatedAulaApi) -> None:
        async def failing(request: web.Request) -> web.Response:
            sent.append(request.query["method"])
            return web.json_response({"status": {"code": 500, "message": "Server error"}}, status=500)

        aula.answers["presence.updatePresenceTemplate"] = failing

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(AulaApiError, match="HTTP 500"):
            await client.save_presence_plan(child, _change())

    _run(arrange, act)
    assert sent == ["presence.updatePresenceTemplate"]


# Overlaps


def test_the_overlap_of_a_repeating_plan_is_its_period_and_none_where_nothing_overlaps() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_plans = [_plan(byDate=(MONDAY + timedelta(days=14)).isoformat())]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        endless = await client.get_presence_plan_overlap(child, MONDAY, AulaRepeatPattern.WEEKLY)
        bounded = await client.get_presence_plan_overlap(child, MONDAY, AulaRepeatPattern.WEEKLY, MONDAY + timedelta(days=21))
        clear = await client.get_presence_plan_overlap(child, MONDAY, AulaRepeatPattern.WEEKLY, MONDAY + timedelta(days=7))
        urls = [exchange.url for exchange in client.api.recorder.exchanges() if exchange.endpoint == "presence.getOverlappingPresenceTemplates"]
        return endless, bounded, clear, urls

    (endless, bounded, clear, urls), _, _ = _run(arrange, act)
    assert endless == AulaPresencePlanOverlap(MONDAY + timedelta(days=14), None)
    assert bounded == AulaPresencePlanOverlap(MONDAY + timedelta(days=14), MONDAY + timedelta(days=21))
    assert clear is None
    assert "endDate" not in urls[0] and f"endDate={(MONDAY + timedelta(days=21)).isoformat()}" in urls[1]
    assert f"startDate={MONDAY.isoformat()}" in urls[0] and "institutionProfileId=11" in urls[0] and "repeatPattern=weekly" in urls[0]


def test_an_overlap_with_a_plan_of_an_end_ends_with_it() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_plans = [_plan(repeatToDate=(MONDAY + timedelta(days=6)).isoformat())]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return await client.get_presence_plan_overlap(child, MONDAY, AulaRepeatPattern.EVERY_2_WEEKS)

    overlap, _, _ = _run(arrange, act)
    assert overlap == AulaPresencePlanOverlap(MONDAY, MONDAY)


def test_every_other_week_falls_on_week_1_after_week_53_as_both_are_odd() -> None:
    week_53, week_1 = date(2026, 12, 28), date(2027, 1, 4)

    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_plans = [_plan(byDate=week_53.isoformat(), repeatToDate=week_1.isoformat())]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return await client.get_presence_plan_overlap(child, week_53, AulaRepeatPattern.EVERY_2_WEEKS)

    overlap, _, _ = _run(arrange, act)
    assert overlap == AulaPresencePlanOverlap(week_53, week_1)


def test_an_overlap_aula_tells_without_a_start_is_none() -> None:
    assert AulaPresencePlanParser.parse_overlap_response({"data": {"endDate": None}, "status": {"code": 0, "message": "OK"}}) is None
    assert AulaPresencePlanParser.parse_overlap_response({"data": None, "status": {"code": 0, "message": "OK"}}) is None


# Deleting a repeat


def test_a_repeat_deleted_from_a_day_ends_the_day_before() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_plans = [_plan()]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        await client.delete_presence_plan_repeat(child, 801, MONDAY + timedelta(days=7))
        return await client.get_presence_plans([child], MONDAY, MONDAY + timedelta(days=14))

    plans, aula, _ = _run(arrange, act)
    assert [plan.day for plan in plans] == [MONDAY]
    assert plans[0].repeat_to == MONDAY + timedelta(days=6)
    assert _written(aula) == ["presence.deleteRepeatingPresenceTemplate"]


def test_a_repeat_deleted_from_its_first_day_is_gone() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_plans = [_plan()]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        await client.delete_presence_plan_repeat(child, 801, MONDAY)
        return await client.get_presence_plans([child], MONDAY, MONDAY + timedelta(days=14))

    plans, aula, _ = _run(arrange, act)
    assert plans == [] and aula.presence_plans == []


@pytest.mark.parametrize(
    ("custody", "plan_id", "day", "pattern", "message"),
    [
        (False, 801, MONDAY, "weekly", "no custody"),
        (True, 801, TODAY - timedelta(days=1), "weekly", "has passed"),
        (True, 802, MONDAY, "weekly", "No plan"),
        (True, 801, MONDAY + timedelta(days=5), "weekly", "No plan"),
        (True, 801, MONDAY, "never", "does not repeat"),
    ],
    ids=["no custody", "past day", "other id", "weekend", "one time plan"],
)
def test_a_repeat_the_portal_would_not_delete_is_not_deleted(custody: bool, plan_id: int, day: date, pattern: str, message: str) -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.custody = custody
        aula.presence_plans = [_plan(repeatPattern=pattern)]

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match=message):
            await client.delete_presence_plan_repeat(child, plan_id, day)

    _, aula, _ = _run(arrange, act)
    assert _written(aula) == []


# Who may fetch the child


def test_a_pickup_name_added_is_listed_with_the_parents_and_deleted() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        before = await client.get_pickup_responsibles([child])
        await client.add_pickup_name([child, child], "Moster Ida")
        [added] = await client.get_pickup_responsibles([child])
        await client.delete_pickup_suggestion(added.suggestions[0].id)
        return before, added, await client.get_pickup_responsibles([child])

    ([before], added, [after]), aula, _ = _run(_nothing, act)
    assert before.child_id == 11 and before.suggestions == []
    [parent] = before.related_persons
    assert (parent.name, parent.relation, parent.institution_profile_id) == ("Pat Example", "Mor", 21)
    [suggestion] = added.suggestions
    assert (suggestion.name, suggestion.child_id) == ("Moster Ida", 11)
    assert after.suggestions == []
    assert _written(aula) == ["presence.savePickupNames", "presence.deletePickupResponsible"]


@pytest.mark.parametrize(
    ("children", "custody", "name", "message"),
    [
        (False, True, "Moster Ida", "No child"),
        (True, False, "Moster Ida", "no custody"),
        (True, True, " I ", "shorter than 2"),
        (True, True, "x" * 101, "longer than 100"),
    ],
    ids=["no child", "no custody", "too short", "too long"],
)
def test_a_pickup_name_the_portal_would_not_save_is_refused_and_nothing_sent(children: bool, custody: bool, name: str, message: str) -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.custody = custody

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match=message):
            await client.add_pickup_name([child] if children else [], name)

    _, aula, _ = _run(arrange, act)
    assert _written(aula) == []


def test_a_pickup_name_of_two_and_of_a_hundred_characters_is_taken() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        await client.add_pickup_name([child], "Bo")
        await client.add_pickup_name([child], "x" * 100)
        [found] = await client.get_pickup_responsibles([child])
        return [suggestion.name for suggestion in found.suggestions]

    names, _, _ = _run(_nothing, act)
    assert names == ["Bo", "x" * 100]


@pytest.mark.parametrize(("custody", "suggestion", "message"), [(True, 902, "No name"), (False, 901, "no custody")], ids=["other id", "no custody"])
def test_a_pickup_name_not_the_childrens_or_without_custody_is_not_deleted(custody: bool, suggestion: int, message: str) -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.custody = custody
        aula.pickup_suggestions = [{"id": 901, "pickupName": "Moster Ida", "uniStudentId": 11}]

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match=message):
            await client.delete_pickup_suggestion(suggestion)

    _, aula, _ = _run(arrange, act)
    assert _written(aula) == []


def test_a_pickup_name_is_taken_as_the_childs_where_aula_does_not_tell_whose() -> None:
    [found] = AulaPresencePlanParser.parse_pickup_responsibles_response(
        {"data": [{"uniStudentId": 11, "pickupSuggestions": [{"id": 1, "pickupName": "Bo"}], "relatedPersons": [{"name": "Pat", "relation": ""}]}], "status": {"code": 0, "message": "OK"}}
    )
    assert found.suggestions[0].child_id == 11
    assert (found.related_persons[0].relation, found.related_persons[0].institution_profile_id) == (None, None)


def test_the_children_a_child_may_go_home_with_are_named_as_a_plan_names_them() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.go_home_with = [{"fullName": "Bo Sample", "mainGroup": "3A"}, {"fullName": "Liv Sample", "mainGroup": None}, {"fullName": "", "mainGroup": "3A"}]

    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return await client.get_go_home_with(child)

    children, _, _ = _run(arrange, act)
    assert children == [AulaGoHomeWithChild("Bo Sample", "3A"), AulaGoHomeWithChild("Liv Sample", None)]
    assert [found.exit_with for found in children] == ["Bo Sample (3A)", "Liv Sample"]
    assert AulaPresencePlanParser.parse_go_home_with_response({"data": None, "status": {"code": 0, "message": "OK"}}) == []


# Methods and answers


@pytest.mark.parametrize("method", sorted(WRITES))
def test_reading_a_write_of_the_plans_is_refused(method: str) -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(MethodRefusedError):
            await client.read(method, {}, b"a key for the tests", body={})

    _run(_nothing, act)


def test_the_staff_s_reads_of_a_day_are_never_asked() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(MethodRefusedError, match="staff"):
            await client.read("presence.getTemplateForDate", {"childId": "11", "date": MONDAY.isoformat()}, b"a key for the tests")

    _, aula, _ = _run(_nothing, act)
    assert "presence.getTemplateForDate" not in aula.requests


def test_the_simulated_answers_of_the_plans_are_in_the_types_the_library_declares() -> None:
    declared = {
        "presence.getPresenceConfigurationByChildIds": AulaGetPresenceConfigurationByChildIdsResponse,
        "presence.getPresenceTemplates": AulaGetPresenceTemplatesResponse,
        "presence.getOverlappingPresenceTemplates": AulaGetOverlappingPresenceTemplatesResponse,
        "presence.getPickupResponsibles": AulaGetPickupResponsiblesResponse,
        "presence.getGoHomeWithList": AulaGetGoHomeWithListResponse,
    }

    def arrange(aula: SimulatedAulaApi) -> None:
        aula.presence_plans = [_plan(spareTimeActivity={"startTime": "13:00:00", "endTime": "14:00:00", "comment": "Svømning"})]
        aula.pickup_suggestions = [{"id": 901, "pickupName": "Moster Ida", "uniStudentId": 11}]

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        await client.save_presence_plan(child, _change(day=MONDAY + timedelta(days=1)))
        await client.get_presence_plans([child], MONDAY, FRIDAY)
        await client.get_presence_plan_overlap(child, MONDAY, AulaRepeatPattern.WEEKLY)
        await client.get_pickup_responsibles([child])
        await client.get_go_home_with(child)

    _, _, client = _run(arrange, act)
    exchanges = [exchange for exchange in client.api.recorder.exchanges() if exchange.endpoint in declared]
    assert {exchange.endpoint for exchange in exchanges} == set(declared)
    for exchange in exchanges:
        assert mismatches(declared[exchange.endpoint], exchange.response) == [], exchange.endpoint
    assert [anomaly.detail for anomaly in client.anomalies()] == []


def _held(**fields: Any) -> AulaPresencePlan:
    plan = AulaPresencePlan(
        801, 11, MONDAY, AulaPresenceActivityType.PICKED_UP_BY, clock(7), clock(15, 30), "Mor (Mor)", None, None, None, None,
        AulaRepeatPattern.NEVER, MONDAY, None, False, True, False, False,
    )
    return dataclasses.replace(plan, **fields)


def _configuration(*editable: str) -> AulaPresenceConfiguration:
    return AulaPresenceConfiguration(11, {module: AulaPresencePermission.EDITABLE for module in editable}, pickup=True)


def test_a_plan_holds_a_change_by_what_it_sends_and_not_a_time_the_institution_sets() -> None:
    change = _change(comment="Mor  henter")
    times = _configuration(AulaPresenceModuleType.PICKUP_TIMES)
    assert change.saved_in(_held(comment=" Mor henter"), times)
    assert not change.saved_in(_held(comment="Mor henter", exit_time=clock(16)), times)
    assert not change.saved_in(_held(comment="Mor henter", entry_time=clock(7)), _configuration(AulaPresenceModuleType.PICKUP_TIMES, AulaPresenceModuleType.DROP_OFF_TIME))
    assert not change.saved_in(_held(comment="Mor henter", exit_with="Far (Far)"), times)


def test_a_plan_holds_a_change_with_no_way_home_by_its_comment_and_repeat_alone() -> None:
    change = _change(activity_type=None, comment="Syg", repeat_pattern=AulaRepeatPattern.WEEKLY, repeat_to=FRIDAY)
    every = _configuration(AulaPresenceModuleType.PICKUP_TIMES, AulaPresenceModuleType.DROP_OFF_TIME)
    held = _held(activity_type=AulaPresenceActivityType.SEND_HOME, entry_time=clock(6), exit_time=clock(17), comment="Syg", repeat_pattern=AulaRepeatPattern.WEEKLY, repeat_to=FRIDAY)
    assert change.saved_in(held, every)
    assert not change.saved_in(dataclasses.replace(held, repeat_to=None), every)
    assert not change.saved_in(dataclasses.replace(held, repeat_pattern=None), every)


def test_a_plan_holds_a_self_decider_s_interval_and_a_spare_time_activity_as_sent() -> None:
    spare = AulaSpareTimeActivity(clock(13), clock(14), "Svømning")
    change = _change(activity_type=AulaPresenceActivityType.SELF_DECIDER, self_decider_start=clock(15), self_decider_end=clock(16), spare_time_activity=spare)
    every = _configuration(AulaPresenceModuleType.PICKUP_TIMES, AulaPresenceModuleType.DROP_OFF_TIME)
    held = _held(activity_type=AulaPresenceActivityType.SELF_DECIDER, entry_time=clock(8), exit_time=None, self_decider_start=clock(15), self_decider_end=clock(16), spare_time_activity=spare)
    assert change.saved_in(held, every)
    assert not change.saved_in(dataclasses.replace(held, self_decider_end=clock(17)), every)
    assert not change.saved_in(dataclasses.replace(held, spare_time_activity=None), every)
