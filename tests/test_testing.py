"""Tests that the simulated Aula refuses what the real one refuses, so that a client that sends it
wrongly fails its tests."""

from __future__ import annotations

import asyncio
import json

import aiohttp
import pytest

from aula_connect.login import AulaLoginClient
from aula_connect.login.exceptions import SAMLError
from aula_connect.testing import APP_REDIRECT_URI, SimulatedAulaApi, SimulatedAulaLogin, SimulatedTabulex, _LocalResolver

BROKER = "AUTH_SESSION_ID=broker-session"
NEMLOGIN = "SessionUuid=nemlogin-session"
AULA = "SimpleSAMLSessionID=aula-session"
PKCE = f"response_type=code&code_challenge_method=S256&redirect_uri={APP_REDIRECT_URI}&state=s&code_challenge=c"

LOGIN_REFUSALS: list[tuple[str, str, str, dict[str, str], int]] = [
    ("GET", "/broker/first-broker-login", "", {}, 403),
    ("GET", "/login/simplesaml/module.php/oidc/authorize.php", "", {}, 400),
    ("GET", f"/login/simplesaml/module.php/oidc/authorize.php?{PKCE.replace(APP_REDIRECT_URI, 'https://example.com')}", "", {}, 400),
    ("GET", "/broker/auth/realms/broker/protocol/saml?SAMLRequest=a+b/c=", "", {}, 400),
    ("POST", "/broker/select", BROKER, {"selectedIdp": "google"}, 400),
    ("POST", "/nemlogin/login/mitid/initialize", NEMLOGIN, {"__RequestVerificationToken": "forged"}, 400),
    ("POST", "/nemlogin/login/mitid", NEMLOGIN, {"MitIDAuthCode": "forged"}, 400),
    ("POST", "/broker/auth/realms/broker/broker/nemlogin3/endpoint", BROKER, {"SAMLResponse": "forged"}, 400),
    ("POST", "/broker/auth/realms/broker/login-actions/post-broker-login?session_code=sc&execution=ex", BROKER, {"selected-aktoer": "ELEV"}, 400),
    ("POST", "/broker/confirm", BROKER, {"confirmed": "no"}, 400),
    ("POST", "/login/simplesaml/module.php/saml/sp/saml2-acs.php/uni-sp", AULA, {"SAMLResponse": "forged"}, 400),
    ("POST", "/login/simplesaml/module.php/oidc/token.php", "", {"grant_type": "authorization_code", "code": "forged"}, 400),
]


@pytest.mark.parametrize(("method", "path", "cookie", "form", "status"), LOGIN_REFUSALS)
def test_the_simulated_login_refuses_a_step_sent_wrongly(method: str, path: str, cookie: str, form: dict[str, str], status: int) -> None:
    async def send() -> int:
        async with SimulatedAulaLogin() as aula, aiohttp.ClientSession() as session:
            headers = {"Cookie": cookie} if cookie else {}
            async with session.request(method, aula.url + path, data=form or None, headers=headers, allow_redirects=False) as response:
                return response.status

    assert asyncio.run(send()) == status


def test_a_login_that_does_not_keep_its_cookies_fails() -> None:
    async def login() -> None:
        # aiohttp keeps no cookie of an IP address unless told to.
        async with SimulatedAulaLogin() as aula, aiohttp.ClientSession() as session:
            await aula.point(AulaLoginClient(session, "parent")).authenticate()

    with pytest.raises(SAMLError):
        asyncio.run(login())


API_REFUSALS: list[tuple[str, str, int]] = [
    ("POST", f"/api/v{SimulatedAulaApi.VERSION}?method=calendar.getEventsByProfileIdsAndResourceIds&access_token=access", 403),
    ("GET", f"/api/v{SimulatedAulaApi.VERSION}?method=no.suchMethod&access_token=access", 404),
    ("GET", "/aulaapi/relatedweekplan/all", 401),
    ("POST", "/easyiq/weekplaninfo", 401),
    ("GET", "/minuddannelse/ugebrev", 401),
]


@pytest.mark.parametrize(("method", "path", "status"), API_REFUSALS)
def test_the_simulated_api_refuses_a_request_without_its_tokens(method: str, path: str, status: int) -> None:
    async def send() -> int:
        async with SimulatedAulaApi() as aula, aiohttp.ClientSession() as session:
            async with session.request(method, aula.url + path) as response:
                return response.status

    assert asyncio.run(send()) == status


MONDAY = "2026-12-28"
REQUEST: dict[str, object] = {
    "responseId": 501, "childId": 11, "startDate": MONDAY, "endDate": "2027-01-03", "isPresenceTimesRequired": True,
}
DAY: dict[str, object] = {"date": MONDAY, "isComing": True, "entryTime": "08:00", "exitTime": "15:00"}
ANSWER: dict[str, object] = {"vacationRegistrationResponseId": 501, "childId": 11, "days": [DAY], "comment": ""}
VACATION: dict[str, object] = {"childIds": [11], "intervals": [{"startDate": MONDAY, "endDate": MONDAY}], "comment": ""}
REPLY: dict[str, object] = {"threadId": 7, "message": {"text": "<p>Hej</p>", "attachmentIds": []}, "commonInboxId": None, "otpInboxId": None}
HOME: dict[str, object] = {"activityType": 2, "sendHome": {"entryTime": "08:00", "exitTime": "15:00"}}
PLAN: dict[str, object] = {
    "institutionProfileId": 11, "byDate": MONDAY, "presenceActivity": HOME, "comment": None, "repeatPattern": "never", "expiresAt": None,
}
SPARE: dict[str, object] = {"startDate": "13:00", "endDate": "14:00", "comment": None}
SIMPLE: dict[str, object] = {
    "eventId": 51, "responseType": "accepted", "occurrenceDateTime": None,
    "numberOfAdultParticipants": 1, "numberOfChildParticipants": 0, "activeGroupHomeId": None,
}
TIME: dict[str, object] = {"eventId": 53, "timeSlotId": 61, "timeSlotIndex": 0, "concerningInstProfileId": 11}
DECLINE: dict[str, object] = {"eventId": 59, "timeSlotId": 61, "timeSlotIndex": 1, "concerningInstitutionProfileId": 11}

WRITE_REFUSALS: list[tuple[str, object]] = [
    ("messaging.setLastReadMessage", {"threadId": 7, "messageId": "m1"}),
    ("messaging.setLastReadMessage", {"threadId": 7, "messageId": "m1", "commonInboxId": None, "otpInboxId": None}),
    ("Notifications.deleteNotifications", {"notifications": []}),
    ("Notifications.deleteNotifications", {"notifications": [{"notificationId": "a"}]}),
    ("Notifications.deleteNotifications", {"notifications": ["a"]}),
    ("Notifications.deleteNotifications", {"notifications": [{"notificationId": "a", "institutionProfileId": 21}], "x": 1}),
    ("notifications.deleteBadgeNotificationByModule", {"notificationAreas": []}),
    ("notifications.deleteBadgeNotificationByModule", {"notificationAreas": "messages"}),
    ("notifications.deleteBadgeNotificationByModule", {"notificationAreas": ["Messages"]}),
    ("notifications.deleteBadgeNotificationByModule", {"notificationAreas": ["messages"], "activeChildrenIds": [11]}),
    ("presence.updateStatusByInstitutionProfileIds", {"institutionProfileIds": [11], "status": 3}),
    ("presence.updateStatusByInstitutionProfileIds", {"institutionProfileIds": [11], "status": True}),
    ("presence.updateStatusByInstitutionProfileIds", {"institutionProfileIds": [12], "status": 1}),
    ("presence.updateStatusByInstitutionProfileIds", {"institutionProfileIds": 11, "status": 1}),
    ("presence.updateStatusByInstitutionProfileIds", {"institutionProfileIds": [11], "status": 1, "date": MONDAY}),
    ("presence.updateStatusByInstitutionProfileIds", [11]),
    ("presence.updateStatusByInstitutionProfileIds", "not json"),
    ("calendar.addVacation", {**VACATION, "childIds": []}),
    ("calendar.addVacation", {**VACATION, "comment": "x" * 251}),
    ("calendar.addVacation", {**VACATION, "comment": None}),
    ("calendar.addVacation", {**VACATION, "intervals": [{"startDate": MONDAY, "endDate": MONDAY}] * 2}),
    ("calendar.addVacation", {**VACATION, "intervals": [MONDAY]}),
    ("calendar.addVacation", {**VACATION, "intervals": [{"startDate": MONDAY}]}),
    ("calendar.addVacation", {**VACATION, "intervals": [{"startDate": "2026-12-28T00:00:00", "endDate": MONDAY}]}),
    ("calendar.addVacation", {**VACATION, "intervals": [{"startDate": "2027-02-30", "endDate": "2027-02-30"}]}),
    ("calendar.addVacation", {**VACATION, "intervals": [{"startDate": MONDAY, "endDate": "2026-12-27"}]}),
    ("calendar.addVacation", {"childIds": [11], "intervals": [{"startDate": MONDAY, "endDate": MONDAY}]}),
    ("calendar.deleteEvent", {"id": 9001, "occurrenceDateTime": None}),
    ("calendar.deleteEvent", {"id": 1}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "vacationRegistrationResponseId": 502}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "childId": 12}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "comment": None}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "days": []}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "days": [MONDAY]}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "days": [{"date": MONDAY, "isComing": False}]}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "days": [{**DAY, "date": "2027-01-02"}]}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "days": [{**DAY, "date": "2027-01-04"}]}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "days": [{**DAY, "isComing": None}]}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "days": [{**DAY, "isComing": False}]}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "days": [{**DAY, "exitTime": ""}]}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "days": [{**DAY, "entryTime": "8:00"}]}),
    ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "days": [{**DAY, "entryTime": "16:00"}]}),
    ("calendar.respondToVacationRegistrationRequest", {"vacationRegistrationResponseId": 501, "childId": 11, "days": [DAY]}),
    ("messaging.reply", {**REPLY, "threadId": 8}),
    ("messaging.reply", {**REPLY, "commonInboxId": 1}),
    ("messaging.reply", {**REPLY, "otpInboxId": 1}),
    ("messaging.reply", {**REPLY, "message": "<p>Hej</p>"}),
    ("messaging.reply", {**REPLY, "message": {"text": "<p>Hej</p>"}}),
    ("messaging.reply", {**REPLY, "message": {"text": "<p>Hej</p>", "attachmentIds": [1]}}),
    ("messaging.reply", {**REPLY, "message": {"text": "<p> </p>", "attachmentIds": []}}),
    ("messaging.reply", {**REPLY, "message": {"text": 1, "attachmentIds": []}}),
    ("messaging.reply", {**REPLY, "message": {"text": "x" * 6601, "attachmentIds": []}}),
    ("messaging.reply", {**REPLY, "message": {"text": "<br>" * 2500, "attachmentIds": []}}),
    ("messaging.reply", {**REPLY, "sensitive": False}),
    ("messaging.updateSubscriptionStatus", {"subscriptionIds": [70], "status": "Unread", "x": 1}),
    ("messaging.updateSubscriptionStatus", {"subscriptionIds": [70], "status": "unread"}),
    ("messaging.updateSubscriptionStatus", {"subscriptionIds": [71], "status": "Unread"}),
    ("messaging.updateSubscriptionStatus", {"subscriptionIds": 70, "status": "Unread"}),
    ("presence.updatePresenceTemplate", {**PLAN, "x": 1}),
    ("presence.updatePresenceTemplate", {**PLAN, "institutionProfileId": 12}),
    ("presence.updatePresenceTemplate", {**PLAN, "byDate": "next monday"}),
    ("presence.updatePresenceTemplate", {**PLAN, "expiresAt": "never"}),
    ("presence.updatePresenceTemplate", {**PLAN, "repeatPattern": "monthly"}),
    ("presence.updatePresenceTemplate", {**PLAN, "comment": 1}),
    ("presence.updatePresenceTemplate", {**PLAN, "presenceActivity": [HOME]}),
    ("presence.updatePresenceTemplate", {**PLAN, "presenceActivity": {**HOME, "activityType": 4}}),
    ("presence.updatePresenceTemplate", {**PLAN, "presenceActivity": {**HOME, "activityType": True}}),
    ("presence.updatePresenceTemplate", {**PLAN, "presenceActivity": {"activityType": 2, "pickup": HOME["sendHome"]}}),
    ("presence.updatePresenceTemplate", {**PLAN, "presenceActivity": {"activityType": 2, "sendHome": "08:00-15:00"}}),
    ("presence.updatePresenceTemplate", {**PLAN, "presenceActivity": {"activityType": 3, "goHomeWith": {"entryTime": None, "exitTime": None, "exitWith": "Bo"}}}),
    ("presence.updatePresenceTemplate", {**PLAN, "presenceActivity": {"activityType": 2, "sendHome": {"entryTime": "08:00"}}}),
    ("presence.updatePresenceTemplate", {**PLAN, "presenceActivity": {"activityType": 2, "sendHome": {"entryTime": "8:00", "exitTime": "15:00"}}}),
    ("presence.updatePresenceTemplate", {**PLAN, "spareTimeActivity": None}),
    ("presence.updatePresenceTemplate", {**PLAN, "spareTimeActivity": {"startDate": "13:00", "endDate": "14:00"}}),
    ("presence.updatePresenceTemplate", {**PLAN, "spareTimeActivity": {**SPARE, "startDate": "1 pm"}}),
    ("presence.deleteRepeatingPresenceTemplate", {"presentTemplateId": 801}),
    ("presence.deleteRepeatingPresenceTemplate", {"presentTemplateId": 899, "deleteFromDay": MONDAY}),
    ("presence.deleteRepeatingPresenceTemplate", {"presentTemplateId": 801, "deleteFromDay": "2026-12-21"}),
    ("presence.deleteRepeatingPresenceTemplate", {"presentTemplateId": 801, "deleteFromDay": "monday"}),
    ("presence.deleteRepeatingPresenceTemplate", {"presentTemplateId": 802, "deleteFromDay": MONDAY}),
    ("presence.savePickupNames", {"uniStudentIds": [11]}),
    ("presence.savePickupNames", {"uniStudentIds": [12], "pickupName": "Moster Ida"}),
    ("presence.savePickupNames", {"uniStudentIds": [11], "pickupName": 1}),
    ("presence.savePickupNames", {"uniStudentIds": [11], "pickupName": " I "}),
    ("presence.savePickupNames", {"uniStudentIds": [11], "pickupName": "x" * 101}),
    ("presence.deletePickupResponsible", {"presencePickupSuggestionId": 902}),
    ("presence.deletePickupResponsible", {"presencePickupSuggestionId": 901, "uniStudentIds": [11]}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "eventId": "51"}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "eventId": 99}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "eventId": 54}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "x": 1}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "eventId": 60}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "eventId": 53}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "activeGroupHomeId": 7}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "responseType": "tentative"}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "occurrenceDateTime": MONDAY}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "eventId": 52, "occurrenceDateTime": "monday", "numberOfAdultParticipants": None, "numberOfChildParticipants": None}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "eventId": 52, "numberOfAdultParticipants": None, "numberOfChildParticipants": None}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "eventId": 52, "occurrenceDateTime": MONDAY}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "numberOfAdultParticipants": 21}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "numberOfChildParticipants": True}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "numberOfAdultParticipants": 0}),
    ("calendar.respondToSimpleEvent", {**SIMPLE, "numberOfAdultParticipants": 2}),
    ("calendar.respondToTimeSlotEvent", {**TIME, "eventId": 51}),
    ("calendar.respondToTimeSlotEvent", {**TIME, "eventId": 55}),
    ("calendar.respondToTimeSlotEvent", {**TIME, "eventId": 56}),
    ("calendar.respondToTimeSlotEvent", {**TIME, "x": 1}),
    ("calendar.respondToTimeSlotEvent", {**TIME, "concerningInstProfileId": 12}),
    ("calendar.respondToTimeSlotEvent", {**TIME, "eventId": 58}),
    ("calendar.respondToTimeSlotEvent", {**TIME, "eventId": 57}),
    ("calendar.respondToTimeSlotEvent", {**TIME, "timeSlotId": 62}),
    ("calendar.respondToTimeSlotEvent", {**TIME, "timeSlotIndex": 2}),
    ("calendar.respondToTimeSlotEvent", {**TIME, "timeSlotIndex": "0"}),
    ("calendar.respondToTimeSlotEvent", {**TIME, "eventId": 59}),
    ("calendar.updateResponseToTimeSlotEvent", TIME),
    ("calendar.removeBlockingOrResponseToTimeSlot", {**DECLINE, "timeSlotIndex": 0}),
    ("calendar.removeBlockingOrResponseToTimeSlot", {**TIME, "eventId": 59, "timeSlotIndex": 1}),
]


def _simulated(aula: SimulatedAulaApi) -> None:
    aula.vacation_requests = [REQUEST]
    aula.vacations = [{"vacationId": 9001, "startDate": MONDAY, "endDate": MONDAY, "isEditable": True, "childIds": [11]}]
    aula.threads = [{"id": 7, "subscriptionId": 70}]
    aula.presence_ways["goHomeWith"] = False
    aula.presence_plans = [
        {"id": 801, "byDate": MONDAY, "repeatPattern": "weekly", "repeatToDate": None},
        {"id": 802, "byDate": MONDAY, "repeatPattern": "never", "repeatToDate": None},
    ]
    aula.pickup_suggestions = [{"id": 901, "pickupName": "Moster Ida", "uniStudentId": 11}]
    _events(aula)


def _invited(*rows: tuple[int, str]) -> list[dict[str, object]]:
    return [{"instProfile": {"id": invited, "role": role}, "responseType": "waiting"} for invited, role in rows]


def _events(aula: SimulatedAulaApi) -> None:
    """Invitations and meetings, each of which lets the guardian do one thing less."""
    times = [{"startTime": "2027-01-07T14:00:00+00:00", "endTime": "2027-01-07T14:20:00+00:00"}] * 2
    booked = {"id": 1, "selectedTimeSlotIndex": 1, "concerningProfile": {"id": 11}, "instProfile": {"id": 21}}
    meeting: dict[str, object] = {"invitees": _invited((21, "guardian"), (11, "child"))}
    details: dict[int, dict[str, object]] = {
        51: {"invitees": _invited((21, "guardian")), "doRequestNumberOfParticipants": True, "maximumNumberOfParticipants": 10, "actualNumberOfParticipants": 9},
        52: {"invitees": _invited((21, "guardian")), "repeating": {"pattern": "weekly"}},
        53: meeting,
        54: {"invitees": _invited((21, "guardian")), "isDeadlineExceeded": True},
        55: {"invitees": _invited((11, "child"))},
        56: {"invitees": _invited((21, "child"), (11, "child"))},
        57: {"invitees": _invited((21, "guardian"))},
        58: meeting,
        59: {**meeting, "timeSlot": {"timeSlots": [{"id": 61, "timeSlotIndexes": times, "answers": [booked]}]}},
        60: {"invitees": _invited((22, "guardian"))},
    }
    for event_id in (53, 55, 56, 57, 58):
        details[event_id] = {**details[event_id], "timeSlot": {"timeSlots": [{"id": 61, "timeSlotIndexes": times, "answers": []}]}}
    aula.events = [{"id": event_id, "title": "Event"} for event_id in details]
    aula.event_details = details
    aula.declined_meetings = {(58, 11)}


@pytest.mark.parametrize(("method", "body"), WRITE_REFUSALS)
def test_the_simulated_api_refuses_a_write_not_sent_as_aulas_portal_sends_it(method: str, body: object) -> None:
    async def send() -> tuple[int, object]:
        async with SimulatedAulaApi() as aula, aiohttp.ClientSession() as session:
            _simulated(aula)
            url = f"{aula.url}/api/v{aula.VERSION}?method={method}&access_token=access"
            data = body if isinstance(body, str) else json.dumps(body)
            async with session.post(url, data=data, headers={"csrfp-token": aula.csrf_token}) as response:
                return response.status, (await response.json())["status"]["code"]

    assert asyncio.run(send()) == (400, 40)


READ_REFUSALS = [
    "presence.getPresenceConfigurationByChildIds",
    "presence.getVacationAnnouncementsByChildren&childIds[]=12",
    "presence.getVacationRegistrationsByChildren&childIds[]=11&childIds[]=x",
    "presence.getVacationRegistrationResponse&vacationRegistrationResponseId=502",
    "presence.getVacationRegistrationResponse",
    "presence.getPresenceTemplates&filterInstitutionProfileIds[]=12&fromDate=2026-12-28&toDate=2027-01-03",
    "presence.getPresenceTemplates&filterInstitutionProfileIds[]=11&toDate=2027-01-03",
    "presence.getPresenceTemplates&filterInstitutionProfileIds[]=11&fromDate=2026-12-29&toDate=2027-01-04",
    "presence.getPresenceTemplates&filterInstitutionProfileIds[]=11&fromDate=2026-12-28&toDate=2027-01-10",
    "presence.getOverlappingPresenceTemplates&startDate=2026-12-28&institutionProfileId=11",
    "presence.getOverlappingPresenceTemplates&startDate=2026-12-28&institutionProfileId=12&repeatPattern=weekly",
    "presence.getOverlappingPresenceTemplates&startDate=monday&institutionProfileId=11&repeatPattern=weekly",
    "presence.getOverlappingPresenceTemplates&startDate=2026-12-28&endDate=never&institutionProfileId=11&repeatPattern=weekly",
    "presence.getOverlappingPresenceTemplates&startDate=2026-12-28&institutionProfileId=11&repeatPattern=monthly",
    "presence.getPickupResponsibles&uniStudentIds[]=12",
    "presence.getGoHomeWithList&institutionProfileId=12",
    "presence.getGoHomeWithList&institutionProfileIds[]=11",
    "calendar.getEventById&eventId=x",
    "calendar.getEventById&eventId=51&occurrenceDateTime=monday",
]


@pytest.mark.parametrize("query", READ_REFUSALS)
def test_the_simulated_api_refuses_a_read_not_asked_as_aulas_portal_asks_it(query: str) -> None:
    async def send() -> tuple[int, object]:
        async with SimulatedAulaApi() as aula, aiohttp.ClientSession() as session:
            _simulated(aula)
            async with session.get(f"{aula.url}/api/v{aula.VERSION}?method={query}&access_token=access") as response:
                return response.status, (await response.json())["status"]["code"]

    assert asyncio.run(send()) == (400, 40)


def test_the_simulated_api_answers_a_write_sent_as_aulas_portal_sends_it() -> None:
    async def send() -> list[int]:
        async with SimulatedAulaApi() as aula, aiohttp.ClientSession() as session:
            _simulated(aula)
            statuses: list[int] = []
            for method, body in [
                ("calendar.respondToVacationRegistrationRequest", {**ANSWER, "days": [{**DAY, "isComing": False, "entryTime": "", "exitTime": ""}]}),
                ("calendar.respondToVacationRegistrationRequest", ANSWER),
                ("calendar.deleteEvent", {"id": 9001}),
                ("messaging.reply", REPLY),
            ]:
                url = f"{aula.url}/api/v{aula.VERSION}?method={method}&access_token=access"
                async with session.post(url, json=body, headers={"csrfp-token": aula.csrf_token}) as response:
                    statuses.append(response.status)
            return statuses

    assert asyncio.run(send()) == [200, 200, 200, 200]


TABULEX_ANSWERS: list[tuple[str, str, int]] = [
    ("GET", f"http://{SimulatedTabulex.IDP}{{port}}{SimulatedTabulex.SSO}", 500),
    ("GET", f"http://{SimulatedTabulex.IDP}{{port}}{SimulatedTabulex.LOGIN}", 500),
    ("POST", f"http://{SimulatedTabulex.SP}{{port}}{SimulatedTabulex.ACS}", 403),
    ("GET", f"http://{SimulatedTabulex.SP}{{port}}/elsewhere", 403),
    ("GET", f"http://{SimulatedTabulex.IDP}{{port}}/simplesaml/resources/post.js", 200),
    ("GET", f"http://{SimulatedTabulex.SP}{{port}}{SimulatedTabulex.PRP}", 302),
    ("GET", f"http://{SimulatedTabulex.SP}{{port}}{SimulatedTabulex.DISCO}", 200),
    ("GET", f"http://{SimulatedTabulex.API}{{port}}/v1/children", 401),
    ("POST", f"http://{SimulatedTabulex.PORTAL}{{port}}/", 400),
    ("GET", f"http://{SimulatedTabulex.ELSEWHERE}{{port}}/login", 200),
]


@pytest.mark.parametrize(("method", "url", "status"), TABULEX_ANSWERS)
def test_the_simulated_tabulex_refuses_a_step_without_its_session_and_serves_what_needs_none(method: str, url: str, status: int) -> None:
    async def send() -> int:
        async with SimulatedAulaApi() as aula, SimulatedTabulex(aula) as tabulex, tabulex.session() as session:
            port = tabulex.portal.rsplit(":", 1)[1].rstrip("/")
            async with session.request(method, url.format(port=f":{port}"), data={"wresult": "forged"}, allow_redirects=False) as response:
                return response.status

    assert asyncio.run(send()) == status


def test_the_simulated_tabulex_reaches_no_host_of_its_own_choosing() -> None:
    async def send() -> None:
        async with SimulatedAulaApi() as aula, SimulatedTabulex(aula) as tabulex, tabulex.session() as session:
            await session.get("http://unknown.tabulex.test/")

    with pytest.raises(aiohttp.ClientConnectorError):
        asyncio.run(send())
    assert asyncio.run(_LocalResolver([]).close()) is None
