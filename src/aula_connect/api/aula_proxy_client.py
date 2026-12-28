"""The client of Aula's API and of its widgets' (Meebook, EasyIQ, MinUddannelse), on an access token."""

import base64
from functools import partial
import re
import binascii
import asyncio
from dataclasses import dataclass
from http import HTTPStatus
import aiohttp
from typing import Any, Awaitable, Callable, Dict, Iterable, List, Sequence, cast
from datetime import datetime, time, timedelta, date, timezone
import html
import json
import logging
from time import monotonic
from ..anomaly import Anomaly, AnomalyKind
from ..capture import Recorder, endpoint
from ..shapes import NOTIFICATIONS, unknown
from ..http import HttpResponse, HttpSession
from ..redact import redact
from .aula_errors import AulaCredentialError, AulaApiError, ParseError, TimeSlotTakenError, WriteUnconfirmedError
from .models.constants import AulaWidgetId
from .models.aula_message_thread_models import AulaMessageType
from .models.aula_notification_models import MODULE_AREAS, NotificationModule, NotificationType, fields_read, opened_album, shown_media
from .aula_errors import NoSickReportRouteError, SickReportRouteNotSupportedError
from .models.aula_calendar_models import AulaEventResponse
from .models.aula_parser import now
from .models.aula_presence_models import sick_route_of
from .unknown import NONE_SENT, raw_value, unknown_values
from .models.module import (
    AulaNotification,
    AulaGroup,
    AulaBirthdayEvent,
    AulaBirthdayParser,
    AulaCalendarEvent,
    AulaCalendarParser,
    AulaChildProfile,
    AulaContact,
    AulaContactParser,
    AulaDailyOverview,
    AulaEasyiqWeeklyPlan,
    AulaEasyiqWeekplanParser,
    AulaEventDetail,
    AulaEventDetailParser,
    EVENT_ANSWERS,
    PARTICIPANTS_MAX,
    AulaInstitutionProfile,
    AulaLoginData,
    AulaMessage,
    AulaMessageThread,
    AulaMessageThreadPage,
    AulaMessageThreadParser,
    AulaNewsletterParser,
    AulaNotificationParser,
    AulaProfile,
    AulaProfileParser,
    AulaGoHomeWithChild,
    AulaPickupResponsibles,
    AulaPresenceActivityType,
    AulaPresenceConfiguration,
    AulaPresenceModuleType,
    AulaPresenceParser,
    AulaPresencePlan,
    AulaPresencePlanChange,
    AulaPresencePlanOverlap,
    AulaPresencePlanParser,
    AulaRepeatPattern,
    AulaPresenceStatus,
    AulaProfilePicture,
    AulaSickReportRoute,
    AulaToken,
    AulaClosedDay,
    AulaOpeningDay,
    AulaAlbum,
    AulaAlbumMedia,
    AulaGalleryParser,
    AulaMedia,
    AulaPost,
    AulaPostParser,
    AulaPosts,
    AulaVacation,
    AulaVacationDay,
    AulaVacationParser,
    AulaVacationRequest,
    AulaVacationRequestDetail,
    AulaWeeklyNewsletter,
    AulaWeeklyPlan,
    AulaWeeklyPlanParser,
    AulaWidget,
)
from .responses.get_profile_context_response import AulaGetProfileContextResponse
from .responses.get_daily_overview_response import AulaGetDailyOverviewResponse
from .responses.get_profile_master_data_response import AulaGetProfileMasterDataResponse
from .responses.get_profiles_by_login_response import AulaGetProfilesByLoginResponse
from .responses.get_weekly_plans_response import AulaGetWeeklyPlansResponse
from .const import (
    API,
    API_VERSION,
    EASYIQ_API,
    MEEBOOK_API,
    MIN_UDDANNELSE_API,
)

_LOGGER = logging.getLogger(__name__)

_FIELDS_READ = fields_read()
"""The fields of a notification this client reads, known though Aula was never seen to send some."""

REQUEST_MAX_ATTEMPTS = 3
"""How many times a request is sent before a network or server error is given up on."""
REQUEST_TIMEOUT = 30
"""Seconds a single request may take."""
TOKEN_EXPIRATION_TIME = timedelta(minutes=5)
"""How long a widget token is used before a new one is fetched. Aula's own expiry of its widget
tokens cannot be relied on, as it is now and then already past when it hands one out."""
RECOVERY_COOLDOWN = timedelta(minutes=10)
"""The least time between two recoveries of a widget token. During an outage at Aula, recovering
again only churns its token endpoint."""
VACATION_COMMENT_MAX_LENGTH = 250
"""The longest comment of a vacation Aula's portal lets a guardian write."""
MESSAGE_MAX_LENGTH = 6600
"""The longest message Aula's portal lets a user send, in characters without its HTML's tags."""
MESSAGE_HTML_MAX_LENGTH = 10000
"""The longest message Aula's portal lets a user send, in characters of its HTML."""
PLAN_COMMENT_MAX_LENGTH = 250
"""The longest comment of a day's plan, or of its spare time activity, Aula's portal lets a guardian write."""
PICKUP_NAME_MIN_LENGTH = 2
"""The shortest name of one who may fetch a child Aula's portal saves, without the spaces around it."""
PICKUP_NAME_MAX_LENGTH = 100
"""The longest name of one who may fetch a child Aula's portal lets a guardian write."""
CONTACT_PAGE = 20
"""How many people a page of a contact list holds, as Aula's portal reads it."""
CONTACT_PAGES = 10
"""How many pages of a contact list are read at most."""


def _message_html(text: str) -> str:
    """`text` as HTML: a paragraph for each run of lines between blank lines, a line break within one.

    Raises:
        ValueError: The text is empty, or longer than Aula takes.
    """
    paragraphs = [
        "<br>".join(html.escape(line.strip(), quote=False) for line in block.strip().splitlines())
        for block in re.split(r"\n\s*\n", text.strip())
    ]
    markup = "".join(f"<p>{paragraph}</p>" for paragraph in paragraphs if paragraph)
    if not markup:
        raise ValueError("The message is empty")
    without_tags = len(re.sub(r"<[^>]*>", "", markup))
    if without_tags > MESSAGE_MAX_LENGTH or len(markup) > MESSAGE_HTML_MAX_LENGTH:
        raise ValueError(f"The message is longer than Aula takes: {MESSAGE_MAX_LENGTH} characters")
    return markup


def _one_year_after(day: date) -> date:
    """The same day a year later; the 28th of February for the 29th."""
    if (day.month, day.day) == (2, 29):
        return date(day.year + 1, 2, 28)
    return day.replace(year=day.year + 1)


def _clock(value: time) -> str:
    """A time of day as Aula takes it, "HH:MM"."""
    return value.strftime("%H:%M")


def _area_name(area: object) -> str | None:
    """What stands in for a notification area Aula sent none of, or one an unknown value does not
    keep as Aula sent it; None for any other area."""
    if area is None:
        return "<missing>"
    return "<unrecognised>" if raw_value(area) != area else None


def _describe_token(token: 'AulaToken | None') -> str:
    """A widget token's age and expiry, as a log tells them, without the token itself."""
    if token is None:
        return "token=None"
    now = datetime.now(timezone.utc)
    age = (now - token.timestamp).total_seconds()
    if token.expires_at is None:
        return f"token age={age:.0f}s, JWT exp=undecoded"
    ttl = (token.expires_at - now).total_seconds()
    state = "EXPIRED" if ttl <= 0 else "valid"
    return f"token age={age:.0f}s, JWT exp={token.expires_at.isoformat()}, TTL={ttl:.0f}s ({state})"


def _decode_jwt_exp(jwt_token: str) -> datetime | None:
    """The expiry (exp) of a JWT, unverified, None where it has none that can be read."""
    try:
        parts = jwt_token.split('.')
        if len(parts) != 3:
            return None
        payload = parts[1]
        # JWT base64url encoding has no padding — add it back
        payload += '=' * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
        if not isinstance(claims, dict):
            return None
        exp = cast(dict[str, object], claims).get('exp')
        if not isinstance(exp, (int, float)):
            return None
        # exp is in seconds; an issuer that sends milliseconds would otherwise make the token
        # last for ever.
        if exp <= 0 or exp > 32503680000:
            return None
        return datetime.fromtimestamp(exp, tz=timezone.utc)
    except (ValueError, TypeError, binascii.Error, OverflowError, OSError) as e:
        _LOGGER.debug("Could not decode JWT exp claim (%s): %s", type(e).__name__, e)
        return None


class _TokenSession(HttpSession):
    """A session that appends the access token to Aula API URLs."""

    _access_token: str = ""
    api_base: str = API
    recorder: Recorder | None = None
    on_answer: Callable[[str, str, HttpResponse], None] | None = None
    """Called with each answer, after the verb and the address it was asked at."""

    def set_access_token(self, token: str) -> None:
        """Send `token` with every request of the Aula API from now on."""
        self._access_token = token

    @property
    def access_token(self) -> str:
        """The access token sent with every request of the Aula API."""
        return self._access_token

    async def request(self, method: str, url: str, *, record: bool = True, **kwargs: Any) -> HttpResponse:
        """Send a request, with the access token where it is one of the Aula API, and record it where `record`."""
        sent = url
        if self._access_token and self.api_base in url:
            separator = "&" if "?" in url else "?"
            sent = f"{url}{separator}access_token={self._access_token}"
        recorder = self.recorder if record else None
        try:
            response = await super().request(method, sent, **kwargs)
        except Exception as error:
            if recorder is not None:
                recorder.record_error(method, url, kwargs.get("params"), kwargs.get("json"), error)
            raise
        if recorder is not None:
            recorder.record(method, url, kwargs.get("params"), kwargs.get("json"), response)
        if self.on_answer is not None:
            self.on_answer(method, url, response)
        return response


@dataclass
class _WidgetCall:
    """One read of a widget: its token, and whether it was recovered once already."""

    widgetid: AulaWidgetId
    name: str
    token: AulaToken | None
    recovered: bool = False


class AulaProxyClient:
    """Aula's API and its widgets, read on an access token into typed models.

    A read Aula refuses raises: AulaCredentialError where the access token is refused,
    PermissionError where the data is not the user's, AulaApiError otherwise; an answer that
    cannot be read raises ParseError. An access token refused once is renewed through the
    callback set, where one is, and the read tried again.
    """

    api_version:int = int(API_VERSION)

    _login_result: AulaLoginData | None = None
    _tokens: dict[str, AulaToken]
    _is_logged_in: bool = False
    _apiurl:str = ""
    _session:_TokenSession
    _token_refresh_callback: Callable[[], Awaitable[bool]] | None = None
    _last_recovery_at: datetime | None = None

    def __init__(self, session: aiohttp.ClientSession, access_token: str):
        """Read Aula on `session` with `access_token`."""
        self._session = _TokenSession(session, timeout=REQUEST_TIMEOUT)
        self._session.set_access_token(access_token)
        self.recorder = Recorder()
        """The newest answers Aula gave this client."""
        # Keyed by the value's type too, as 25 and 25.0, or 1 and True, are equal keys yet two values.
        self._anomalies: dict[tuple[AnomalyKind, str, str | None, str, str | int | float | bool | None], datetime] = {}
        self._session.on_answer = self._check_shape
        self._session.recorder = self.recorder
        self.meebook_api = MEEBOOK_API
        self.easyiq_api = EASYIQ_API
        self.min_uddannelse_api = MIN_UDDANNELSE_API
        self._tokens = dict()
        # One widget token fetch, and one recovery, at a time: reads at once would otherwise
        # each fetch the same token, or each reset the session under the others.
        self._token_refresh_lock = asyncio.Lock()
        self._children_without_presence: set[int] = set()
        self._notifications: List[AulaNotification] = []

    def _note(self, kind: AnomalyKind, detail: str, field: str | None = None, value: str | int | float | bool | None = None) -> None:
        self._anomalies[(kind, detail, field, type(value).__name__, value)] = datetime.now(timezone.utc)

    def _check_shape(self, method: str, url: str, response: HttpResponse) -> None:
        if response.status_code != HTTPStatus.OK:
            return
        try:
            answer = response.json()
        except ValueError:
            return
        request = f"{method} {endpoint(url)}"
        for place in unknown(request, answer, _FIELDS_READ if request == NOTIFICATIONS else None):
            self._note(AnomalyKind.UNKNOWN_SHAPE, f"{request}: {place}")

    def _note_api_version(self) -> None:
        if self.api_version != int(API_VERSION):
            self._note(AnomalyKind.API_VERSION_CHANGED, str(self.api_version))

    def anomalies(self, since: datetime | None = None) -> tuple[Anomaly, ...]:
        """What this client met that it does not know or could not read, the latest first.

        Each is given once, and only what was last met at or after `since` where given. The
        client keeps them for as long as it lives, and is read on the event loop it runs on.

        Raises:
            ValueError: `since` has no time zone.
        """
        if since is not None and since.utcoffset() is None:
            raise ValueError("since must have a time zone")
        found = [
            Anomaly(kind, detail, seen, field, value)
            for (kind, detail, field, _, value), seen in self._anomalies.items()
            if since is None or seen >= since
        ]
        return tuple(sorted(found, key=lambda anomaly: anomaly.last_seen, reverse=True))

    def secrets(self) -> list[str]:
        """The access token and the widgets' tokens this client holds."""
        return [self._session.access_token, *(token.bearer_token for token in self._tokens.values())]

    def set_token_refresh_callback(self, callback: Callable[[], Awaitable[bool]]) -> None:
        """Renew the access token with `callback` where Aula refuses it.

        The callback answers whether it renewed the token, False for a failure that may pass,
        and raises AulaCredentialError where only a new login helps.
        """
        self._token_refresh_callback = callback

    def use_api(self, api_base: str) -> None:
        """Send the Aula API requests to `api_base`, followed by the version, as for a test server."""
        self._session.api_base = api_base

    def update_token(self, new_token: str) -> None:
        """Update the access token used for API calls."""
        self._session.set_access_token(new_token)

    @staticmethod
    def _is_widget_token_expired_body(response: HttpResponse) -> bool:
        """Whether a 200 OK answer says the widget token has expired, as Aula now and then answers instead of 401."""
        if response.status_code != HTTPStatus.OK:
            return False
        try:
            body = response.json()
        except ValueError:
            return False
        if not isinstance(body, dict):
            return False
        msg = cast(dict[str, object], body).get("message")
        if not isinstance(msg, str):
            return False
        return "expired" in msg.lower()

    async def _full_recovery(self, widgetid: AulaWidgetId) -> AulaToken | None:
        """Fetch a new token for a widget that refused its token, on a new session and access token.

        Aula keeps handing out the same expired widget token as long as the session and the
        access token are the same, so both are renewed first. Recovers at most once in
        RECOVERY_COOLDOWN, giving the token there is meanwhile.

        Raises:
            AulaApiError: No new widget token could be fetched.
            AulaCredentialError: The access token can no longer be renewed.
        """
        async with self._token_refresh_lock:
            now = datetime.now(timezone.utc)
            if self._last_recovery_at is not None and (now - self._last_recovery_at) < RECOVERY_COOLDOWN:
                age = (now - self._last_recovery_at).total_seconds()
                _LOGGER.warning(
                    "Skipping full recovery for widget %s — last recovery was %.0fs ago "
                    "(cooldown %ss). Aula's bug appears persistent; serving cached token.",
                    widgetid, age, RECOVERY_COOLDOWN.total_seconds(),
                )
                return self._tokens.get(widgetid)
            self._last_recovery_at = now

            _LOGGER.info("Triggering full recovery for widget %s (cookies + access_token + session)", widgetid)
            self.reset_session()
            if self._token_refresh_callback is not None and not await self._token_refresh_callback():
                _LOGGER.warning(
                    "OAuth access_token refresh returned False during widget recovery — "
                    "continuing anyway with the existing token",
                )
            try:
                await self.login()
            except Exception as login_err:
                # The widget token may be handed out on a session only partly set up.
                _LOGGER.warning("login() after session reset failed during widget recovery: %s", redact(login_err))
            # The lock is held already.
            return await self._refresh_token_locked(widgetid, force=True)

    def reset_session(self) -> None:
        """Forget the session's cookies, the login and the widget tokens, for a new session at Aula.

        Aula keeps the widget tokens it hands out by its session, not by the access token.
        """
        self._session.clear_cookies()
        self._is_logged_in = False
        self._login_result = None
        self._tokens.clear()
        _LOGGER.info("HTTP session reset (cookies dropped, widget cache cleared, login state reset)")

    def _get_csrf_token(self) -> str | None:
        """The session's CSRF token, which Aula sets at login, None before."""
        return self._session.cookies.get_dict().get("Csrfp-Token")

    async def custom_api_call(self, uri:str, post_data:str|None) -> Any:
        """Call the Aula API at `uri`, after the versioned API URL, with `post_data` as JSON where given.

        Returns:
            Aula's answer; `raw_response` where it is no JSON; `result` saying why where the
            data to post is no JSON.
        """
        headers: Dict[str, str] = {"content-type": "application/json"}
        csrf_token = self._get_csrf_token()
        if csrf_token:
            headers["csrfp-token"] = csrf_token
        url = self._apiurl + uri
        if post_data is None:
            response = await self._session.get(url, headers=headers)
        else:
            try:
                payload = json.loads(post_data)
            except json.JSONDecodeError as e:
                _LOGGER.error("Invalid json supplied as post_data: %s", e)
                return {"result": "Fail - invalid json supplied as post_data"}
            response = await self._session.post(url, headers=headers, json=payload)
        _LOGGER.debug("custom_api_call: HTTP %s", response.status_code)
        try:
            return response.json()
        except ValueError:
            return {"raw_response": response.text}

    async def login(self) -> AulaLoginData:
        """Read the user's profiles, the children's and the widgets the institutions have, where Aula's API is now.

        A client logged in already gives what it read then. Where Aula has moved its API on to
        a newer version, the version is followed.

        Raises:
            AulaCredentialError: Aula refused the access token.
            ConnectionRefusedError: Aula's API could not be found, or answered with an error.
        """
        self._is_logged_in = False
        if self._apiurl:
            try:
                response = await self._session.get(self._apiurl + "?method=profiles.getProfilesByLogin")
                if response.status_code == HTTPStatus.OK:
                    self._is_logged_in = response.json()["status"]["message"] == "OK"
            except (ValueError, KeyError, TypeError, TimeoutError, aiohttp.ClientError) as e:
                _LOGGER.debug("Quick login check failed, will proceed with full login: %s", type(e).__name__)
        if self._is_logged_in and self._login_result is not None:
            self._note_api_version()
            return self._login_result

        while True:
            self._apiurl = self._get_aula_api()
            response = await self._session.get(f"{self._apiurl}?method=profiles.getProfilesByLogin")
            if response.status_code == HTTPStatus.OK:
                responsedata: AulaGetProfilesByLoginResponse = response.json()
                profiles = self._parse("profiles", AulaProfileParser.parse_profiles_response, responsedata)
                break
            if response.status_code == HTTPStatus.GONE:
                msg = f"API was expected at {self._apiurl} but responded with HTTP 410. The client tries the next version."
                _LOGGER.debug(msg)
                self.api_version += 1
                if self.api_version - int(API_VERSION) > 10:
                    raise ConnectionRefusedError(msg)
            elif response.status_code == HTTPStatus.FORBIDDEN:
                msg = "Access to Aula API was denied. Please check that you have entered the correct credentials. (Your password automatically expires on regular intervals!)"
                _LOGGER.error(msg)
                raise AulaCredentialError(msg)
            else:
                msg = f"Unknown error occured. Received status code {response.status_code}."
                _LOGGER.error(msg)
                raise ConnectionRefusedError(msg)

        widgets: List[AulaWidget] = []
        if profiles:
            widgets = await self._read_profile_context(profiles)
            await self._read_main_groups(profiles)

        self._note_api_version()
        result = AulaLoginData(profiles=profiles, widgets=widgets, api_version=self.api_version)
        self._login_result = result
        _LOGGER.debug("Login found %s profiles and the widgets %s", len(profiles), ", ".join(widget.widget_id for widget in widgets))
        return result

    async def _read_profile_context(self, profiles: List[AulaProfile]) -> List[AulaWidget]:
        """Set the user ids of the profiles and their children, and whether the user has custody of
        each child, and give the institutions' widgets.

        Raises:
            AulaCredentialError: Aula refused the access token.
        """
        api_method = "profiles.getProfileContext"
        response = await self._session.get(f"{self._apiurl}?method={api_method}&portalrole=guardian")
        if response.status_code == HTTPStatus.FORBIDDEN:
            raise AulaCredentialError(f"Access denied for {api_method}")
        if response.status_code != HTTPStatus.OK:
            _LOGGER.warning("Failed to fetch %s: HTTP %s, some data may be missing", api_method, response.status_code)
            return []
        try:
            responsedata: AulaGetProfileContextResponse = response.json()
            data = responsedata["data"]
            for profile in profiles:
                profile.user_id = data["userId"]
            children = {child.id: child for child in self.flatten_children(profiles)}
            for institutiondata in data.get("institutions") or []:
                for childdata in institutiondata.get("children") or []:
                    child = children.get(childdata["id"])
                    if child:
                        child.user_id = childdata["userId"]
                        # Aula's portal takes custody from here: getProfilesByLogin's own flag
                        # says false for a guardian who has it.
                        custody = childdata.get("hasCustodyOrExtendedAccess")
                        child.has_custody_or_extended_access = custody if isinstance(custody, bool) else None
            widgetsdata = [configuration["widget"] for configuration in data["pageConfiguration"]["widgetConfigurations"]]
        except (ValueError, KeyError, TypeError) as e:
            _LOGGER.warning("Failed to parse %s response: %s", api_method, type(e).__name__)
            self._note(AnomalyKind.UNREADABLE_RESPONSE, "profile context")
            return []
        try:
            return self._parse("widgets", AulaProfileParser.parse_widgets, widgetsdata)
        except ParseError:
            return []

    async def _read_main_groups(self, profiles: List[AulaProfile]) -> None:
        """Set the main group of each child, as far as Aula tells it."""
        api_method = "profiles.getProfileMasterData"
        inst_profile_ids = list(set(str(institution_profile.id) for profile in profiles for institution_profile in profile.institution_profiles))
        response = await self._session.get(f"{self._apiurl}?method={api_method}&instProfileIds[]={"&instProfileIds[]=".join(inst_profile_ids)}&fromAdministration=false")
        if response.status_code != HTTPStatus.OK:
            _LOGGER.warning("Failed to fetch %s: HTTP %s, master group data may be missing", api_method, response.status_code)
            return
        try:
            responsedata: AulaGetProfileMasterDataResponse = response.json()
        except ValueError as e:
            _LOGGER.warning("Failed to parse %s response: %s", api_method, type(e).__name__)
            self._note(AnomalyKind.UNREADABLE_RESPONSE, "profile master data")
            return
        try:
            relations = self._parse("profile master data", AulaProfileParser.parse_profile_master_data_response, responsedata)
        except ParseError:
            return
        children = {child.id: child for child in self.flatten_children(profiles)}
        for relation in relations:
            child = children.get(relation.child_id)
            if child:
                child.main_group = relation.main_group

    async def _send(self, name: str, send: Callable[[], Awaitable[HttpResponse]]) -> HttpResponse:
        """Send a request, again where the network or the server failed, up to REQUEST_MAX_ATTEMPTS
        times, and log how long it took in all.

        Raises:
            aiohttp.ClientError, TimeoutError: The last attempt failed on the network.
        """
        start = monotonic()
        try:
            response = await self._attempt(name, send)
        except (TimeoutError, aiohttp.ClientError):
            _LOGGER.debug("Finished %s in %.3f seconds (success: False)", name, monotonic() - start)
            raise
        _LOGGER.debug("Finished %s in %.3f seconds (success: True)", name, monotonic() - start)
        return response

    async def _attempt(self, name: str, send: Callable[[], Awaitable[HttpResponse]]) -> HttpResponse:
        """`send`'s response, sent again where the network or the server failed, up to
        REQUEST_MAX_ATTEMPTS times.

        Raises:
            aiohttp.ClientError, TimeoutError: The last attempt failed on the network.
        """
        attempt = 1
        while True:
            try:
                response = await send()
            except (TimeoutError, aiohttp.ClientError) as e:
                if attempt >= REQUEST_MAX_ATTEMPTS:
                    raise
                _LOGGER.debug("Request for %s failed (%s), will retry (attempt %s/%s)", name, type(e).__name__, attempt, REQUEST_MAX_ATTEMPTS)
            else:
                # 401 is not tried again with the same token here: the caller renews it first.
                if attempt >= REQUEST_MAX_ATTEMPTS or not 500 <= response.status_code < 600:
                    return response
                _LOGGER.debug("Request failed due to server error, will retry (attempt %s/%s): HTTP %s", attempt, REQUEST_MAX_ATTEMPTS, response.status_code)
            attempt += 1

    async def _read(self, api_method: str, what: str, send: Callable[[], Awaitable[HttpResponse]]) -> Any:
        """Aula's JSON answer to a request of the API, None where it answered with no content.

        Raises:
            AulaCredentialError, PermissionError, AulaApiError: Aula refused the request.
            ConnectionError: The access token could not be renewed, or was refused once renewed.
        """
        response = await self._retry_on_401(await self._send(api_method, send), send)
        if response.status_code != HTTPStatus.OK:
            _LOGGER.debug("Failed to retrieve %s: HTTP %s %s", what, response.status_code, response.reason)
            self._raise_error(response)
            return None
        return response.json()

    def _parse[T, D](self, what: str, parser: Callable[[D], T], data: D) -> T:
        """`data` parsed, each unknown value it holds noted, and each enumeration Aula sent none of
        where one is wanted noted as of a shape not known; the failure logged without the data, and
        noted, where it cannot be parsed.

        Raises:
            ParseError: `data` could not be parsed; its text holds none of the data.
        """
        try:
            parsed = parser(data)
        except Exception as e:
            _LOGGER.error("Error parsing %s: %s", what, type(e).__name__)
            self._note(AnomalyKind.UNREADABLE_RESPONSE, what)
            raise ParseError(f"Aula's answer of {what} could not be read ({type(e).__name__})") from None
        for found in unknown_values(parsed):
            if found.value == NONE_SENT:
                self._note(AnomalyKind.UNKNOWN_SHAPE, f"{found.field} (null)")
                continue
            _LOGGER.debug("Aula sent a value not known in %s: %s", found.field, found.value)
            self._note(AnomalyKind.UNKNOWN_VALUE, found.field, found.field, found.value)
        return parsed

    def _overviews(self, data: AulaGetDailyOverviewResponse) -> List[AulaDailyOverview]:
        """The daily overviews of Aula's answer, each without a status noted as of a shape not known.

        Raises:
            ParseError: The answer could not be read.
        """
        overviews = self._parse("daily overviews", AulaProfileParser.parse_daily_overview_response, data)
        if any(overview.status is None for overview in overviews):
            self._note(AnomalyKind.UNKNOWN_SHAPE, "GET presence.getDailyOverview: data[].status (null)")
        return overviews

    async def get_birthday_events(self, profiles: List[AulaChildProfile], start_datetime: datetime, end_datetime: datetime) -> List[AulaBirthdayEvent]:
        """The birthdays from `start_datetime` to `end_datetime` that Aula ties to one of the children, or to none."""
        if len(profiles) == 0: return []
        inst_profile_codes = list(set(profile.institution_code for profile in profiles))
        start = start_datetime.strftime("%Y-%m-%dT00:00:00.0000%:z").replace("+", "%2B")
        end = end_datetime.strftime("%Y-%m-%dT23:59:59.9990%:z").replace("+", "%2B")
        api_method = "calendar.getBirthdayEventsForInstitutions"
        requesturl = f"{self._apiurl}?method={api_method}&start={start}&end={end}&instCodes[]={str.join("&instCodes[]=", inst_profile_codes)}"
        data = await self._read(api_method, "birthday events", lambda: self._session.get(requesturl))
        if data is None: return []
        events = self._parse("birthday events", AulaBirthdayParser.parse_birthday_event_response, data)
        # Aula answers for the whole institution: a classmate of one child is no birthday of another's.
        ids = {profile.id for profile in profiles}
        events = [event for event in events if not event.related_children_ids or ids.intersection(event.related_children_ids)]
        _LOGGER.debug("Fetched birthday events: %s", len(events))
        return events

    async def get_calendar_events(self, profiles: List[AulaInstitutionProfile], start_datetime: datetime, end_datetime: datetime) -> List[AulaCalendarEvent]:
        """The calendar events of the institution profiles from `start_datetime` to `end_datetime`."""
        if len(profiles) == 0: return []
        headers = self._json_headers()
        post_data: Dict[str, Any] = {
            "instProfileIds": list(set(profile.id for profile in profiles)),
            "resourceIds": [],
            "start": start_datetime.strftime("%Y-%m-%d 00:00:00.0000%:z"),
            "end": end_datetime.strftime("%Y-%m-%d 00:00:00.0000%:z"),
        }
        api_method = "calendar.getEventsByProfileIdsAndResourceIds"
        requesturl = f"{self._apiurl}?method={api_method}"
        data = await self._read(api_method, "calendar events", lambda: self._session.post(requesturl, json=post_data, headers=headers))
        if data is None: return []
        events = self._parse("calendar events", AulaCalendarParser.parse_calendar_event_response, data)
        _LOGGER.debug("Fetched calendar events: %s", len(events))
        return events

    async def get_event(self, event_id: int, occurrence: date | None = None) -> AulaEventDetail | None:
        """The event `event_id` as Aula tells it alone, of the occurrence on `occurrence` where it
        repeats; None where Aula answered with no content."""
        api_method = "calendar.getEventById"
        requesturl = f"{self._apiurl}?method={api_method}&eventId={event_id}"
        if occurrence is not None:
            requesturl += f"&occurrenceDateTime={occurrence.isoformat()}"
        data = await self._read(api_method, "event", lambda: self._session.get(requesturl))
        if data is None: return None
        return self._parse("event", AulaEventDetailParser.parse_response, data)

    def _own_institution_profile_ids(self) -> List[int]:
        """The institution profiles of the user who logged in, not of the children."""
        profiles = [] if self._login_result is None else self._login_result.profiles
        return [institution.id for profile in profiles for institution in profile.institution_profiles]

    async def _event_to_change(self, event_id: int, occurrence: date | None = None) -> AulaEventDetail:
        """The event `event_id` read to be answered: Aula tells it, and its deadline has not passed.

        Raises:
            ValueError: Aula tells nothing of the event, or its deadline has passed.
        """
        event = await self.get_event(event_id, occurrence)
        if event is None:
            raise ValueError("Aula tells nothing of the event")
        if event.deadline_exceeded:
            raise ValueError("The deadline of the event has passed")
        return event

    async def answer_event(
        self, event_id: int, answer: str, occurrence: date | None = None, adults: int | None = None, children: int | None = None
    ) -> None:
        """Answer the invitation to the event `event_id` for the user, as Aula's portal does; sent once.

        The event is read first. The rules are those of Aula's portal: the user is invited, the
        event is no meeting (whose times are booked), and its deadline has not passed; the answer
        is one of EVENT_ANSWERS. A repeating event is answered for the occurrence on `occurrence`,
        or for the whole series where Aula lets it be; one that does not repeat has no occurrence.
        Where the event asks how many come, `adults` and `children` are each none or from 0 to
        PARTICIPANTS_MAX, at least one comes to an acceptance, and no more than the room left with
        the user's own earlier acceptance; where it does not ask, none is given.

        Raises:
            ValueError: Aula tells nothing of the event, or a rule is broken.
        """
        if answer not in EVENT_ANSWERS:
            raise ValueError(f"The answer is none of {', '.join(EVENT_ANSWERS)}")
        event = await self._event_to_change(event_id, occurrence)
        if event.has_time_slots:
            raise ValueError("The event is a meeting, whose time is booked")
        invitation = event.invitation_of(self._own_institution_profile_ids())
        if invitation is None:
            raise ValueError("The user is not invited to the event")
        day: str | None = None
        if occurrence is not None:
            starts = event.occurrence
            if starts is None:
                raise ValueError("The event does not repeat")
            if starts != occurrence:
                raise ValueError(f"Aula tells the occurrence of {starts.isoformat()}, not of {occurrence.isoformat()}")
            day = starts.isoformat()
        elif event.repeating and not event.can_answer_for_series:
            raise ValueError("The series cannot be answered at once; answer an occurrence")
        if not event.asks_participants:
            if adults is not None or children is not None:
                raise ValueError("The event does not ask how many come")
        else:
            for count in (adults, children):
                if count is not None and not 0 <= count <= PARTICIPANTS_MAX:
                    raise ValueError(f"A number of participants is not from 0 to {PARTICIPANTS_MAX}")
            coming = (adults or 0) + (children or 0)
            if answer == "accepted":
                if coming == 0:
                    raise ValueError("At least one comes to an acceptance")
                earlier = (invitation.adults or 0) + (invitation.children or 0) if invitation.response is AulaEventResponse.ACCEPTED else 0
                if event.max_participants and (event.actual_participants or 0) + coming - earlier > event.max_participants:
                    raise ValueError("More come than there is room for")
        body: Dict[str, Any] = {
            "eventId": event.id,
            "responseType": answer,
            "occurrenceDateTime": day,
            "numberOfAdultParticipants": adults,
            "numberOfChildParticipants": children,
            "activeGroupHomeId": None,
        }
        await self._write("calendar.respondToSimpleEvent", body)

    async def _meeting_to_change(self, event_id: int, child: AulaChildProfile) -> AulaEventDetail:
        """The meeting `event_id` read to book, move or decline the child's time in, as Aula's
        portal lets a guardian: the user is invited, but not as a child, and the child is invited.

        Raises:
            ValueError: Aula tells nothing of the event, it is no meeting, its deadline has passed,
                or the user or the child is not invited.
        """
        event = await self._event_to_change(event_id)
        if not event.has_time_slots:
            raise ValueError("The event is no meeting with times to book")
        own = event.invitation_of(self._own_institution_profile_ids())
        if own is None or own.role == "child":
            raise ValueError("The user is not invited to the meeting as one who books")
        if event.invitation_of([child.id]) is None:
            raise ValueError("The child is not invited to the meeting")
        return event

    @staticmethod
    def _free_time(event: AulaEventDetail, slot_id: int, index: int) -> None:
        """Check that the time `index` of the slot `slot_id` is one the event has, with room left.

        Raises:
            ValueError: The event has no such time.
            TimeSlotTakenError: The time has no room left.
        """
        slot = event.time_slot(slot_id)
        chosen = None if slot is None else slot.time(index)
        if chosen is None:
            raise ValueError("The meeting has no such time")
        if chosen.free <= 0:
            raise TimeSlotTakenError("The time is taken")

    async def book_meeting_time(self, event_id: int, child: AulaChildProfile, slot_id: int, index: int) -> None:
        """Book the time `index` of the slot `slot_id` of the meeting `event_id` for the child, as
        Aula's portal does; sent once.

        The meeting is read first, and booked while its deadline has not passed, where the user is
        invited but not as a child, the child is invited, has no time booked, and the time has room.

        Raises:
            ValueError: Aula tells nothing of the meeting, or a rule is broken.
            TimeSlotTakenError: The time has no room left, as read, or Aula answered that it was
                taken meanwhile.
        """
        event = await self._meeting_to_change(event_id, child)
        if event.booked_time(child.id) is not None:
            raise ValueError("The child has a time booked already; move it")
        self._free_time(event, slot_id, index)
        body: Dict[str, Any] = {"eventId": event.id, "timeSlotId": slot_id, "timeSlotIndex": index, "concerningInstProfileId": child.id}
        await self._write("calendar.respondToTimeSlotEvent", body, taken=True)

    async def move_meeting_time(self, event_id: int, child: AulaChildProfile, slot_id: int, index: int) -> None:
        """Move the child's time booked in the meeting `event_id` to the time `index` of the slot
        `slot_id`, as Aula's portal does; sent once.

        The meeting is read first, and the time moved while its deadline has not passed, where the
        user is invited but not as a child, the child is invited and has a time booked, and the new
        time is another, with room.

        Raises:
            ValueError: Aula tells nothing of the meeting, or a rule is broken.
            TimeSlotTakenError: The time has no room left, as read, or Aula answered that it was
                taken meanwhile.
        """
        event = await self._meeting_to_change(event_id, child)
        booked = event.booked_time(child.id)
        if booked is None:
            raise ValueError("The child has no time booked; book one")
        if (booked[0].id, booked[1].index) == (slot_id, index):
            raise ValueError("The time is the one booked already")
        self._free_time(event, slot_id, index)
        body: Dict[str, Any] = {"eventId": event.id, "timeSlotId": slot_id, "timeSlotIndex": index, "concerningInstProfileId": child.id}
        await self._write("calendar.updateResponseToTimeSlotEvent", body, taken=True)

    async def decline_meeting(self, event_id: int, child: AulaChildProfile) -> None:
        """Decline the meeting `event_id` for the child, by its time booked, as Aula's portal's
        "decline the meeting for my child" does; sent once.

        Aula's portal warns that this declines it for all the child's guardians, takes it from
        their calendars, and that no other time can be chosen after. The meeting is read first,
        and declined while its deadline has not passed, where the user is invited but not as a
        child, and the child is invited and has a time booked.

        Raises:
            ValueError: Aula tells nothing of the meeting, or a rule is broken.
        """
        event = await self._meeting_to_change(event_id, child)
        booked = event.booked_time(child.id)
        if booked is None:
            raise ValueError("The child has no time booked to decline the meeting by")
        body: Dict[str, Any] = {
            "eventId": event.id,
            "timeSlotId": booked[0].id,
            "timeSlotIndex": booked[1].index,
            "concerningInstitutionProfileId": child.id,
        }
        await self._write("calendar.removeBlockingOrResponseToTimeSlot", body)

    async def get_daily_overviews(self, profiles: List[AulaProfile]) -> List[AulaDailyOverview]:
        """Aula's present registration of each of the profiles' children."""
        if len(profiles) == 0: return []
        children = self.flatten_children(profiles)
        child_ids_as_str_list = list(set(str(child.id) for child in children))
        api_method = "presence.getDailyOverview"
        requesturl = f"{self._apiurl}?method={api_method}&childIds[]={str.join("&childIds[]=", child_ids_as_str_list)}"
        data = await self._read(api_method, "daily overviews", lambda: self._session.get(requesturl))
        if data is None: return []
        daily_overviews = self._overviews(data)
        present = set(overview.institution_profile.id for overview in daily_overviews)
        missing = set(child.id for child in children if child.id not in present)
        if missing - self._children_without_presence:
            _LOGGER.warning("Unable to retrieve presence data from Aula for a child. Some data will be missing from sensor entities.")
        if self._children_without_presence - missing:
            _LOGGER.info("Aula gives presence data for a child again")
        self._children_without_presence = missing
        _LOGGER.debug("Fetched daily overviews: %s", len(daily_overviews))
        return daily_overviews

    async def get_message_thread_page(self, page: int) -> AulaMessageThreadPage:
        """The `page`th page of the user's message threads, counted from 0, the newest first."""
        api_method = "messaging.getThreads"
        requesturl = f"{self._apiurl}?method={api_method}&sortOn=date&orderDirection=desc&page={page}"
        data = await self._read(api_method, "message threads", lambda: self._session.get(requesturl))
        if data is None: return AulaMessageThreadPage([], False)
        threads = self._parse("message threads", AulaMessageThreadParser.parse_message_threads_response, data)
        _LOGGER.debug("Fetched message threads: %s", len(threads))
        page_data = cast(dict[str, Any], data).get("data")
        return AulaMessageThreadPage(threads, isinstance(page_data, dict) and cast(dict[str, Any], page_data).get("moreMessagesExist") is True)

    async def get_message_threads(self) -> List[AulaMessageThread]:
        """The newest page of the user's message threads."""
        return (await self.get_message_thread_page(0)).threads

    async def find_threads(
        self, thread_ids: Iterable[int], pages: int = 10, first: AulaMessageThreadPage | None = None
    ) -> Dict[int, AulaMessageThread]:
        """The threads `thread_ids` from the list of the user's threads, by id, the list read a page
        at a time from the newest, as Aula's portal does when it is scrolled, until every one is
        found, Aula has no more or `pages` were read; one not among them is left out. Nothing of a
        thread's messages is read but the newest, as the list has it. `first`, the newest page
        where it was read already, is not read again."""
        missing = set(thread_ids)
        found: Dict[int, AulaMessageThread] = {}
        for page in range(pages):
            if not missing: break
            read = first if page == 0 and first is not None else await self.get_message_thread_page(page)
            for thread in read.threads:
                if thread.id in missing:
                    missing.discard(thread.id)
                    found[thread.id] = thread
            if not read.more: break
        return found

    async def find_thread(self, thread_id: int, pages: int = 10) -> AulaMessageThread | None:
        """The thread `thread_id` from the list of the user's threads, as `find_threads` finds it;
        None where it is not among them."""
        return (await self.find_threads([thread_id], pages)).get(thread_id)

    async def get_messages(self, thread: AulaMessageThread) -> List[AulaMessage]:
        """The newest page of the messages of `thread`.

        Raises:
            PermissionError: The thread is sensitive, to be read in Aula only, or not the user's.
            AulaApiError: Aula answered with an error.
        """
        if thread.sensitive: raise PermissionError("Use Aula to read this message.")
        api_method = "messaging.getMessagesForThread"
        requesturl = f"{self._apiurl}?method={api_method}&threadId={thread.id}&page=0"
        data = await self._read(api_method, "messages of a thread", lambda: self._session.get(requesturl))
        if data is None: return []
        messages = self._parse("messages", AulaMessageThreadParser.parse_messages_response, data)
        _LOGGER.debug("Fetched messages: %s", len(messages))
        return messages

    async def get_notifications(self, profiles: List[AulaChildProfile]) -> List[AulaNotification]:
        """The user's notifications about the children, each read into the model of its kind."""
        if len(profiles) == 0: return []
        child_ids_as_str_list = list(set(str(child.id) for child in profiles))
        institution_profile_codes = list(set(child.institution_code for child in profiles))
        api_method = "notifications.getNotificationsForActiveProfile"
        headers = self._get_aula_header()
        requesturl = f"{self._get_aula_api()}?method={api_method}&activeChildrenIds[]={str.join("&activeChildrenIds[]=",child_ids_as_str_list)}&activeInstitutionCodes[]={str.join("&activeInstitutionCodes[]=",institution_profile_codes)}"
        data = await self._read(api_method, "notifications", lambda: self._session.get(requesturl, headers=headers))
        if data is None: return []
        notifications = self._parse("notifications", AulaNotificationParser.parse_notification_response, data)
        self._notifications = list(notifications)
        for item in cast(list[dict[str, Any]], data.get("data") or []):
            name = _area_name(item.get("notificationArea"))
            if name is not None:
                self._note(AnomalyKind.UNKNOWN_NOTIFICATION_AREA, name)
        _LOGGER.debug("Fetched notifications: %s", len(notifications))
        return notifications

    def _json_headers(self) -> Dict[str, str]:
        """The headers of a request with a JSON body, with the CSRF token Aula wants with every POST."""
        headers: Dict[str, str] = {"content-type": "application/json"}
        csrf_token = self._get_csrf_token()
        if csrf_token:
            headers["csrfp-token"] = csrf_token
        return headers

    async def _get[T](self, api_method: str, what: str, query: str, parser: Callable[[Any], T], empty: T) -> T:
        """Aula's answer to GET `api_method` with `query` read by `parser`; `empty` where it answered with no content.

        Raises:
            AulaCredentialError, PermissionError, AulaApiError: Aula refused the request.
            ParseError: The answer could not be read.
        """
        url = f"{self._apiurl}?method={api_method}{query}"
        data = await self._read(api_method, what, lambda: self._session.get(url))
        if data is None: return empty
        return self._parse(what, parser, data)

    async def _write(self, api_method: str, body: Dict[str, Any], taken: bool = False) -> Any:
        """POST `body` to `api_method`, once; the `data` Aula answered with, None where none.

        A write is never sent again after a failure of the network or of Aula's server, as Aula
        may have done it; only once more where Aula refused the access token, once it is renewed.
        It is not recorded, as it may hold what the user wrote.

        Raises:
            AulaCredentialError, PermissionError, AulaApiError: Aula refused it.
            TimeSlotTakenError: `taken` is true and Aula refused it with its code 409, that what
                it books is taken.
            WriteUnconfirmedError: It went out, and no answer came, or one telling Aula failed on
                its own side; it may or may not have been done.
            ConnectionError: The access token could not be renewed, or Aula refused it once
                renewed.
            aiohttp.ClientConnectorError, aiohttp.ConnectionTimeoutError: Aula could not be
                reached; nothing went out.
        """
        url = f"{self._apiurl}?method={api_method}"

        async def send() -> HttpResponse:
            try:
                return await self._session.post(url, json=body, headers=self._json_headers(), record=False)
            except (aiohttp.ClientConnectorError, aiohttp.ConnectionTimeoutError):
                raise
            except (aiohttp.ClientError, TimeoutError) as error:
                raise WriteUnconfirmedError(f"No answer came to {api_method}: {type(error).__name__}") from None

        response = await self._retry_on_401(await send(), send)
        _LOGGER.debug("%s: HTTP %s", api_method, response.status_code)
        if response.status_code >= HTTPStatus.INTERNAL_SERVER_ERROR:
            try:
                self._raise_error(response)
            except AulaApiError as error:
                raise WriteUnconfirmedError(str(error)) from None
        self._raise_error(response, TimeSlotTakenError if taken else None)
        try:
            answer: Any = response.json()
        except ValueError:
            return None
        return cast(Dict[str, Any], answer).get("data") if isinstance(answer, dict) else None

    @property
    def notifications(self) -> List[AulaNotification]:
        """The notifications Aula last answered with, but those deleted since."""
        return list(self._notifications)

    async def delete_notifications(self, notifications: Sequence[AulaNotification]) -> List[AulaNotification]:
        """Tell Aula the user has seen what `notifications` are about, as Aula's portal does when
        a post or a picture is shown: Aula deletes them, and what they were about is no longer new.

        Each is deleted with its twin, the same notification shown the other way, found among
        `notifications` and those Aula last answered with by the first two ':'-separated parts of
        its id, as Aula's portal finds it.

        Returns:
            The notifications deleted, each once.

        Raises:
            ValueError: No notification is given.
        """
        if not notifications:
            raise ValueError("No notification is given")
        keys = {item.twin_key for item in notifications}
        return await self._delete([item for item in [*notifications, *self._notifications] if item.twin_key in keys])

    async def _delete(self, notifications: Iterable[AulaNotification]) -> List[AulaNotification]:
        """Delete exactly `notifications` in Aula, each once, and leave them out of those last read."""
        chosen = {(item.notification_id, item.institution_profile_id): item for item in notifications}
        body = {
            "notifications": [
                {"notificationId": notification_id, "institutionProfileId": profile_id}
                for notification_id, profile_id in chosen
            ]
        }
        await self._write("Notifications.deleteNotifications", body)
        self._forget(chosen.values())
        return list(chosen.values())

    async def mark_album_opened(self, album_id: int, notifications: Sequence[AulaNotification] | None = None) -> List[AulaNotification]:
        """Delete what Aula's portal deletes when the album `album_id` is opened: its notifications
        that it was shared or had pictures added, shown either way, and no others.

        They are looked for among `notifications`, or those Aula last answered with.

        Returns:
            The notifications deleted; none, and nothing sent, where none is found.
        """
        found = opened_album(self._notifications if notifications is None else notifications, album_id)
        return await self._delete(found) if found else []

    async def mark_media_shown(self, media_ids: Iterable[int], notifications: Sequence[AulaNotification] | None = None) -> List[AulaNotification]:
        """Delete what Aula's portal deletes when the pictures and videos `media_ids` are shown:
        the badges of those new and of those the user is tagged in, and no others: not their alerts.

        They are looked for among `notifications`, or those Aula last answered with.

        Returns:
            The notifications deleted; none, and nothing sent, where none is found.
        """
        found = shown_media(self._notifications if notifications is None else notifications, media_ids)
        return await self._delete(found) if found else []

    async def clear_notifications(self, modules: Sequence[NotificationModule]) -> None:
        """Delete the user's badge notifications of `modules`, parts of Aula, as Aula's portal
        does when told to clear them ("clear notifications from"); sent once, never again.

        Aula deletes the badges of the areas Aula's portal counts under each part: messages,
        calendar, posts and file scanning under overview, gallery, documents and presence. They
        are left out of the notifications last read.

        Raises:
            ValueError: No part, or one Aula's portal does not clear, is given.
        """
        chosen = list(dict.fromkeys(modules))
        if not chosen:
            raise ValueError("No part of Aula is given")
        known = {str(module) for module in NotificationModule}
        if any(module not in known for module in chosen):
            raise ValueError("A part of Aula is given whose notifications Aula's portal does not clear")
        await self._write("notifications.deleteBadgeNotificationByModule", {"notificationAreas": [str(module) for module in chosen]})
        areas = {area for module in chosen for area in MODULE_AREAS[NotificationModule(module)]}
        self._forget(item for item in self._notifications if item.area in areas and item.notification_type == NotificationType.BADGE)

    def _forget(self, gone: Iterable[AulaNotification]) -> None:
        """Leave out of the notifications last answered those deleted."""
        keys = {(item.notification_id, item.institution_profile_id) for item in gone}
        self._notifications = [item for item in self._notifications if (item.notification_id, item.institution_profile_id) not in keys]

    @staticmethod
    def _child_ids(children: Iterable[AulaChildProfile], name: str = "childIds[]") -> str:
        """The children's institution profile ids as a query's parameters, each once."""
        return "".join(f"&{name}={child_id}" for child_id in dict.fromkeys(child.id for child in children))

    async def sso_login_forms(self) -> List[tuple[str, str, str, Dict[str, str]]]:
        """Each widget that logs in to a service of its own: its id, supplier, address, and the fields Aula's portal posts there on a desktop.

        The user's context is read anew, as the portal has it, and a new widget token fetched for
        each. The fields hold the token: they are a credential, never to be logged. A widget
        whose token could not be fetched is left out; none where Aula tells nothing of the context.
        """
        url = f"{self._apiurl}?method=profiles.getProfileContext&portalrole=guardian"
        response: AulaGetProfileContextResponse | None = await self._read("profiles.getProfileContext", "profile context", lambda: self._session.get(url))
        if response is None:
            return []
        data = response["data"]
        widgets = [configuration["widget"] for configuration in data["pageConfiguration"]["widgetConfigurations"]]
        institutions = data.get("institutions") or []
        week = now().isocalendar()
        forms: List[tuple[str, str, str, Dict[str, str]]] = []
        for widget in widgets:
            widget_id, address = str(widget.get("widgetId") or ""), str(widget.get("url") or "")
            if widget.get("type") != "sso" or not address.startswith(("https://", "http://")):
                continue
            try:
                token = await self._refresh_token(widget_id, force=True)
            except AulaApiError:
                continue
            fields = {
                "sessionUUID": data["userId"],
                "isMobileApp": "false",
                "aulaToken": "" if token is None else token.bearer_token.removeprefix("Bearer "),
                "assuranceLevel": "3" if data.get("isSteppedUp") else "2",
                "userProfile": str((data.get("institutionProfile") or {}).get("role") or ""),
                "childFilter": ",".join(dict.fromkeys(child["userId"] for institution in institutions for child in institution.get("children") or [])),
                "institutionFilter": ",".join(dict.fromkeys(str(institution.get("institutionCode") or "") for institution in institutions)),
                "group": "",
                "currentWeekNumber": f"{week.year}-W{week.week}",
            }
            forms.append((widget_id, str(widget.get("widgetSupplier") or ""), address, fields))
        return forms

    async def get_presence_configurations(self, children: List[AulaChildProfile]) -> List[AulaPresenceConfiguration]:
        """What the children's guardian may see and do in the presence module, for each child Aula tells it of."""
        if not children: return []
        return await self._get(
            "presence.getPresenceConfigurationByChildIds", "presence configurations", self._child_ids(children),
            AulaPresenceParser.parse_response, [],
        )

    async def get_sick_report_route(self, child: AulaChildProfile) -> AulaSickReportRoute:
        """Where the child is reported sick.

        In Aula's presence module where the guardian's dashboard may change the part `report_sick`;
        else through IST's Tabulex, where the login has its widget; else nowhere known.
        """
        return sick_route_of(await self.get_presence_configurations([child]), child, self.has_tabulex())

    def has_tabulex(self) -> bool:
        """Whether the login has IST's widget into Tabulex."""
        widgets = [] if self._login_result is None else self._login_result.widgets
        return any(self.is_tabulex(widget.widget_supplier, widget.url) for widget in widgets)

    @staticmethod
    def is_tabulex(supplier: str | None, url: str | None) -> bool:
        """Whether a widget of `supplier` at `url` is IST's way into Tabulex."""
        return (supplier or "").casefold() == "ist" and "tabulexaulalogin" in (url or "").casefold()

    async def report_sick(self, child: AulaChildProfile) -> None:
        """Report the child sick today, where its route is Aula's presence module.

        Raises:
            SickReportRouteNotSupportedError: The child is reported sick through Tabulex.
            NoSickReportRouteError: No way is known to report the child sick.
        """
        await self._update_sick_status(child, AulaPresenceStatus.SICK)

    async def undo_sick(self, child: AulaChildProfile) -> None:
        """Take back today's report that the child is sick, where its route is Aula's presence module.

        Raises:
            ValueError: Aula does not tell the child as sick today.
            SickReportRouteNotSupportedError: The child is reported sick through Tabulex.
            NoSickReportRouteError: No way is known to report the child sick.
        """
        overview = await self.get_child_overview(child)
        if overview is None or overview.status != AulaPresenceStatus.SICK:
            raise ValueError("The child is not reported sick today")
        await self._update_sick_status(child, AulaPresenceStatus.NOT_PRESENT)

    async def get_child_overview(self, child: AulaChildProfile) -> AulaDailyOverview | None:
        """Aula's present registration of the child; None where Aula tells none."""
        api_method = "presence.getDailyOverview"
        url = f"{self._apiurl}?method={api_method}{self._child_ids([child])}"
        data = await self._read(api_method, "daily overviews", lambda: self._session.get(url))
        overviews = [] if data is None else self._overviews(data)
        return next((overview for overview in overviews if overview.institution_profile.id == child.id), None)

    async def _update_sick_status(self, child: AulaChildProfile, status: AulaPresenceStatus) -> None:
        route = await self.get_sick_report_route(child)
        if route is AulaSickReportRoute.TABULEX:
            raise SickReportRouteNotSupportedError("IST Tabulex")
        if route is AulaSickReportRoute.NONE:
            raise NoSickReportRouteError("No way is known to report the child sick")
        await self._write("presence.updateStatusByInstitutionProfileIds", {"institutionProfileIds": [child.id], "status": int(status)})

    async def get_posts(self, profiles: List[AulaProfile], limit: int = 20) -> AulaPosts:
        """The newest posts of the news feed, `limit` of them, for the guardian and the children.

        Reading them moves Aula's date of when the guardian last saw the feed to now; the posts
        stay unread, and their notifications stay.
        """
        ids = dict.fromkeys(
            [own.id for profile in profiles for own in profile.institution_profiles]
            + [child.id for profile in profiles for child in profile.children]
        )
        query = f"&parent=profile&index=0&limit={limit}" + "".join(f"&institutionProfileIds[]={i}" for i in ids)
        return await self._get("posts.getAllPosts", "posts", query, AulaPostParser.parse_posts_response, AulaPosts([], None, False))

    async def get_post(self, post_id: int) -> AulaPost | None:
        """The post `post_id` alone, as Aula's portal reads one opened; None where Aula answered with none."""
        return await self._get("posts.getById", "post", f"&id={post_id}", AulaPostParser.parse_post_response, None)

    async def get_media(self, media_id: int) -> AulaMedia | None:
        """The picture or video `media_id` alone; None where Aula answered with none, or has deleted it."""
        return await self._get("gallery.getMediaById", "picture", f"&id={media_id}", AulaGalleryParser.parse_media_by_id_response, None)

    @staticmethod
    def _gallery_profiles(profiles: List[AulaProfile]) -> str:
        """The children's institution profile ids, as the gallery's filter a guardian sends in Aula's portal."""
        ids = dict.fromkeys(child.id for profile in profiles for child in profile.children)
        return "".join(f"&filterInstProfileIds[]={i}" for i in ids)

    async def get_albums(self, profiles: List[AulaProfile], limit: int = 20) -> List[AulaAlbum]:
        """The albums of the gallery shared with the children, those with the newest pictures first, `limit` of them."""
        query = f"&index=0&limit={limit}&sortOn=mediaCreatedAt&orderDirection=desc&filterBy=all" + self._gallery_profiles(profiles)
        return await self._get("gallery.getAlbums", "albums", query, AulaGalleryParser.parse_albums_response, [])

    async def get_album_media(
        self, profiles: List[AulaProfile], album_id: int, index: int = 0, limit: int = 60
    ) -> AulaAlbumMedia:
        """An album's pictures and videos, the newest first, `limit` of them from the `index`th."""
        query = (
            f"&albumId={album_id}&index={index}&limit={limit}&sortOn=uploadedAt&orderDirection=desc&filterBy=all"
            + self._gallery_profiles(profiles)
        )
        return await self._get(
            "gallery.getMedia", "album", query, AulaGalleryParser.parse_media_response, AulaAlbumMedia(None, [], 0)
        )

    async def get_groups(self, children: List[AulaChildProfile]) -> Dict[int, List[AulaGroup]]:
        """The groups each child is in, such as its class, by the child's id, as Aula's portal
        lists them for its contact lists."""
        if not children: return {}
        # Aula's portal names the institutions only for an employee.
        query = "".join(f"&childInstitutionProfileIds[]={child.id}" for child in children)
        found = await self._get("groups.getGroupsByContext", "groups", query, AulaContactParser.parse_groups_response, {})
        return {child.id: found.get(child.profile_id, found.get(child.id, [])) for child in children}

    async def get_contacts(self, group_id: int, role: str = "guardian", pages: int = CONTACT_PAGES) -> List[AulaContact]:
        """The people with `role` of a group's contact list, by name, read a page of
        CONTACT_PAGE at a time as Aula's portal does, at most `pages` pages.

        Raises:
            ValueError: `role` is none of "guardian", "child" and "employee".
        """
        if role not in ("guardian", "child", "employee"):
            raise ValueError(f"No contact list of {role!r}")
        found: List[AulaContact] = []
        for page in range(1, pages + 1):
            query = f"&groupId={group_id}&filter={role}&field=name&page={page}&order=asc"
            batch = await self._get("profiles.getContactlist", "contacts", query, AulaContactParser.parse_contacts_response, [])
            found += batch
            if len(batch) < CONTACT_PAGE: break
        return found

    @staticmethod
    def _institution_codes(children: Iterable[AulaChildProfile]) -> str:
        """The children's institutions' codes as a query's parameters, each once."""
        return "".join(f"&institutionCodes[]={code}" for code in dict.fromkeys(child.institution_code for child in children))

    async def get_closed_days(self, children: List[AulaChildProfile]) -> List[AulaClosedDay]:
        """The days the children's institutions are closed, such as holidays."""
        if not children: return []
        return await self._get(
            "presence.getClosedDays", "closed days", self._institution_codes(children),
            AulaPostParser.parse_closed_days_response, [],
        )

    async def get_opening_hours(self, children: List[AulaChildProfile], start: date, end: date) -> List[AulaOpeningDay]:
        """The children's institutions' hours from `start` to `end`, day by day."""
        if not children: return []
        query = f"{self._institution_codes(children)}&startDate={start.isoformat()}&endDate={end.isoformat()}"
        return await self._get(
            "presence.getOpeningHoursByInstitutionCodes", "opening hours", query,
            AulaPostParser.parse_opening_hours_response, [],
        )

    async def get_vacations(self, children: List[AulaChildProfile]) -> List[AulaVacation]:
        """The vacations and time off registered for the children."""
        if not children: return []
        return await self._get(
            "presence.getVacationAnnouncementsByChildren", "vacations", self._child_ids(children),
            AulaVacationParser.parse_vacations_response, [],
        )

    async def add_vacation(self, children: List[AulaChildProfile], start: date, end: date, comment: str = "") -> None:
        """Register a vacation or time off for the children, from `start` to `end`, both included.

        The rules are those of Aula's portal: the start is today or later, in the institution's
        time zone; the end is not before the start, and at most a year after it; the comment is
        at most VACATION_COMMENT_MAX_LENGTH characters.

        Raises:
            ValueError: No child is given, or a rule is broken.
        """
        if not children:
            raise ValueError("No child is given")
        today = now().date()
        if start < today:
            raise ValueError(f"The vacation starts before today, {today.isoformat()}")
        if end < start:
            raise ValueError("The vacation ends before it starts")
        if end > _one_year_after(start):
            raise ValueError("The vacation ends more than a year after it starts")
        if len(comment) > VACATION_COMMENT_MAX_LENGTH:
            raise ValueError(f"The comment is longer than {VACATION_COMMENT_MAX_LENGTH} characters")
        body: Dict[str, Any] = {
            "childIds": list(dict.fromkeys(child.id for child in children)),
            "intervals": [{"startDate": start.isoformat(), "endDate": end.isoformat()}],
            "comment": comment,
        }
        await self._write("calendar.addVacation", body)

    async def delete_vacation(self, vacation_id: int) -> None:
        """Delete the vacation `vacation_id` of one of the login's children.

        Raises:
            ValueError: No vacation of the login's children has the id, or it cannot be changed.
        """
        children = [] if self._login_result is None else self.flatten_children(self._login_result.profiles)
        found = [vacation for vacation in await self.get_vacations(children) if vacation.id == vacation_id]
        if not found:
            raise ValueError("No vacation of the children has the id")
        if not all(vacation.is_editable for vacation in found):
            raise ValueError("The vacation cannot be changed")
        await self._write("calendar.deleteEvent", {"id": vacation_id})

    async def get_vacation_requests(self, children: List[AulaChildProfile]) -> List[AulaVacationRequest]:
        """The institutions' requests to say whether the children come, answered or not."""
        if not children: return []
        return await self._get(
            "presence.getVacationRegistrationsByChildren", "vacation requests", self._child_ids(children),
            AulaVacationParser.parse_requests_response, [],
        )

    async def get_vacation_request(self, response_id: int) -> AulaVacationRequestDetail | None:
        """The vacation request `response_id` with its answer as it stands; None where Aula answered with no content."""
        parser: Callable[[Any], AulaVacationRequestDetail | None] = AulaVacationParser.parse_request_response
        return await self._get(
            "presence.getVacationRegistrationResponse", "vacation request", f"&vacationRegistrationResponseId={response_id}",
            parser, None,
        )

    async def answer_vacation_request(self, response_id: int, days: Sequence[AulaVacationDay], comment: str = "") -> None:
        """Answer the vacation request `response_id`: for each of `days`, whether the child comes.

        A day is a weekday of the request's period, today or later, and answered once. A day the
        child comes on has its entry and exit times where the request asks for them, the entry
        first; other times are not sent. The request is read first, and answered while its
        deadline has not passed; an answer given already is replaced.

        Raises:
            ValueError: Aula tells nothing of the request, its deadline has passed, or a day
                breaks a rule.
        """
        request = await self.get_vacation_request(response_id)
        if request is None:
            raise ValueError("Aula tells nothing of the vacation request")
        today = now().date()
        if request.response_deadline is not None and request.response_deadline < today:
            raise ValueError("The deadline of the vacation request has passed")
        if not days:
            raise ValueError("No day is answered")
        answered: Dict[date, Dict[str, Any]] = {}
        for day in days:
            if day.day in answered:
                raise ValueError(f"{day.day.isoformat()} is answered twice")
            if not request.start_date <= day.day <= request.end_date:
                raise ValueError(f"{day.day.isoformat()} is not in the request's period")
            if day.day.weekday() >= 5:
                raise ValueError(f"{day.day.isoformat()} is no weekday")
            if day.day < today:
                raise ValueError(f"{day.day.isoformat()} has passed")
            if day.is_coming is None:
                raise ValueError(f"{day.day.isoformat()} is not answered")
            entry, leave = "", ""
            if day.sends_times(request):
                if day.entry_time is None or day.exit_time is None:
                    raise ValueError(f"{day.day.isoformat()} needs its entry and exit times")
                if day.entry_time >= day.exit_time:
                    raise ValueError(f"{day.day.isoformat()} has its entry time after its exit time")
                entry, leave = _clock(day.entry_time), _clock(day.exit_time)
            answered[day.day] = {"date": day.day.isoformat(), "isComing": day.is_coming, "entryTime": entry, "exitTime": leave}
        body: Dict[str, Any] = {
            "vacationRegistrationResponseId": request.response_id,
            "childId": request.child_id,
            "days": [answered[day] for day in sorted(answered)],
            "comment": comment,
        }
        await self._write("calendar.respondToVacationRegistrationRequest", body)

    async def get_presence_plans(self, children: List[AulaChildProfile], start: date, end: date) -> List[AulaPresencePlan]:
        """The children's planned days from `start` to `end`, both included, read a week at a time,
        Monday to Sunday, as Aula's portal reads them.

        Raises:
            ValueError: `end` is before `start`.
        """
        if end < start:
            raise ValueError("The period ends before it starts")
        if not children: return []
        ids = self._child_ids(children, "filterInstitutionProfileIds[]")
        plans: List[AulaPresencePlan] = []
        monday = start - timedelta(days=start.weekday())
        while monday <= end:
            query = f"{ids}&fromDate={monday.isoformat()}&toDate={(monday + timedelta(days=6)).isoformat()}"
            plans += await self._get("presence.getPresenceTemplates", "presence plans", query, AulaPresencePlanParser.parse_plans_response, [])
            monday += timedelta(days=7)
        return [plan for plan in plans if start <= plan.day <= end]

    async def get_presence_plan_overlap(
        self, child: AulaChildProfile, day: date, repeat_pattern: AulaRepeatPattern, repeat_to: date | None = None
    ) -> AulaPresencePlanOverlap | None:
        """The period of the child's plans saved before that a plan from `day`, repeating by
        `repeat_pattern` until `repeat_to`, would overlap; None where it overlaps none."""
        query = f"&startDate={day.isoformat()}"
        if repeat_to is not None:
            query += f"&endDate={repeat_to.isoformat()}"
        query += f"&institutionProfileId={child.id}&repeatPattern={repeat_pattern}"
        parser: Callable[[Any], AulaPresencePlanOverlap | None] = AulaPresencePlanParser.parse_overlap_response
        return await self._get("presence.getOverlappingPresenceTemplates", "overlapping presence plans", query, parser, None)

    async def save_presence_plan(self, child: AulaChildProfile, change: AulaPresencePlanChange) -> None:
        """Save the child's plan for `change.day`, and from it on where it repeats, with the body
        Aula's portal sends; sent once.

        The rules are those of Aula's portal, the child's presence configuration read for them:
        the user has custody of the child, where Aula tells it; the day is a weekday, today or
        later in the institution's time zone, and at most a year ahead; a repeat ends on the day or
        later; the way home is one the child is offered, with who fetches it or the child it goes
        home with, and the interval of one that decides itself in order and not before it comes;
        the entry time is given where the guardian may change it, and the exit time where they may
        change it and the way home has one, the entry first; the comments are at most
        PLAN_COMMENT_MAX_LENGTH characters; a spare time activity is given only where the child has
        it, its start first. A time the guardian may not change is sent as none, and with no way
        home, no time is sent. The institution's opening hours and closed days, and the child's
        vacations, are not checked.

        Raises:
            ValueError: Aula tells nothing of the child's presence configuration, or a rule is broken.
        """
        today = now().date()
        if child.has_custody_or_extended_access is False:
            raise ValueError("The user has no custody of the child")
        if change.day.weekday() >= 5:
            raise ValueError(f"{change.day.isoformat()} is no weekday")
        if change.day < today:
            raise ValueError(f"{change.day.isoformat()} has passed")
        if change.day > _one_year_after(today):
            raise ValueError(f"{change.day.isoformat()} is more than a year ahead")
        if change.repeat_to is not None and change.repeat_to < change.day:
            raise ValueError("The repeat ends before the day")
        spare = change.spare_time_activity
        for comment in (change.comment, None if spare is None else spare.comment):
            if comment is not None and len(comment) > PLAN_COMMENT_MAX_LENGTH:
                raise ValueError(f"A comment is longer than {PLAN_COMMENT_MAX_LENGTH} characters")
        configuration = next((found for found in await self.get_presence_configurations([child]) if found.child_id == child.id), None)
        if configuration is None:
            raise ValueError("Aula tells nothing of how the child comes and goes")
        kind = change.activity_type
        if kind is not None and kind not in configuration.activity_types():
            raise ValueError(f"The child is not offered {kind.name}")
        entry = change.entry_time if configuration.editable(AulaPresenceModuleType.DROP_OFF_TIME) else None
        leave = change.exit_time if configuration.editable(AulaPresenceModuleType.PICKUP_TIMES) else None
        if configuration.editable(AulaPresenceModuleType.DROP_OFF_TIME) and entry is None:
            raise ValueError("The plan needs its entry time")
        if kind in (AulaPresenceActivityType.PICKED_UP_BY, AulaPresenceActivityType.GO_HOME_WITH) and not (change.exit_with or "").strip():
            raise ValueError("The plan needs who fetches the child, or whom it goes home with")
        activity: Dict[str, Any] = {}
        if kind is AulaPresenceActivityType.SELF_DECIDER:
            first, last = change.self_decider_start, change.self_decider_end
            if first is None or last is None:
                raise ValueError("The plan needs the interval the child goes within")
            if last <= first:
                raise ValueError("The interval ends before it starts")
            if entry is not None and entry > first:
                raise ValueError("The child comes after the interval starts")
            activity = {
                "activityType": int(kind),
                "selfDecider": {"entryTime": self._clock_or_none(change.entry_sent(configuration)), "exitStartTime": _clock(first), "exitEndTime": _clock(last)},
            }
        elif kind is not None:
            if configuration.editable(AulaPresenceModuleType.PICKUP_TIMES) and leave is None:
                raise ValueError("The plan needs its exit time")
            if entry is not None and leave is not None and entry >= leave:
                raise ValueError("The entry time is not before the exit time")
            times: Dict[str, Any] = {
                "entryTime": self._clock_or_none(change.entry_sent(configuration)),
                "exitTime": self._clock_or_none(change.exit_sent(configuration)),
            }
            key = {
                AulaPresenceActivityType.PICKED_UP_BY: "pickup",
                AulaPresenceActivityType.SEND_HOME: "sendHome",
                AulaPresenceActivityType.GO_HOME_WITH: "goHomeWith",
            }[kind]
            if kind is not AulaPresenceActivityType.SEND_HOME:
                times["exitWith"] = change.exit_with
            activity = {"activityType": int(kind), key: times}
        body: Dict[str, Any] = {
            "institutionProfileId": child.id,
            "byDate": change.day.isoformat(),
            "presenceActivity": activity,
            "comment": change.comment,
            "repeatPattern": str(change.repeat_pattern),
            "expiresAt": None if change.repeat_to is None else change.repeat_to.isoformat(),
        }
        if spare is not None:
            if not configuration.editable(AulaPresenceModuleType.SPARE_TIME_ACTIVITY):
                raise ValueError("The child has no spare time activity to plan")
            if spare.start_time is None or spare.end_time is None or spare.end_time <= spare.start_time:
                raise ValueError("The spare time activity needs its start before its end")
            body["spareTimeActivity"] = {"startDate": _clock(spare.start_time), "endDate": _clock(spare.end_time), "comment": spare.comment or ""}
        await self._write("presence.updatePresenceTemplate", body)

    @staticmethod
    def _clock_or_none(value: time | None) -> str | None:
        """A time of day as Aula takes it, None for none."""
        return None if value is None else _clock(value)

    async def delete_presence_plan_repeat(self, child: AulaChildProfile, plan_id: int, day: date) -> None:
        """Delete the child's repeating plan `plan_id` from `day` on, as Aula's portal's "remove this repeat" does; sent once.

        The child's plans that day are read first.

        Raises:
            ValueError: The user has no custody of the child, the day has passed, or the child's
                plan that day is not a repeating plan of the id.
        """
        if child.has_custody_or_extended_access is False:
            raise ValueError("The user has no custody of the child")
        if day < now().date():
            raise ValueError(f"{day.isoformat()} has passed")
        found = [plan for plan in await self.get_presence_plans([child], day, day) if plan.id == plan_id and plan.child_id == child.id]
        if not found:
            raise ValueError("No plan of the child that day has the id")
        if not found[0].repeats:
            raise ValueError("The plan does not repeat")
        await self._write("presence.deleteRepeatingPresenceTemplate", {"presentTemplateId": plan_id, "deleteFromDay": day.isoformat()})

    async def get_pickup_responsibles(self, children: List[AulaChildProfile]) -> List[AulaPickupResponsibles]:
        """Who may fetch each child Aula tells of: the people it relates to the child, and the names saved."""
        if not children: return []
        return await self._get(
            "presence.getPickupResponsibles", "pickup responsibles", self._child_ids(children, "uniStudentIds[]"),
            AulaPresencePlanParser.parse_pickup_responsibles_response, [],
        )

    async def add_pickup_name(self, children: List[AulaChildProfile], name: str) -> None:
        """Save `name` as one who may fetch the children, as Aula's portal does; sent once.

        Raises:
            ValueError: No child is given, the user has no custody of one, or the name is shorter
                than PICKUP_NAME_MIN_LENGTH characters without the spaces around it, or longer
                than PICKUP_NAME_MAX_LENGTH.
        """
        if not children:
            raise ValueError("No child is given")
        if any(child.has_custody_or_extended_access is False for child in children):
            raise ValueError("The user has no custody of a child")
        if len(name.strip()) < PICKUP_NAME_MIN_LENGTH:
            raise ValueError(f"The name is shorter than {PICKUP_NAME_MIN_LENGTH} characters")
        if len(name) > PICKUP_NAME_MAX_LENGTH:
            raise ValueError(f"The name is longer than {PICKUP_NAME_MAX_LENGTH} characters")
        await self._write("presence.savePickupNames", {"uniStudentIds": list(dict.fromkeys(child.id for child in children)), "pickupName": name})

    async def delete_pickup_suggestion(self, suggestion_id: int) -> None:
        """Delete the name `suggestion_id` saved as one who may fetch one of the login's children; sent once.

        Raises:
            ValueError: No name saved for the login's children has the id, or the user has no
                custody of its child.
        """
        children = [] if self._login_result is None else self.flatten_children(self._login_result.profiles)
        found = [
            suggestion.child_id
            for responsibles in await self.get_pickup_responsibles(children)
            for suggestion in responsibles.suggestions
            if suggestion.id == suggestion_id
        ]
        if not found:
            raise ValueError("No name saved for the children has the id")
        if any(child.id in found and child.has_custody_or_extended_access is False for child in children):
            raise ValueError("The user has no custody of the child")
        await self._write("presence.deletePickupResponsible", {"presencePickupSuggestionId": suggestion_id})

    async def get_go_home_with(self, child: AulaChildProfile) -> List[AulaGoHomeWithChild]:
        """The children the child may go home with, as Aula's portal lists them to choose from."""
        return await self._get(
            "presence.getGoHomeWithList", "go home with", f"&institutionProfileId={child.id}",
            AulaPresencePlanParser.parse_go_home_with_response, [],
        )

    async def threads_about(
        self, child: AulaChildProfile, wanted: Iterable[int] = (), pages: int = 10
    ) -> List[AulaMessageThread]:
        """The threads of the newest page that are about the child, in Aula's order, then those of
        `wanted` about the child that are not among them, as `find_threads` finds them within
        `pages`, the newest page read once."""
        first = await self.get_message_thread_page(0)

        def regards(thread: AulaMessageThread) -> bool:
            return any(regarding.profile_id == child.profile_id for regarding in thread.regarding_children)

        about = list(filter(regards, first.threads))
        missing = set(wanted) - {thread.id for thread in about}
        if missing:
            about += filter(regards, (await self.find_threads(missing, pages, first)).values())
        return about

    async def reply(self, thread_id: int, text: str) -> str | None:
        """Send `text` to everyone still in the thread `thread_id`, from the user's own inbox; the
        id of the message sent, None where Aula does not tell it.

        The text is plain: it is sent as HTML, a paragraph for each run of lines between blank
        lines. The thread is not marked read.

        Raises:
            ValueError: The text is empty, or longer than MESSAGE_MAX_LENGTH characters.
        """
        body: Dict[str, Any] = {
            "threadId": thread_id,
            "message": {"text": _message_html(text), "attachmentIds": []},
            "commonInboxId": None,
            "otpInboxId": None,
        }
        data = await self._write("messaging.reply", body)
        sent: Any = cast(List[Any], data)[0] if isinstance(data, list) and data else None
        message_id: Any = cast(Dict[str, Any], sent).get("id") if isinstance(sent, dict) else None
        return message_id if isinstance(message_id, str) and message_id else None

    async def mark_read_to(self, thread_id: int, message_id: str) -> None:
        """Tell Aula the user has read the thread `thread_id` to the message `message_id`, as
        showing the thread in Aula's portal does."""
        body: Dict[str, Any] = {"threadId": thread_id, "messageId": message_id, "commonInboxId": None, "otpInboxId": None}
        await self._write("messaging.setLastReadMessage", body)

    async def mark_thread_unread(self, thread: AulaMessageThread) -> bool:
        """Tell Aula the user has not read `thread`, as "mark as unread" in Aula's portal does;
        whether it was sent, which it is not for a thread Aula told no subscription of.

        Raises:
            PermissionError: The thread is sensitive, to be read in Aula only.
        """
        if thread.sensitive: raise PermissionError("Use Aula to read this message.")
        if thread.subscription_id is None: return False
        await self._write("messaging.updateSubscriptionStatus", {"subscriptionIds": [thread.subscription_id], "status": "Unread"})
        return True

    async def mark_thread_read(self, thread: AulaMessageThread) -> str | None:
        """Tell Aula the user has read `thread` to its newest message, as opening it in Aula's
        portal does; that message's id, or None where the newest page has none to read and
        nothing is sent.

        Raises:
            PermissionError: The thread is sensitive, to be read in Aula only.
        """
        readable = {AulaMessageType.MESSAGE, AulaMessageType.MESSAGE_EDITED, AulaMessageType.MESSAGE_DELETED, AulaMessageType.AUTO_REPLY}
        newest = next((message for message in await self.get_messages(thread) if message.message_type in readable), None)
        if newest is None: return None
        await self.mark_read_to(thread.id, newest.id)
        return newest.id

    async def get_profile_picture(self, child: AulaChildProfile) -> AulaProfilePicture | None:
        """The child's profile picture as Aula tells it now; None where it has none.

        Aula's address of a picture expires within about an hour, so it is read anew each time.
        """
        profiles = await self._get("profiles.getProfilesByLogin", "profiles", "", AulaProfileParser.parse_profiles_response, [])
        return next((found.profile_picture for found in self.flatten_children(profiles) if found.id == child.id), None)

    async def _widget_send(self, call: _WidgetCall, send: Callable[[AulaToken | None], Awaitable[HttpResponse]]) -> HttpResponse | None:
        """A widget's answer, sent once more after recovering the widget token where it refused it, the first time in a read.

        Aula signals an expired widget token as 401, or now and then as 200 with an "expired" message.
        Returns None where the network failed once recovered.
        """
        response = await self._send(call.name, lambda: send(call.token))
        if call.recovered or not (response.status_code == HTTPStatus.UNAUTHORIZED or self._is_widget_token_expired_body(response)):
            return response
        _LOGGER.warning(
            "%s rejected widget %s token (HTTP %s). Triggering full recovery (cookies + OAuth + re-warm). Rejected %s.",
            call.name, call.widgetid, response.status_code, _describe_token(call.token),
        )
        call.recovered = True
        call.token = await self._full_recovery(call.widgetid)
        _LOGGER.info("After full recovery: %s", _describe_token(call.token))
        try:
            return await send(call.token)
        except (TimeoutError, aiohttp.ClientError) as e:
            _LOGGER.warning("%s retry after full recovery failed with network error: %s", call.name, type(e).__name__)
            return None

    def _widget_failed(self, call: _WidgetCall, response: HttpResponse | None, first: bool) -> None:
        """Raise for a widget's failed answer to the first request of a read; a later one is only logged.

        Raises:
            AulaApiError: The widget refused its token even once recovered, or answered with an error.
            PermissionError: The data is not the user's.
        """
        if response is None:
            return
        _LOGGER.warning("Failed to retrieve %s data: HTTP %s %s", call.name, response.status_code, response.reason)
        if not first:
            return
        if response.status_code == HTTPStatus.UNAUTHORIZED:
            # A widget's 401 is no reason for a new login: the access token is Aula's, not the widget's.
            raise AulaApiError(
                f"{call.name} widget {call.widgetid} returned HTTP 401 even after full recovery "
                f"({_describe_token(call.token)}). This is a confirmed Aula server-side issue."
            )
        self._raise_error(response)

    async def get_weekly_plans(self, profiles: List[AulaChildProfile], from_datetime: datetime, to_datetime: datetime) -> List[AulaWeeklyPlan]:
        """The children's weekly plans in Meebook (widget 0004), week by week from the Monday of `from_datetime` to `to_datetime`."""
        if len(profiles) == 0: return []
        if not self.has_widget(AulaWidgetId.WEEKPLAN_PARENTS): return []
        child_userids_as_str_list = list(set(str(child.user_id) for child in profiles))
        institution_profile_codes = list(set(child.institution_code for child in profiles))
        guardian_user_id = await self._get_guardian_user_id()
        call = _WidgetCall(AulaWidgetId.WEEKPLAN_PARENTS, "Meebook", await self._get_token(AulaWidgetId.WEEKPLAN_PARENTS))
        requesturl = f"{self.meebook_api}/relatedweekplan/all?currentWeekNumber={{weekno}}&userProfile=guardian&childFilter[]={str.join("&childFilter[]=",child_userids_as_str_list)}&institutionFilter[]={str.join("&institutionFilter[]=",institution_profile_codes)}"

        weeklyplans = list[AulaWeeklyPlan]()
        from_datetime = from_datetime - timedelta(days=from_datetime.weekday())
        first = True
        while from_datetime < to_datetime:
            from_date = from_datetime.date()
            weekno = self._get_aula_week_formatted(from_date)
            url = requesturl.format(weekno=weekno)
            response = await self._widget_send(call, lambda token: self._session.get(url, headers=self._get_meebook_header(guardian_user_id, token)))
            from_datetime += timedelta(weeks=1)
            if response is None or response.status_code != HTTPStatus.OK:
                self._widget_failed(call, response, first)
                continue
            first = False
            responsedata = response.json()
            # Meebook answers a week it cannot give with an object, such as an error.
            if not isinstance(responsedata, list):
                _LOGGER.warning("Unexpected Meebook response type (%s) for week %s, skipping", type(responsedata).__name__, weekno)
                continue
            plans = cast(list[AulaGetWeeklyPlansResponse], responsedata)
            for respdata in plans:
                respdata["from_date"] = from_date
                respdata["to_date"] = from_date + timedelta(days=6)
            weeklyplans.extend(self._parse("weekly plans", AulaWeeklyPlanParser.parse_weekly_plans, plans))
        _LOGGER.debug("Fetched meebook weekplan: %s", len(weeklyplans))
        return weeklyplans

    async def _get_guardian_user_id(self) -> str:
        """The user id of the guardian logged in, as the login read it or else as Aula tells it."""
        if self._login_result is not None:
            for profile in self._login_result.profiles:
                if profile.user_id:
                    return profile.user_id
        response = await self._session.get(f"{self._apiurl}?method=profiles.getProfileContext&portalrole=guardian")
        if response.status_code != HTTPStatus.OK:
            raise AulaApiError(f"Failed to fetch guardian user ID: HTTP {response.status_code}")
        return response.json()["data"]["userId"]

    async def get_easyiq_weekly_plans(self, profiles: List[AulaChildProfile], from_datetime: datetime, to_datetime: datetime) -> List[AulaEasyiqWeeklyPlan]:
        """The children's weekly plans in EasyIQ (widget 0001), week by week from the Monday of `from_datetime` to `to_datetime`."""
        if len(profiles) == 0: return []
        if not self.has_widget(AulaWidgetId.EASYIQ_WEEKPLAN): return []
        guardian_user_id = await self._get_guardian_user_id()
        institution_profile_codes = list(set(child.institution_code for child in profiles))
        call = _WidgetCall(AulaWidgetId.EASYIQ_WEEKPLAN, "EasyIQ", await self._get_token(AulaWidgetId.EASYIQ_WEEKPLAN))
        csrf_token = self._get_csrf_token()

        weeklyplans = list[AulaEasyiqWeeklyPlan]()
        from_datetime = from_datetime - timedelta(days=from_datetime.weekday())
        first = True
        while from_datetime < to_datetime:
            from_date = from_datetime.date()
            weekno = self._get_aula_week_formatted(from_date)
            for child in profiles:
                for inst_code in institution_profile_codes:
                    post_data: Dict[str, Any] = {
                        "sessionId": guardian_user_id,
                        "currentWeekNr": weekno,
                        "userProfile": "guardian",
                        "institutionFilter": [inst_code],
                        "childFilter": [child.user_id],
                    }

                    def send(token: AulaToken | None, inst_code: str = inst_code, post_data: Dict[str, Any] = post_data) -> Awaitable[HttpResponse]:
                        headers = self._get_easyiq_header(token, inst_code, csrf_token)
                        return self._session.post(self.easyiq_api + "/weekplaninfo", json=post_data, headers=headers)

                    response = await self._widget_send(call, send)
                    if response is None or response.status_code != HTTPStatus.OK:
                        self._widget_failed(call, response, first)
                        continue
                    plan = self._parse(
                        "EasyIQ weekly plans",
                        partial(AulaEasyiqWeekplanParser.parse_events_as_weekly_plan, child_name=child.first_name, child_user_id=str(child.user_id), from_date=from_date),
                        response.json(),
                    )
                    if plan.daily_plans:
                        weeklyplans.append(plan)
            from_datetime += timedelta(weeks=1)
            first = False
        _LOGGER.debug("Fetched easyiq weekplan: %s", len(weeklyplans))
        return weeklyplans

    async def get_newsletters(self, profiles: List[AulaChildProfile], from_datetime: datetime, to_datetime: datetime) -> List[AulaWeeklyNewsletter]:
        """The children's weekly newsletters in MinUddannelse (widget 0029), week by week from the Monday of `from_datetime` to `to_datetime`."""
        if len(profiles) == 0: return []
        if not self.has_widget(AulaWidgetId.MY_EDUCATION_WEEKLETTER): return []
        guardian_user_id = await self._get_guardian_user_id()
        child_userids_as_str_list = list(set(str(child.user_id) for child in profiles))
        call = _WidgetCall(AulaWidgetId.MY_EDUCATION_WEEKLETTER, "MinUddannelse", await self._get_token(AulaWidgetId.MY_EDUCATION_WEEKLETTER))
        requesturl = f"{self.min_uddannelse_api}/ugebrev?assuranceLevel=2&childFilter={",".join(child_userids_as_str_list)}&currentWeekNumber={{weekno}}&isMobileApp=false&placement=narrow&sessionUUID={guardian_user_id}&userProfile=guardian"

        newsletters = list[AulaWeeklyNewsletter]()
        from_datetime = from_datetime - timedelta(days=from_datetime.weekday())
        first = True
        while from_datetime < to_datetime:
            from_date = from_datetime.date()
            url = requesturl.format(weekno=self._get_aula_week_formatted(from_date))
            response = await self._widget_send(call, lambda token: self._session.get(url, headers=self._get_myeducation_header(token)))
            from_datetime += timedelta(weeks=1)
            if response is None or response.status_code != HTTPStatus.OK:
                self._widget_failed(call, response, first)
            else:
                newsletters.extend(self._parse("newsletters", partial(AulaNewsletterParser.parse_response, from_date=from_date), response.json()))
            first = False
        _LOGGER.debug("Fetched newsletters: %s", len(newsletters))
        return newsletters

    async def _refresh_token(self, widgetid: str, force: bool = False) -> AulaToken | None:
        """Fetch a new token for a widget, one fetch at a time; see `_refresh_token_locked`."""
        async with self._token_refresh_lock:
            return await self._refresh_token_locked(widgetid, force)

    async def _refresh_token_locked(self, widgetid: str, force: bool = False) -> AulaToken | None:
        """Fetch a new token for a widget, unless one was fetched within 5 minutes; with the lock held.

        Its expiry is not checked: Aula hands out tokens already expired now and then, and only
        the widget knows whether it takes one.

        Returns:
            The new token; where none could be fetched, the token there was, unless `force`.

        Raises:
            AulaApiError: No token could be fetched, where `force`d; the token there was is
                forgotten.
            AulaCredentialError: The access token can no longer be renewed.
        """
        token = self._tokens.get(widgetid)
        current_time = datetime.now(timezone.utc)
        if not force and token is not None and current_time - token.timestamp < timedelta(minutes=5):
            _LOGGER.debug("Ignoring token refresh request to avoid refreshing too often for widget id: %s", widgetid)
            return token

        url = f"{self._apiurl}?method=aulaToken.getAulaToken&widgetId={widgetid}"
        try:
            response = await self._retry_on_401(await self._send("aulaToken.getAulaToken", lambda: self._session.get(url)), lambda: self._session.get(url))
            if response.status_code != HTTPStatus.OK:
                if force:
                    self._tokens.pop(widgetid, None)
                    raise AulaApiError(
                        f"Force-refresh failed for widget {widgetid}: aulaToken.getAulaToken returned "
                        f"HTTP {response.status_code} {response.reason}"
                    )
                _LOGGER.warning("Failed to refresh token for widget %s: HTTP %s %s",
                                widgetid, response.status_code, response.reason)
                return token
            data = response.json()["data"]
            if not isinstance(data, str):
                if force:
                    self._tokens.pop(widgetid, None)
                    raise AulaApiError(
                        f"Force-refresh failed for widget {widgetid}: aulaToken.getAulaToken returned "
                        f"non-string data (type={type(data).__name__}). This is an Aula server-side bug."
                    )
                _LOGGER.warning("Widget token response for %s contained non-string data (%s), skipping", widgetid, type(data).__name__)
                return token
            token = AulaToken(
                bearer_token = "Bearer " + data,
                timestamp = datetime.now(timezone.utc),
                expires_at = _decode_jwt_exp(data),
            )
            self._tokens[widgetid] = token
            if token.expires_at is not None:
                now = datetime.now(timezone.utc)
                ttl = (token.expires_at - now).total_seconds()
                if ttl <= 0:
                    _LOGGER.warning(
                        "Aula returned widget %s JWT with non-positive TTL (exp: %s, now: %s, age: %.0fs). "
                        "Widget call will likely fail. This is a known Aula server-side issue, "
                        "which the client cannot work around.",
                        widgetid, token.expires_at.isoformat(), now.isoformat(), -ttl,
                    )
                else:
                    _LOGGER.debug(
                        "Widget %s token refreshed, JWT exp: %s (TTL: %.0fs)",
                        widgetid, token.expires_at.isoformat(), ttl,
                    )
            return token
        except (TimeoutError, aiohttp.ClientError, ConnectionError, ValueError, KeyError, TypeError) as e:
            # AulaCredentialError is left to propagate: only a new login helps.
            if force:
                self._tokens.pop(widgetid, None)
                raise AulaApiError(
                    f"Force-refresh failed for widget {widgetid}: aulaToken.getAulaToken raised "
                    f"{type(e).__name__}: {redact(e)}"
                ) from e
            _LOGGER.warning("Failed to refresh widget token for %s: %s: %s", widgetid, type(e).__name__, redact(e))
            return token

    async def _get_token(self, widgetid:AulaWidgetId) -> AulaToken | None:
        """A widget's token, the one there is while younger than TOKEN_EXPIRATION_TIME."""
        token = self._tokens.get(widgetid)
        if token is not None and datetime.now(timezone.utc) - token.timestamp < TOKEN_EXPIRATION_TIME:
            return token
        return await self._refresh_token(widgetid)

    def has_widget(self, widget_match: AulaWidgetId) -> bool:
        """Whether one of the institutions has the widget, as the login read them."""
        widgets = [] if self._login_result is None else self._login_result.widgets
        return any(widget.widget_id == widget_match for widget in widgets)

    def _get_aula_api(self) -> str:
        return self._session.api_base + str(self.api_version)

    def _get_user_agent(self) -> str:
        # Some of the widgets refuse a client that does not look like a browser.
        return "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:131.0) Gecko/20100101 Firefox/131.0"

    def _get_myeducation_header(self, token: AulaToken|None = None) -> Dict[str,str]:
        result: Dict[str, str] = {
            "user-agent": self._get_user_agent(),
            "accept": "application/json"
        }
        if token:
            result["authorization"] = token.bearer_token
        return result

    def _get_meebook_header(self, guardian_user_id: str, token: AulaToken|None = None) -> Dict[str,str]:
        result: Dict[str, str] = {
            "user-agent": self._get_user_agent(),
            "authority": "app.meebook.com",
            "accept": "application/json",
            "dnt": "1",
            "origin": "https://www.aula.dk",
            "referer": "https://www.aula.dk/",
            "sessionuuid": guardian_user_id,
            "x-version": "1.0",
        }
        if token:
            result["authorization"] = token.bearer_token
        return result

    def _get_easyiq_header(self, token: AulaToken|None, institution_profile_code: str, csrf_token: str | None) -> Dict[str,str]:
        result: Dict[str, str] = {
            "user-agent": self._get_user_agent(),
            "x-aula-institutionfilter": institution_profile_code,
            "x-aula-userprofile": "guardian",
            "accept": "application/json",
            "origin": "https://www.aula.dk",
            "referer": "https://www.aula.dk/",
            "authority": "api.easyiqcloud.dk",
            }
        if csrf_token:
            result["csrfp-token"] = csrf_token
        if token:
            result["authorization"] = token.bearer_token
        return result

    def _get_aula_header(self) -> Dict[str,str]:
        return {
            "user-agent": self._get_user_agent(),
            "Accept": "application/json, text/plain, */*",
            "Accept-Encoding": "gzip, deflate, br",
            "Accept-Language": "en-US,en;q=0.9,da;q=0.8",
            "Origin": "https://www.aula.dk",
            "Referer": "https://www.aula.dk/",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "cross-site",
            "zone": "Europe/Copenhagen",
        }

    @staticmethod
    def flatten_children(profiles: Iterable[AulaProfile]) -> List[AulaChildProfile]:
        """The children of all the profiles."""
        return [child for profile in profiles for child in profile.children]

    @staticmethod
    def _get_aula_week_formatted(timestamp: datetime|date) -> str:
        # The ISO week's own year: 29 December 2025 is in 2026-W01.
        return timestamp.strftime("%G-W%V")

    async def _retry_on_401(self, response: HttpResponse, request_fn: Callable[[], Awaitable[HttpResponse]]) -> HttpResponse:
        """Where Aula refused the access token, renew it with the callback and send the request once more.

        A 401 Aula answers now and then for a token it takes is no reason for a new login.

        Raises:
            AulaCredentialError: The callback can no longer renew the access token.
            ConnectionError: The token could not be renewed for now, or the request failed again.
        """
        if response.status_code != HTTPStatus.UNAUTHORIZED:
            return response
        if self._token_refresh_callback is None:
            return response
        if not await self._token_refresh_callback():
            _LOGGER.warning("Access token refresh failed (transient), returning error without reauth")
            raise ConnectionError("Access token refresh failed — could not retry after 401")
        _LOGGER.debug("Got 401, retrying after access token refresh")
        try:
            retried = await request_fn()
        except (TimeoutError, aiohttp.ClientError):
            _LOGGER.debug("Retry after token refresh failed with network error")
            raise ConnectionError("Request failed after token refresh (network error)")
        if retried.status_code == HTTPStatus.UNAUTHORIZED:
            # The token was renewed just now: Aula refusing it is its own passing failure.
            _LOGGER.warning("API returned 401 even after successful token refresh — treating as transient")
            raise ConnectionError("API returned 401 after successful token refresh")
        return retried

    @staticmethod
    def _raise_error(response: HttpResponse, conflict: type[AulaApiError] | None = None) -> None:
        """Raise the error an answer of 400 or more says: its HTTP status, and Aula's code, sub-code
        and message where it has them; `conflict` where it is given and Aula's code is 409."""
        if response.ok: return
        message: str = f"HTTP {response.status_code} {response.reason or ''}".rstrip()
        code: Any = None
        try:
            responsedata: dict[str, Any] = response.json()
            status: dict[str, Any] | None = responsedata.get("status")
            if isinstance(status, dict):
                code = status.get("code")
                for key, name in (("code", "Aula code"), ("subCode", "sub-code")):
                    value: Any = status.get(key)
                    if value is not None:
                        message += f", {name} {value}"
                msg: Any = status.get("message")
                if msg:
                    message += f": {msg}"
        except (ValueError, AttributeError):
            pass
        if response.status_code == HTTPStatus.UNAUTHORIZED:
            raise AulaCredentialError(message)
        if response.status_code == HTTPStatus.PAYMENT_REQUIRED: raise PermissionError(message)
        if response.status_code == HTTPStatus.FORBIDDEN: raise PermissionError(message)
        if conflict is not None and code == HTTPStatus.CONFLICT: raise conflict(message)
        raise AulaApiError(message)
