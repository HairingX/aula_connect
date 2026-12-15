"""The newest answers Aula gave, and the newest failures, kept in memory to show what Aula sends."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from typing import Any
from urllib.parse import parse_qsl, urlsplit

from yarl import URL

from .http import HttpResponse
from .redact import redact

MAX_EXCHANGES = 200
"""How many requests a recorder keeps the newest answer to."""

MAX_FAILURES = 50
"""How many requests a recorder keeps the newest failure of, besides."""

PRIVATE = frozenset({"profiles.getContactlist", "profiles.getContactParents"})
"""The methods whose answers tell other families' contact details: kept only while asked for."""

class PrivateScope:
    """Where answers to the methods of `PRIVATE` are kept: one `keeping_private` context."""


_keeping_private: ContextVar[PrivateScope | None] = ContextVar("keeping_private", default=None)


@contextmanager
def keeping_private() -> Generator[PrivateScope]:
    """Keep the answers to the methods of `PRIVATE` that come within: in this task, and in those it
    starts within, never in another that runs meanwhile; they are kept as this scope's."""
    scope = PrivateScope()
    token = _keeping_private.set(scope)
    try:
        yield scope
    finally:
        _keeping_private.reset(token)


@dataclass(frozen=True)
class Exchange:
    """A request to Aula and its answer, or the error that came in its place, as sent and read
    but for the access token and the request's headers."""

    method: str
    url: str
    request: Any
    """The JSON the request sent; None without one."""
    status: int
    """The answer's status; 0 where no answer came."""
    response: Any
    """The answer as JSON, or as text where it is none."""
    at: datetime
    """When the answer, or the error, came."""
    headers: dict[str, str] = field(default_factory=lambda: {})
    """The answer's headers, those of one name joined by ", "."""
    error: str | None = None
    """What went wrong where no answer came, with every secret in it redacted."""
    scope: PrivateScope | None = field(default=None, compare=False, repr=False)
    """The `keeping_private` context an answer to a method of `PRIVATE` was kept in."""

    @property
    def endpoint(self) -> str:
        """What was asked for: the Aula API method, or the path of a widget's request."""
        return endpoint(self.url)

    @property
    def failed(self) -> bool:
        """Whether no answer came, or one with an error's status."""
        return self.error is not None or self.status >= 400


class Recorder:
    """The newest answer to each request, and the newest failure of each that failed, the
    oldest forgotten first beyond `limit` and `failures`; a failure stays when a later answer
    to the same request succeeds. An answer to a method of `PRIVATE`, or its failure, is kept
    only where it comes within `keeping_private`, until `forget_private` forgets it."""

    def __init__(self, limit: int = MAX_EXCHANGES, failures: int = MAX_FAILURES) -> None:
        self.limit = limit
        self.failures = failures
        self._latest: OrderedDict[str, Exchange] = OrderedDict()
        self._failed: OrderedDict[str, Exchange] = OrderedDict()

    def record(
        self, method: str, url: str, params: Mapping[str, str] | None, request: Any, response: HttpResponse
    ) -> None:
        """Keep `response` as the newest answer to the request."""
        headers: dict[str, str] = {}
        for name, value in response.headers.items():
            headers[name] = f"{headers[name]}, {value}" if name in headers else value
        self._keep(
            Exchange(method, _url(url, params), request, response.status_code, _body(response), _now(), headers)
        )

    def record_error(
        self, method: str, url: str, params: Mapping[str, str] | None, request: Any, error: BaseException
    ) -> None:
        """Keep `error` as what came in place of an answer to the request."""
        text = f"{type(error).__name__}: {redact(error)}"
        self._keep(Exchange(method, _url(url, params), request, 0, None, _now(), error=text))

    def _keep(self, exchange: Exchange) -> None:
        if exchange.endpoint in PRIVATE:
            scope = _keeping_private.get()
            if scope is None:
                return
            exchange = replace(exchange, scope=scope)
        key = f"{exchange.method} {exchange.url}"
        for kept, limit, keep in ((self._latest, self.limit, True), (self._failed, self.failures, exchange.failed)):
            if keep:
                kept.pop(key, None)
                kept[key] = exchange
                while len(kept) > limit:
                    kept.popitem(last=False)

    def exchanges(self) -> list[Exchange]:
        """The answers and failures kept, the oldest first."""
        latest = list(self._latest.values())
        failed = [exchange for exchange in self._failed.values() if exchange not in latest]
        return sorted(latest + failed, key=lambda exchange: exchange.at)

    def forget_private(self, scope: PrivateScope | None = None) -> None:
        """Forget the answers and failures kept of a method of `PRIVATE`: those `scope` kept, or
        every one without it."""
        for kept in (self._latest, self._failed):
            for key in [key for key, exchange in kept.items() if exchange.endpoint in PRIVATE and (scope is None or exchange.scope is scope)]:
                del kept[key]

    def clear(self) -> None:
        """Forget every answer and failure kept."""
        self._latest.clear()
        self._failed.clear()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def endpoint(url: str) -> str:
    """What `url` asks for: the Aula API method, or the path of a widget's request."""
    parts = urlsplit(url)
    return dict(parse_qsl(parts.query)).get("method") or parts.path


def _url(url: str, params: Mapping[str, str] | None) -> str:
    return url if params is None else str(URL(url, encoded=True).update_query(params))


def _body(response: HttpResponse) -> Any:
    try:
        return response.json()
    except ValueError:
        return response.text
