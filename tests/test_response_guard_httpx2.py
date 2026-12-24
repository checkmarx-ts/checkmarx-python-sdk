"""The response guard must also work with httpx2 (the Pydantic fork of httpx).

Skipped unless httpx2 is installed. httpx2 decoders return iterators of bytes
instead of bytes, which the guard has to handle.
"""
import gzip

import pytest

httpx2 = pytest.importorskip("httpx2")

from CheckmarxPythonSDK.utilities.response_guard import (  # noqa: E402
    MAX_DECODED_SIZE_EXTENSION,
    ResponseTooLargeError,
    UnsupportedContentEncodingError,
    guard_response,
)

MIB = 1024 * 1024


def make_client(raw, content_encoding=None):
    headers = {"Content-Encoding": content_encoding} if content_encoding else {}
    return httpx2.Client(
        transport=httpx2.MockTransport(lambda r: httpx2.Response(
            200, headers=headers, stream=httpx2.ByteStream(raw))),
        event_hooks={"response": [guard_response]},
    )


def get(client, limit=None):
    extensions = {MAX_DECODED_SIZE_EXTENSION: limit} if limit is not None else {}
    return client.get("http://test/", extensions=extensions)


def test_single_layer_is_decoded():
    assert get(make_client(gzip.compress(b"hello"), "gzip"), 1 * MIB).content == b"hello"


def test_stacked_layers_are_rejected():
    with pytest.raises(UnsupportedContentEncodingError):
        get(make_client(gzip.compress(gzip.compress(b"x")), "gzip, gzip"))


def test_single_layer_bomb_is_rejected_over_the_limit():
    bomb = gzip.compress(b"\0" * (20 * MIB))
    with pytest.raises(ResponseTooLargeError):
        get(make_client(bomb, "gzip"), 1 * MIB)


def test_response_under_the_limit_is_intact():
    payload = b"a" * (2 * MIB)
    assert get(make_client(gzip.compress(payload), "gzip"), 4 * MIB).content == payload


def test_streamed_read_is_limited():
    bomb = gzip.compress(b"\0" * (20 * MIB))
    client = make_client(bomb, "gzip")
    with pytest.raises(ResponseTooLargeError):
        with client.stream("GET", "http://test/", extensions={MAX_DECODED_SIZE_EXTENSION: 1 * MIB}) as r:
            list(r.iter_bytes())
