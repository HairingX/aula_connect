"""Reading everything asks each method the client asks with the parameters the client sends."""

import datetime
import inspect
import re
from pathlib import Path

from aula_connect import AulaClient
from aula_connect.api.aula_proxy_client import AulaProxyClient
from aula_connect.api.module import AulaRepeatPattern
from aula_connect.catalog_read import Account, plan, then
from aula_connect.methods import known
from aula_connect.testing import SimulatedAulaApi

from test_capture import _client_run
from test_family_actions import REQUEST

DAY = datetime.date(2026, 12, 7)

def _client_gets() -> set[str]:
    """The methods the client names that are asked with GET."""
    names = set(re.findall(r'"([A-Za-z]+\.[A-Za-z]+)"', Path(inspect.getfile(AulaProxyClient)).read_text()))
    return {name for name in names if (method := known(name)) is not None and method.verb == "GET"}


def _asked_by_the_client() -> tuple[dict[str, set[str]], Account]:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[dict[str, set[str]], Account]:
        login = await client.login()
        profiles = login.profiles
        children = AulaProxyClient.flatten_children(profiles)
        child = children[0]
        aula.queries.clear()
        await client.get_posts(profiles)
        albums = await client.get_albums(profiles)
        await client.get_album_media(profiles, albums[0].id)
        await client.get_media(801)
        groups = await client.get_groups(children)
        await client.get_contacts(next(iter(groups.values()))[0].id)
        await client.get_closed_days(children)
        await client.get_opening_hours(children, DAY, DAY + datetime.timedelta(days=6))
        await client.get_go_home_with(child)
        await client.get_presence_plan_overlap(child, DAY, AulaRepeatPattern.WEEKLY)
        await client.get_pickup_responsibles(children)
        await client.get_presence_configurations(children)
        await client.get_presence_plans(children, DAY, DAY + datetime.timedelta(days=6))
        await client.get_vacations(children)
        aula.vacation_requests = [REQUEST]
        requests = await client.get_vacation_requests(children)
        await client.get_vacation_request(requests[0].response_id)
        asked: dict[str, set[str]] = {}
        for query in aula.queries:
            asked.setdefault(query["method"], set()).update(name for name in query if name != "method")
        account = Account(
            children=[c.id for c in children],
            own=[own.id for profile in profiles for own in profile.institution_profiles],
            profiles=[c.id for c in children],
            institutions=[child.institution_code],
            groups=[child.main_group.id],
            start=DAY,
            end=DAY + datetime.timedelta(days=6),
            contact_groups=[child.main_group.id],
        )
        return asked, account

    return _client_run(act)


def _planned(account: Account) -> dict[str, set[str]]:
    """The parameters reading everything asks each method with, the items of a list's answer too."""
    answers: dict[str, object] = {
        "posts.getAllPosts": {"posts": [{"id": 1, "commentCount": 1}]},
        "gallery.getAlbums": {"albums": [{"id": 1}]},
        "gallery.getMedia": {"results": [{"id": 1}]},
        "presence.getVacationRegistrationsByChildren": [{"vacationRegistrations": [{"responseId": 1}]}],
    }
    asked = plan(account) + [followed for method, data in answers.items() for followed in then(method, data, account)]
    planned: dict[str, set[str]] = {}
    for method, params in asked:
        planned.setdefault(method, set()).update(name for name, _ in params)
    return planned


def test_every_method_both_ask_is_asked_with_the_same_parameters_by_reading_everything_as_by_the_client() -> None:
    asked, account = _asked_by_the_client()
    planned = _planned(account)
    differ = {
        method: (asked[method], planned[method])
        for method in asked.keys() & planned.keys()
        if asked[method] != planned[method]
    }
    assert differ == {}


def test_the_comparison_covers_every_method_the_client_asks_that_reading_everything_asks_from_its_catalog() -> None:
    asked, account = _asked_by_the_client()
    both = _client_gets() & set(_planned(account))
    assert both and both <= set(asked), both - set(asked)

