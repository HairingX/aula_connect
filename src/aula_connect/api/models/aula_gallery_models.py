"""Aula's gallery: the albums shared with the family, and their pictures and videos."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List


@dataclass
class AulaAlbum:
    """An album in Aula's gallery."""
    id: int
    title: str
    description: str
    created: datetime | None
    creator: str | None
    """Who made it, by name."""
    thumbnails: List[str]
    """Small pictures of some of its pictures, for a while: Aula's links expire."""
    creator_picture_url: str | None = None
    """Where the picture of who made it is, for a while; None where they have none."""


@dataclass
class AulaMedia:
    """A picture or a video in an album."""
    id: int
    is_video: bool
    title: str | None
    description: str | None
    created: datetime | None
    """When it was put in the album."""
    thumbnail_url: str | None
    """A picture of it at the size of a tile; for a video, a still."""
    large_url: str | None
    """A picture of it at the size of a screen; for a video, a still."""
    url: str | None
    """Its file: the picture in full, or the video."""
    children: List[int]
    """The institution profile ids of the children tagged in it."""
    creator: str | None = None
    """Who put it in the album, by name."""
    creator_role: str = ""
    """Their role in Aula: "employee", "guardian" or "child"; empty where Aula does not say."""
    tagged: List[str] = field(default_factory=lambda: list[str]())
    """The names of every child tagged in it, in Aula's order."""


@dataclass
class AulaAlbumMedia:
    """A page of an album's pictures and videos, the newest first."""
    album: AulaAlbum | None
    media: List[AulaMedia]
    total: int
    """How many it has in all."""
