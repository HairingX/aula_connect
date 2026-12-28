"""The shape of each of Aula's answers as Aula was seen to send it: the type at each place.

A shape holds the names Aula gives its fields and the type of each, never a value. It is kept as
a reference, so that an answer Aula sends otherwise is told apart from the one known. The
notifications are kept by kind too, and where the ids of one answer were seen in another: the
places, never the values.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable, Mapping
from importlib.resources import files
from typing import Any, cast

from .pseudonym import shapes
from .tabulex import API as TABULEX_API

Shape = Mapping[str, list[str]]
"""The types at each place of an answer, by the place, such as "data[].id"."""


def _load(name: str) -> Any:
    return json.loads(files(__package__).joinpath(name).read_text(encoding="utf-8"))


KNOWN: Mapping[str, Shape] = _load("shapes.json")
"""The shape of each answer seen, by its request: the verb and what was asked for, such as
"GET calendar.getEventById" or "GET /aulaapi/relatedweekplan/all"."""

NOTIFICATIONS = "GET notifications.getNotificationsForActiveProfile"
"""The request whose answer lists the user's notifications."""

KNOWN_KINDS: Mapping[str, Shape] = _load("notification_shapes.json")
"""The shape of each kind of notification seen, by its area and event type, such as "Album/NewMedia"."""

RELATIONS: Mapping[str, list[str]] = _load("relations.json")
"""Each place of an id in an answer, and the places of the ids in other answers it was seen equal to."""

MIN_ID_LENGTH = 4
"""The fewest characters a value has to tell where it was seen again: a shorter one could be a
count or a status equal by chance."""

_NAME = re.compile(r"[A-Za-z_]{1,40}")
_KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_NUMBER = re.compile(rf"\d{{{MIN_ID_LENGTH},}}")


def _named(request: str) -> bool:
    """Whether `request` names no id, as a widget's path may: only such a request is kept."""
    return not _NUMBER.search(request)


def unknown(request: str, answer: Any, read: Shape | None = None) -> list[str]:
    """The places in `answer` to `request` that tell its shape changed, each with its type.

    A place tells it where it is a field the known shape lacks in an object it knows, or where it
    has a type other than null the known shape does not give it, though it gives it another. What
    lies under a place the known shape saw only as null is not known, and tells nothing. A request
    with no known shape has none.

    Args:
        read: places known though never seen, with the types they are read as.
    """
    seen_shape = KNOWN.get(request)
    if seen_shape is None:
        return []
    known = {**(read or {}), **seen_shape}
    found: list[str] = []
    for at, types in shapes(answer).items():
        if at in known:
            seen = set(known[at]) - {"null"}
            found.extend(f"{at} ({kind})" for kind in types if seen and kind not in seen and kind != "null")
        elif not at.endswith("[]") and "object" in known.get(_parent(at), ()):
            found.extend(f"{at} ({kind})" for kind in types)
    return found


def _parent(at: str) -> str:
    """The object that holds the field `at`: "data" holds "data.id", and "data[]" holds "data[].id"."""
    head, dot, _ = at.rpartition(".")
    return head if dot else "."


def merged(reference: Mapping[str, Shape], answers: Iterable[Mapping[str, Any]]) -> dict[str, dict[str, list[str]]]:
    """`reference` with the shape of each of `answers` added, as `responses` lists them.

    Only an answer of status 200 is added, by its method and endpoint, where they name no id;
    none of the Tabulex portal's, which the client does not hold to the known shapes.
    """
    result = {request: {at: set(types) for at, types in shape.items()} for request, shape in reference.items()}
    for answer in answers:
        request = f"{answer['method']} {answer['endpoint']}"
        if answer.get("status") != 200 or not _named(request) or str(answer["endpoint"]).startswith(TABULEX_API):
            continue
        shape = result.setdefault(request, {})
        for at, types in shapes(answer.get("response")).items():
            shape.setdefault(at, set()).update(types)
    return {request: {at: sorted(types) for at, types in sorted(shape.items())} for request, shape in sorted(result.items())}


def kind(notification: Mapping[str, Any]) -> str:
    """A notification's kind: its area and event type as Aula names them, such as "Album/NewMedia".

    A name Aula sent none of is "<missing>", and one that is no name "<unrecognised>".
    """
    def name(value: Any) -> str:
        if value is None:
            return "<missing>"
        return value if isinstance(value, str) and _NAME.fullmatch(value) else "<unrecognised>"

    return f"{name(notification.get('notificationArea'))}/{name(notification.get('notificationEventType'))}"


def kinds(answer: Any) -> dict[str, dict[str, list[str]]]:
    """The shape of each kind of notification in `answer` to NOTIFICATIONS, each place in a notification."""
    found: dict[str, dict[str, set[str]]] = {}
    for item in _items(_field(answer, "data")):
        shape = found.setdefault(kind(item), {})
        for at, types in shapes(item).items():
            shape.setdefault(at, set()).update(types)
    return {name: {at: sorted(types) for at, types in sorted(shape.items())} for name, shape in sorted(found.items())}


def _field(value: Any, name: str) -> Any:
    return cast(dict[str, Any], value).get(name) if isinstance(value, dict) else None


def _items(value: Any) -> list[dict[str, Any]]:
    return [cast(dict[str, Any], item) for item in cast(list[Any], value) if isinstance(item, dict)] if isinstance(value, list) else []


def _is_id(key: str) -> bool:
    return key == "id" or key.endswith(("Id", "Ids", "ID"))


def ids(request: str, answer: Any) -> dict[str, set[str]]:
    """The ids in `answer` to `request`, each as text, by its place: "GET posts.getAllPosts data.posts[].id".

    An id is a number or a text under a key of an id - "id", or one ending in "Id" or "Ids" - at
    least MIN_ID_LENGTH characters long. A notification's are placed under its kind, such as
    "notification Album/NewMedia albumId". A key that is no name, such as a child's id an object
    is keyed by, is placed as "<key>".
    """
    found: dict[str, set[str]] = {}

    def walk(item: Any, at: str, label: str) -> None:
        if isinstance(item, dict):
            for key, inner in cast(dict[str, Any], item).items():
                name = key if _KEY.fullmatch(key) else "<key>"
                path = f"{at}.{name}" if at else name
                values = cast(list[Any], inner) if isinstance(inner, list) else [inner]
                if _is_id(key):
                    for value in values:
                        if isinstance(value, int | str) and not isinstance(value, bool) and len(str(value)) >= MIN_ID_LENGTH:
                            found.setdefault(f"{label} {path}{'[]' if isinstance(inner, list) else ''}", set()).add(str(value))
                walk(inner, path, label)
        elif isinstance(item, list):
            for inner in cast(list[Any], item):
                walk(inner, f"{at}[]", label)

    if request == NOTIFICATIONS and isinstance(answer, dict):
        for item in _items(_field(answer, "data")):
            walk(item, "", f"notification {kind(item)}")
        answer = {name: value for name, value in cast(dict[str, Any], answer).items() if name != "data"}
    walk(answer, "", request)
    return found


def relations(answers: Iterable[tuple[str, Any]]) -> dict[str, list[str]]:
    """Each place of an id in the answers, and the places of an object's own id ("id") in answers
    to other requests that a value of it equals, as `ids` names the places.

    `answers` are each request with its answer; one whose request names an id, as a widget's
    path may, is left out. Only places are given, never a value.
    """
    places: list[tuple[str, str, set[str]]] = []
    for request, answer in answers:
        if _named(request):
            places.extend((request, place, values) for place, values in ids(request, answer).items())
    own: dict[str, set[tuple[str, str]]] = {}
    for request, place, values in places:
        if place.removesuffix("[]").endswith((".id", " id")):
            for value in values:
                own.setdefault(value, set()).add((request, place))
    found: dict[str, set[str]] = {}
    for request, place, values in places:
        for value in values:
            found_at = {other for asked, other in own.get(value, ()) if asked != request}
            if found_at:
                found.setdefault(place, set()).update(found_at)
    return {place: sorted(others) for place, others in sorted(found.items())}


def _answers(answers: Iterable[Mapping[str, Any]]) -> list[tuple[str, Any]]:
    """Each answer of status 200 in diagnostics' exchanges, with its request."""
    return [(f"{answer['method']} {answer['endpoint']}", answer.get("response")) for answer in answers if answer.get("status") == 200]


def merged_kinds(reference: Mapping[str, Shape], answers: Iterable[tuple[str, Any]]) -> dict[str, dict[str, list[str]]]:
    """`reference` with the shape of each kind of notification in `answers`, each request with its answer."""
    result = {name: {at: set(types) for at, types in shape.items()} for name, shape in reference.items()}
    for request, answer in answers:
        if request == NOTIFICATIONS:
            for name, shape in kinds(answer).items():
                for at, types in shape.items():
                    result.setdefault(name, {}).setdefault(at, set()).update(types)
    return {name: {at: sorted(types) for at, types in sorted(shape.items())} for name, shape in sorted(result.items())}


def merged_relations(reference: Mapping[str, list[str]], answers: Iterable[tuple[str, Any]]) -> dict[str, list[str]]:
    """`reference` with the relations between the ids of `answers`, each request with its answer."""
    result = {place: set(others) for place, others in reference.items()}
    for place, others in relations(answers).items():
        result.setdefault(place, set()).update(others)
    return {place: sorted(others) for place, others in sorted(result.items())}


def _update(path: str, update: Callable[[Any], Any]) -> None:
    with open(path, encoding="utf-8") as file:
        known = json.load(file)
    with open(path, "w", encoding="utf-8") as file:
        json.dump(update(known), file, indent=1, sort_keys=True)
        file.write("\n")


def main(paths: list[str], reference: str, kinds_reference: str | None = None, relations_reference: str | None = None) -> None:
    """Add the answers in the diagnostics at `paths` to the reference files: their shapes to
    `reference`, the shapes of each kind of notification to `kinds_reference`, and the relations
    between their ids to `relations_reference`, where given."""
    answers: list[Mapping[str, Any]] = []
    for path in paths:
        with open(path, encoding="utf-8") as file:
            diagnostics = cast(dict[str, Any], json.load(file))
        answers.extend(diagnostics["data"]["aula"]["exchanges"])
    _update(reference, lambda known: merged(known, answers))
    if kinds_reference is not None:
        _update(kinds_reference, lambda known: merged_kinds(known, _answers(answers)))
    if relations_reference is not None:
        _update(relations_reference, lambda known: merged_relations(known, _answers(answers)))
