"""The gallery's albums, and their pictures and videos."""

from datetime import datetime, timezone

from aula_connect import AulaClient
from aula_connect.api.models.aula_gallery_parser import AulaGalleryParser
from aula_connect.api.module import AulaAlbum, AulaAlbumMedia, AulaMedia
from aula_connect.api.responses.common_data import AulaStatusData
from aula_connect.testing import SimulatedAulaApi

from test_capture import _client_run

STATUS: AulaStatusData = {"code": 0, "message": "OK"}


def test_the_albums_are_read_by_their_newest_picture_first_for_the_children_alone() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[list[AulaAlbum], str]:
        login = await client.login()
        return await client.get_albums(login.profiles, 5), client.api.recorder.exchanges()[-1].url

    albums, url = _client_run(act)
    for part in ("limit=5", "sortOn=mediaCreatedAt", "orderDirection=desc", "filterBy=all"):
        assert part in url
    assert "filterInstProfileIds[]=21" not in url and "filterInstProfileIds%5B%5D=21" not in url
    assert "filterInstProfileIds[]=11" in url or "filterInstProfileIds%5B%5D=11" in url
    assert albums == [
        AulaAlbum(
            701,
            "Udflugt",
            "Turen til skoven",
            datetime(2026, 11, 24, 9, tzinfo=timezone.utc),
            "Karen Lund",
            ["https://media.example/701/1.jpg"],
        )
    ]


def test_an_album_s_pictures_are_read_with_the_children_tagged_in_them() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[AulaAlbumMedia, str]:
        login = await client.login()
        return await client.get_album_media(login.profiles, 701, 0, 30), client.api.recorder.exchanges()[-1].url

    page, url = _client_run(act)
    for part in ("albumId=701", "index=0", "limit=30", "sortOn=uploadedAt"):
        assert part in url
    assert "filterInstProfileIds%5B%5D=11" in url or "filterInstProfileIds[]=11" in url
    assert "filterInstProfileIds%5B%5D=21" not in url and "filterInstProfileIds[]=21" not in url
    assert page.total == 1
    assert page.album is not None and page.album.title == "Udflugt"
    assert page.media == [
        AulaMedia(
            801,
            False,
            None,
            None,
            datetime(2026, 11, 24, 9, 5, tzinfo=timezone.utc),
            "https://media.example/801/m.jpg",
            "https://media.example/801/l.jpg",
            "https://media.example/801.jpg",
            [11, 12, 13],
            "Karen Lund",
            "employee",
            ["Alma Example", "Bo Sample"],
        )
    ]


def test_a_video_is_told_apart_and_what_aula_deleted_is_left_out() -> None:
    page = AulaGalleryParser.parse_media_response(
        {
            "data": {
                "results": [
                    {"id": 1, "mediaType": "video", "thumbnailUrl": "https://media.example/1.jpg"},
                    {"id": 2, "mediaType": "image", "isDeleted": True},
                ],
            },
            "status": STATUS,
            "version": 25,
        }
    )
    assert page == AulaAlbumMedia(
        None, [AulaMedia(1, True, None, None, None, "https://media.example/1.jpg", None, None, [])], 1
    )


def test_an_album_without_its_fields_is_read_with_none_and_nothing() -> None:
    assert AulaGalleryParser.parse_albums_response({"data": [{"id": 3}], "status": STATUS, "version": 25}) == [
        AulaAlbum(3, "", "", None, None, [])
    ]
    assert AulaGalleryParser.parse_media_response({"data": {}, "status": STATUS, "version": 25}) == AulaAlbumMedia(None, [], 0)


def test_who_made_an_album_has_their_picture_where_aula_has_one() -> None:
    album = AulaGalleryParser.parse_album({"id": 3, "creator": {"name": "Karen Lund", "profilePicture": {"url": "https://media.example/karen.jpg"}}})
    assert album.creator_picture_url == "https://media.example/karen.jpg"


def test_a_picture_is_read_alone_by_its_id_and_one_deleted_or_not_given_is_none() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[AulaMedia | None, str]:
        await client.login()
        return await client.get_media(801), client.api.recorder.exchanges()[-1].url

    media, url = _client_run(act)
    assert media is not None and (media.id, media.large_url, media.children) == (801, "https://media.example/801/l.jpg", [11, 12, 13])
    assert "method=gallery.getMediaById" in url and "id=801" in url
    deleted = AulaGalleryParser.parse_media_by_id_response({"data": {"id": 801, "isDeleted": True}, "status": STATUS, "version": 25})
    none = AulaGalleryParser.parse_media_by_id_response({"data": None, "status": STATUS, "version": 25})
    assert deleted is None and none is None
