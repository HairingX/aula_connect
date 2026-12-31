"""The children's groups, and the guardians of a group's contact list."""

import asyncio
from dataclasses import replace
from typing import Any

import pytest
from aiohttp import web

from aula_connect import AulaClient
from aula_connect.api.aula_errors import AulaApiError
from aula_connect.api.aula_proxy_client import AulaProxyClient, CONTACT_PAGE
from aula_connect.api.models.aula_contact_parser import AulaContactParser
from aula_connect.api.module import AulaContact, AulaContactChild, AulaContactGuardian, AulaGroup
from aula_connect.api.responses.common_data import AulaStatusData
from aula_connect.api.responses.get_contacts_response import AulaContactData
from aula_connect.testing import SimulatedAulaApi

from test_capture import END, START, _client_run

STATUS: AulaStatusData = {"code": 0, "message": "OK"}


def _guardian(n: int) -> dict[str, object]:
    return {"id": 1000 + n, "fullName": f"Parent {n:02}", "firstName": f"Parent{n}", "role": "guardian", "relations": []}


def test_a_child_s_groups_are_read_by_the_child_s_id_alone_as_a_guardian_s_portal_asks() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[dict[int, list[AulaGroup]], str]:
        login = await client.login()
        children = AulaProxyClient.flatten_children(login.profiles)
        return await client.get_groups(children), client.api.recorder.exchanges()[-1].url

    groups, url = _client_run(act)
    assert "childInstitutionProfileIds" in url and "institutionCodes" not in url
    assert groups == {11: [AulaGroup(61, "3.B", "S1", True), AulaGroup(62, "SFO Myretuen", "S1", False)]}


def test_no_groups_are_asked_for_without_children() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> dict[int, list[AulaGroup]]:
        found = await client.get_groups([])
        assert "groups.getGroupsByContext" not in aula.requests
        return found

    assert _client_run(act) == {}


def test_a_group_s_guardians_are_read_with_how_to_reach_them_and_their_children() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[list[AulaContact], dict[str, str]]:
        await client.login()
        return await client.get_contacts(61), aula.queries[-1]

    contacts, query = _client_run(act)
    assert query.items() >= {"method": "profiles.getContactlist", "groupId": "61", "filter": "guardian", "field": "name", "page": "1", "order": "asc"}.items()
    assert contacts == [
        AulaContact(
            41,
            "Sam Sample",
            "Sam",
            "guardian",
            "Skolevej 1, 1234 Byen",
            None,
            "12 34 56 78",
            None,
            None,
            [AulaContactChild(51, "Bo Sample", "Bo", "Far")],
        )
    ]


def test_a_group_s_children_are_read_with_their_guardians_and_how_to_reach_them_as_aula_s_portal_lists_them() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[list[AulaContact], dict[str, str]]:
        await client.login()
        return await client.get_contacts(61, "child"), aula.queries[-1]

    contacts, query = _client_run(act)
    assert query["filter"] == "child"
    assert contacts == [
        AulaContact(
            52,
            "Ida Sample",
            "Ida",
            "child",
            None,
            None,
            None,
            None,
            None,
            [],
            [
                AulaContactGuardian(41, "Sam Sample", "Sam", "Far", "Skolevej 1, 1234 Byen", None, "12 34 56 78", None, None),
                AulaContactGuardian(42, "Kim Sample", "Kim", "Mor", None, None, None, None, None),
            ],
        )
    ]


def test_the_people_of_a_contact_list_have_their_pictures_where_aula_has_one() -> None:
    parse = AulaContactParser.parse_contact
    related: AulaContactData = {"id": 42, "fullName": "Kim Sample", "firstName": "Kim", "relation": "Mor", "profilePicture": {"id": 7, "url": "https://media.example/kim.jpg?sig=a"}}
    child = parse({"id": 52, "role": "child", "profilePicture": {"id": 8, "url": "https://media.example/ida.jpg?sig=a"}, "relations": [{**related, "role": "guardian"}]})
    assert child.picture_url == "https://media.example/ida.jpg?sig=a"
    assert [guardian.picture_url for guardian in child.guardians] == ["https://media.example/kim.jpg?sig=a"]
    guardian = parse({"id": 41, "role": "guardian", "profilePicture": None, "relations": [{**related, "role": "child"}]})
    assert guardian.picture_url is None
    assert [each.picture_url for each in guardian.children] == ["https://media.example/kim.jpg?sig=a"]


def test_a_guardian_who_lets_aula_show_nothing_is_listed_by_name_and_relation_alone() -> None:
    guardian = AulaContactParser.parse_contact(
        {
            "id": 52,
            "fullName": "Ida Sample",
            "firstName": "Ida",
            "role": "child",
            "relations": [
                {
                    "id": 42,
                    "fullName": "Kim Sample",
                    "firstName": "Kim",
                    "role": "guardian",
                    "relation": "Mor",
                    "mobilePhoneNumber": "87 65 43 21",
                    "currentUserCanViewContactInformation": False,
                },
                {"fullName": "No id", "role": "guardian"},
            ],
        }
    ).guardians
    assert guardian == [AulaContactGuardian(42, "Kim Sample", "Kim", "Mor", None, None, None, None, None)]


def test_a_long_contact_list_is_read_a_page_at_a_time_and_no_further_than_asked() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[list[AulaContact], list[AulaContact], int]:
        await client.login()
        aula.contacts = {61: [_guardian(n) for n in range(CONTACT_PAGE * 2 + 3)]}
        everyone = await client.get_contacts(61)
        asked = aula.requests.count("profiles.getContactlist")
        aula.contacts = {61: [_guardian(n) for n in range(CONTACT_PAGE * 2)]}
        aula.requests.clear()
        even = await client.get_contacts(61)
        assert aula.requests.count("profiles.getContactlist") == 3
        return everyone, even, asked

    everyone, even, asked = _client_run(act)
    assert (len(everyone), asked) == (CONTACT_PAGE * 2 + 3, 3)
    assert len(even) == CONTACT_PAGE * 2


def test_a_contact_list_stops_at_the_pages_asked_for() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> list[AulaContact]:
        await client.login()
        aula.contacts = {61: [_guardian(n) for n in range(CONTACT_PAGE * 3)]}
        return await client.api.get_contacts(61, "guardian", pages=2)

    assert len(_client_run(act)) == CONTACT_PAGE * 2


def test_no_contact_list_but_of_guardians_children_and_employees_is_asked_for() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> None:
        with pytest.raises(ValueError, match="teachers"):
            await client.get_contacts(61, "teachers")
        assert "profiles.getContactlist" not in aula.requests

    _client_run(act)


def test_how_to_reach_someone_is_left_out_where_aula_says_it_may_not_be_seen() -> None:
    hidden: Any = {
        "id": 7,
        "fullName": "Kim Hidden",
        "firstName": "Kim",
        "role": "guardian",
        "address": {"street": "Gade 2", "postalCode": None, "postalDistrict": "By"},
        "mobilePhoneNumber": "99 99 99 99",
        "email": "kim@example.org",
        "currentUserCanViewContactInformation": False,
        "relations": [{"id": 8, "fullName": "Mo", "firstName": "Mo", "role": "employee"}, {"fullName": "No id", "role": "child"}],
    }
    assert AulaContactParser.parse_contacts_response({"status": STATUS, "data": [hidden, {"fullName": "No id"}]}) == [
        AulaContact(7, "Kim Hidden", "Kim", "guardian", None, None, None, None, None, [])
    ]
    shown: Any = {**hidden, "currentUserCanViewContactInformation": True}
    [contact] = AulaContactParser.parse_contacts_response({"status": STATUS, "data": [shown]})
    assert (contact.address, contact.mobile_phone, contact.email) == ("Gade 2, By", "99 99 99 99", "kim@example.org")
    assert AulaContactParser.parse_contacts_response({"status": STATUS}) == []
    [bare] = AulaContactParser.parse_contacts_response({"status": STATUS, "data": [{"id": 9, "address": {"street": ""}}]})
    assert (bare.name, bare.address, bare.children) == ("", None, [])


def test_groups_are_read_by_the_child_s_profile_and_those_without_an_id_left_out() -> None:
    data: Any = [
        {"profileId": 101, "groups": [{"id": 61, "name": "3.B", "institutionCode": "S1", "showAsDefault": True}, {"name": "No id"}]},
        {"displayName": "No profile", "groups": []},
        {"profileId": 102},
    ]
    assert AulaContactParser.parse_groups_response({"status": STATUS, "data": data}) == {
        101: [AulaGroup(61, "3.B", "S1", True)],
        102: [],
    }
    assert AulaContactParser.parse_groups_response({"status": STATUS}) == {}


def test_the_simulated_aula_refuses_groups_of_another_child_and_a_contact_list_it_does_not_hold() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> None:
        login = await client.login()
        [child] = AulaProxyClient.flatten_children(login.profiles)
        with pytest.raises(AulaApiError):
            await client.get_groups([replace(child, id=99)])
        with pytest.raises(AulaApiError):
            await client.get_contacts(61, "employee")

    _client_run(act)


def test_reading_a_contact_list_keeps_nothing_of_it_in_the_recorder() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> list[str]:
        await client.login()
        await client.get_contacts(61)
        return [exchange.endpoint for exchange in client.api.recorder.exchanges()]

    kept = _client_run(act)
    assert "profiles.getProfilesByLogin" in kept
    assert "profiles.getContactlist" not in kept


def test_a_contact_list_reading_everything_read_is_given_once_and_then_forgotten() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[list[str], list[str], list[str]]:
        await client.read_everything(START, END)
        given = [exchange["endpoint"] for exchange in client.responses(b"k" * 32)["exchanges"]]
        again = [exchange["endpoint"] for exchange in client.responses(b"k" * 32)["exchanges"]]
        return given, again, [exchange.endpoint for exchange in client.api.recorder.exchanges()]

    given, again, kept = _client_run(act)
    assert "profiles.getContactlist" in given
    assert "profiles.getContactlist" not in again
    assert "profiles.getContactlist" not in kept and "profiles.getProfilesByLogin" in kept


def test_a_contact_list_read_while_reading_everything_waits_is_kept_by_neither() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> list[str]:
        waiting, going = asyncio.Event(), asyncio.Event()

        async def hold(request: web.Request) -> web.StreamResponse:
            waiting.set()
            await going.wait()
            return await aula._api(request)

        aula.answers["notifications.getNotificationsForActiveProfile"] = hold
        everything = asyncio.create_task(client.read_everything(START, END))
        await waiting.wait()
        await client.get_contacts(61)
        kept = [exchange.endpoint for exchange in client.api.recorder.exchanges()]
        going.set()
        await everything
        return kept

    assert "profiles.getContactlist" not in _client_run(act)


def test_a_contact_list_read_as_aula_answers_is_given_and_then_forgotten() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[dict[str, Any], list[str]]:
        await client.login()
        params = {"groupId": "61", "filter": "guardian", "field": "name", "page": "1", "order": "asc"}
        answer = await client.read("profiles.getContactlist", params, b"k" * 32)
        return answer, [exchange.endpoint for exchange in client.api.recorder.exchanges()]

    answer, kept = _client_run(act)
    assert answer["endpoint"] == "profiles.getContactlist" and "Sam Sample" not in str(answer)
    assert "profiles.getContactlist" not in kept


def test_a_contact_list_read_as_aula_answers_forgets_none_that_reading_everything_keeps_meanwhile() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[list[str], list[str]]:
        holding, going = asyncio.Event(), asyncio.Event()
        asked = 0

        async def hold_the_second(request: web.Request) -> web.StreamResponse:
            nonlocal asked
            asked += 1
            if asked == 2:
                holding.set()
                await going.wait()
            return await aula._api(request)

        aula.answers["notifications.getNotificationsForActiveProfile"] = hold_the_second
        everything = asyncio.create_task(client.read_everything(START, END))
        await holding.wait()
        kept = [exchange.url for exchange in client.api.recorder.exchanges() if exchange.endpoint == "profiles.getContactlist"]
        params = {"groupId": "61", "filter": "guardian", "field": "name", "page": "1", "order": "desc"}
        await client.read("profiles.getContactlist", params, b"k" * 32)
        going.set()
        await everything
        given = [exchange["url"] for exchange in client.responses(b"k" * 32)["exchanges"] if exchange["endpoint"] == "profiles.getContactlist"]
        return kept, given

    kept, given = _client_run(act)
    assert kept and len(given) == len(kept)
