"""Deleting Aula's notifications as Aula's portal does when the user sees what they are about."""

from typing import Any

from aula_connect import AulaClient
from aula_connect.api.module import AulaNotification, AulaProxyClient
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
