"""Reading Aula's gallery into the models."""

from typing import List

from ..responses.get_gallery_response import AulaAlbumData, AulaGetAlbumsResponse, AulaGetMediaByIdResponse, AulaGetMediaResponse, AulaMediaData
from .aula_gallery_models import AulaAlbum, AulaAlbumMedia, AulaMedia
from .aula_parser import AulaParser


class AulaGalleryParser(AulaParser):
    """Reads the albums and their pictures and videos."""

    @staticmethod
    def parse_albums_response(data: AulaGetAlbumsResponse) -> List[AulaAlbum]:
        """The albums in Aula's answer, in its order."""
        return [AulaGalleryParser.parse_album(album) for album in data.get("data") or []]

    @staticmethod
    def parse_album(album: AulaAlbumData) -> AulaAlbum:
        """An album."""
        parse = AulaGalleryParser
        return AulaAlbum(
            id=parse._parse_int(album.get("id")),
            title=parse._parse_str(album.get("title")),
            description=parse._parse_str(album.get("description")),
            created=parse._parse_nullable_datetime(album.get("creationDate") or None, fix_timezone=False),
            creator=(album.get("creator") or {}).get("name") or None,
            thumbnails=[url for url in album.get("thumbnailsUrls") or [] if url],
            creator_picture_url=parse._parse_picture_url((album.get("creator") or {}).get("profilePicture")),
        )

    @staticmethod
    def parse_media_response(data: AulaGetMediaResponse) -> AulaAlbumMedia:
        """An album and a page of its pictures and videos in Aula's answer, in its order; one Aula
        has deleted is left out."""
        parse = AulaGalleryParser
        page = data.get("data") or {}
        album = page.get("album")
        media = [item for item in page.get("results") or [] if not item.get("isDeleted")]
        return AulaAlbumMedia(
            album=parse.parse_album(album) if album else None,
            media=[parse.parse_media(item) for item in media],
            total=parse._parse_int(page.get("totalSize") or page.get("mediaCount") or len(media)),
        )

    @staticmethod
    def parse_media_by_id_response(data: AulaGetMediaByIdResponse) -> AulaMedia | None:
        """The picture or video in Aula's answer to gallery.getMediaById; None where it holds
        none, or one Aula has deleted."""
        media = data.get("data")
        return AulaGalleryParser.parse_media(media) if media and not media.get("isDeleted") else None

    @staticmethod
    def parse_media(media: AulaMediaData) -> AulaMedia:
        """A picture or a video."""
        parse = AulaGalleryParser
        file = media.get("file") or {}
        return AulaMedia(
            id=parse._parse_int(media.get("id")),
            is_video=media.get("mediaType") == "video",
            title=media.get("title") or None,
            description=media.get("description") or None,
            created=parse._parse_nullable_datetime(file.get("created") or None, fix_timezone=False),
            thumbnail_url=media.get("mediumThumbnailUrl") or media.get("thumbnailUrl") or media.get("smallThumbnailUrl") or None,
            large_url=media.get("largeThumbnailUrl") or media.get("mediumThumbnailUrl") or None,
            url=file.get("url") or None,
            children=[
                tag_id for tag in media.get("tags") or []
                if tag.get("role") == "child" and isinstance(tag_id := tag.get("id"), int)
            ],
            creator=(media.get("creator") or {}).get("name") or None,
            creator_role=(media.get("creator") or {}).get("role") or "",
            tagged=[
                name for tag in media.get("tags") or []
                if tag.get("role") == "child" and (name := tag.get("name"))
            ],
        )
