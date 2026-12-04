"""Tests of the HTTP session the login and the API client send their requests on."""

from __future__ import annotations

import asyncio
import socket
from collections.abc import Awaitable, Callable

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

from aula_connect.http import MAX_REDIRECTS, HttpSession, NotResentError
from aula_connect.widget_probe import probe_session


def test_a_redirect_without_end_is_followed_only_so_far() -> None:
    requests: list[str] = []

    async def redirect_to_itself(request: web.Request) -> web.StreamResponse:
        requests.append(request.path_qs)
        raise web.HTTPFound(f"/loop?hop={len(requests)}")

    async def run() -> None:
        app = web.Application()
        app.router.add_get("/loop", redirect_to_itself)
        async with TestServer(app) as server, aiohttp.ClientSession() as session:
            await HttpSession(session).get(str(server.make_url("/loop")))

    with pytest.raises(aiohttp.TooManyRedirects):
        asyncio.run(run())
    assert len(requests) == MAX_REDIRECTS + 1


def test_a_cookie_the_session_does_not_have_reads_as_the_default() -> None:
    async def run() -> tuple[str, str]:
        async with aiohttp.ClientSession() as session:
            cookies = HttpSession(session).cookies
            return cookies.get("SessionUuid"), cookies.get("SessionUuid", "none")

    assert asyncio.run(run()) == ("", "none")



def _serve(received: list[str]) -> Callable[[asyncio.StreamReader, asyncio.StreamWriter], Awaitable[None]]:
    """A server keeping its connections alive that answers /ok, and closes the connection of a
    request to /drop once it has read it, without an answer; the methods it read at /drop."""

    async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        while not reader.at_eof():
            try:
                head = (await reader.readuntil(b"\r\n\r\n")).decode()
            except asyncio.IncompleteReadError:
                break
            method, path, _ = head.split("\r\n")[0].split(" ")
            sizes = [int(line.split(":")[1]) for line in head.split("\r\n") if line.lower().startswith("content-length:")]
            await reader.readexactly(sizes[0] if sizes else 0)
            if path == "/drop":
                received.append(method)
                break
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
            await writer.drain()
        writer.close()

    return serve


async def _drop(method: str, received: list[str]) -> None:
    """Send a GET, answered on a kept-alive connection, then `method` on it to /drop, on the
    probe's session."""
    server = await asyncio.start_server(_serve(received), "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    async with server, probe_session() as session:
        http = HttpSession(session)
        await http.get(f"http://127.0.0.1:{port}/ok")
        await http.request(method, f"http://127.0.0.1:{port}/drop", json={"Cpr": "0000000000"})


@pytest.mark.parametrize("method", ["PUT", "DELETE", "POST", "PATCH"])
def test_a_request_that_changes_something_is_sent_once_when_its_kept_alive_connection_breaks(method: str) -> None:
    received: list[str] = []
    with pytest.raises(aiohttp.ClientError) as raised:
        asyncio.run(_drop(method, received))
    assert received == [method]
    assert isinstance(raised.value, NotResentError)


def test_a_read_whose_kept_alive_connection_breaks_is_sent_again_as_aiohttp_does() -> None:
    """The server breaks the connection as aiohttp's retry needs: a read is sent again."""
    received: list[str] = []
    with pytest.raises(aiohttp.ServerDisconnectedError):
        asyncio.run(_drop("GET", received))
    assert received == ["GET", "GET"]


def test_a_request_that_changes_something_and_cannot_connect_raises_that_it_did_not_connect() -> None:
    async def run() -> None:
        with socket.socket() as closed:
            closed.bind(("127.0.0.1", 0))
            port = closed.getsockname()[1]
        async with probe_session() as session:
            await HttpSession(session).request("PUT", f"http://127.0.0.1:{port}/drop", json={})

    with pytest.raises(aiohttp.ClientConnectorError):
        asyncio.run(run())
