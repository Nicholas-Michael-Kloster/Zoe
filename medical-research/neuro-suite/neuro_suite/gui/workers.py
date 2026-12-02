"""Background QThread worker infrastructure, cooperative cancellation, and Matplotlib lock."""

from __future__ import annotations

import io
import os
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from email.message import Message
from typing import Any, ClassVar, cast

from PyQt6.QtCore import QObject, Qt, QThread, pyqtSignal, pyqtSlot

from neuro_suite.core.formatting import strip_em_dashes
from neuro_suite.core.http import ApiError, HttpClient
from neuro_suite.core.validation import ValidationError

_ORIG_URLOPEN = urllib.request.urlopen
_PROXY_ENV_KEYS = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
)

MATPLOTLIB_LOCK: threading.Lock = threading.Lock()
_LIVE_REFS_LOCK: threading.Lock = threading.Lock()
_LIVE_REFS: set[WorkerHandle] = set()

ProgressCallback = Callable[[int, str], None]
WorkerTask = Callable[["CancellationToken", ProgressCallback], Any]


class TaskCancelledError(RuntimeError):
    """Raised when a background workbench task is cancelled cooperatively."""


class CancellationToken:
    """Thread-safe cooperative cancellation token for background workers."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def cancel(self) -> None:
        """Signal cooperative cancellation."""
        self._event.set()

    def is_cancelled(self) -> bool:
        """Return True once cancellation has been requested."""
        return self._event.is_set()

    def raise_if_cancelled(self) -> None:
        """Raise TaskCancelledError if cancellation was requested."""
        if self._event.is_set():
            raise TaskCancelledError("Operation cancelled by user.")


class _CancellableResponseProxy:
    """Wraps an HTTP response object so chunked reads poll CancellationToken."""

    def __init__(self, resp: Any, token: CancellationToken, chunk_size: int = 65536) -> None:
        self._resp = resp
        self._token = token
        self._chunk_size = max(1024, int(chunk_size))

    def __enter__(self) -> _CancellableResponseProxy:
        enter = getattr(self._resp, "__enter__", None)
        if callable(enter):
            enter()
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> Any:
        exit_fn = getattr(self._resp, "__exit__", None)
        if callable(exit_fn):
            return exit_fn(exc_type, exc_val, exc_tb)
        close_fn = getattr(self._resp, "close", None)
        if callable(close_fn):
            close_fn()
        return False

    def read(self, amt: int | None = None) -> bytes:
        """Read bytes while checking cancellation between chunks."""
        self._token.raise_if_cancelled()
        if amt is not None:
            raw = self._resp.read(amt)
            self._token.raise_if_cancelled()
            return bytes(raw) if not isinstance(raw, bytes) else raw

        chunks: list[bytes] = []
        while True:
            self._token.raise_if_cancelled()
            piece = self._resp.read(self._chunk_size)
            if not piece:
                break
            chunks.append(bytes(piece) if not isinstance(piece, bytes) else piece)
        return b"".join(chunks)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._resp, name)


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

    tls = threading.local()

    def _get_thread_session() -> Any:
        sess = getattr(tls, "session", None)
        if sess is None:
            sess = requests.Session()
            adapter = HTTPAdapter(pool_connections=4, pool_maxsize=4)
            sess.mount("https://", adapter)
            sess.mount("http://", adapter)
            tls.session = sess
        return sess

    def _keepalive_open(
        req: urllib.request.Request,
        timeout: float | None = None,
    ) -> io.BytesIO:
        if any(os.environ.get(k, "").strip() for k in _PROXY_ENV_KEYS):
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


def make_cancellable_http_client(
    token: CancellationToken,
    *,
    timeout: float = 20.0,
    max_retries: int = 3,
    base_opener: Callable[..., Any] | None = None,
) -> HttpClient:
    """Create an HttpClient whose opener and backoff sleep poll CancellationToken."""
    raw_opener = base_opener if base_opener is not None else _build_keepalive_opener()

    def _cancellable_opener(
        req: urllib.request.Request,
        timeout: float | None = None,
    ) -> _CancellableResponseProxy:
        token.raise_if_cancelled()
        resp = raw_opener(req, timeout=timeout)
        token.raise_if_cancelled()
        return _CancellableResponseProxy(resp, token)

    def _cancellable_sleep(seconds: float) -> None:
        token.raise_if_cancelled()
        remaining = max(0.0, float(seconds))
        step = 0.05
        while remaining > 0.0:
            token.raise_if_cancelled()
            chunk = min(step, remaining)
            time.sleep(chunk)
            remaining -= chunk
        token.raise_if_cancelled()

    return HttpClient(
        timeout=timeout,
        max_retries=max_retries,
        opener=_cancellable_opener,
        sleep_fn=_cancellable_sleep,
    )


class WorkbenchWorker(QObject):
    """QObject worker executing a callable inside a dedicated QThread."""

    started: ClassVar[pyqtSignal] = pyqtSignal()
    progress: ClassVar[pyqtSignal] = pyqtSignal(int, str)
    succeeded: ClassVar[pyqtSignal] = pyqtSignal(object)
    failed: ClassVar[pyqtSignal] = pyqtSignal(str)
    cancelled: ClassVar[pyqtSignal] = pyqtSignal()
    finished: ClassVar[pyqtSignal] = pyqtSignal()

    def __init__(
        self,
        task: WorkerTask,
        *,
        token: CancellationToken | None = None,
    ) -> None:
        super().__init__(None)
        self._task = task
        self._token = token if token is not None else CancellationToken()

    @property
    def token(self) -> CancellationToken:
        return self._token

    def _emit_progress(self, percent: int, message: str) -> None:
        if self._token.is_cancelled():
            return
        clamped = max(0, min(100, int(percent)))
        self.progress.emit(clamped, strip_em_dashes(str(message)))

    @pyqtSlot()
    def run(self) -> None:
        """Execute task and emit lifecycle signals without freezing the GUI thread."""
        self.started.emit()
        try:
            self._token.raise_if_cancelled()
            result = self._task(self._token, self._emit_progress)
        except TaskCancelledError:
            self.cancelled.emit()
        except (ValidationError, ApiError, RuntimeError, OSError, ValueError) as exc:
            msg = strip_em_dashes(f"{type(exc).__name__}: {exc}")
            self.failed.emit(msg)
        except Exception as exc:
            msg = strip_em_dashes(f"{type(exc).__name__}: {exc}")
            self.failed.emit(msg)
        else:
            thread = QThread.currentThread()
            interrupted = thread is not None and thread.isInterruptionRequested()
            if self._token.is_cancelled() or interrupted:
                self.cancelled.emit()
            else:
                self.succeeded.emit(result)
        finally:
            self.finished.emit()


class WorkerHandle:
    """Lifetime and cancellation handle for a running WorkbenchWorker + QThread."""

    def __init__(
        self,
        *,
        worker: WorkbenchWorker,
        thread: QThread,
        token: CancellationToken,
        label: str,
    ) -> None:
        self.worker = worker
        self.thread = thread
        self.token = token
        self.label = strip_em_dashes(label)

    def cancel(self) -> None:
        """Request cooperative cancellation and thread interruption."""
        self.token.cancel()
        try:
            self.thread.requestInterruption()
        except RuntimeError:
            pass

    def is_running(self) -> bool:
        """Return True if the underlying QThread is still running."""
        try:
            return bool(self.thread.isRunning())
        except RuntimeError:
            return False

    def wait(self, timeout_ms: int = 5000) -> bool:
        """Wait for the worker QThread to finish, guarding deleted C++ objects."""
        try:
            if not self.thread.isRunning():
                return True
            return bool(self.thread.wait(max(0, int(timeout_ms))))
        except RuntimeError:
            return True


class WorkerTracker(QObject):
    """Tracks active WorkerHandles for global status reporting and clean shutdown."""

    active_count_changed: ClassVar[pyqtSignal] = pyqtSignal(int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._lock = threading.Lock()
        self._handles: list[WorkerHandle] = []

    def add(self, handle: WorkerHandle) -> None:
        with self._lock:
            if handle not in self._handles:
                self._handles.append(handle)
            count = len(self._handles)
        try:
            self.active_count_changed.emit(count)
        except RuntimeError:
            pass

    def discard(self, handle: WorkerHandle) -> None:
        with self._lock:
            if handle in self._handles:
                self._handles.remove(handle)
            count = len(self._handles)
        try:
            self.active_count_changed.emit(count)
        except RuntimeError:
            pass

    def active_count(self) -> int:
        with self._lock:
            return len(self._handles)

    def active_labels(self) -> list[str]:
        with self._lock:
            return [h.label for h in self._handles]

    def cancel_all(self) -> None:
        with self._lock:
            handles = list(self._handles)
        for handle in handles:
            handle.cancel()

    def wait_all(self, timeout_ms: int = 5000) -> bool:
        with self._lock:
            handles = list(self._handles)
        all_done = True
        for handle in handles:
            if handle.wait(timeout_ms):
                self.discard(handle)
            else:
                all_done = False
        return all_done


def run_in_thread(
    task: WorkerTask,
    *,
    label: str = "Background task",
    token: CancellationToken | None = None,
    tracker: WorkerTracker | None = None,
    parent: QObject | None = None,
    on_started: Callable[[], None] | None = None,
    on_progress: Callable[[int, str], None] | None = None,
    on_succeeded: Callable[[Any], None] | None = None,
    on_failed: Callable[[str], None] | None = None,
    on_cancelled: Callable[[], None] | None = None,
    on_finished: Callable[[], None] | None = None,
) -> WorkerHandle:
    """Launch a callable on a background QThread with cooperative cancellation."""
    tok = token if token is not None else CancellationToken()
    worker = WorkbenchWorker(task, token=tok)
    thread = QThread(parent)
    worker.moveToThread(thread)

    handle = WorkerHandle(
        worker=worker,
        thread=thread,
        token=tok,
        label=label,
    )

    parent_alive = [True]
    if parent is not None:
        parent.destroyed.connect(lambda _obj=None: parent_alive.__setitem__(0, False))

    def _guard_cb(cb: Callable[..., Any]) -> Callable[..., None]:
        def _wrapped(*args: Any) -> None:
            if not parent_alive[0]:
                return
            cb(*args)

        return _wrapped

    if tracker is not None:
        tracker.add(handle)

    with _LIVE_REFS_LOCK:
        _LIVE_REFS.add(handle)

    if on_started is not None:
        worker.started.connect(_guard_cb(on_started))
    if on_progress is not None:
        worker.progress.connect(_guard_cb(on_progress))
    if on_succeeded is not None:
        worker.succeeded.connect(_guard_cb(on_succeeded))
    if on_failed is not None:
        worker.failed.connect(_guard_cb(on_failed))
    if on_cancelled is not None:
        worker.cancelled.connect(_guard_cb(on_cancelled))
    if on_finished is not None:
        worker.finished.connect(_guard_cb(on_finished))

    def _cleanup_refs() -> None:
        try:
            if tracker is not None:
                tracker.discard(handle)
        finally:
            with _LIVE_REFS_LOCK:
                _LIVE_REFS.discard(handle)

    thread.started.connect(worker.run)
    # PyQt6's QtCore.pyi omits the optional Qt.ConnectionType parameter on pyqtBoundSignal.connect.
    cast(Callable[[Any, Qt.ConnectionType], Any], worker.finished.connect)(
        thread.quit,
        Qt.ConnectionType.DirectConnection,
    )
    worker.finished.connect(worker.deleteLater)
    cast(Callable[[Any, Qt.ConnectionType], Any], thread.finished.connect)(
        _cleanup_refs,
        Qt.ConnectionType.QueuedConnection,
    )
    cast(Callable[[Any, Qt.ConnectionType], Any], thread.finished.connect)(
        thread.deleteLater,
        Qt.ConnectionType.QueuedConnection,
    )

    thread.start()
    return handle


__all__ = [
    "MATPLOTLIB_LOCK",
    "CancellationToken",
    "ProgressCallback",
    "TaskCancelledError",
    "WorkbenchWorker",
    "WorkerHandle",
    "WorkerTask",
    "WorkerTracker",
    "make_cancellable_http_client",
    "run_in_thread",
]
