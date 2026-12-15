"""Small stdlib HTTP client for the fetch step: retries with backoff, per-host rate limiting,
and clear errors for hosts that are blocked or unreachable from the current network.

No third-party HTTP library is needed. Proxy settings (HTTPS_PROXY) and CA bundles
(SSL_CERT_FILE) are picked up from the environment by urllib/OpenSSL as usual.
"""

from __future__ import annotations

import http.client
import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

USER_AGENT = "lotcheck-fetch/0.1 (Lot Check Portland data download; see data/sources.yaml)"
RETRY_STATUS = {429, 500, 502, 503, 504}


class FetchError(RuntimeError):
    """A request failed in a way that retrying will not fix (bad response, 4xx, bad data)."""


class HostUnreachable(FetchError):
    """The host could not be reached: blocked by a proxy/firewall, connection reset, DNS, timeout."""

    def __init__(self, host: str, reason: str):
        self.host = host
        self.reason = reason
        super().__init__(
            f"host {host} is blocked or unreachable from this network ({reason}). "
            f"Allow {host} in your proxy/firewall settings, or download the files by hand "
            f"(endpoints are in data/sources.yaml and docs/data-sources.md)."
        )


def _is_proxy_denial(err: BaseException) -> bool:
    text = str(err)
    return "Tunnel connection failed" in text and any(c in text for c in ("403", "407"))


class Http:
    """GET/POST with retries and a minimum delay between requests to the same host.

    `opener(request, timeout)` returns a response object with .read() and optional .headers;
    tests inject a fake one. `sleep` is injectable so tests run instantly.
    """

    def __init__(self, delay: float = 0.5, retries: int = 4, timeout: float = 180.0, backoff: float = 2.0,
                 opener: Callable[..., Any] | None = None, sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic):
        self.delay = delay
        self.retries = retries
        self.timeout = timeout
        self.backoff = backoff
        self._opener = opener or (lambda req, timeout: urllib.request.urlopen(req, timeout=timeout))
        self._sleep = sleep
        self._clock = clock
        self._last: dict[str, float] = {}
        self.requests = 0

    def _throttle(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            wait = self.delay - (self._clock() - last)
            if wait > 0:
                self._sleep(wait)
        self._last[host] = self._clock()

    def request(self, url: str, params: dict | None = None, data: bytes | None = None,
                headers: dict | None = None, method: str | None = None) -> bytes:
        if params:
            url = f"{url}?{urllib.parse.urlencode(params)}"
        host = urllib.parse.urlsplit(url).hostname or url
        hdrs = {"User-Agent": USER_AGENT, **(headers or {})}
        last_err = "no attempt made"
        for attempt in range(1, self.retries + 1):
            self._throttle(host)
            self.requests += 1
            req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
            retry_after = None
            try:
                with self._opener(req, timeout=self.timeout) as resp:
                    return resp.read()
            except urllib.error.HTTPError as e:
                if e.code not in RETRY_STATUS:
                    raise FetchError(f"HTTP {e.code} from {url[:200]}") from e
                last_err = f"HTTP {e.code}"
                ra = e.headers.get("Retry-After") if e.headers else None
                retry_after = float(ra) if ra and ra.isdigit() else None
            except urllib.error.URLError as e:
                if _is_proxy_denial(e.reason if e.reason else e):
                    raise HostUnreachable(host, f"proxy refused the connection: {e.reason}") from e
                last_err = f"{type(e.reason).__name__}: {e.reason}"
            except (ConnectionError, socket.timeout, TimeoutError, http.client.HTTPException, OSError) as e:
                if _is_proxy_denial(e):
                    raise HostUnreachable(host, f"proxy refused the connection: {e}") from e
                last_err = f"{type(e).__name__}: {e}"
            if attempt < self.retries:
                self._sleep(retry_after if retry_after is not None else self.backoff ** attempt)
        if last_err.startswith("HTTP "):
            raise FetchError(f"{last_err} from {url[:200]} after {self.retries} attempts")
        raise HostUnreachable(host, f"{last_err} after {self.retries} attempts")

    def get_json(self, url: str, params: dict | None = None, data: bytes | None = None,
                 headers: dict | None = None) -> Any:
        """Fetch and parse JSON. ArcGIS returns errors as HTTP 200 + {"error": {...}}: server-side
        errors (5xx codes, timeouts) are retried like HTTP 5xx; others raise FetchError."""
        for attempt in range(1, self.retries + 1):
            body = self.request(url, params=params, data=data, headers=headers)
            try:
                doc = json.loads(body)
            except json.JSONDecodeError as e:
                raise FetchError(f"invalid JSON from {url[:200]}: {body[:200]!r}") from e
            err = doc.get("error") if isinstance(doc, dict) else None
            if not err:
                return doc
            code = err.get("code") if isinstance(err, dict) else None
            if code in RETRY_STATUS and attempt < self.retries:
                self._sleep(self.backoff ** attempt)
                continue
            raise FetchError(f"service error from {url[:200]}: {err}")
        raise FetchError(f"service error from {url[:200]}")  # pragma: no cover

    def post_json(self, url: str, payload: dict) -> Any:
        return self.get_json(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})

    def head_length(self, url: str) -> int | None:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="HEAD")
        try:
            with self._opener(req, timeout=self.timeout) as resp:
                n = resp.headers.get("Content-Length")
                return int(n) if n else None
        except Exception:
            return None
