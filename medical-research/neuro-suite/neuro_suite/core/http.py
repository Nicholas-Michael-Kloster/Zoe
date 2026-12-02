"""Pure-stdlib HTTP client with per-host throttling and selective retry/backoff."""

from __future__ import annotations

import http.client
import io
import json
import os
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping
from email.message import Message
from pathlib import Path
from typing import Any, cast

from neuro_suite.core.formatting import strip_em_dashes

DEFAULT_USER_AGENT = "NeuroSuite/1.0 (open-biomedical-research; non-clinical)"

DEFAULT_HOST_INTERVALS: dict[str, float] = {
    "eutils.ncbi.nlm.nih.gov": 0.35,
    "api.fda.gov": 0.25,
    "www.ebi.ac.uk": 0.10,
    "clinicaltrials.gov": 0.20,
    "rest.uniprot.org": 0.10,
    "rxnav.nlm.nih.gov": 0.10,
    "dailymed.nlm.nih.gov": 0.15,
}

DEFAULT_MIN_INTERVAL = 0.0
RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})

_ORIG_URLOPEN = urllib.request.urlopen
_PROXY_ENV_KEYS = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
)
_KEEPALIVE_TLS = threading.local()


def _build_keepalive_opener() -> Callable[..., Any]:
    """Return a thread-safe HTTP keep-alive opener when no proxy override is active."""
    if urllib.request.urlopen is not _ORIG_URLOPEN:
        return urllib.request.urlopen
    if any(os.environ.get(k, "").strip() for k in _PROXY_ENV_KEYS):
        return urllib.request.urlopen
    try:
        import requests
        from requests.adapters import HTTPAdapter
    except ImportError:
        return urllib.request.urlopen

    def _get_thread_session() -> Any:
        sess = getattr(_KEEPALIVE_TLS, "session", None)
        if sess is None:
            sess = requests.Session()
            adapter = HTTPAdapter(pool_connections=4, pool_maxsize=4)
            sess.mount("https://", adapter)
            sess.mount("http://", adapter)
            _KEEPALIVE_TLS.session = sess
        return sess

    def _keepalive_open(
        req: urllib.request.Request,
        timeout: float | None = None,
    ) -> io.BytesIO:
        if (
            urllib.request.urlopen is not _ORIG_URLOPEN
            or any(os.environ.get(k, "").strip() for k in _PROXY_ENV_KEYS)
        ):
            with urllib.request.urlopen(req, timeout=timeout) as fallback_resp:
                return io.BytesIO(fallback_resp.read())
        hdrs = {str(k): str(v) for k, v in req.header_items()}
        eff_timeout = 20.0 if timeout is None else float(timeout)
        session = _get_thread_session()
        try:
            resp = session.get(req.full_url, headers=hdrs, timeout=eff_timeout)
        except requests.RequestException as exc:
            raise urllib.error.URLError(str(exc)) from exc
        if resp.status_code >= 400:
            msg_hdrs = Message()
            for hk, hv in resp.headers.items():
                msg_hdrs[str(hk)] = str(hv)
            raise urllib.error.HTTPError(
                req.full_url,
                int(resp.status_code),
                str(resp.reason or f"HTTP {resp.status_code}"),
                msg_hdrs,
                io.BytesIO(resp.content),
            )
        return io.BytesIO(resp.content)

    return _keepalive_open


class ApiError(RuntimeError):
    """Raised when a remote API or HTTP fetch fails."""

    def __init__(
        self,
        message: str,
        *,
        url: str = "",
        status_code: int | None = None,
        body_excerpt: str = "",
        attempts: int = 1,
    ) -> None:
        cleaned = strip_em_dashes(message)
        super().__init__(cleaned)
        self.message = cleaned
        self.url = url
        self.status_code = status_code
        self.body_excerpt = strip_em_dashes(body_excerpt)
        self.attempts = attempts


class HttpNotFoundError(ApiError):
    """Raised immediately on HTTP 404 without retrying (e.g., OpenFDA empty match)."""


class HttpRateLimitError(ApiError):
    """Raised when HTTP 429 rate-limit persists after exhausting retries."""


def _read_error_excerpt(exc: urllib.error.HTTPError, limit: int = 300) -> str:
    try:
        raw = exc.read(limit)
    except Exception:
        return ""
    if not raw:
        return ""
    text = raw.decode("utf-8", errors="replace")
    return strip_em_dashes(text[:limit].strip())


class HttpClient:
    """Thread-safe HTTP client with per-host rate limiting and exponential backoff."""

    def __init__(
        self,
        *,
        user_agent: str = DEFAULT_USER_AGENT,
        timeout: float = 20.0,
        max_retries: int = 3,
        backoff_base: float = 0.5,
        max_backoff: float = 8.0,
        host_intervals: Mapping[str, float] | None = None,
        default_interval: float = DEFAULT_MIN_INTERVAL,
        opener: Callable[..., Any] | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self.user_agent = user_agent
        self.timeout = timeout
        self.max_retries = max(0, int(max_retries))
        self.backoff_base = float(backoff_base)
        self.max_backoff = float(max_backoff)
        self.host_intervals: dict[str, float] = dict(DEFAULT_HOST_INTERVALS)
        if host_intervals is not None:
            for host, interval in host_intervals.items():
                self.host_intervals[host.lower()] = float(interval)
        self.default_interval = float(default_interval)
        self._opener = opener
        self.sleep_fn = sleep_fn
        self.clock_fn = clock_fn
        self._lock = threading.Lock()
        self._last_request_ts: dict[str, float] = {}

    def _throttle(self, host: str) -> None:
        interval = self.host_intervals.get(host.lower(), self.default_interval)
        if interval <= 0.0:
            return
        sleep_needed = 0.0
        with self._lock:
            now = self.clock_fn()
            prev = self._last_request_ts.get(host.lower())
            if prev is not None:
                elapsed = now - prev
                if elapsed < interval:
                    sleep_needed = interval - elapsed
            if sleep_needed > 0.0:
                self._last_request_ts[host.lower()] = now + sleep_needed
            else:
                self._last_request_ts[host.lower()] = now
        if sleep_needed > 0.0:
            self.sleep_fn(sleep_needed)

    def _compute_backoff(
        self, attempt: int, retry_after_header: str | None = None
    ) -> float:
        delay = float(min(self.max_backoff, self.backoff_base * (2**attempt)))
        if retry_after_header:
            try:
                ra = float(retry_after_header.strip())
                if ra > 0.0:
                    delay = min(self.max_backoff, max(delay, ra))
            except ValueError:
                pass
        return float(delay)

    def _request_bytes(
        self,
        url: str,
        *,
        timeout: float | None = None,
        headers: Mapping[str, str] | None = None,
        max_bytes: int | None = None,
    ) -> bytes:
        try:
            parsed = urllib.parse.urlparse(url)
        except ValueError as exc:
            raise ApiError(
                f"Unsupported or invalid URL: {url} ({exc})",
                url=url,
                attempts=1,
            ) from exc
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ApiError(f"Unsupported or invalid URL: {url}", url=url, attempts=1)

        eff_timeout = self.timeout if timeout is None else float(timeout)
        req_headers: dict[str, str] = {"User-Agent": self.user_agent}
        if headers:
            req_headers.update(headers)

        host = (parsed.hostname or parsed.netloc).lower()
        opener = (
            self._opener
            if self._opener is not None
            else _build_keepalive_opener()
        )
        total_attempts = self.max_retries + 1

        for attempt in range(total_attempts):
            self._throttle(host)
            try:
                req = urllib.request.Request(url, headers=req_headers)
            except ValueError as exc:
                raise ApiError(
                    f"Unsupported or invalid URL: {url} ({exc})",
                    url=url,
                    attempts=attempt + 1,
                ) from exc
            try:
                with opener(req, timeout=eff_timeout) as resp:
                    if max_bytes is not None:
                        data = resp.read(max_bytes + 1)
                        if len(data) > max_bytes:
                            raise ApiError(
                                f"Response exceeded max_bytes ({max_bytes}) for {url}",
                                url=url,
                                attempts=attempt + 1,
                            )
                        return cast(bytes, data)
                    return cast(bytes, resp.read())
            except urllib.error.HTTPError as exc:
                code = getattr(exc, "code", None)
                excerpt = _read_error_excerpt(exc)
                if code == 404:
                    raise HttpNotFoundError(
                        f"HTTP 404 Not Found for {url}",
                        url=url,
                        status_code=404,
                        body_excerpt=excerpt,
                        attempts=attempt + 1,
                    ) from exc
                if code is not None and 400 <= code < 500 and code != 429:
                    raise ApiError(
                        f"HTTP {code} client error for {url}",
                        url=url,
                        status_code=code,
                        body_excerpt=excerpt,
                        attempts=attempt + 1,
                    ) from exc
                is_retryable = code in RETRYABLE_STATUS_CODES or (
                    code is not None and 500 <= code < 600
                )
                if is_retryable and attempt < self.max_retries:
                    retry_after = None
                    if getattr(exc, "headers", None) is not None:
                        retry_after = exc.headers.get("Retry-After")
                    delay = self._compute_backoff(attempt, retry_after)
                    self.sleep_fn(delay)
                    continue
                if code == 429:
                    raise HttpRateLimitError(
                        f"HTTP 429 rate limited for {url} after {attempt + 1} attempt(s)",
                        url=url,
                        status_code=429,
                        body_excerpt=excerpt,
                        attempts=attempt + 1,
                    ) from exc
                raise ApiError(
                    f"HTTP {code} error for {url} after {attempt + 1} attempt(s)",
                    url=url,
                    status_code=code,
                    body_excerpt=excerpt,
                    attempts=attempt + 1,
                ) from exc
            except (
                urllib.error.URLError,
                http.client.HTTPException,
                TimeoutError,
                socket.timeout,
                ConnectionError,
                OSError,
            ) as exc:
                if attempt < self.max_retries:
                    delay = self._compute_backoff(attempt)
                    self.sleep_fn(delay)
                    continue
                raise ApiError(
                    f"Network error for {url} after {attempt + 1} attempt(s): {exc}",
                    url=url,
                    attempts=attempt + 1,
                ) from exc

        raise ApiError(f"Request failed for {url}", url=url, attempts=total_attempts)

    def fetch_bytes(
        self,
        url: str,
        *,
        timeout: float | None = None,
        headers: Mapping[str, str] | None = None,
        max_bytes: int | None = None,
    ) -> bytes:
        """Fetch raw bytes from an HTTP/HTTPS URL."""
        merged_headers = {"Accept": "*/*"}
        if headers:
            merged_headers.update(headers)
        return self._request_bytes(
            url, timeout=timeout, headers=merged_headers, max_bytes=max_bytes
        )

    def fetch_text(
        self,
        url: str,
        *,
        timeout: float | None = None,
        headers: Mapping[str, str] | None = None,
        encoding: str = "utf-8",
    ) -> str:
        """Fetch decoded text from an HTTP/HTTPS URL."""
        data = self.fetch_bytes(url, timeout=timeout, headers=headers)
        return data.decode(encoding, errors="replace")

    def fetch_json(
        self,
        url: str,
        *,
        timeout: float | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> Any:
        """Fetch and parse JSON from an HTTP/HTTPS URL (does not retry bad JSON)."""
        merged_headers = {"Accept": "application/json"}
        if headers:
            merged_headers.update(headers)
        text = self.fetch_text(url, timeout=timeout, headers=merged_headers)
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise ApiError(
                f"Invalid JSON response from {url}: {exc}",
                url=url,
                body_excerpt=text[:300],
                attempts=1,
            ) from exc

    def download_file(
        self,
        url: str,
        dest: str | Path,
        *,
        timeout: float | None = None,
        max_bytes: int | None = None,
    ) -> Path:
        """Download binary content from URL to local destination path."""
        data = self.fetch_bytes(url, timeout=timeout, max_bytes=max_bytes)
        dest_path = Path(dest)
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        dest_path.write_bytes(data)
        return dest_path


_DEFAULT_CLIENT_LOCK = threading.Lock()
_DEFAULT_CLIENT: HttpClient | None = None


def get_default_client() -> HttpClient:
    """Return process-wide shared HttpClient instance."""
    global _DEFAULT_CLIENT
    with _DEFAULT_CLIENT_LOCK:
        if _DEFAULT_CLIENT is None:
            _DEFAULT_CLIENT = HttpClient()
        return _DEFAULT_CLIENT


def fetch_bytes(
    url: str,
    *,
    timeout: float | None = None,
    headers: Mapping[str, str] | None = None,
    max_bytes: int | None = None,
) -> bytes:
    """Convenience wrapper using default HttpClient."""
    return get_default_client().fetch_bytes(
        url, timeout=timeout, headers=headers, max_bytes=max_bytes
    )


def fetch_text(
    url: str,
    *,
    timeout: float | None = None,
    headers: Mapping[str, str] | None = None,
    encoding: str = "utf-8",
) -> str:
    """Convenience wrapper using default HttpClient."""
    return get_default_client().fetch_text(
        url, timeout=timeout, headers=headers, encoding=encoding
    )


def fetch_json(
    url: str,
    *,
    timeout: float | None = None,
    headers: Mapping[str, str] | None = None,
) -> Any:
    """Convenience wrapper using default HttpClient."""
    return get_default_client().fetch_json(url, timeout=timeout, headers=headers)


def download_file(
    url: str,
    dest: str | Path,
    *,
    timeout: float | None = None,
    max_bytes: int | None = None,
) -> Path:
    """Convenience wrapper using default HttpClient."""
    return get_default_client().download_file(
        url, dest, timeout=timeout, max_bytes=max_bytes
    )


__all__ = [
    "DEFAULT_USER_AGENT",
    "DEFAULT_HOST_INTERVALS",
    "DEFAULT_MIN_INTERVAL",
    "RETRYABLE_STATUS_CODES",
    "ApiError",
    "HttpNotFoundError",
    "HttpRateLimitError",
    "HttpClient",
    "get_default_client",
    "fetch_bytes",
    "fetch_text",
    "fetch_json",
    "download_file",
]
