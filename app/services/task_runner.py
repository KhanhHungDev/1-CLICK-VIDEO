"""Cancellation tokens, stale-response guard, timeouts, and structured AI error classification."""

from __future__ import annotations

import concurrent.futures
import subprocess
import threading
from typing import Any, Callable, TypeVar

from app.core.security import redact_sensitive_text

T = TypeVar("T")


class TaskCancelledError(Exception):
    """Raised when the user clicks Stop."""


class AITaskError(Exception):
    """Structured error containing model name + specific Vietnamese cause."""

    def __init__(self, model: str, category: str, detail: str) -> None:
        self.model = model
        self.category = category  # "timeout" | "auth" | "quota" | "network" | "unknown"
        self.detail = redact_sensitive_text(detail)
        super().__init__(f"[Model: {model}] {self.category_vi}: {self.detail}")

    @property
    def category_vi(self) -> str:
        return {
            "timeout": "Hết thời gian chờ (Timeout)",
            "auth": "Sai quyền truy cập / API Key không hợp lệ",
            "quota": "Hết hạn mức / Quá giới hạn tốc độ (Quota)",
            "overloaded": "Máy chủ model đang quá tải hoặc tạm ngừng (503) — hãy đổi model khác hoặc Thử lại",
            "network": "Lỗi kết nối mạng",
            "unknown": "Lỗi thực thi AI",
        }.get(self.category, "Lỗi thực thi AI")


def classify_ai_exception(model: str, exc: Exception) -> AITaskError:
    """Classify an API exception into timeout / auth / quota / overloaded / network / unknown."""
    if isinstance(exc, AITaskError):
        return exc
    if isinstance(exc, (TimeoutError, concurrent.futures.TimeoutError)):
        return AITaskError(model, "timeout", str(exc) or "Quá thời gian quy định.")

    msg = redact_sensitive_text(str(exc))
    low = msg.lower()
    if any(k in low for k in ("401", "403", "api_key_invalid", "invalid api key", "permission", "unauthorized", "unauthenticated")):
        return AITaskError(model, "auth", msg)
    if any(k in low for k in ("429", "quota", "resource_exhausted", "rate limit", "billing", "insufficient_quota")):
        return AITaskError(model, "quota", msg)
    if any(k in low for k in ("503", "unavailable", "overloaded", "high demand")):
        return AITaskError(model, "overloaded", msg)
    if any(k in low for k in ("timeout", "timed out", "deadline exceeded")):
        return AITaskError(model, "timeout", msg)
    if any(k in low for k in ("connection", "dns", "ssl", "network", "name or service not known")):
        return AITaskError(model, "network", msg)
    return AITaskError(model, "unknown", msg)


class CancelToken:
    """Thread-safe cancellation token with active subprocess tracking and generation ID."""

    def __init__(self, generation_id: int) -> None:
        self.generation_id = generation_id
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._procs: list[subprocess.Popen] = []

    def cancel(self) -> None:
        self._event.set()
        with self._lock:
            for proc in list(self._procs):
                try:
                    if proc.poll() is None:
                        proc.terminate()
                        try:
                            proc.wait(timeout=2)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                except Exception:
                    pass
            self._procs.clear()

    @property
    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def check(self) -> None:
        if self._event.is_set():
            raise TaskCancelledError("Người dùng đã bấm Dừng tác vụ.")

    def register_process(self, proc: subprocess.Popen) -> None:
        with self._lock:
            if self._event.is_set():
                try:
                    proc.terminate()
                except Exception:
                    pass
                raise TaskCancelledError("Người dùng đã bấm Dừng tác vụ.")
            self._procs.append(proc)

    def unregister_process(self, proc: subprocess.Popen) -> None:
        with self._lock:
            if proc in self._procs:
                self._procs.remove(proc)


def run_with_timeout(
    fn: Callable[..., T],
    timeout_sec: float,
    model_name: str,
    cancel_token: CancelToken | None = None,
    *args: Any,
    **kwargs: Any,
) -> T:
    """Execute a blocking AI/network function with strict timeout and cancellation polling."""
    if cancel_token:
        cancel_token.check()

    pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    future = pool.submit(fn, *args, **kwargs)
    elapsed = 0.0
    step = 0.25
    try:
        while elapsed < timeout_sec:
            if cancel_token and cancel_token.is_cancelled:
                future.cancel()
                raise TaskCancelledError("Người dùng đã bấm Dừng tác vụ.")
            try:
                return future.result(timeout=step)
            except concurrent.futures.TimeoutError:
                elapsed += step
        future.cancel()
        raise AITaskError(
            model_name,
            "timeout",
            f"Tác vụ vượt quá giới hạn {int(timeout_sec)} giây ({int(timeout_sec // 60)} phút).",
        )
    except TaskCancelledError:
        raise
    except Exception as exc:
        raise classify_ai_exception(model_name, exc) from exc
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
