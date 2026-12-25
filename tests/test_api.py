"""API client tests."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import pytest

from custom_components.tuneshine.api import TuneshineClient, TuneshineError
from custom_components.tuneshine.const import REQUEST_TIMEOUT, UPLOAD_TIMEOUT


class _Response:
    status = 200
    body = b'{"hardwareId": "24:58:7c:d1:3d:58"}'

    async def read(self) -> bytes:
        return self.body


class _Session:
    """Records the timeout each request was made with."""

    def __init__(self) -> None:
        self.timeouts: dict[tuple[str, str], float | None] = {}
        self.response = _Response()

    @asynccontextmanager
    async def request(self, method: str, url: str, *, timeout: Any, **kwargs: Any):
        self.timeouts[(method, url.removeprefix("http://tuneshine"))] = timeout.total
        yield self.response


@pytest.mark.parametrize("body", [b"", b"null", b"[]", b"{}", b'{"hardwareId":"a","config":null}'])
async def test_invalid_state(body):
    session = _Session()
    session.response.body = body
    with pytest.raises(TuneshineError):
        await TuneshineClient(session, "tuneshine").get_state()


@pytest.mark.parametrize("header, delay", [("200", 200), ("1", 60), ("bad", 60), ("999999", 86400)])
async def test_rate_limit(header, delay):
    session = _Session()
    session.response.status = 429
    session.response.headers = {"Retry-After": header}
    with pytest.raises(TuneshineError) as error:
        await TuneshineClient(session, "tuneshine").get_state()
    assert error.value.retry_after == delay


async def test_uploads_get_longer_timeout() -> None:
    """Animated WebPs can take the device over 10 s to accept; polling stays quick."""
    session = _Session()
    client = TuneshineClient(session, "tuneshine")  # type: ignore[arg-type]

    await client.post_image(b"webp", {"idle": True})
    await client.get_state()
    await client.delete_image(preserve_image=False)

    assert UPLOAD_TIMEOUT > REQUEST_TIMEOUT
    assert session.timeouts == {
        ("POST", "/image"): UPLOAD_TIMEOUT,
        ("GET", "/state"): REQUEST_TIMEOUT,
        ("DELETE", "/image"): REQUEST_TIMEOUT,
    }
