"""Whether reading a post alone deletes its notifications, as read_everything measures it."""

from typing import Any

from aiohttp import web

from aula_connect.read_marks import compare, post_read_alone

from test_capture import _read_everything


def _post_notes() -> list[dict[str, object]]:
    note: dict[str, object] = {"institutionProfileId": 21, "notificationArea": "Posts", "notificationEventType": "PostSharedWithMe", "postId": 501}
    return [
        {**note, "notificationId": "PostSharedWithMe:4001:Badge", "notificationType": "Badge"},
        {**note, "notificationId": "PostSharedWithMe:4001:Alert", "notificationType": "Alert"},
        {**note, "notificationId": "PostSharedWithMe:4002:Badge", "notificationType": "Badge", "postId": 502},
    ]


def test_the_notifications_of_a_post_are_read_before_and_after_it_is_read_alone() -> None:
    _, responses, _, aula = _read_everything(notifications=_post_notes())
    marks = [mark for mark in responses["read_marks"] if mark["method"] == "posts.getById"]
    assert [(mark["mark"], mark["before"], mark["after"], mark["moved"]) for mark in marks] == [
        ("notifications of the post read alone", 2, 2, 0)
    ]
    asked = aula.requests
    first_post = asked.index("posts.getById")
    assert asked[first_post - 1] == asked[first_post + 1] == "notifications.getNotificationsForActiveProfile"


def test_a_post_read_alone_that_deletes_its_notifications_is_told_moved() -> None:
    notes = _post_notes()

    async def post_seen(request: web.Request) -> web.Response:
        notes[:] = [note for note in notes if note["postId"] != 501]
        return web.json_response({"status": {"code": 0, "message": "OK"}, "data": {"id": 501}, "version": 25})

    _, responses, _, _ = _read_everything(answers={"posts.getById": post_seen}, notifications=notes)
    [mark] = [mark for mark in responses["read_marks"] if mark["method"] == "posts.getById"]
    assert (mark["before"], mark["after"], mark["moved"]) == (2, 0, 2)


def test_no_mark_is_told_where_the_notifications_could_not_be_read_again() -> None:
    reads: list[int] = []

    async def notifications(request: web.Request) -> web.Response:
        reads.append(1)
        if len(reads) == 2:
            return web.json_response({"status": {"code": 40, "message": ""}, "data": None}, status=400)
        return web.json_response({"status": {"code": 0, "message": "OK"}, "data": _post_notes(), "version": 25})

    failed, responses, _, _ = _read_everything(answers={"notifications.getNotificationsForActiveProfile": notifications})
    assert [mark for mark in responses["read_marks"] if mark["method"] == "posts.getById"] == []
    assert any(line.startswith("notifications.getNotificationsForActiveProfile after posts.getById:") for line in failed)


def test_only_the_notifications_of_the_post_read_count() -> None:
    first: dict[str, Any] = {"data": [{"notificationId": "a", "postId": 1}, {"notificationId": "b", "postId": 2}, "x"]}
    second: dict[str, Any] = {"data": [{"notificationId": "b", "postId": 2}]}
    mark = compare(post_read_alone(1), first, second, 5)
    assert (mark.method, mark.before, mark.after, mark.moved) == ("posts.getById", 1, 0, 1)
