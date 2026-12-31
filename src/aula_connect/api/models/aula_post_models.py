"""The posts of Aula's news feed, and the days and hours an institution is open."""

from dataclasses import dataclass, field
from datetime import date, datetime, time
from enum import StrEnum
from typing import List

from ..unknown import AulaUnknown


class AulaMediaType(StrEnum):
    """What Aula tells a medium is."""
    IMAGE = "image"
    VIDEO = "video"
    SOUND = "sound"
    LINK = "link"


@dataclass
class AulaPostAttachment:
    """What is attached to a post: a file or a medium."""
    name: str
    url: str | None
    """Where it is, for a while: Aula's links to files expire."""
    thumbnail_url: str | None
    """A small picture of it, for a picture or a video; None for a file."""
    is_media: bool
    media_type: AulaMediaType | AulaUnknown | None = None
    """What the medium is; None for a file, and where Aula does not tell."""


@dataclass
class AulaPost:
    """A post in Aula's news feed."""
    id: int
    title: str
    html: str
    """Its text, as Aula's HTML."""
    timestamp: datetime
    """When it was written."""
    publish_at: datetime | None
    edited_at: datetime | None
    expire_at: datetime | None
    is_important: bool
    important_from: date | None
    important_to: date | None
    author: str | None
    institution: str | None
    groups: List[str]
    """The groups it is shared with, by their names."""
    attachments: List[AulaPostAttachment]
    comment_count: int
    children: List[int] = field(default_factory=lambda: list[int]())
    """The institution profile ids of the user's children it concerns, as Aula relates it to them."""
    author_picture_url: str | None = None
    """Where the author's picture is, for a while: Aula's links expire; None where they have none."""


@dataclass
class AulaPosts:
    """A page of posts, the newest first."""
    posts: List[AulaPost]
    last_seen: datetime | None
    """When the guardian last saw the posts in Aula; a post written later is new to them."""
    has_more: bool


@dataclass
class AulaClosedDay:
    """Days an institution is closed, such as a holiday, the last day included."""
    institution_code: str
    name: str
    start_date: date
    end_date: date


class AulaOpeningHoursType(StrEnum):
    """Aula's kind of an institution's day of opening hours."""
    GENERAL_OPENING_HOURS = "general_opening_hours"
    """The institution's general hours."""
    SPECIFIC_OPENING_HOURS = "specific_opening_hours"
    """Hours of the day alone, which Aula's portal calls changed opening hours."""
    DEFAULT_OPENING_HOURS = "default_opening_hours"
    CLOSED_DAY = "closed_day"
    """A day the institution is closed."""


@dataclass
class AulaOpeningDay:
    """An institution's hours on one day."""
    institution_code: str
    day: date
    kind: AulaOpeningHoursType | AulaUnknown
    open_time: time | None
    close_time: time | None

    @property
    def closed(self) -> bool:
        """Whether the institution is closed that day."""
        return self.kind is AulaOpeningHoursType.CLOSED_DAY
