"""Decompression-bomb protection: stacked Content-Encoding layers and a decoded-size limit.

No network: responses come from httpx.MockTransport and are decoded by httpx's
real decoders, so these tests exercise the same code path as a live response.
"""
import gzip
import zlib

import httpx
import pytest

from CheckmarxPythonSDK import api_client
from CheckmarxPythonSDK.api_client import ApiClient
from CheckmarxPythonSDK.configuration import Configuration
from CheckmarxPythonSDK.utilities.response_guard import (
    DEFAULT_MAX_DECODED_RESPONSE_SIZE,
    MAX_DECODED_SIZE_EXTENSION,
    ResponseRejectedError,
    ResponseTooLargeError,
    UnsupportedContentEncodingError,
    guard_response,
)

MIB = 1024 * 1024


def make_client(raw: bytes, content_encoding: str = None, content_length: int = None):
    headers = {}
    if content_encoding:
        headers["Content-Encoding"] = content_encoding
    if content_length is not None:
        headers["Content-Length"] = str(content_length)

    def handler(request):
        return httpx.Response(200, headers=headers, stream=httpx.ByteStream(raw))

    return httpx.Client(
        transport=httpx.MockTransport(handler),
        event_hooks={"response": [guard_response]},
    )


def get(client, limit=None):
    extensions = {MAX_DECODED_SIZE_EXTENSION: limit} if limit is not None else {}
    return client.get("http://test/", extensions=extensions)


# ------------------------------------------------------ Content-Encoding layers

def test_single_gzip_layer_is_decoded():
    client = make_client(gzip.compress(b"hello"), "gzip")
    assert get(client).content == b"hello"


def test_two_stacked_layers_are_rejected_even_when_tiny():
    body = gzip.compress(gzip.compress(b"hello"))
    with pytest.raises(UnsupportedContentEncodingError):
        get(make_client(body, "gzip, gzip"))


def test_layers_listed_in_separate_headers_are_counted():
    body = gzip.compress(gzip.compress(b"hello"))
    client = httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(
            200, headers=[("Content-Encoding", "gzip"), ("Content-Encoding", "deflate")],
            stream=httpx.ByteStream(body))),
        event_hooks={"response": [guard_response]},
    )
    with pytest.raises(UnsupportedContentEncodingError):
        get(client)


def test_identity_does_not_count_as_a_layer():
    client = make_client(gzip.compress(b"hello"), "gzip, identity")
    assert get(client).content == b"hello"


def test_layer_rule_applies_without_a_size_limit():
    body = gzip.compress(gzip.compress(b"x" * 1000))
    with pytest.raises(ResponseRejectedError):
        get(make_client(body, "gzip, gzip"), limit=None)


def test_layer_rule_applies_to_streamed_responses():
    body = gzip.compress(gzip.compress(b"hello"))
    client = make_client(body, "gzip, gzip")
    with pytest.raises(UnsupportedContentEncodingError):
        with client.stream("GET", "http://test/") as response:
            list(response.iter_bytes())


# ---------------------------------------------------------------- size limit

def test_single_layer_bomb_is_rejected_when_over_the_limit():
    bomb = gzip.compress(b"\0" * (20 * MIB))  # about 20 KB on the wire
    assert len(bomb) < 100_000
    with pytest.raises(ResponseTooLargeError):
        get(make_client(bomb, "gzip"), limit=1 * MIB)


def test_deflate_bomb_is_rejected_too():
    bomb = zlib.compress(b"\0" * (20 * MIB))
    with pytest.raises(ResponseTooLargeError):
        get(make_client(bomb, "deflate"), limit=1 * MIB)


def test_response_under_the_limit_is_returned_intact():
    payload = b"a" * (2 * MIB)
    assert get(make_client(gzip.compress(payload), "gzip"), limit=4 * MIB).content == payload


def test_without_a_limit_nothing_is_capped():
    bomb = gzip.compress(b"\0" * (20 * MIB))
    assert len(get(make_client(bomb, "gzip"), limit=None).content) == 20 * MIB


def test_zero_disables_the_limit():
    bomb = gzip.compress(b"\0" * (5 * MIB))
    assert len(get(make_client(bomb, "gzip"), limit=0).content) == 5 * MIB


def test_uncompressed_body_over_the_limit_is_rejected():
    with pytest.raises(ResponseTooLargeError):
        get(make_client(b"x" * (3 * MIB)), limit=1 * MIB)


def test_declared_content_length_over_the_limit_is_rejected_before_reading():
    client = make_client(b"tiny", content_length=10 * 1024 * MIB)
    with pytest.raises(ResponseTooLargeError, match="exceeds the limit"):
        get(client, limit=1 * MIB)


def test_streamed_read_is_limited_too():
    bomb = gzip.compress(b"\0" * (20 * MIB))
    client = make_client(bomb, "gzip")
    with pytest.raises(ResponseTooLargeError):
        with client.stream("GET", "http://test/", extensions={MAX_DECODED_SIZE_EXTENSION: 1 * MIB}) as r:
            list(r.iter_bytes(chunk_size=64 * 1024))


def test_rejections_are_value_errors():
    # call sites already handle ValueError for HTTP errors
    assert issubclass(ResponseTooLargeError, ValueError)
    assert issubclass(UnsupportedContentEncodingError, ValueError)


# ---------------------------------------------------------- SDK integration

def make_api_client(transport, **config):
    configuration = Configuration(
        server_base_url="http://test", iam_base_url="http://iam", token_url="http://iam/token",
        tenant_name="t", grant_type="refresh_token", client_id="c", **config)
    client = ApiClient(configuration=configuration)
    client.session = httpx.Client(transport=transport, event_hooks={"response": [guard_response]})
    return client


def raw_call_api(client, **kwargs):
    # skip the @retry wrapper: it fetches a token from the network
    return ApiClient.call_api.__wrapped__(client, "GET", "http://test/", **kwargs)


def bomb_transport(size=20 * MIB):
    bomb = gzip.compress(b"\0" * size)
    return httpx.MockTransport(lambda r: httpx.Response(
        200, headers={"Content-Encoding": "gzip"}, stream=httpx.ByteStream(bomb)))


def test_create_session_registers_the_guard():
    session = api_client.create_session(Configuration(server_base_url="http://x", verify=False))
    assert guard_response in session.event_hooks["response"]


def test_default_limit_is_512_mib():
    assert Configuration().max_decoded_response_size == DEFAULT_MAX_DECODED_RESPONSE_SIZE == 512 * MIB


def test_call_api_uses_the_configured_limit():
    client = make_api_client(bomb_transport(), max_decoded_response_size=1 * MIB)
    with pytest.raises(ResponseTooLargeError):
        raw_call_api(client)


def test_call_api_allows_a_response_within_the_limit():
    client = make_api_client(bomb_transport(), max_decoded_response_size=64 * MIB)
    assert len(raw_call_api(client).content) == 20 * MIB


def test_call_api_per_call_override():
    client = make_api_client(bomb_transport(), max_decoded_response_size=64 * MIB)
    with pytest.raises(ResponseTooLargeError):
        raw_call_api(client, max_decoded_size=1 * MIB)
    # 0 turns the limit off for one call
    client = make_api_client(bomb_transport(), max_decoded_response_size=1 * MIB)
    assert len(raw_call_api(client, max_decoded_size=0).content) == 20 * MIB


def test_call_api_rejects_stacked_layers():
    body = gzip.compress(gzip.compress(b"hi"))
    transport = httpx.MockTransport(lambda r: httpx.Response(
        200, headers={"Content-Encoding": "gzip, gzip"}, stream=httpx.ByteStream(body)))
    with pytest.raises(UnsupportedContentEncodingError):
        raw_call_api(make_api_client(transport))


def test_cxone_config_reads_the_limit(monkeypatch):
    from CheckmarxPythonSDK.CxOne import config as cxone_config

    def fake_get_config(config_default, section, prefix):
        return dict(config_default, tenant_name="t", max_decoded_response_size="1048576")

    monkeypatch.setattr(cxone_config, "get_config", fake_get_config)
    assert cxone_config.construct_configuration().max_decoded_response_size == 1048576
