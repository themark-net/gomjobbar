"""LLM / long-job control: timeouts, call budgets, smoke-model selection, preflight.

Keeps interactive and CI paths from hanging indefinitely on oversized models
or unresponsive Ollama (see MVP smoke hang on qwen3-coder:30b).

No network I/O except optional preflight probes the user opts into.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from contextvars import copy_context
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional, TypeVar
from urllib.error import URLError
from urllib.request import urlopen

from .config import logger

T = TypeVar("T")


class LLMTimeoutError(TimeoutError):
    """A single LLM/DSPy call exceeded the configured wall-clock timeout."""


class LLMBudgetExceeded(RuntimeError):
    """Too many LLM calls in one orchestration (job control hard stop)."""


@dataclass
class JobControl:
    """Runtime knobs for bounded LLM work."""

    llm_timeout_sec: float = 120.0
    max_llm_calls: int = 6
    smoke_mode: bool = False
    ollama_model: str = "llama3.1:8b"
    ollama_model_smoke: str = "llama3.1:8b"
    ollama_host: str = "http://localhost:11434"
    max_tokens: int = 1024
    max_tokens_smoke: int = 512
    temperature: float = 0.7
    _calls_used: int = field(default=0, init=False, repr=False)

    @classmethod
    def from_env(cls, base: Optional[Dict[str, Any]] = None) -> "JobControl":
        b = base or {}
        smoke = os.getenv("LLM_SMOKE_MODE", "false").lower() in ("1", "true", "yes")
        # Prefer explicit smoke flag; also treat GOMJOBBAR_SMOKE=1 as smoke
        if os.getenv("GOMJOBBAR_SMOKE", "").lower() in ("1", "true", "yes"):
            smoke = True
        return cls(
            llm_timeout_sec=float(os.getenv("LLM_TIMEOUT_SEC", b.get("llm_timeout_sec", 120))),
            max_llm_calls=int(os.getenv("LLM_MAX_CALLS", b.get("max_llm_calls", 6))),
            smoke_mode=smoke,
            ollama_model=os.getenv("OLLAMA_MODEL", b.get("ollama_model", "llama3.1:8b")),
            ollama_model_smoke=os.getenv(
                "OLLAMA_MODEL_SMOKE", b.get("ollama_model_smoke", "llama3.1:8b")
            ),
            ollama_host=os.getenv("OLLAMA_HOST", b.get("ollama_host", "http://localhost:11434")),
            max_tokens=int(os.getenv("MAX_TOKENS", b.get("max_tokens", 1024))),
            max_tokens_smoke=int(os.getenv("MAX_TOKENS_SMOKE", b.get("max_tokens_smoke", 512))),
            temperature=float(os.getenv("TEMPERATURE", b.get("temperature", 0.7))),
        )

    def reset_budget(self) -> None:
        self._calls_used = 0

    @property
    def calls_used(self) -> int:
        return self._calls_used

    def remaining_calls(self) -> int:
        return max(0, self.max_llm_calls - self._calls_used)

    def effective_ollama_model(self) -> str:
        return self.ollama_model_smoke if self.smoke_mode else self.ollama_model

    def effective_max_tokens(self) -> int:
        return self.max_tokens_smoke if self.smoke_mode else self.max_tokens

    def charge_call(self, label: str = "llm") -> None:
        if self._calls_used >= self.max_llm_calls:
            raise LLMBudgetExceeded(
                f"LLM call budget exceeded ({self.max_llm_calls} max); last attempted={label!r}"
            )
        self._calls_used += 1
        logger.info(
            "llm call budget",
            label=label,
            used=self._calls_used,
            max=self.max_llm_calls,
            timeout_sec=self.llm_timeout_sec,
            smoke=self.smoke_mode,
        )

    def refund_calls(self, count: int = 1) -> None:
        """Give back charges for a call that fell back to the heuristic."""
        self._calls_used = max(0, self._calls_used - max(0, int(count)))


def run_with_timeout(
    fn: Callable[[], T],
    timeout_sec: float,
    *,
    label: str = "operation",
) -> T:
    """Run fn in a worker thread; raise LLMTimeoutError if wall clock exceeded.

    Note: underlying work may continue briefly after timeout (thread cannot be
    hard-killed in pure Python). Callers should still treat the result as failed
    and fall back. Prefer short timeouts for smoke tests.
    """
    if timeout_sec <= 0:
        return fn()
    # dspy.context stores the LM in a ContextVar. The worker must run that
    # context or Predict sees no LM and the score falls back to the heuristic.
    ctx = copy_context()
    # Do not use context-manager shutdown(wait=True): on timeout the worker may
    # still be blocked in a live LLM call and would hang the whole process.
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="gomjobbar-llm")
    fut = pool.submit(ctx.run, fn)
    try:
        return fut.result(timeout=timeout_sec)
    except FuturesTimeout as exc:
        logger.warning("operation timed out", label=label, timeout_sec=timeout_sec)
        fut.cancel()
        raise LLMTimeoutError(
            f"{label} timed out after {timeout_sec}s (job control)"
        ) from exc
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def check_ollama_reachable(host: str, *, timeout_sec: float = 3.0) -> Dict[str, Any]:
    """Lightweight preflight: GET {host}/api/tags. No model load."""
    base = host.rstrip("/")
    url = f"{base}/api/tags"
    try:
        with urlopen(url, timeout=timeout_sec) as resp:  # noqa: S310 — local operator host
            body = resp.read(200_000)
        import json

        data = json.loads(body.decode("utf-8", errors="replace"))
        models = [m.get("name") for m in (data.get("models") or []) if isinstance(m, dict)]
        return {"ok": True, "host": base, "models": models, "error": None}
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        return {"ok": False, "host": base, "models": [], "error": f"{type(exc).__name__}: {exc}"}


def preflight_llm(control: JobControl, *, require_model: bool = True) -> Dict[str, Any]:
    """Preflight Ollama before a multi-call pipeline. Does not start generation."""
    probe = check_ollama_reachable(control.ollama_host)
    want = control.effective_ollama_model()
    result: Dict[str, Any] = {
        "ok": probe["ok"],
        "smoke_mode": control.smoke_mode,
        "model": want,
        "timeout_sec": control.llm_timeout_sec,
        "max_llm_calls": control.max_llm_calls,
        "ollama": probe,
        "model_available": None,
        "error": probe.get("error"),
    }
    if not probe["ok"]:
        result["ok"] = False
        return result
    names = probe.get("models") or []
    # Exact match preferred (tags are full "name:tag" strings)
    exact = want in names
    result["model_available"] = exact
    if require_model and not exact:
        result["ok"] = False
        result["error"] = (
            f"model {want!r} not in ollama tags; available sample={names[:8]}"
        )
    return result
