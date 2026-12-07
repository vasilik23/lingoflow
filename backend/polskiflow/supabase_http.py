"""Thread-safe HTTP/1.1 Keep-Alive connection pool for Supabase REST and Auth."""

from __future__ import annotations

import gzip
import http.client
import io
import select
import socket
import ssl
import threading
import time
import urllib.request
from collections import deque
from email.message import Message
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request

try:
    import certifi
except ImportError:  # pragma: no cover - certifi is installed in production
    certifi = None


_ORIGINAL_URLLIB_URLOPEN = urllib.request.urlopen
_IDEMPOTENT_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"})
_STALE_SOCKET_ERRORS = (
    http.client.RemoteDisconnected,
    http.client.BadStatusLine,
    http.client.CannotSendRequest,
    http.client.ResponseNotReady,
    BrokenPipeError,
    ConnectionResetError,
    ConnectionAbortedError,
)


def create_default_ssl_context() -> ssl.SSLContext:
    if certifi is not None:
        return ssl.create_default_context(cafile=certifi.where())
    return ssl.create_default_context()


DEFAULT_SSL_CONTEXT = create_default_ssl_context()


class _PooledResponse:
    """urllib-compatible response wrapper backed by an eagerly read body."""

    def __init__(
        self,
        body: bytes,
        *,
        status: int,
        reason: str,
        headers: Message,
        url: str,
    ) -> None:
        self._buffer = io.BytesIO(body)
        self.status = status
        self.code = status
        self.reason = reason
        self.headers = headers
        self.url = url

    def read(self, amt: int | None = None) -> bytes:
        return self._buffer.read() if amt is None else self._buffer.read(amt)

    def readline(self, size: int = -1) -> bytes:
        return self._buffer.readline(size)

    def readlines(self, hint: int = -1) -> list[bytes]:
        return self._buffer.readlines(hint)

    def getcode(self) -> int:
        return self.status

    def geturl(self) -> str:
        return self.url

    def info(self) -> Message:
        return self.headers

    def close(self) -> None:
        self._buffer.close()

    def __iter__(self):
        return iter(self._buffer)

    def __enter__(self) -> _PooledResponse:
        return self

    def __exit__(self, *_args) -> None:
        self.close()


def _is_socket_stale(conn: http.client.HTTPConnection) -> bool:
    sock = getattr(conn, "sock", None)
    if sock is None:
        return True
    try:
        fileno = sock.fileno()
    except (AttributeError, ValueError):
        return False
    except OSError:
        return True
    if not isinstance(fileno, int) or fileno < 0:
        return True
    try:
        readable, _, errored = select.select([fileno], [], [fileno], 0)
    except (OSError, ValueError):
        return True
    return bool(readable or errored)


def _close_quietly(conn: http.client.HTTPConnection) -> None:
    try:
        conn.close()
    except Exception:
        pass


def _copy_headers(raw_headers: Message) -> Message:
    copied = Message()
    for key, value in raw_headers.items():
        copied[key] = value
    return copied


class SupabaseConnectionPool:
    """Bounded per-origin HTTP/HTTPS Keep-Alive pool with stale-socket recovery."""

    def __init__(
        self,
        *,
        max_per_origin: int = 8,
        idle_ttl: float = 45.0,
        connection_factory=None,
    ) -> None:
        self.max_per_origin = max(1, int(max_per_origin))
        self.idle_ttl = max(0.0, float(idle_ttl))
        self._connection_factory = connection_factory
        self._lock = threading.Lock()
        self._pools: dict[tuple[str, str, int, int], deque[tuple[http.client.HTTPConnection, float]]] = {}

    def _new_connection(
        self,
        scheme: str,
        host: str,
        port: int,
        timeout: float | object,
        ssl_context: ssl.SSLContext | None,
    ) -> http.client.HTTPConnection:
        if self._connection_factory is not None:
            return self._connection_factory(scheme, host, port, timeout, ssl_context)
        if scheme == "https":
            return http.client.HTTPSConnection(
                host, port, timeout=timeout, context=ssl_context
            )
        return http.client.HTTPConnection(host, port, timeout=timeout)

    def _acquire(
        self,
        key: tuple[str, str, int, int],
        scheme: str,
        host: str,
        port: int,
        timeout: float | object,
        ssl_context: ssl.SSLContext | None,
    ) -> tuple[http.client.HTTPConnection, bool]:
        now = time.monotonic()
        stale: list[http.client.HTTPConnection] = []
        chosen: http.client.HTTPConnection | None = None
        with self._lock:
            bucket = self._pools.get(key)
            while bucket:
                conn, last_used = bucket.pop()
                if (now - last_used) > self.idle_ttl or _is_socket_stale(conn):
                    stale.append(conn)
                    continue
                chosen = conn
                break
        for conn in stale:
            _close_quietly(conn)
        if chosen is not None:
            chosen.timeout = timeout
            sock = getattr(chosen, "sock", None)
            if (
                sock is not None
                and timeout is not socket._GLOBAL_DEFAULT_TIMEOUT
                and hasattr(sock, "settimeout")
            ):
                try:
                    sock.settimeout(timeout)
                except OSError:
                    _close_quietly(chosen)
                    return self._new_connection(scheme, host, port, timeout, ssl_context), False
            return chosen, True
        return self._new_connection(scheme, host, port, timeout, ssl_context), False

    def _release(
        self,
        key: tuple[str, str, int, int],
        conn: http.client.HTTPConnection,
    ) -> None:
        if getattr(conn, "sock", None) is None:
            _close_quietly(conn)
            return
        now = time.monotonic()
        evicted: list[http.client.HTTPConnection] = []
        with self._lock:
            bucket = self._pools.setdefault(key, deque())
            while bucket and (now - bucket[0][1]) > self.idle_ttl:
                evicted.append(bucket.popleft()[0])
            if len(bucket) >= self.max_per_origin:
                evicted.append(conn)
            else:
                bucket.append((conn, now))
        for old in evicted:
            _close_quietly(old)

    def close_all(self) -> None:
        with self._lock:
            buckets = list(self._pools.values())
            self._pools.clear()
        for bucket in buckets:
            for conn, _ in bucket:
                _close_quietly(conn)

    def pool_size(self) -> int:
        with self._lock:
            return sum(len(bucket) for bucket in self._pools.values())

    def urlopen(
        self,
        request: Request | str,
        timeout: float | None = None,
        *,
        context: ssl.SSLContext | None = None,
    ) -> _PooledResponse:
        if isinstance(request, str):
            url = request
            method = "GET"
            body = None
            raw_headers: list[tuple[str, str]] = []
        else:
            url = request.full_url
            method = request.get_method().upper()
            body = request.data
            raw_headers = list(request.header_items())

        parsed = urlsplit(url)
        scheme = parsed.scheme.lower()
        if scheme not in ("http", "https") or not parsed.hostname:
            kwargs: dict[str, object] = {}
            if timeout is not None:
                kwargs["timeout"] = timeout
            if context is not None:
                kwargs["context"] = context
            return _ORIGINAL_URLLIB_URLOPEN(request, **kwargs)

        host = parsed.hostname
        port = parsed.port or (443 if scheme == "https" else 80)
        target = parsed.path or "/"
        if parsed.query:
            target = f"{target}?{parsed.query}"

        ssl_context = (context or DEFAULT_SSL_CONTEXT) if scheme == "https" else None
        effective_timeout: float | object = (
            socket._GLOBAL_DEFAULT_TIMEOUT if timeout is None else timeout
        )
        key = (scheme, host, port, id(ssl_context) if ssl_context is not None else 0)

        headers: dict[str, str] = {}
        lower_names: set[str] = set()
        for name, value in raw_headers:
            headers[name] = value
            lower_names.add(name.lower())
        if "connection" not in lower_names:
            headers["Connection"] = "keep-alive"
        if "accept-encoding" not in lower_names:
            headers["Accept-Encoding"] = "gzip"

        allow_retry_on_stale = method in _IDEMPOTENT_METHODS
        for attempt in range(2):
            conn, reused = self._acquire(
                key, scheme, host, port, effective_timeout, ssl_context
            )
            try:
                conn.request(method, target, body=body, headers=headers)
                response = conn.getresponse()
                raw_body = response.read()
                status = response.status
                reason = response.reason or ""
                response_headers = _copy_headers(response.headers)
                keep_alive = (
                    not response.will_close
                    and response_headers.get("Connection", "").lower() != "close"
                )
            except TimeoutError:
                _close_quietly(conn)
                raise
            except _STALE_SOCKET_ERRORS as exc:
                _close_quietly(conn)
                if reused and attempt == 0 and (
                    allow_retry_on_stale or isinstance(exc, http.client.CannotSendRequest)
                ):
                    continue
                raise URLError(exc) from exc
            except (http.client.HTTPException, OSError) as exc:
                _close_quietly(conn)
                raise URLError(exc) from exc

            if keep_alive:
                self._release(key, conn)
            else:
                _close_quietly(conn)

            if raw_body and response_headers.get("Content-Encoding", "").lower() == "gzip":
                try:
                    raw_body = gzip.decompress(raw_body)
                except OSError as exc:
                    raise URLError(exc) from exc
                del response_headers["Content-Encoding"]

            if status >= 400:
                raise HTTPError(
                    url, status, reason, response_headers, io.BytesIO(raw_body)
                )
            return _PooledResponse(
                raw_body,
                status=status,
                reason=reason,
                headers=response_headers,
                url=url,
            )

        raise URLError("Supabase HTTP request failed after stale connection retry")


DEFAULT_POOL = SupabaseConnectionPool()


def supabase_urlopen(
    request: Request | str,
    timeout: float | None = None,
    *,
    context: ssl.SSLContext | None = None,
):
    """Drop-in urllib urlopen replacement backed by the Keep-Alive pool.

    Respects unittest monkeypatches applied directly to urllib.request.urlopen.
    """
    if urllib.request.urlopen is not _ORIGINAL_URLLIB_URLOPEN:
        kwargs: dict[str, object] = {}
        if timeout is not None:
            kwargs["timeout"] = timeout
        if context is not None:
            kwargs["context"] = context
        return urllib.request.urlopen(request, **kwargs)
    return DEFAULT_POOL.urlopen(request, timeout=timeout, context=context)
