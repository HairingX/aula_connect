"""Tests of answering invitations and booking meeting times as a guardian, against the simulated Aula."""

from __future__ import annotations

import asyncio
import copy
import json
import time
from collections.abc import Awaitable, Callable, Iterator
from datetime import date, datetime, timezone
from typing import Any, cast
from zoneinfo import ZoneInfo

import aiohttp
import pytest
from aiohttp import web

from aula_connect import AulaClient, AulaLoginClient, set_time_zone
from aula_connect.api.aula_errors import AulaApiError, MethodRefusedError, TimeSlotTakenError
from aula_connect.api.models.aula_event_detail_parser import AulaEventDetailParser
from aula_connect.api.module import AulaChildProfile, AulaEventDetail
from aula_connect.testing import SimulatedAulaApi

GUARDIAN = 21
CHILD = 11
OTHER_CHILD = 12
WRITES = {
    "calendar.respondToSimpleEvent",
    "calendar.respondToTimeSlotEvent",
    "calendar.updateResponseToTimeSlotEvent",
    "calendar.removeBlockingOrResponseToTimeSlot",
}

Act = Callable[[AulaClient, AulaChildProfile], Awaitable[Any]]


def _invitee(institution_profile_id: int, role: str, response: str = "waiting", **fields: object) -> dict[str, object]:
    profile = {"id": institution_profile_id, "profileId": institution_profile_id + 100, "fullName": f"Person {institution_profile_id}", "role": role}
    return {"instProfile": profile, "responseType": response, "responseDateTime": None, **fields}


def _answer(answer_id: int, index: int, child: int | None, booked_by: int | None = GUARDIAN) -> dict[str, object]:
    return {
        "id": answer_id,
        "selectedTimeSlotIndex": index,
        "concerningProfile": None if child is None else {"id": child, "profileId": child + 100, "fullName": f"Child {child}", "role": "child"},
        "instProfile": None if booked_by is None else {"id": booked_by, "profileId": booked_by + 100, "fullName": f"Person {booked_by}", "role": "guardian"},
        "canRemoveBlockingOrResponseForTimeSlot": False,
    }


def _times(*starts: str) -> list[dict[str, str]]:
    return [{"startTime": f"2027-01-07T{start}:00+00:00", "endTime": f"2027-01-07T{start[:3]}{int(start[3:]) + 15:02d}:00+00:00"} for start in starts]


INVITATION: dict[str, object] = {
    "invitees": [_invitee(GUARDIAN, "guardian")],
    "responseRequired": True,
    "responseDeadline": "2027-01-05T22:59:59+00:00",
    "doRequestNumberOfParticipants": True,
    "maximumNumberOfParticipants": 10,
    "actualNumberOfParticipants": 7,
}
"""An invitation to the guardian that asks how many come."""

MEETING: dict[str, object] = {
    "invitees": [_invitee(GUARDIAN, "guardian"), _invitee(CHILD, "child"), _invitee(OTHER_CHILD, "child")],
    "responseRequired": True,
    "timeSlot": {
        "childRequired": True,
        "numberOfParticipantsPerTimeSlot": None,
        "timeSlots": [
            {
                "id": 61,
                "startDate": "2027-01-07T00:00:00+00:00",
                "endDate": "2027-01-07T00:00:00+00:00",
                "primaryResource": {"id": 4, "name": "Lokale 12", "displayName": "Lokale 12 (School)"},
                "primaryResourceText": None,
                "timeSlotIndexes": _times("14:00", "14:20", "14:40"),
                "answers": [_answer(1, 0, OTHER_CHILD, 22), _answer(2, 2, None, None)],
            },
            {
                "id": 62,
                "startDate": "2027-01-08T00:00:00+00:00",
                "endDate": "2027-01-08T00:00:00+00:00",
                "primaryResource": None,
                "primaryResourceText": "Klassen",
                "timeSlotIndexes": _times("08:00"),
                "answers": [],
            },
        ],
    },
}
"""A meeting with three times on one day, the first booked for another child and the last blocked, and one on the next."""

EVENTS: list[dict[str, object]] = [
    {"id": 51, "title": "Juleklip", "type": "event", "startDateTime": "2026-12-18T08:00:00+00:00", "endDateTime": "2026-12-18T12:00:00+00:00"},
    {"id": 53, "title": "Skole-hjem-samtale", "type": "school_home_meeting", "startDateTime": "2027-01-07T13:00:00+00:00", "endDateTime": "2027-01-08T16:00:00+00:00"},
]


def _arrange(**details: dict[str, object]) -> Callable[[SimulatedAulaApi], None]:
    def arrange(aula: SimulatedAulaApi) -> None:
        aula.events = copy.deepcopy(EVENTS)
        aula.event_details = {51: copy.deepcopy(INVITATION), 53: copy.deepcopy(MEETING)}
        for event_id, fields in details.items():
            aula.event_details[int(event_id.removeprefix("e"))].update(copy.deepcopy(fields))

    return arrange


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


def _answers(detail: dict[str, Any], slot: int = 0) -> list[dict[str, object]]:
    """The answers of the `slot`th time slot of a meeting in Aula's fields."""
    return cast(dict[str, Any], detail["timeSlot"])["timeSlots"][slot]["answers"]


def _written(aula: SimulatedAulaApi) -> list[str]:
    return [method for method in aula.requests if method in WRITES]


def _bodies(aula: SimulatedAulaApi, method: str) -> list[Any]:
    """Each body `method` was sent with, kept as Aula's portal would see it."""
    sent: list[Any] = []

    async def keep(request: web.Request) -> web.StreamResponse:
        sent.append(await request.json())
        return await aula._api(request)

    aula.answers[method] = keep
    return sent


# Reading an event's answers and times


def test_a_meeting_with_a_time_blocked_is_read_with_the_time_full_and_no_one_booked_at_it() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> Any:
        return await client.get_event(53), [anomaly.detail for anomaly in client.anomalies()]

    (meeting, anomalies), _, _ = _run(_arrange(), act)
    assert anomalies == []
    blocked = meeting.time_slots[0].times[2]
    assert (blocked.blocked, blocked.free, blocked.booked_for) == (True, 0, [])
    assert [booking.concerning_profile_id for booking in meeting.bookings] == [OTHER_CHILD]


def test_an_answer_that_names_no_child_and_no_one_who_booked_is_read_as_a_time_blocked() -> None:
    answer: dict[str, Any] = {"id": 5, "selectedTimeSlotIndex": 0, "concerningProfile": None, "instProfile": None}
    slot = {"id": 1, "timeSlotIndexes": _times("10:00"), "answers": [answer]}
    data: Any = {"id": 1, "startDateTime": "2027-01-07T10:00:00+00:00", "endDateTime": "2027-01-07T11:00:00+00:00", "timeSlot": {"timeSlots": [slot]}}
    meeting = AulaEventDetailParser.parse_event(data)
    assert (meeting.has_time_slots, meeting.bookings, meeting.time_slots[0].times[0].blocked) == (True, [], True)


def test_an_answer_that_names_the_child_and_no_one_who_booked_is_the_child_s_time_as_the_portal_takes_it() -> None:
    meeting = copy.deepcopy(MEETING)
    _answers(meeting).append(_answer(3, 1, CHILD, None))

    async def act(client: AulaClient, child: AulaChildProfile) -> AulaEventDetail | None:
        with pytest.raises(ValueError, match="move it"):
            await client.book_meeting_time(53, child, 62, 0)
        return await client.get_event(53)

    event, aula, _ = _run(_arrange(e53=meeting), act)
    booking, booked = event.booking_for(CHILD), event.booked_time(CHILD)
    assert booking is not None and booked is not None
    assert (booked[0].id, booked[1].index, booked[1].blocked, booked[1].start_datetime) == (61, 1, True, booking.time.start_datetime)
    assert _written(aula) == []


def test_each_time_of_a_meeting_tells_its_room_whom_it_is_booked_for_and_its_place() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> AulaEventDetail | None:
        return await client.get_event(53)

    meeting, _, _ = _run(_arrange(), act)
    assert meeting.has_time_slots and meeting.participants_per_time == 1
    [first, second] = meeting.time_slots
    assert [(time.index, time.free, time.blocked, time.booked_for) for time in first.times] == [
        (0, 0, False, [OTHER_CHILD]),
        (1, 1, False, []),
        (2, 0, True, []),
    ]
    assert first.times[1].start_datetime.astimezone(timezone.utc) == datetime(2027, 1, 7, 14, 20, tzinfo=timezone.utc)
    assert (first.location, second.location) == ("Lokale 12 (School)", "Klassen")
    assert meeting.time_slot(62) is second and meeting.time_slot(63) is None
    assert first.time(1) is first.times[1] and first.time(3) is None
    assert meeting.booked_time(OTHER_CHILD) == (first, first.times[0]) and meeting.booked_time(CHILD) is None


def test_a_time_with_room_for_more_counts_each_child_once_and_each_blocking_once() -> None:
    slot = {
        "id": 1,
        "timeSlotIndexes": _times("10:00"),
        "answers": [_answer(1, 0, OTHER_CHILD), _answer(2, 0, OTHER_CHILD, 22), _answer(3, 0, None, None), _answer(4, 0, None, None)],
    }
    data: Any = {
        "id": 1,
        "startDateTime": "2027-01-07T10:00:00+00:00",
        "endDateTime": "2027-01-07T11:00:00+00:00",
        "timeSlot": {"numberOfParticipantsPerTimeSlot": 4, "timeSlots": [slot]},
    }
    [shared] = AulaEventDetailParser.parse_event(data).time_slots[0].times
    assert (shared.free, shared.blocked, shared.booked_for) == (1, True, [OTHER_CHILD])


@pytest.mark.parametrize("per_time", [None, 0, "x"])
def test_a_meeting_that_tells_no_room_for_each_time_has_room_for_one(per_time: object) -> None:
    data: Any = {"id": 1, "startDateTime": "2027-01-07T10:00:00+00:00", "endDateTime": "2027-01-07T11:00:00+00:00", "timeSlot": {"numberOfParticipantsPerTimeSlot": per_time, "timeSlots": []}}
    assert AulaEventDetailParser.parse_event(data).participants_per_time == 1


def test_an_invitation_tells_how_many_come_and_who_answered_with_what_role() -> None:
    arrange = _arrange(e51={"invitees": [_invitee(GUARDIAN, "guardian", "accepted", numberOfAdultParticipants=2, numberOfChildParticipants=1)]})

    async def act(client: AulaClient, child: AulaChildProfile) -> AulaEventDetail | None:
        return await client.get_event(51)

    event, _, _ = _run(arrange, act)
    assert (event.has_time_slots, event.time_slots, event.asks_participants, event.max_participants, event.actual_participants) == (False, [], True, 10, 7)
    [invitation] = event.invitations
    assert (invitation.role, invitation.response, invitation.adults, invitation.children) == ("guardian", "accepted", 2, 1)
    assert (event.repeating, event.can_answer_for_series, event.occurrence_date) == (False, False, None)


@pytest.mark.parametrize(
    ("occurrence", "expected"), [("2026-12-18T00:00:00+01:00", date(2026, 12, 18)), ("2026-12-18", date(2026, 12, 18)), ("x", None), (5, None)]
)
def test_the_occurrence_of_a_repeating_event_is_read_as_its_day(occurrence: object, expected: date | None) -> None:
    data: Any = {
        "id": 1, "startDateTime": "2026-12-18T08:00:00+00:00", "endDateTime": "2026-12-18T09:00:00+00:00",
        "repeating": {"pattern": "weekly"}, "canAnswerForSeries": True, "occurrenceDate": occurrence,
    }
    event = AulaEventDetailParser.parse_event(data)
    assert (event.repeating, event.can_answer_for_series, event.occurrence_date) == (True, True, expected)


def test_an_event_is_read_for_the_occurrence_asked_with_its_day() -> None:
    asked: list[str | None] = []

    def arrange(aula: SimulatedAulaApi) -> None:
        _arrange()(aula)

        async def keep(request: web.Request) -> web.StreamResponse:
            asked.append(request.query.get("occurrenceDateTime"))
            return await aula._api(request)

        aula.answers["calendar.getEventById"] = keep

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        await client.get_event(51, date(2026, 12, 18))
        await client.get_event(51)

    _run(arrange, act)
    assert asked == ["2026-12-18", None]


# Answering an invitation


def test_an_invitation_accepted_is_sent_with_the_body_aula_s_portal_builds_and_read_back() -> None:
    bodies: list[list[Any]] = []

    def arrange(aula: SimulatedAulaApi) -> None:
        _arrange()(aula)
        bodies.append(_bodies(aula, "calendar.respondToSimpleEvent"))

    async def act(client: AulaClient, child: AulaChildProfile) -> AulaEventDetail | None:
        await client.answer_event(51, "accepted", adults=2, children=1)
        return await client.get_event(51)

    event, aula, _ = _run(arrange, act)
    assert bodies[0] == [
        {
            "eventId": 51,
            "responseType": "accepted",
            "occurrenceDateTime": None,
            "numberOfAdultParticipants": 2,
            "numberOfChildParticipants": 1,
            "activeGroupHomeId": None,
        }
    ]
    [invitation] = event.invitations
    assert (invitation.response, invitation.adults, invitation.children, event.actual_participants) == ("accepted", 2, 1, 10)
    assert _written(aula) == ["calendar.respondToSimpleEvent"]


def test_an_acceptance_changed_counts_back_the_earlier_one_and_a_decline_frees_its_room() -> None:
    earlier = _invitee(GUARDIAN, "guardian", "accepted", numberOfAdultParticipants=2, numberOfChildParticipants=1)
    arrange = _arrange(e51={"invitees": [earlier], "actualNumberOfParticipants": 10})

    async def act(client: AulaClient, child: AulaChildProfile) -> list[int | None]:
        await client.answer_event(51, "accepted", adults=1, children=2)
        changed = await client.get_event(51)
        await client.answer_event(51, "declined", adults=1, children=2)
        declined = await client.get_event(51)
        assert changed is not None and declined is not None
        return [changed.actual_participants, declined.actual_participants]

    counts, _, _ = _run(arrange, act)
    assert counts == [10, 7]


def test_an_invitation_that_asks_no_numbers_is_answered_with_none() -> None:
    arrange = _arrange(e51={"doRequestNumberOfParticipants": False, "maximumNumberOfParticipants": None, "actualNumberOfParticipants": None})

    async def act(client: AulaClient, child: AulaChildProfile) -> AulaEventDetail | None:
        await client.answer_event(51, "declined")
        return await client.get_event(51)

    event, _, _ = _run(arrange, act)
    assert [(invitation.response, invitation.adults) for invitation in event.invitations] == [("declined", None)]


def test_a_repeating_event_is_answered_for_the_occurrence_on_its_day_or_for_the_series_where_aula_lets_it() -> None:
    sent: list[list[Any]] = []

    def arrange(aula: SimulatedAulaApi) -> None:
        _arrange(e51={"repeating": {"pattern": "weekly"}, "canAnswerForSeries": True, "doRequestNumberOfParticipants": False})(aula)
        sent.append(_bodies(aula, "calendar.respondToSimpleEvent"))

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        await client.answer_event(51, "accepted", date(2026, 12, 18))
        await client.answer_event(51, "declined")

    _run(arrange, act)
    assert [body["occurrenceDateTime"] for body in sent[0]] == ["2026-12-18", None]


def test_a_later_occurrence_of_a_repeating_event_is_read_and_answered_for_its_own_day() -> None:
    sent: list[list[Any]] = []

    def arrange(aula: SimulatedAulaApi) -> None:
        _arrange(e51={"repeating": {"pattern": "weekly"}, "doRequestNumberOfParticipants": False})(aula)
        sent.append(_bodies(aula, "calendar.respondToSimpleEvent"))

    async def act(client: AulaClient, child: AulaChildProfile) -> list[datetime]:
        occurrence = await client.get_event(51, date(2026, 12, 25))
        series = await client.get_event(51)
        assert occurrence is not None and series is not None
        await client.answer_event(51, "accepted", date(2026, 12, 25))
        return [occurrence.start_datetime, occurrence.end_datetime, series.start_datetime]

    times, _, _ = _run(arrange, act)
    assert times == [
        datetime(2026, 12, 25, 8, tzinfo=timezone.utc),
        datetime(2026, 12, 25, 12, tzinfo=timezone.utc),
        datetime(2026, 12, 18, 8, tzinfo=timezone.utc),
    ]
    assert [body["occurrenceDateTime"] for body in sent[0]] == ["2026-12-25"]


def test_an_occurrence_aula_tells_of_another_day_than_asked_is_not_answered() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        _arrange(e51={"repeating": {"pattern": "weekly"}})(aula)

        async def series(request: web.Request) -> web.StreamResponse:
            query = {name: value for name, value in request.query.items() if name != "occurrenceDateTime"}
            return await aula._api(request.clone(rel_url=request.rel_url.with_query(query)))

        aula.answers["calendar.getEventById"] = series

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match="occurrence of 2026-12-18, not of 2026-12-25"):
            await client.answer_event(51, "accepted", date(2026, 12, 25), 1, 0)

    _, aula, _ = _run(arrange, act)
    assert _written(aula) == []


@pytest.mark.parametrize(
    ("fields", "event_id", "answer", "occurrence", "counts", "message"),
    [
        ({}, 51, "tentative", None, (None, None), "none of accepted, declined"),
        ({"isDeadlineExceeded": True}, 51, "accepted", None, (1, 0), "deadline"),
        ({"invitees": [_invitee(22, "guardian")]}, 51, "accepted", None, (1, 0), "not invited"),
        ({}, 51, "accepted", date(2026, 12, 18), (1, 0), "does not repeat"),
        ({"repeating": {"pattern": "weekly"}, "canAnswerForSeries": None}, 51, "accepted", None, (1, 0), "answer an occurrence"),
        ({"doRequestNumberOfParticipants": False}, 51, "accepted", None, (1, 0), "does not ask how many"),
        ({}, 51, "accepted", None, (21, 0), "from 0 to 20"),
        ({}, 51, "declined", None, (0, -1), "from 0 to 20"),
        ({}, 51, "accepted", None, (0, None), "At least one"),
        ({}, 51, "accepted", None, (2, 2), "room for"),
    ],
)
def test_an_answer_the_portal_would_not_send_is_refused_and_nothing_sent(
    fields: dict[str, object], event_id: int, answer: str, occurrence: date | None, counts: tuple[int | None, int | None], message: str
) -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match=message):
            await client.answer_event(event_id, answer, occurrence, *counts)

    _, aula, _ = _run(_arrange(e51=fields), act)
    assert _written(aula) == []


def test_an_event_aula_tells_nothing_of_is_not_answered() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        async def no_content(request: web.Request) -> web.Response:
            return web.Response(status=204)

        aula.answers["calendar.getEventById"] = no_content

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match="Aula tells nothing"):
            await client.answer_event(51, "accepted")

    _, aula, _ = _run(arrange, act)
    assert _written(aula) == []


def test_a_meeting_is_not_answered_as_an_invitation() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match="meeting"):
            await client.answer_event(53, "accepted")

    _, aula, _ = _run(_arrange(), act)
    assert _written(aula) == []


def test_an_acceptance_with_no_limit_on_how_many_come_is_taken() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        await client.answer_event(51, "accepted", adults=20, children=20)

    _, aula, _ = _run(_arrange(e51={"maximumNumberOfParticipants": None}), act)
    assert _written(aula) == ["calendar.respondToSimpleEvent"]


def test_a_conflict_aula_answers_to_an_invitation_is_no_time_taken() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        _arrange()(aula)

        async def conflict(request: web.Request) -> web.Response:
            return web.json_response({"status": {"code": 409, "message": "Conflict"}}, status=409)

        aula.answers["calendar.respondToSimpleEvent"] = conflict

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(AulaApiError, match="Aula code 409") as raised:
            await client.answer_event(51, "declined")
        assert not isinstance(raised.value, TimeSlotTakenError)

    _run(arrange, act)


# Booking, moving and declining a meeting's time


def test_a_time_booked_moved_and_the_meeting_declined_are_sent_as_aula_s_portal_sends_them() -> None:
    sent: dict[str, list[Any]] = {}

    def arrange(aula: SimulatedAulaApi) -> None:
        _arrange()(aula)
        for method in sorted(WRITES - {"calendar.respondToSimpleEvent"}):
            sent[method] = _bodies(aula, method)

    async def act(client: AulaClient, child: AulaChildProfile) -> list[Any]:
        seen: list[Any] = []
        await client.book_meeting_time(53, child, 61, 1)
        booked = await client.get_event(53)
        assert booked is not None and (booked_time := booked.booked_time(child.id)) is not None
        seen.append((booked_time[0].id, booked_time[1].index, booked_time[1].free, booked_time[0].location))
        await client.move_meeting_time(53, child, 62, 0)
        moved = await client.get_event(53)
        assert moved is not None and (moved_time := moved.booked_time(child.id)) is not None
        seen.append((moved_time[0].id, moved_time[1].index, moved.time_slots[0].times[1].free))
        await client.decline_meeting(53, child)
        declined = await client.get_event(53)
        assert declined is not None
        seen.append(declined.booked_time(child.id))
        return seen

    seen, aula, _ = _run(arrange, act)
    assert seen == [(61, 1, 0, "Lokale 12 (School)"), (62, 0, 1), None]
    assert sent == {
        "calendar.respondToTimeSlotEvent": [{"eventId": 53, "timeSlotId": 61, "timeSlotIndex": 1, "concerningInstProfileId": CHILD}],
        "calendar.updateResponseToTimeSlotEvent": [{"eventId": 53, "timeSlotId": 62, "timeSlotIndex": 0, "concerningInstProfileId": CHILD}],
        "calendar.removeBlockingOrResponseToTimeSlot": [{"eventId": 53, "timeSlotId": 62, "timeSlotIndex": 0, "concerningInstitutionProfileId": CHILD}],
    }
    assert aula.declined_meetings == {(53, CHILD)}


def test_a_meeting_declined_is_not_booked_again() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        await client.book_meeting_time(53, child, 61, 1)
        await client.decline_meeting(53, child)
        with pytest.raises(AulaApiError):
            await client.book_meeting_time(53, child, 61, 1)

    _run(_arrange(), act)


def test_a_time_full_as_read_is_taken_and_nothing_sent() -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        for index in (0, 2):
            with pytest.raises(TimeSlotTakenError, match="taken"):
                await client.book_meeting_time(53, child, 61, index)

    _, aula, _ = _run(_arrange(), act)
    assert _written(aula) == []


@pytest.mark.parametrize("move", [False, True])
def test_a_time_taken_meanwhile_is_told_apart_and_sent_once(move: bool) -> None:
    method = "calendar.updateResponseToTimeSlotEvent" if move else "calendar.respondToTimeSlotEvent"
    sent: list[str] = []

    def arrange(aula: SimulatedAulaApi) -> None:
        meeting = copy.deepcopy(MEETING)
        if move:
            _answers(meeting).append(_answer(3, 0, CHILD))
        _arrange(e53=meeting)(aula)

        async def taken_meanwhile(request: web.Request) -> web.StreamResponse:
            sent.append(method)
            _answers(aula.event_details[53]).append(_answer(9, 1, 13, 23))
            return await aula._api(request)

        aula.answers[method] = taken_meanwhile

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(TimeSlotTakenError, match="Aula code 409"):
            await (client.move_meeting_time if move else client.book_meeting_time)(53, child, 61, 1)

    _run(arrange, act)
    assert sent == [method]


@pytest.mark.parametrize(
    ("fields", "event_id", "booked", "call", "slot", "index", "message"),
    [
        ({}, 51, None, "book", 61, 1, "no meeting"),
        ({"isDeadlineExceeded": True}, 53, None, "book", 61, 1, "deadline"),
        ({"invitees": [_invitee(CHILD, "child")]}, 53, None, "book", 61, 1, "not invited to the meeting as one who books"),
        ({"invitees": [_invitee(GUARDIAN, "child"), _invitee(CHILD, "child")]}, 53, None, "book", 61, 1, "as one who books"),
        ({"invitees": [_invitee(GUARDIAN, "guardian"), _invitee(OTHER_CHILD, "child")]}, 53, None, "book", 61, 1, "child is not invited"),
        ({}, 53, 1, "book", 62, 0, "move it"),
        ({}, 53, None, "book", 63, 0, "no such time"),
        ({}, 53, None, "book", 61, 3, "no such time"),
        ({}, 53, None, "move", 61, 1, "book one"),
        ({}, 53, 1, "move", 61, 1, "booked already"),
        ({}, 53, None, "decline", 0, 0, "no time booked"),
    ],
)
def test_a_meeting_time_the_portal_would_not_send_is_refused_and_nothing_sent(
    fields: dict[str, object], event_id: int, booked: int | None, call: str, slot: int, index: int, message: str
) -> None:
    meeting = copy.deepcopy({**MEETING, **fields})
    if booked is not None:
        _answers(meeting).append(_answer(3, booked, CHILD))

    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(ValueError, match=message):
            match call:
                case "book":
                    await client.book_meeting_time(event_id, child, slot, index)
                case "move":
                    await client.move_meeting_time(event_id, child, slot, index)
                case _:
                    await client.decline_meeting(event_id, child)

    _, aula, _ = _run(_arrange(e53=meeting), act)
    assert _written(aula) == []


# Methods


@pytest.mark.parametrize("method", sorted(WRITES))
def test_reading_an_answer_or_a_booking_is_refused(method: str) -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(MethodRefusedError, match="changes Aula"):
            await client.read(method, {}, b"a key for the tests", body={})

    _run(_arrange(), act)


@pytest.mark.parametrize("method", ["calendar.blockTimeSlot", "calendar.removeAttendeeFromEvent"])
def test_an_organiser_s_or_an_administrator_s_change_of_a_meeting_is_never_asked(method: str) -> None:
    async def act(client: AulaClient, child: AulaChildProfile) -> None:
        with pytest.raises(MethodRefusedError, match="staff"):
            await client.read(method, {}, b"a key for the tests", body={"eventId": 53})

    _, aula, _ = _run(_arrange(), act)
    assert method not in aula.requests


def test_the_simulated_aula_answers_a_time_taken_with_its_code_409() -> None:
    async def send() -> tuple[int, object]:
        async with SimulatedAulaApi() as aula, aiohttp.ClientSession() as session:
            _arrange()(aula)
            url = f"{aula.url}/api/v{aula.VERSION}?method=calendar.respondToTimeSlotEvent&access_token=access"
            body = {"eventId": 53, "timeSlotId": 61, "timeSlotIndex": 0, "concerningInstProfileId": CHILD}
            async with session.post(url, data=json.dumps(body), headers={"csrfp-token": aula.csrf_token}) as response:
                return response.status, (await response.json())["status"]["code"]

    assert asyncio.run(send()) == (409, 409)


def test_a_listed_event_repeats_where_aula_s_repeating_is_not_null_each_occurrence_with_its_own_start() -> None:
    def arrange(aula: SimulatedAulaApi) -> None:
        _arrange()(aula)
        weekly = {"id": 52, "title": "Lektiecafé", "type": "event", "repeating": {"pattern": "weekly"}}
        aula.events.extend(
            {**weekly, "startDateTime": f"2026-12-{day}T13:00:00+00:00", "endDateTime": f"2026-12-{day}T14:00:00+00:00"} for day in (15, 22)
        )

    async def act(client: AulaClient, child: AulaChildProfile) -> list[tuple[int, bool, date]]:
        events = await client.get_calendar_events([child.institution_profile], datetime(2026, 12, 14, tzinfo=timezone.utc), datetime(2027, 1, 10, tzinfo=timezone.utc))
        return [(event.id, event.repeating, event.start_datetime.date()) for event in events]

    listed, _, _ = _run(arrange, act)
    assert listed == [
        (51, False, date(2026, 12, 18)), (53, False, date(2027, 1, 7)), (52, True, date(2026, 12, 15)), (52, True, date(2026, 12, 22))
    ]


@pytest.fixture
def danish_time() -> Iterator[None]:
    set_time_zone(ZoneInfo("Europe/Copenhagen"))
    yield
    set_time_zone(None)


@pytest.mark.usefixtures("danish_time")
def test_an_occurrence_is_the_day_it_starts_in_the_institution_s_time_zone_listed_read_and_answered() -> None:
    sent: list[list[Any]] = []

    def arrange(aula: SimulatedAulaApi) -> None:
        late = {"repeating": {"pattern": "weekly"}, "doRequestNumberOfParticipants": False}
        _arrange(e51={**late, "startDateTime": "2026-12-15T23:30:00+00:00", "endDateTime": "2026-12-16T01:00:00+00:00"})(aula)
        aula.events[0].update(late, startDateTime="2026-12-15T23:30:00+00:00", endDateTime="2026-12-16T01:00:00+00:00")
        sent.append(_bodies(aula, "calendar.respondToSimpleEvent"))

    async def act(client: AulaClient, child: AulaChildProfile) -> tuple[date | None, date | None, date | None]:
        listed = await client.get_calendar_events([child.institution_profile], datetime(2026, 12, 14, tzinfo=timezone.utc), datetime(2027, 1, 10, tzinfo=timezone.utc))
        later = await client.get_event(51, date(2026, 12, 23))
        assert later is not None
        await client.answer_event(51, "accepted", date(2026, 12, 23))
        return listed[0].occurrence, later.occurrence, listed[1].occurrence

    assert _run(arrange, act)[0] == (date(2026, 12, 16), date(2026, 12, 23), None)
    assert [body["occurrenceDateTime"] for body in sent[0]] == ["2026-12-23"]


@pytest.mark.usefixtures("danish_time")
def test_an_all_day_occurrence_without_a_time_zone_is_on_its_own_day() -> None:
    data: Any = {"id": 1, "allDay": True, "startDateTime": "2026-12-16", "endDateTime": "2026-12-17", "repeating": {"pattern": "weekly"}}
    assert AulaEventDetailParser.parse_event(data).occurrence == date(2026, 12, 16)
