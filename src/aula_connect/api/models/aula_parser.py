"""Reading Aula's values - numbers, texts, dates and times - as Python's."""

from datetime import datetime, date, time, tzinfo
import re
import logging
from typing import Any, List, TypeVar, cast

from ..responses.common_data import AulaProfilePictureData

_time_zone: tzinfo | None = None


def set_time_zone(time_zone: tzinfo | None) -> None:
    """Take `time_zone` as the institution's, for the times Aula sends without one; None takes the system's."""
    global _time_zone
    _time_zone = time_zone


def now() -> datetime:
    """The current time, in the institution's time zone."""
    if _time_zone is None:
        return datetime.now().astimezone()
    return datetime.now(_time_zone)


def local_day(at: datetime) -> date:
    """The day `at` falls on in the institution's time zone; a time without a zone, such as an
    all-day event's midnight, is on its own day."""
    return at.date() if at.tzinfo is None else at.astimezone(_time_zone).date()

_LOGGER = logging.getLogger(__name__)

_LABEL = re.compile(r"(.*\S)\s*\(([^()]*\S[^()]*)\)")


def parse_person_label(text: str) -> tuple[str, str | None]:
    """The name and the text in parentheses at the end of a person's label, as Aula writes them:
    "Mette Hansen (Mor)" is ("Mette Hansen", "Mor"); a label without one is its name alone, and
    each part is stripped."""
    found = _LABEL.fullmatch(text.strip())
    if found is None:
        return text.strip(), None
    return found.group(1), found.group(2).strip()

class AulaParser:
    """
    AulaParser provides methods to parse various general types of values, including strings, integers, booleans, dates, times, and datetimes.
    """

    _library_icon_regex = re.compile(r"library")
    _outdoor_icon_regex = re.compile(r"outdoor|outside|playground|slide|swing")
    _animals_icon_regex = re.compile(r"pets|animals")
    _cycling_icon_regex = re.compile(r"cycling|cykling")
    _gymnastics_icon_regex = re.compile(r"gymnastic|sports.*hall")
    _theater_icon_regex = re.compile(r"theater")
    _walking_icon_regex = re.compile(r"walking")
    _skateboard_icon_regex = re.compile(r"skateboard")
    _hammer_icon_regex = re.compile(r"hammer")
    _scissor_icon_regex = re.compile(r"scissor")
    _books_icon_regex = re.compile(r"books")
    _swim_icon_regex = re.compile(r"swim")
    _pens_icon_regex = re.compile(r"pens")
    _painting_icon_regex = re.compile(r"paint|brush")
    _football_icon_regex = re.compile(r"ball")
    _fire_icon_regex = re.compile(r"fire")
    _skating_icon_regex = re.compile(r"ice")

    @staticmethod
    def _parse_nullable_icon_str(value: Any) -> str | None:
        if value is None: return None
        result = str(value)
        # ordered on purpose, most explicit first, least explicit last
        if AulaParser._library_icon_regex.search(result): return "mdi:library"
        if AulaParser._outdoor_icon_regex.search(result): return "mdi:slide"
        if AulaParser._animals_icon_regex.search(result): return "mdi:paw"
        if AulaParser._cycling_icon_regex.search(result): return "mdi:bike"
        if AulaParser._gymnastics_icon_regex.search(result): return "mdi:gymnastics"
        if AulaParser._theater_icon_regex.search(result): return "mdi:theater"
        if AulaParser._walking_icon_regex.search(result): return "mdi:walk"
        if AulaParser._skateboard_icon_regex.search(result): return "mdi:skateboard"
        if AulaParser._hammer_icon_regex.search(result): return "mdi:hammer"
        if AulaParser._scissor_icon_regex.search(result): return "mdi:content-cut"
        if AulaParser._books_icon_regex.search(result): return "mdi:bookshelf"
        if AulaParser._swim_icon_regex.search(result): return "mdi:swim"
        if AulaParser._pens_icon_regex.search(result): return "mdi:lead-pencil"
        if AulaParser._painting_icon_regex.search(result): return "mdi:brush"
        if AulaParser._football_icon_regex.search(result): return "mdi:soccer"
        if AulaParser._fire_icon_regex.search(result): return "mdi:campfire"
        if AulaParser._skating_icon_regex.search(result): return "mdi:skate"
        return None

    @staticmethod
    def _parse_bool(value: Any) -> bool:
        if isinstance(value, bool): return value
        return value == True

    @staticmethod
    def _parse_nullable_bool(value: Any) -> bool | None:
        if value is None: return None
        if isinstance(value, bool): return value
        return value == True

    @staticmethod
    def _parse_picture_url(picture: AulaProfilePictureData | None) -> str | None:
        """Where someone's picture is; None where Aula tells of none."""
        return (picture or {}).get("url") or None

    @staticmethod
    def _parse_int(value: Any) -> int:
        if value is None: return -1
        if isinstance(value, int): return value
        return int(value)

    @staticmethod
    def _parse_int_list(value: Any) -> List[int]:
        if value and isinstance(value, list):
            items = cast(List[Any], value)
            if isinstance(items[0], int):
                return [int(val) for val in items]
        return list[int]()

    @staticmethod
    def _parse_nullable_int(value: Any) -> int | None:
        if value is None: return None
        if isinstance(value, int): return value
        return int(value)

    @staticmethod
    def _parse_nullable_int_safe(value: Any) -> int | None:
        """Like _parse_nullable_int but never raises on non-numeric input.

        Returns None when the value is missing or cannot be interpreted as an
        int. Use for fields whose type/presence is not yet confirmed against the
        real API, so a surprising value cannot crash parsing."""
        if value is None: return None
        if isinstance(value, bool): return None  # bools are ints in Python; reject them
        if isinstance(value, int): return value
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _parse_str(value: Any) -> str:
        if value is None: return ""
        return str(value)

    @staticmethod
    def _parse_nullable_str(value: Any) -> str | None:
        if value is None: return None
        return str(value)

    @staticmethod
    def _parse_time(value: Any, fix_timezone: bool) -> time:
        newval = AulaParser._parse_nullable_time(value, fix_timezone)
        if newval is None: return time.min
        return newval

    @staticmethod
    def _parse_nullable_time(value: Any, fix_timezone: bool) -> time | None:
        if value is None: return None
        if isinstance(value, time): return value
        if isinstance(value, datetime): return value.time()
        value = value.split("T")[-1] # remove date part if present
        result = time.fromisoformat(value)
        if fix_timezone: return AulaParser._fix_timezone(result)
        return result

    @staticmethod
    def _parse_date(value: Any) -> date:
        newval = AulaParser._parse_nullable_date(value)
        if newval is None: return date.min
        return newval

    @staticmethod
    def _parse_nullable_date(value: Any) -> date | None:
        if value is None: return None
        if isinstance(value, date): return value
        if isinstance(value, datetime): return value.date()
        value = value.split("T")[0] # remove time part if present
        return date.fromisoformat(value)

    @staticmethod
    def _parse_datetime(value: Any, fix_timezone: bool) -> datetime:
        """The datetime `value` tells; datetime.min for None.

        A text with a time is moved to the institution's time zone, a date is midnight without a
        zone, and a datetime is kept as it is. With `fix_timezone`, the clock time of a text is
        taken as the institution's, for a time Aula sends as UTC that is the institution's local
        time.
        """
        newval = AulaParser._parse_nullable_datetime(value, fix_timezone)
        if newval is None: return datetime.min
        return newval

    @staticmethod
    def _parse_nullable_datetime(value: Any, fix_timezone: bool) -> datetime | None:
        if value is None: return None
        if isinstance(value, datetime): return value
        if isinstance(value, date): return datetime.combine(value, time.min)
        if not "T" in value: # no time part in the value
            parsed_date = AulaParser._parse_nullable_date(value)
            if not parsed_date: return None
            return datetime.combine(parsed_date, time.min)
        result = datetime.fromisoformat(value)
        if fix_timezone: return AulaParser._fix_timezone(result)
        return result.astimezone(_time_zone)

    TIME_TYPE = TypeVar("TIME_TYPE", datetime, time)
    @staticmethod
    def _fix_timezone(value: TIME_TYPE) -> TIME_TYPE:
        """`value`'s clock time, which Aula sends as UTC, in the institution's time zone.

        A datetime takes the offset of the zone given to `set_time_zone` at that date and time,
        or the system's there without one; a time is given without a zone.
        """
        if isinstance(value, datetime):
            local = value.replace(tzinfo=None)
            return local.astimezone() if _time_zone is None else local.replace(tzinfo=_time_zone)
        # value is time
        return now().time().replace(hour=value.hour, minute=value.minute, second=value.second, microsecond=value.microsecond)
