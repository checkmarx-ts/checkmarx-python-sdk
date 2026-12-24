import certifi
import functools
import httpx
import ssl
import time
import typing
from typing import Callable, Union
import logging
logger = logging.getLogger(__name__)
from .configuration import Configuration
from .rate_limiter import RateLimiter
from .__version__ import __version__
from CheckmarxPythonSDK.utilities.response_guard import (
    guard_response,
    MAX_DECODED_SIZE_EXTENSION,
)
from CheckmarxPythonSDK.utilities.compat import (
    OK,
    UNAUTHORIZED,
    NO_CONTENT,
    CREATED,
    ACCEPTED,
)


def create_session(configuration: Configuration) -> httpx.Client:
    raw_verify = configuration.verify
    if isinstance(raw_verify, str):
        raw_verify = False if raw_verify.lower() == "false" else (True if raw_verify.lower() == "true" else raw_verify)
    if raw_verify is False:
        verify = False
    else:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.maximum_version = ssl.TLSVersion.TLSv1_3
        ctx.load_verify_locations(certifi.where())
        if raw_verify is not True:
            ctx.load_verify_locations(raw_verify)
        verify = ctx
    # httpx ignores Client-level proxy/cert when a custom transport is given,
    # so they must be configured on the transport itself.
    return httpx.Client(
        timeout=configuration.timeout,
        transport=httpx.HTTPTransport(
            retries=3,
            verify=verify,
            cert=configuration.cert,
            proxy=configuration.proxy,
        ),
        follow_redirects=True,
        headers={"User-Agent": f"checkmarx-python-sdk/{__version__}"},
        # reject stacked Content-Encoding layers and enforce the decoded-size
        # limit of a request (decompression-bomb protection)
        event_hooks={"response": [guard_response]},
    )


def create_token_request_data(configuration: Configuration) -> dict:
    # default to SAST platform
    token_req_data = {
        "username": configuration.username,
        "password": configuration.password,
        "grant_type": configuration.grant_type,
        "scope": configuration.scope,
        "client_id": configuration.client_id,
        "client_secret": configuration.client_secret,
    }
    # CxOne uses Keycloak OIDC — detect by URL shape so multi-tenant
    # (iam.checkmarx.net), single-tenant (*.cxone.cloud), and any future
    # deployment topology are all covered without a hostname allowlist.
    if "/auth/realms/" in configuration.token_url and "/protocol/openid-connect/token" in configuration.token_url:
        token_req_data = {
            "grant_type": "client_credentials",
            "client_id": configuration.client_id,
            "client_secret": configuration.client_secret,
        }
        if configuration.grant_type == "refresh_token":
            token_req_data = {
                "grant_type": "refresh_token",
                "client_id": "ast-app",
                "refresh_token": configuration.api_key,
            }
    # SCA platform
    if "platform.checkmarx.net" in configuration.token_url:
        token_req_data = {
            "username": configuration.username,
            "password": configuration.password,
            "acr_values": "Tenant:" + str(configuration.tenant_name),
            "grant_type": "password",
            "scope": configuration.scope,
            "client_id": "sca_resource_owner",
        }
    return token_req_data


class TokenManager:
    def __init__(self, token_refresh_func: Callable[..., str], *args, **kwargs):
        self.token_refresh_func = token_refresh_func
        self.args = args
        self.kwargs = kwargs
        self.current_token = None

    def get_token(self) -> str:
        if self.current_token is None:
            self.refresh_token()
        return self.current_token

    def refresh_token(self) -> None:
        self.current_token = self.token_refresh_func(*self.args, **self.kwargs)


def _retry_after_seconds(response) -> typing.Optional[float]:
    """
    Parse a Retry-After header as a wait time in seconds.

    Args:
        response: the HTTP response whose headers are inspected.

    Returns:
        float seconds to wait, at least 1; None if the header is absent or unparseable.
    """
    retry_after = response.headers.get("Retry-After")
    if not retry_after:
        return None
    try:
        # If it's a number of seconds
        return max(1, float(retry_after))
    except ValueError:
        # If it's a GMT date string, parse it
        from email.utils import parsedate_to_datetime

        import datetime

        retry_date = parsedate_to_datetime(retry_after)
        backoff_time = (
            retry_date - datetime.datetime.now(datetime.timezone.utc)
        ).total_seconds()
        return max(1, backoff_time)


_IDEMPOTENT_METHODS = ("GET", "HEAD", "OPTIONS")


def retry():
    """
    Decorator that retries the HTTP request when receiving a 401 Unauthorized, 429 Too Many Requests,
    or 500/502/503/504 server error response. Uses self.configuration.max_retries to determine the retry count.
    """

    def decorator(func: Callable):
        @functools.wraps(func)
        def wrapper(self, *args, **kwargs):
            max_retries = self.configuration.max_retries
            retries = 0
            last_exception = None

            while retries <= max_retries:
                try:
                    headers = dict(kwargs.get("headers", {}) or {})
                    token = self.token_manager.get_token()
                    headers["Authorization"] = f"Bearer {token}"
                    kwargs["headers"] = headers

                    try:
                        response = func(self, *args, **kwargs)
                    except httpx.TransportError as transport_error:
                        # Timeouts and connection drops. Only idempotent reads are
                        # retried; repeating a POST could create duplicates.
                        method = kwargs.get("method") or (args[0] if args else "")
                        if (
                            str(method).upper() in _IDEMPOTENT_METHODS
                            and retries < max_retries
                        ):
                            wait = min(5 * (2**retries), 60)
                            logger.info(
                                f"{type(transport_error).__name__}, retrying in "
                                f"{wait}s ({retries + 1}/{max_retries})"
                            )
                            time.sleep(wait)
                            retries += 1
                            continue
                        raise

                    if hasattr(response, "status_code"):
                        if response.status_code == 401:
                            if retries < max_retries:
                                self.token_manager.refresh_token()
                                retries += 1
                                continue
                            else:
                                response.raise_for_status()
                        elif response.status_code in (500, 502, 503, 504):
                            if retries < max_retries:
                                # Server-side errors such as gateway timeouts (504) often
                                # resolve after a short wait — e.g. a report export may
                                # still be generating server-side. Back off before retrying.
                                backoff_time = _retry_after_seconds(response)
                                if backoff_time is None:
                                    # Exponential backoff: 30s, 60s, 120s, ... capped at
                                    # 180s (3 minutes). Gateway timeouts (504) often mean the
                                    # operation is still running server-side, so the waits are
                                    # generous enough to let report generation finish.
                                    base_wait = 30
                                    max_wait = 180
                                    backoff_time = min(
                                        base_wait * (2**retries), max_wait
                                    )

                                logger.info(f"Server error ({response.status_code}), waiting {backoff_time:.2f} seconds before retrying...")
                                time.sleep(backoff_time)
                                retries += 1
                                continue
                            else:
                                # Retries exhausted — raise the same ValueError format the
                                # SDK has always used for HTTP errors.
                                check_response(response)
                        elif response.status_code == 429:
                            if retries < max_retries:
                                # Handle rate limiting
                                # 1. Try to get Retry-After header first
                                backoff_time = _retry_after_seconds(response)

                                # 2. If no Retry-After, use exponential backoff
                                if backoff_time is None:
                                    # Initial wait: 60 seconds (1 minute), max wait: 300 seconds (5 minutes)
                                    base_wait = 60
                                    max_wait = 300
                                    backoff_time = min(
                                        base_wait * (2**retries), max_wait
                                    )

                                logger.info(f"Rate limited (429), waiting {backoff_time:.2f} seconds before retrying...")
                                time.sleep(backoff_time)
                                retries += 1
                                continue
                            else:
                                # Retries exhausted — raise the same ValueError format the
                                # SDK has always used for HTTP errors.
                                check_response(response)

                    # Statuses the retry logic does not handle (e.g. 404, 400) must still
                    # raise; success responses pass through unchanged.
                    check_response(response)
                    return response

                except Exception as e:
                    logger.error(f"error: {e}")
                    raise

            if last_exception:
                raise last_exception
            raise Exception("Max retries exceeded")

        return wrapper

    return decorator


def check_response(response):
    method = response.request.method
    status_code = response.status_code
    text = response.text
    if True in [
        method in ["GET", "HEAD"] and status_code not in [OK, UNAUTHORIZED],
        method == "POST"
        and status_code not in [OK, NO_CONTENT, CREATED, UNAUTHORIZED, ACCEPTED],
        method in ["PUT", "PATCH", "DELETE"]
        and status_code not in [OK, NO_CONTENT, ACCEPTED, UNAUTHORIZED],
    ]:
        raise ValueError(
            "HttpStatusCode: {code}".format(code=status_code),
            "ErrorMessage: {msg}".format(msg=text),
        )


class ApiClient:
    def __init__(self, configuration: Configuration = None, url_prefix: str = ""):
        self.configuration = configuration
        self.session = create_session(configuration=configuration)
        self.token_req_data = create_token_request_data(configuration=configuration)
        self.token_manager = TokenManager(token_refresh_func=self.refresh_token)
        self.url_prefix = url_prefix

        # Initialize rate limiter with configuration values
        capacity = configuration.rate_limit_capacity
        if configuration.rate_limit_refill_rate:
            refill_rate = configuration.rate_limit_refill_rate
        else:
            # Calculate refill rate if not provided
            refill_rate = capacity / configuration.rate_limit_period
        self.rate_limiter = RateLimiter(capacity=capacity, refill_rate=refill_rate)

    def refresh_token(self):
        auth_response = self.session.post(
            url=self.configuration.token_url,
            data=self.token_req_data,
            timeout=self.configuration.timeout,
        )
        auth_response.raise_for_status()
        return auth_response.json()["access_token"]

    @retry()
    def call_api(
        self,
        method: str,
        url: str,
        params: dict = None,
        data=None,
        files=None,
        json: Union[typing.Any, None] = None,
        auth=None,
        headers: dict = None,
        timeout: Union[float, None] = None,
        max_decoded_size: Union[int, None] = None,
    ):
        """Send a request.

        ``timeout`` overrides ``configuration.timeout`` for this call only, e.g.
        for large report downloads that need longer than ordinary requests.

        ``max_decoded_size`` overrides ``configuration.max_decoded_response_size``
        for this call: the largest decoded response body in bytes. A bigger
        response raises ``ResponseTooLargeError`` (a ``ValueError``) instead of
        being read into memory; ``0`` disables the limit. For bodies that really
        are huge use ``download_to``, which streams to disk.
        """
        # Acquire token for rate limiting
        if not self.rate_limiter.acquire():
            raise RuntimeError("Rate limiter failed to acquire token")

        if params:
            params = {k: v for k, v in params.items() if v is not None}

        # httpx auto-sets Content-Type for multipart uploads; explicit Content-Type
        # from get_headers() would override it, breaking file uploads.
        if files and headers:
            headers.pop("Content-Type", None)

        response = self.session.request(
            method=method,
            url=url,
            params=params,
            data=data,
            files=files,
            json=json,
            auth=auth,
            timeout=self.configuration.timeout if timeout is None else timeout,
            headers=headers,
            extensions={
                MAX_DECODED_SIZE_EXTENSION: (
                    self.configuration.max_decoded_response_size
                    if max_decoded_size is None
                    else max_decoded_size
                )
            },
        )
        # Note: check_response() runs in the @retry wrapper after the retry
        # decision, so 429/5xx responses reach the retry logic instead of
        # raising immediately.
        return response

    def download_to(
        self,
        method: str,
        url: str,
        path: str,
        params: dict = None,
        json: Union[typing.Any, None] = None,
        headers: dict = None,
        timeout: Union[float, None] = None,
        chunk_size: int = 1024 * 1024,
    ) -> str:
        """Stream a response body to ``path`` without holding it in memory.

        Use this for large reports and exports instead of ``call_api`` followed by
        ``response.content``. The body is written to ``<path>.part`` and moved to
        ``path`` only after it was fully received, so a failed download never leaves
        a truncated file at ``path``.

        A 401 refreshes the token and retries once. Idempotent requests (GET/HEAD)
        are retried on timeouts and connection errors up to
        ``configuration.max_retries`` times, restarting the download from the start.

        Args:
            method (str): HTTP method.
            url (str): request url.
            path (str): destination file path.
            timeout (float): per-call timeout in seconds; defaults to
                ``configuration.timeout``. The read timeout applies between chunks.
            chunk_size (int): bytes read per chunk.

        Returns:
            str: ``path``

        Raises:
            ValueError: on an HTTP error status, in the same format as call_api.
            httpx.TransportError: when retries are exhausted.
        """
        import os

        if not self.rate_limiter.acquire():
            raise RuntimeError("Rate limiter failed to acquire token")
        if params:
            params = {k: v for k, v in params.items() if v is not None}
        effective_timeout = self.configuration.timeout if timeout is None else timeout
        idempotent = str(method).upper() in _IDEMPOTENT_METHODS
        part_path = f"{path}.part"
        token_refreshed = False
        transport_retries = 0

        while True:
            request_headers = dict(headers or {})
            request_headers["Authorization"] = f"Bearer {self.token_manager.get_token()}"
            try:
                with self.session.stream(
                    method=method,
                    url=url,
                    params=params,
                    json=json,
                    headers=request_headers,
                    timeout=effective_timeout,
                ) as response:
                    if response.status_code == UNAUTHORIZED and not token_refreshed:
                        token_refreshed = True
                        self.token_manager.refresh_token()
                        continue
                    if response.status_code not in (OK, ACCEPTED, NO_CONTENT):
                        response.read()  # error bodies are small
                        check_response(response)
                        raise ValueError(
                            f"HttpStatusCode: {response.status_code}",
                            f"ErrorMessage: {response.text}",
                        )
                    with open(part_path, "wb") as file:
                        for chunk in response.iter_bytes(chunk_size=chunk_size):
                            file.write(chunk)
                os.replace(part_path, path)
                return path
            except httpx.TransportError as transport_error:
                self._remove_quietly(part_path)
                if idempotent and transport_retries < self.configuration.max_retries:
                    wait = min(5 * (2**transport_retries), 60)
                    logger.info(
                        f"{type(transport_error).__name__} while downloading, "
                        f"retrying in {wait}s"
                    )
                    time.sleep(wait)
                    transport_retries += 1
                    continue
                raise
            except BaseException:
                self._remove_quietly(part_path)
                raise

    @staticmethod
    def _remove_quietly(path: str) -> None:
        import os

        try:
            os.remove(path)
        except OSError:
            pass

