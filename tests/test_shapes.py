"""The known shape of Aula's answers, and what tells an answer's shape changed."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from aula_connect.anomaly import AnomalyKind
from aula_connect.api.models.aula_notification_models import fields_read
from aula_connect.shapes import (
    KNOWN,
    KNOWN_KINDS,
    NOTIFICATIONS,
    RELATIONS,
    ids,
    kind,
    kinds,
    main,
    merged,
    merged_kinds,
    merged_relations,
    relations,
    unknown,
)

from test_capture import _read_everything

EVENT = "GET calendar.getEventById"


def _event(**data: Any) -> dict[str, Any]:
    return {"status": {"code": 0, "message": "OK"}, "data": {"id": 1, "title": "Meeting", **data}}


def test_an_answer_in_the_known_shape_tells_nothing() -> None:
    assert unknown(EVENT, _event(lesson=None, description={"html": "<p>x</p>"})) == []


def test_a_field_new_to_an_object_known_is_told_with_its_type() -> None:
    assert unknown(EVENT, _event(newField="x")) == ["data.newField (str)"]
    assert unknown(EVENT, {"newTop": 1}) == ["newTop (int)"]


def test_a_type_other_than_the_one_known_is_told_but_not_null() -> None:
    assert unknown(EVENT, _event(id="1")) == ["data.id (str)"]
    assert unknown(EVENT, _event(title=None)) == []


def test_what_lies_under_a_place_seen_only_as_null_tells_nothing() -> None:
    assert unknown(EVENT, _event(lesson={"lessonId": "x"})) == []


def test_a_request_with_no_known_shape_tells_nothing() -> None:
    assert unknown("GET calendar.getNothing", {"anything": 1}) == []


def test_the_answers_of_diagnostics_are_added_to_a_reference_but_a_failure_and_the_tabulex_portal_s() -> None:
    answers = [
        {"method": "GET", "endpoint": "calendar.getNothing", "status": 200, "response": {"data": [1]}},
        {"method": "GET", "endpoint": "calendar.getNothing", "status": 200, "response": {"data": [None]}},
        {"method": "GET", "endpoint": "calendar.getFailure", "status": 404, "response": {"status": {"code": 10}}},
        {"method": "GET", "endpoint": "/api/PersonsAdgangTilBoern", "status": 200, "response": [{"Fornavn": "x"}]},
    ]
    assert merged({"GET x.getY": {".": ["object"]}}, answers) == {
        "GET calendar.getNothing": {".": ["object"], "data": ["list"], "data[]": ["int", "null"]},
        "GET x.getY": {".": ["object"]},
    }


def test_the_reference_file_takes_the_answers_of_diagnostics_files(tmp_path: Path) -> None:
    reference = tmp_path / "shapes.json"
    reference.write_text(json.dumps({"GET x.getY": {".": ["object"]}}), encoding="utf-8")
    diagnostics = tmp_path / "diagnostics.json"
    exchange = {"method": "GET", "endpoint": "x.getZ", "status": 200, "response": {"id": 1}}
    diagnostics.write_text(json.dumps({"data": {"aula": {"exchanges": [exchange]}}}), encoding="utf-8")
    main([str(diagnostics)], str(reference))
    assert json.loads(reference.read_text(encoding="utf-8")) == {
        "GET x.getY": {".": ["object"]},
        "GET x.getZ": {".": ["object"], "id": ["int"]},
    }
    assert reference.read_text(encoding="utf-8").endswith("}\n")


def test_the_reference_files_take_the_kinds_of_notifications_and_the_relations_of_diagnostics(tmp_path: Path) -> None:
    files = {name: tmp_path / f"{name}.json" for name in ("shapes", "kinds", "relations")}
    for file in files.values():
        file.write_text("{}", encoding="utf-8")
    notification = {"notificationArea": "Album", "notificationEventType": "NewMedia", "albumId": 70001}
    exchanges = [
        {"method": "GET", "endpoint": "notifications.getNotificationsForActiveProfile", "status": 200, "response": {"data": [notification]}},
        {"method": "GET", "endpoint": "gallery.getAlbums", "status": 200, "response": {"data": [{"id": 70001}]}},
        {"method": "GET", "endpoint": "/api/Fravaer/Idag/70001", "status": 200, "response": {"id": 70001}},
        {"method": "GET", "endpoint": "gallery.getMedia", "status": 404, "response": {"data": {"album": {"id": 70001}}}},
    ]
    diagnostics = tmp_path / "diagnostics.json"
    diagnostics.write_text(json.dumps({"data": {"aula": {"exchanges": exchanges}}}), encoding="utf-8")
    main([str(diagnostics)], *(str(file) for file in files.values()))
    shapes, found_kinds, found_relations = (json.loads(file.read_text(encoding="utf-8")) for file in files.values())
    assert sorted(shapes) == ["GET gallery.getAlbums", NOTIFICATIONS]
    assert found_kinds == {
        "Album/NewMedia": {".": ["object"], "albumId": ["int"], "notificationArea": ["str"], "notificationEventType": ["str"]}
    }
    assert found_relations == {"notification Album/NewMedia albumId": ["GET gallery.getAlbums data[].id"]}


def test_a_notifications_kind_is_its_area_and_event_type_by_their_names() -> None:
    assert kind({"notificationArea": "Album", "notificationEventType": "NewMedia"}) == "Album/NewMedia"
    assert kind({"notificationEventType": "Alma Example"}) == "<missing>/<unrecognised>"


def test_each_kind_of_notification_has_a_shape_of_its_own() -> None:
    answer = {
        "data": [
            {"notificationArea": "Posts", "notificationEventType": "PostSharedWithMe", "postId": 1},
            {"notificationArea": "Posts", "notificationEventType": "PostSharedWithMe", "postId": None},
            {"notificationArea": "Album", "notificationEventType": "NewMedia", "mediaId": 2},
            "not a notification",
        ]
    }
    found = kinds(answer)
    assert found["Posts/PostSharedWithMe"]["postId"] == ["int", "null"]
    assert "postId" not in found["Album/NewMedia"] and found["Album/NewMedia"]["mediaId"] == ["int"]
    assert kinds(None) == kinds({"data": "x"}) == {}
    assert merged_kinds({"Album/NewMedia": {"albumId": ["int"]}}, [(NOTIFICATIONS, answer), ("GET x.getY", answer)])["Album/NewMedia"] == {
        ".": ["object"],
        "albumId": ["int"],
        "mediaId": ["int"],
        "notificationArea": ["str"],
        "notificationEventType": ["str"],
    }


def test_the_ids_of_an_answer_are_those_under_keys_of_ids_long_enough_by_their_places() -> None:
    answer = {
        "data": [{"id": 10001, "childIds": [20001, 2, True], "ownerId": "30001", "count": 40001, "groupId": None, "inner": {"id": 50001}}],
        "status": {"code": 0},
    }
    assert ids("GET x.getY", answer) == {
        "GET x.getY data[].id": {"10001"},
        "GET x.getY data[].childIds[]": {"20001"},
        "GET x.getY data[].ownerId": {"30001"},
        "GET x.getY data[].inner.id": {"50001"},
    }
    notifications = {"data": [{"notificationArea": "Album", "notificationEventType": "NewMedia", "mediaId": 60001}], "id": 70001}
    assert ids(NOTIFICATIONS, notifications) == {
        "notification Album/NewMedia mediaId": {"60001"},
        f"{NOTIFICATIONS} id": {"70001"},
    }
    assert ids(NOTIFICATIONS, "text") == {}


def test_a_relation_names_where_an_id_was_seen_as_an_objects_own_id_in_another_answer_never_the_value() -> None:
    answers = [
        ("GET calendar.getEvents", {"data": [{"id": 50001, "creatorId": 30001}]}),
        ("GET profiles.getProfile", {"data": {"id": 30001, "eventIds": [50001]}}),
        ("GET calendar.getEventById", {"data": {"id": 50001, "relatedId": 50001}}),
        (NOTIFICATIONS, {"data": [{"notificationArea": "Calendar", "notificationEventType": "InvitedToEventResponseRequired", "eventId": 50001}]}),
        ("GET /api/Fravaer/Idag/50001", {"id": 50001}),
    ]
    found = relations(answers)
    assert found == {
        "GET calendar.getEventById data.id": ["GET calendar.getEvents data[].id"],
        "GET calendar.getEventById data.relatedId": ["GET calendar.getEvents data[].id"],
        "GET calendar.getEvents data[].creatorId": ["GET profiles.getProfile data.id"],
        "GET calendar.getEvents data[].id": ["GET calendar.getEventById data.id"],
        "GET profiles.getProfile data.eventIds[]": ["GET calendar.getEventById data.id", "GET calendar.getEvents data[].id"],
        "notification Calendar/InvitedToEventResponseRequired eventId": ["GET calendar.getEventById data.id", "GET calendar.getEvents data[].id"],
    }
    assert "50001" not in json.dumps(found)
    assert merged_relations({"a b": ["c d"]}, answers[:2]) == {
        "GET calendar.getEvents data[].creatorId": ["GET profiles.getProfile data.id"],
        "GET profiles.getProfile data.eventIds[]": ["GET calendar.getEvents data[].id"],
        "a b": ["c d"],
    }


@pytest.mark.parametrize("request_", sorted(KNOWN))
def test_the_known_shapes_name_fields_and_types_and_never_a_value(request_: str) -> None:
    for at, types in KNOWN[request_].items():
        assert at == "." or all(part.isidentifier() for part in at.replace("[]", ".").split(".") if part), at
        assert set(types) <= {"object", "list", "str", "int", "float", "bool", "null"}, (at, types)


@pytest.mark.parametrize("name", sorted(KNOWN_KINDS))
def test_the_known_kinds_of_notifications_name_areas_event_types_fields_and_types_and_never_a_value(name: str) -> None:
    area, event_type = name.split("/")
    assert area.isidentifier() and event_type.isidentifier()
    for at, types in KNOWN_KINDS[name].items():
        assert at == "." or all(part.isidentifier() for part in at.replace("[]", ".").split(".") if part), at
        assert set(types) <= {"object", "list", "str", "int", "float", "bool", "null"}, (at, types)


PLACE = re.compile(r"(?:(?:GET|POST) [A-Za-z/.]+|notification [A-Za-z_]+/[A-Za-z_]+) [A-Za-z_.<>\[\]]+")


@pytest.mark.parametrize("place", sorted(RELATIONS))
def test_the_known_relations_name_places_and_never_a_value(place: str) -> None:
    assert PLACE.fullmatch(place), place
    assert RELATIONS[place] and all(PLACE.fullmatch(other) for other in RELATIONS[place]), RELATIONS[place]


def test_a_notification_of_a_post_is_a_known_shape() -> None:
    post = {"postId": 1, "postTitle": "Juleklip", "groupId": None, "groupName": None}
    assert unknown("GET notifications.getNotificationsForActiveProfile", {"data": [post]}) == []


def _told_of(note: dict[str, object]) -> list[str]:
    """What a client that read `note` among the notifications tells of the shape of Aula's answers."""
    _, _, client, _, _ = _read_everything(notifications=[{"notificationId": "x:1:Badge", **note}])
    return [found.detail for found in client.anomalies() if found.kind is AnomalyKind.UNKNOWN_SHAPE]


def test_a_notification_of_a_secure_document_is_a_known_shape() -> None:
    """As a user's client met it."""
    assert _told_of({"notificationArea": "Documents", "notificationEventType": "NewOrUpdatedSecureDocument",
                     "documentId": 1234567}) == []


SENT: dict[str, object] = {"int": 1, "str": "x", "bool": True}


def test_every_field_a_notification_is_read_into_is_known_seen_or_not() -> None:
    note: dict[str, Any] = {}
    for at, (sent,) in fields_read().items():
        *objects, name = at.removeprefix("data[].").split(".")
        inside = note
        for part in objects:
            inside = inside[part]
        if name.endswith("[]"):
            inside[name.removesuffix("[]")] = [SENT[sent]]
        else:
            inside[name] = {} if sent == "object" else [] if sent == "list" else SENT[sent]
    assert {"commentId", "sharedGroupIds", "weekdayMask", "isAllDayEvent"} <= set(note)
    assert _told_of(note) == []


def test_a_field_of_a_notification_never_seen_is_told_where_it_is_new_or_of_another_type_than_it_is_read_as() -> None:
    assert sorted(_told_of({"commentId": "1", "brandNew": 1})) == [
        f"{NOTIFICATIONS}: data[].brandNew (int)", f"{NOTIFICATIONS}: data[].commentId (str)"]


def test_the_responses_tell_the_shape_of_each_kind_of_notification_and_where_ids_were_seen_again() -> None:
    note: dict[str, object] = {"notificationId": "PostSharedWithMe:4001:Badge", "notificationArea": "Posts", "notificationEventType": "PostSharedWithMe", "postId": 501}
    _, responses, _, _, _ = _read_everything(notifications=[note])
    assert sorted(responses["notification_shapes"]) == ["Posts/PostSharedWithMe"]
    assert responses["notification_shapes"]["Posts/PostSharedWithMe"]["postId"] == ["int"]
    assert responses["relations"]["GET messaging.getMessagesForThread data.id"] == ["GET messaging.getThreads data.threads[].id"]


def test_the_kinds_and_relations_the_responses_tell_are_of_the_answers_with_who_someone_is_replaced() -> None:
    note: dict[str, object] = {
        "notificationId": "PostSharedWithMe:4001:Badge",
        "notificationArea": "Posts",
        "notificationEventType": "PostSharedWithMe",
        "7654321": {"id": 7654321},
        "byChild": {"7654321": {"postId": 7654321}},
    }
    _, responses, _, _, _ = _read_everything(notifications=[note])
    told = json.dumps([responses["notification_shapes"], responses["relations"]])
    assert "7654321" not in told and "Posts/PostSharedWithMe" in told


def test_a_key_that_is_no_name_is_placed_as_such_never_by_itself() -> None:
    assert ids("GET x.getY", {"data": {"7654321": {"id": 12345}}}) == {"GET x.getY data.<key>.id": {"12345"}}
