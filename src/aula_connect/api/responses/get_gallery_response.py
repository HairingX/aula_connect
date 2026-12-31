"""Aula's answers to gallery.getAlbums, gallery.getMedia and gallery.getMediaById, as far as they are read."""

from typing import List, NotRequired, TypedDict

from .common_data import AulaProfilePictureData, AulaStatusData


class AulaGalleryProfileData(TypedDict):
    """Who made an album or a picture, or who is tagged in a picture."""
    id: NotRequired[int|None]
    name: NotRequired[str|None]
    role: NotRequired[str|None]
    profilePicture: NotRequired[AulaProfilePictureData|None]


class AulaAlbumData(TypedDict):
    """An album."""
    id: NotRequired[int|None]
    title: NotRequired[str|None]
    description: NotRequired[str|None]
    creationDate: NotRequired[str|None]
    creator: NotRequired[AulaGalleryProfileData|None]
    thumbnailsUrls: NotRequired[List[str]|None]


class AulaMediaFileData(TypedDict):
    """A picture's or a video's file."""
    url: NotRequired[str|None]
    created: NotRequired[str|None]


class AulaMediaData(TypedDict):
    """A picture or a video in an album."""
    id: NotRequired[int|None]
    mediaType: NotRequired[str|None]
    title: NotRequired[str|None]
    description: NotRequired[str|None]
    isDeleted: NotRequired[bool|None]
    thumbnailUrl: NotRequired[str|None]
    smallThumbnailUrl: NotRequired[str|None]
    mediumThumbnailUrl: NotRequired[str|None]
    largeThumbnailUrl: NotRequired[str|None]
    file: NotRequired[AulaMediaFileData|None]
    creator: NotRequired[AulaGalleryProfileData|None]
    tags: NotRequired[List[AulaGalleryProfileData]|None]


class AulaAlbumMediaData(TypedDict):
    """A page of an album's pictures and videos."""
    album: NotRequired[AulaAlbumData|None]
    results: NotRequired[List[AulaMediaData]|None]
    totalSize: NotRequired[int|None]
    mediaCount: NotRequired[int|None]


class AulaGetAlbumsResponse(TypedDict):
    """The answer to gallery.getAlbums."""
    data: List[AulaAlbumData]
    status: AulaStatusData
    version: int


class AulaGetMediaResponse(TypedDict):
    """The answer to gallery.getMedia."""
    data: AulaAlbumMediaData
    status: AulaStatusData
    version: int


class AulaGetMediaByIdResponse(TypedDict):
    """The answer to gallery.getMediaById."""
    data: AulaMediaData | None
    status: AulaStatusData
    version: int
