"""Job control unit tests — pure offline, no Ollama/Grok (must pass before live runs)."""

from __future__ import annotations

import time
from unittest.mock import MagicMock, patch

import pytest

from gomjobbar.job_control import (
    JobControl,
    LLMBudgetExceeded,
    LLMTimeoutError,
    check_ollama_reachable,
    preflight_llm,
    run_with_timeout,
)


def test_run_with_timeout_success():
    assert run_with_timeout(lambda: 42, 2.0, label="ok") == 42


def test_run_with_timeout_fires():
    def slow():
        time.sleep(0.5)
        return "never"

    t0 = time.monotonic()
    with pytest.raises(LLMTimeoutError) as ei:
        run_with_timeout(slow, 0.1, label="slow-op")
    elapsed = time.monotonic() - t0
    assert "slow-op" in str(ei.value)
    assert elapsed < 0.4  # must not wait for full worker sleep


def test_run_with_timeout_disabled_when_zero():
    # timeout <= 0 means no limit (still returns)
    assert run_with_timeout(lambda: "x", 0, label="nolimit") == "x"


def test_call_budget_enforced():
    jc = JobControl(max_llm_calls=2)
    jc.charge_call("a")
    jc.charge_call("b")
    with pytest.raises(LLMBudgetExceeded):
        jc.charge_call("c")
    assert jc.calls_used == 2
    assert jc.remaining_calls() == 0
    jc.reset_budget()
    assert jc.calls_used == 0
    jc.charge_call("again")
    assert jc.calls_used == 1


def test_effective_model_smoke_vs_full():
    full = JobControl(
        smoke_mode=False,
        ollama_model="qwen3-coder:30b",
        ollama_model_smoke="llama3.1:8b",
        max_tokens=4000,
        max_tokens_smoke=512,
    )
    smoke = JobControl(
        smoke_mode=True,
        ollama_model="qwen3-coder:30b",
        ollama_model_smoke="llama3.1:8b",
        max_tokens=4000,
        max_tokens_smoke=512,
    )
    assert full.effective_ollama_model() == "qwen3-coder:30b"
    assert smoke.effective_ollama_model() == "llama3.1:8b"
    assert smoke.effective_max_tokens() == 512
    assert full.effective_max_tokens() == 4000


def test_from_env_smoke_flag(monkeypatch):
    monkeypatch.setenv("LLM_SMOKE_MODE", "true")
    monkeypatch.setenv("OLLAMA_MODEL", "big:99b")
    monkeypatch.setenv("OLLAMA_MODEL_SMOKE", "tiny:1b")
    monkeypatch.setenv("LLM_TIMEOUT_SEC", "30")
    monkeypatch.setenv("LLM_MAX_CALLS", "3")
    jc = JobControl.from_env()
    assert jc.smoke_mode is True
    assert jc.effective_ollama_model() == "tiny:1b"
    assert jc.llm_timeout_sec == 30.0
    assert jc.max_llm_calls == 3


def test_check_ollama_unreachable():
    # Invalid port — must fail fast, not hang
    r = check_ollama_reachable("http://127.0.0.1:1", timeout_sec=0.5)
    assert r["ok"] is False
    assert r["error"]


def test_preflight_requires_listed_model():
    jc = JobControl(smoke_mode=True, ollama_model_smoke="no-such-model:0b")
    fake_probe = {"ok": True, "host": "http://x", "models": ["llama3.1:8b"], "error": None}
    with patch("gomjobbar.job_control.check_ollama_reachable", return_value=fake_probe):
        r = preflight_llm(jc, require_model=True)
    assert r["ok"] is False
    assert "not in ollama tags" in (r.get("error") or "")


def test_preflight_ok_when_model_present():
    jc = JobControl(smoke_mode=True, ollama_model_smoke="llama3.1:8b")
    fake_probe = {"ok": True, "host": "http://x", "models": ["llama3.1:8b"], "error": None}
    with patch("gomjobbar.job_control.check_ollama_reachable", return_value=fake_probe):
        r = preflight_llm(jc, require_model=True)
    assert r["ok"] is True
    assert r["model_available"] is True


def test_intelligence_predict_respects_timeout_and_budget(memory_jb, golden_job):
    """GomJobbar DSPy path must use job control (timeout/budget) without live LLM."""
    import dspy

    from tests.conftest import _RoutingPredict

    memory_jb.job_control = JobControl(
        llm_timeout_sec=5.0,
        max_llm_calls=2,
        smoke_mode=True,
    )
    with patch.object(dspy, "Predict", _RoutingPredict):
        # assess = 1 call, synthesize's assess nested = another if not careful;
        # synthesize calls assess first then predict — budget must cover both
        memory_jb.job_control.max_llm_calls = 4
        memory_jb.job_control.reset_budget()
        out = memory_jb.assess_job_fit("fixture-user", golden_job)
        assert out["assessment_method"] == "dspy"
        assert memory_jb.job_control.calls_used >= 1

    # Budget exceeded path → fallback (no hang)
    memory_jb.job_control = JobControl(max_llm_calls=0, llm_timeout_sec=5.0)
    with patch.object(dspy, "Predict", _RoutingPredict):
        out2 = memory_jb.assess_job_fit("fixture-user", golden_job)
    assert out2["assessment_method"] == "heuristic_fallback"


def test_intelligence_timeout_falls_back(memory_jb, golden_job):
    import dspy

    def hanging_predict(_sig):
        def call(**_kw):
            time.sleep(2.0)
            return MagicMock()

        return call

    memory_jb.job_control = JobControl(llm_timeout_sec=0.1, max_llm_calls=3, smoke_mode=True)
    t0 = time.monotonic()
    with patch.object(dspy, "Predict", side_effect=hanging_predict):
        out = memory_jb.assess_job_fit("fixture-user", golden_job)
    assert out["assessment_method"] == "heuristic_fallback"
    assert time.monotonic() - t0 < 1.0
