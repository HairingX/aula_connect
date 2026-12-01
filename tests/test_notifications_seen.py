"""Deleting Aula's notifications as Aula's portal does when the user sees what they are about."""

from typing import Any, cast

import pytest

from aula_connect import AulaClient
from aula_connect.api.module import AulaNotification, AulaProxyClient, NotificationModule
from aula_connect.testing import SimulatedAulaApi

from test_capture import _client_run


def _note(notification_id: str, area: str = "Posts", **fields: Any) -> dict[str, object]:
    event_type, *_ = notification_id.split(":")
    shown_as = notification_id.rsplit(":", 1)[-1]
    return {
        "notificationId": notification_id,
        "institutionProfileId": 21,
        "notificationArea": area,
        "notificationEventType": event_type,
        "notificationType": shown_as,
        **fields,
    }


def test_a_notification_is_deleted_with_its_twin_found_among_those_last_read() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[list[str], list[str], list[str]]:
        aula.notifications = [
            _note("PostSharedWithMe:501:Badge", postId=501),
            _note("PostSharedWithMe:501:Alert", postId=501),
            _note("PostSharedWithMe:5012:Badge", postId=5012),
            _note("NewMedia:9:Badge", "Album", albumId=1, mediaId=9),
        ]
        children = AulaProxyClient.flatten_children((await client.login()).profiles)
        [badge, *_] = await client.get_notifications(children)
        deleted = await client.delete_notifications([badge])
        left_known = [note.notification_id for note in client.api.notifications]
        return [note.notification_id for note in deleted], [str(note["notificationId"]) for note in aula.notifications], left_known

    deleted, left, left_known = _client_run(act)
    assert deleted == ["PostSharedWithMe:501:Badge", "PostSharedWithMe:501:Alert"]
    assert left == left_known == ["PostSharedWithMe:5012:Badge", "NewMedia:9:Badge"]


def test_a_notification_not_among_those_read_is_deleted_as_it_is_given_and_each_once() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[list[str], list[str]]:
        aula.notifications = [_note("NewMedia:9:Badge", "Album"), _note("NewMedia:9:Alert", "Album")]
        await client.login()
        given = AulaNotification(notification_id="NewMedia:9:Badge", institution_profile_id=21)
        deleted = await client.delete_notifications([given, given])
        return [note.notification_id for note in deleted], [str(note["notificationId"]) for note in aula.notifications]

    assert _client_run(act) == (["NewMedia:9:Badge"], ["NewMedia:9:Alert"])


def test_clearing_parts_of_aula_deletes_the_badges_of_their_areas_by_the_parts_names() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[list[str], list[str], list[str]]:
        aula.notifications = [
            _note("PostSharedWithMe:501:Badge"),
            _note("PostSharedWithMe:501:Alert"),
            _note("FileScanFailedPost:3:Badge", "FileScanning"),
            _note("NewMessagePrivateInbox:7:Badge", "Messages"),
            _note("NewMedia:9:Badge", "Album"),
            _note("AlbumShared:4:Badge", "Gallery"),
        ]
        children = AulaProxyClient.flatten_children((await client.login()).profiles)
        await client.get_notifications(children)
        await client.clear_notifications([NotificationModule.OVERVIEW, NotificationModule.GALLERY, NotificationModule.OVERVIEW])
        with pytest.raises(ValueError, match="No part of Aula"):
            await client.clear_notifications([])
        with pytest.raises(ValueError, match="does not clear"):
            await client.clear_notifications([cast(NotificationModule, "Messages")])
        sent = [name for name in aula.requests if name == "notifications.deleteBadgeNotificationByModule"]
        left = [str(note["notificationId"]) for note in aula.notifications]
        return sent, left, [note.notification_id for note in client.api.notifications]

    sent, left, left_known = _client_run(act)
    assert sent == ["notifications.deleteBadgeNotificationByModule"]
    assert left == left_known == ["PostSharedWithMe:501:Alert", "NewMessagePrivateInbox:7:Badge", "NewMedia:9:Badge"]


def test_opening_an_album_deletes_its_notifications_that_it_was_shared_or_had_pictures_added_and_no_others() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[list[str], list[str], list[AulaNotification], int]:
        aula.notifications = [
            _note("AlbumShared:1:Badge", "Gallery", albumId=701),
            _note("AlbumShared:1:Alert", "Gallery", albumId=701),
            _note("MediaAddedToAlbum:2:Badge", "Gallery", albumId=701, mediaIds=[801]),
            _note("MediaAddedToAlbum:2:Alert", "Gallery"),
            _note("MediaAddedToAlbum:3:Badge", "Gallery", albumId=702),
            _note("NewMedia:4:Badge", "Album", albumId=701, mediaId=801),
        ]
        children = AulaProxyClient.flatten_children((await client.login()).profiles)
        await client.get_notifications(children)
        deleted = await client.mark_album_opened(701)
        again = await client.mark_album_opened(701)
        nothing = await client.mark_album_opened(702, [])
        sent = aula.requests.count("Notifications.deleteNotifications")
        return [note.notification_id for note in deleted], [str(note["notificationId"]) for note in aula.notifications], [*again, *nothing], sent

    deleted, left, again, sent = _client_run(act)
    assert deleted == ["AlbumShared:1:Badge", "AlbumShared:1:Alert", "MediaAddedToAlbum:2:Badge"]
    assert left == ["MediaAddedToAlbum:2:Alert", "MediaAddedToAlbum:3:Badge", "NewMedia:4:Badge"]
    assert again == [] and sent == 1


def test_showing_pictures_deletes_the_badges_of_those_new_and_tagged_and_not_their_alerts() -> None:
    async def act(client: AulaClient, aula: SimulatedAulaApi) -> tuple[list[str], list[str]]:
        aula.notifications = [
            _note("NewMedia:4:Badge", "Album", albumId=701, mediaId=801),
            _note("NewMedia:4:Alert", "Album", albumId=701, mediaId=801),
            _note("TaggedInMedia:11-802:Badge", "Gallery"),
            _note("NewMedia:5:Badge", "Album", albumId=701, mediaId=803),
            _note("TaggedInMedia:11-803:Alert", "Gallery"),
        ]
        children = AulaProxyClient.flatten_children((await client.login()).profiles)
        known = await client.get_notifications(children)
        deleted = await client.mark_media_shown([801, 802], known)
        return [note.notification_id for note in deleted], [str(note["notificationId"]) for note in aula.notifications]

    deleted, left = _client_run(act)
    assert deleted == ["NewMedia:4:Badge", "TaggedInMedia:11-802:Badge"]
    assert left == ["NewMedia:4:Alert", "NewMedia:5:Badge", "TaggedInMedia:11-803:Alert"]
