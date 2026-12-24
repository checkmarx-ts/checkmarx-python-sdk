"""Protection against decompression bombs in HTTP responses.

A hostile or compromised server (or a man-in-the-middle when ``verify=False``)
can answer with a tiny, highly compressed body, or with several stacked
``Content-Encoding`` layers, that expands to gigabytes in the client's memory
(CWE-409; for example CVE-2026-142228 in httpx <= 0.29.0). Neither httpx nor
httpx2 bounds the *total* decoded size of a non-streamed read, so the SDK does:

1. every response with more than one ``Content-Encoding`` layer is rejected
   (:class:`UnsupportedContentEncodingError`). Real servers send one layer, and
   stacked layers are what turn one network read into tens of megabytes;
2. a request may carry a decoded-size limit in its ``extensions``
   (:data:`MAX_DECODED_SIZE_EXTENSION`). The decoded body is counted while it
   is read and the response is rejected (:class:`ResponseTooLargeError`) once
   the limit is exceeded. httpx 0.29.0 decodes one whole network read per
   step, and a read can expand about 1000x, so the check runs after that step
   (measured: a 256 MiB single-layer bomb and a 64 MiB limit peaked at roughly
   160-210 MiB instead of 595 MiB). httpx2 decodes incrementally in small chunks, so the
   limit is enforced chunk by chunk with no such overshoot.

The hook only uses ``response.headers``, ``response.request.extensions`` and
``response._get_content_decoder()``, which httpx and its fork httpx2 share, and
imports neither of them, so it works with both. The decoders' ``decode`` and
``flush`` return ``bytes`` in httpx and an iterator of ``bytes`` in httpx2; both
are handled.
"""
import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)

#: Default limit for the decoded body of a ``call_api`` response (512 MiB).
DEFAULT_MAX_DECODED_RESPONSE_SIZE = 512 * 1024 * 1024

#: Key of the request extension that carries the decoded-size limit in bytes.
MAX_DECODED_SIZE_EXTENSION = "cx_max_decoded_size"


class ResponseRejectedError(ValueError):
    """The response was refused before it could exhaust the client's memory."""


class UnsupportedContentEncodingError(ResponseRejectedError):
    """More than one Content-Encoding layer."""


class ResponseTooLargeError(ResponseRejectedError):
    """The decoded body is larger than the configured limit."""


def content_encoding_layers(response: Any) -> list:
    """The non-identity Content-Encoding values of a response, in order."""
    values = response.headers.get_list("content-encoding", split_commas=True)
    layers = [value.strip().lower() for value in values]
    return [layer for layer in layers if layer and layer != "identity"]


def _limit(response: Any) -> Optional[int]:
    limit = response.request.extensions.get(MAX_DECODED_SIZE_EXTENSION)
    return limit if limit and limit > 0 else None


def guard_response(response: Any) -> None:
    """httpx/httpx2 ``response`` event hook; runs before the body is read."""
    layers = content_encoding_layers(response)
    if len(layers) > 1:
        raise UnsupportedContentEncodingError(
            f"refusing a response with {len(layers)} stacked Content-Encoding "
            f"layers ({', '.join(layers)}); possible decompression bomb"
        )

    limit = _limit(response)
    if limit is None:
        return

    if not layers:
        # not compressed: Content-Length is the real size, reject before reading
        try:
            declared = int(response.headers.get("content-length", ""))
        except ValueError:
            declared = None
        if declared is not None and declared > limit:
            raise ResponseTooLargeError(
                f"response of {declared} bytes exceeds the limit of {limit} bytes"
            )

    get_decoder = getattr(response, "_get_content_decoder", None)
    if get_decoder is None:  # pragma: no cover - unknown client library
        logger.warning(
            "cannot enforce the decoded-size limit: %s has no _get_content_decoder",
            type(response).__module__,
        )
        return
    decoder = get_decoder()
    decoded = 0

    def count(size: int) -> None:
        nonlocal decoded
        decoded += size
        if decoded > limit:
            raise ResponseTooLargeError(
                f"decoded response exceeds the limit of {limit} bytes"
            )

    def counting(method):
        def wrapper(*args, **kwargs):
            out = method(*args, **kwargs)
            if isinstance(out, (bytes, bytearray)):  # httpx
                count(len(out))
                return out
            return _count_chunks(out, count)  # httpx2: iterator of bytes

        return wrapper

    decoder.decode = counting(decoder.decode)
    decoder.flush = counting(decoder.flush)


def _count_chunks(chunks, count):
    for chunk in chunks:
        count(len(chunk))
        yield chunk
