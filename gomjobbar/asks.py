"""Sticky application-prompt answers — journal-backed store (Phase C / E / F).

Persistence is extra keys on the raw journal JSON blob (Decision 0002 / 0015).
`TailoredApplication.qa_answers` remains a working draft, not the reuse store.
Filing a sticky is not submitting to an employer (Decision 0006).
Re-identify preserves filed/drafted `sticky:{id}` maps (Decision 0017) — not fuzzy.
Near stickies are Pick candidates only — Jaccard never auto-binds (Decision 0018).
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from .db import ExperienceJournalDB

ASKS_KEY = "asks"
STICKIES_KEY = "sticky_answers"
CATEGORIES_KEY = "sticky_categories"

SOURCE_FIT_GAP = "fit_gap"
SOURCE_POSTING_FORM = "posting_form"
SOURCE_BEHAVIORAL = "behavioral"
SOURCE_OPERATOR = "operator"

STATUS_OPEN = "open"
STATUS_DRAFTED = "drafted"
STATUS_FILED = "filed"
STATUS_DISMISSED = "dismissed"

MAP_REUSE = "reuse"
MAP_FACT = "fact"
MAP_MISS = "miss"
MAP_CONFLICT = "conflict"

EMPTY_COPY = "No asks identified for this job yet."
EMPTY_NO_JOB_COPY = (
    "No job in scope. Load a mailbox lead (Jobs) — or Poll→Apply on Capture."
)
LOADING_IDENTIFY = "Identifying asks…"
LOADING_FILE = "Filing sticky…"
LOADING_LINK = "Linking sticky…"
FAIL_FILE_COPY = (
    "FAIL store write — could not file sticky. Next: retry / check disk / journal path; ask not marked filed."
)
FAIL_IDENTIFY_COPY = (
    "FAIL store write — could not map asks. Next: retry / check disk / path; continue with warning."
)
FAIL_LINK_COPY = "FAIL — could not link sticky. Next: retry Pick / Create once."
FAIL_STORE_WRITE_COPY = "FAIL store write — could not save sticky/asks to journal."
FAIL_STORE_WRITE_NEXT = "retry; check disk space and journal path; ask not marked filed."
FAIL_NEAR_FILL_COPY = "FAIL — near candidates only; pass --sticky-id or Pick / Create."
FAIL_NEAR_FILL_NEXT = "pass --sticky-id / Pick / Create. Do not auto-fill from Jaccard."
NEAR_PENDING_COPY = "Near stickies — pick one to bind (not auto-filled)."
REVIEW_CONFLICT_COPY = "REVIEW — two stickies match this ask. Pick one or edit."
REVIEW_MISSING_STICKY_COPY = (
    "REVIEW — sticky id missing. Pick another sticky or Create once."
)
# Candidate inclusion (ranking only — never map=reuse). Jaccard floor ~0.35 per
# design 24; ask-coverage ≥ 0.5 catches short templates vs long paraphrases
# (issue #7 work-auth). Alias-family Expansion stays PARK (design 26).
NEAR_JACCARD_FLOOR = 0.35
NEAR_COVERAGE_FLOOR = 0.5
NEAR_CANDIDATE_CAP = 5
_STOPWORDS = frozenset(
    {
        "are",
        "you",
        "the",
        "and",
        "for",
        "with",
        "from",
        "this",
        "that",
        "can",
        "how",
        "what",
        "who",
        "was",
        "were",
        "been",
        "have",
        "has",
        "had",
        "not",
        "but",
        "our",
        "your",
        "their",
        "them",
        "they",
        "into",
        "onto",
        "over",
        "such",
        "than",
        "then",
        "too",
        "very",
        "just",
        "about",
        "will",
        "would",
        "could",
        "should",
        "shall",
        "may",
        "must",
        "also",
        "any",
        "all",
        "each",
        "few",
        "more",
        "most",
        "other",
        "some",
        "own",
        "same",
        "both",
        "does",
        "did",
        "doing",
        "done",
        "tell",
        "me",
        "us",
    }
)
_STEM_SUFFIXES = (
    "ization",
    "isation",
    "ational",
    "fulness",
    "ousness",
    "edness",
    "ement",
    "ally",
    "ated",
    "ator",
    "ations",
    "ation",
    "tions",
    "ized",
    "ised",
    "izes",
    "ises",
    "ness",
    "ment",
    "tion",
    "sion",
    "ers",
    "ies",
    "ied",
    "ing",
    "est",
    "ly",
    "ed",
    "es",
    "s",
)
CTA_PICK = "pick"
CTA_CREATE = "create"
CTA_APPROVE = "approve"
CTA_CONTINUE_WARN = "continue_warn"

_POSTING_SIGNALS: tuple[tuple[str, str, str], ...] = (
    (r"why (this company|us|this role|join)", "Why this company?", SOURCE_POSTING_FORM),
    (r"work authorization|visa |citizenship|eligible to work", "Work authorization / visa?", SOURCE_POSTING_FORM),
    (r"\bsalary\b|\bcompensation\b", "Salary / compensation expectations?", SOURCE_POSTING_FORM),
    (
        r"tell (us|me) about a time|describe a time|behavioral interview",
        "Tell me about a time (behavioral)",
        SOURCE_BEHAVIORAL,
    ),
)

_TOKEN_RE = re.compile(r"[a-z0-9]+")
_NON_ALNUM = re.compile(r"[^a-z0-9\s]+")
_WS = re.compile(r"\s+")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def fingerprint(text: str) -> str:
    t = (text or "").lower().strip()
    t = _NON_ALNUM.sub(" ", t)
    t = _WS.sub(" ", t).strip()
    return t[:200]


def job_scope_id(job: dict[str, Any] | None) -> str:
    if not job:
        return "unknown"
    return str(job.get("id") or job.get("title") or "unknown")


def _tokens(text: str) -> set[str]:
    return {m.group(0) for m in _TOKEN_RE.finditer((text or "").lower()) if len(m.group(0)) > 2}


def _stem(tok: str) -> str:
    for suf in _STEM_SUFFIXES:
        if len(tok) > len(suf) + 2 and tok.endswith(suf):
            return tok[: -len(suf)]
    return tok


def _content_tokens(text: str) -> set[str]:
    """Stemmed content tokens for near *ranking* (not auto-bind). Length ≥ 2, stopwords dropped."""
    out: set[str] = set()
    for m in _TOKEN_RE.finditer((text or "").lower()):
        tok = m.group(0)
        if len(tok) < 2 or tok in _STOPWORDS:
            continue
        out.add(_stem(tok))
    return out


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def _coverage(ask_toks: set[str], sty_toks: set[str]) -> float:
    if not ask_toks or not sty_toks:
        return 0.0
    return len(ask_toks & sty_toks) / len(ask_toks)


def near_rank_score(ask_text: str, sticky_text: str) -> float:
    """max(Jaccard, ask-coverage) on stemmed content tokens. Ranking only."""
    a = _content_tokens(ask_text)
    b = _content_tokens(sticky_text)
    return max(_jaccard(a, b), _coverage(a, b))


def is_near_candidate(ask_text: str, sticky_text: str) -> bool:
    a = _content_tokens(ask_text)
    b = _content_tokens(sticky_text)
    return _jaccard(a, b) >= NEAR_JACCARD_FLOOR or _coverage(a, b) >= NEAR_COVERAGE_FLOOR


def has_near_candidates(ask: dict[str, Any]) -> bool:
    return str(ask.get("map_status") or "") == MAP_MISS and bool(ask.get("map_candidates"))


def _preview(text: str, n: int = 80) -> str:
    t = " ".join((text or "").split())
    return t if len(t) <= n else t[: n - 1] + "…"


def _candidate_dict(
    sty: dict[str, Any],
    cats: list[dict[str, Any]],
    score: float | None = None,
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": sty.get("id"),
        "preview": _preview(str(sty.get("answer_text") or "")),
        "category": _category_name(cats, str(sty.get("category_id") or "")),
        "category_id": sty.get("category_id"),
    }
    if score is not None:
        row["score"] = round(float(score), 2)
    return row


def format_near_cli_line(ask: dict[str, Any]) -> str:
    """Compact identify line: `ask_id  MISS  near: sty(~0.72), …`."""
    cands = ask.get("map_candidates") or []
    bits: list[str] = []
    for cand in cands:
        sid = str(cand.get("id") or "")
        if not sid:
            continue
        if cand.get("score") is not None:
            bits.append(f"{sid}(~{cand['score']})")
        else:
            bits.append(sid)
    near = ", ".join(bits) if bits else "(none)"
    return f"{ask.get('id')}  MISS  near: {near}"


def load_lists(journal: dict[str, Any] | None) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    j = journal or {}
    asks = [a for a in (j.get(ASKS_KEY) or []) if isinstance(a, dict)]
    stickies = [s for s in (j.get(STICKIES_KEY) or []) if isinstance(s, dict)]
    cats = [c for c in (j.get(CATEGORIES_KEY) or []) if isinstance(c, dict)]
    return asks, stickies, cats


def store_counts(journal: dict[str, Any] | None) -> dict[str, int]:
    asks, stickies, cats = load_lists(journal)
    return {"asks": len(asks), "stickies": len(stickies), "categories": len(cats)}


def asks_for_job(asks: list[dict[str, Any]], job_id: str) -> list[dict[str, Any]]:
    return [a for a in asks if str(a.get("job_id") or "") == job_id]


def sticky_id_from_refs(refs: Any) -> str | None:
    """Return the first sticky:{id} target, or None. Id map only — not fuzzy."""
    for ref in refs or []:
        text = str(ref or "")
        if text.startswith("sticky:"):
            sid = text.split(":", 1)[1].strip()
            if sid:
                return sid
    return None


def miss_primary_cta(sticky_count: int) -> str:
    """One primary CTA on a miss row: Pick when stickies exist, else Create once."""
    return CTA_PICK if sticky_count > 0 else CTA_CREATE


def fit_approve_primary(gate: "FitGate") -> str:
    """One primary on the Fit approve strip: clean Approve vs Continue-with-warn."""
    return CTA_APPROVE if gate.can_approve_clean else CTA_CONTINUE_WARN


def should_preserve_sticky_map(ask: dict[str, Any], stickies: list[dict[str, Any]]) -> bool:
    """Filed/drafted + valid sticky:{id} survive re-identify (design 19)."""
    status = str(ask.get("status") or "")
    if status not in (STATUS_FILED, STATUS_DRAFTED):
        return False
    sid = sticky_id_from_refs(ask.get("mapped_fact_refs"))
    if not sid:
        return False
    return _find(stickies, sid) is not None


def preserve_sticky_map(ask: dict[str, Any], stickies: list[dict[str, Any]]) -> dict[str, Any]:
    """Keep refs + map=reuse; refresh note from the bound sticky. Do not remap."""
    sid = sticky_id_from_refs(ask.get("mapped_fact_refs"))
    sty = _find(stickies, sid) if sid else None
    ask["map_status"] = MAP_REUSE
    if sid:
        ask["mapped_fact_refs"] = [f"sticky:{sid}"]
    if sty:
        ask["map_note"] = f"From store · Sticky · {_preview(str(sty.get('answer_text') or ''), 60)}"
    return ask


def stickies_for_picker(
    journal: dict[str, Any] | None,
    *,
    near_first: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Picker rows: id + preview + category. Bind by id, never fuzzy auto-pick.

    When `near_first` ids are given, those rows sort to the top (design 25 §6).
    """
    _asks, stickies, cats = load_lists(journal)
    order = {sid: i for i, sid in enumerate(near_first or []) if sid}
    rows: list[dict[str, Any]] = []
    for sty in stickies:
        sid = str(sty.get("id") or "")
        if not sid:
            continue
        rows.append(
            {
                "id": sid,
                "preview": _preview(str(sty.get("answer_text") or "")),
                "category": _category_name(cats, str(sty.get("category_id") or "")),
                "category_id": sty.get("category_id"),
            }
        )
    if order:
        rows.sort(key=lambda r: (0 if r["id"] in order else 1, order.get(str(r["id"]), 10_000), str(r["id"])))
    return rows


@dataclass
class FitGate:
    identified: bool
    open_asks: int
    needs_judgment: int
    can_approve_clean: bool
    warn_reason: str = ""


def fit_gate(asks: list[dict[str, Any]], *, identified: bool) -> FitGate:
    """Approve is clean only when identified asks were faced (filed/drafted/dismissed).

    Open or conflict asks require an explicit continue-with-open-asks warning so
    `gj_fit_approved` stays meaningful (design 07/08/11).
    """
    if not identified:
        return FitGate(
            identified=False,
            open_asks=0,
            needs_judgment=0,
            can_approve_clean=False,
            warn_reason="Asks not identified for this job.",
        )
    open_n = 0
    judge_n = 0
    for ask in asks:
        status = str(ask.get("status") or STATUS_OPEN)
        if status in (STATUS_DISMISSED, STATUS_FILED):
            continue
        if status == STATUS_DRAFTED:
            # Drafted = faced; filing happens on Tailor.
            continue
        if str(ask.get("map_status") or "") == MAP_CONFLICT:
            judge_n += 1
            open_n += 1
            continue
        if status == STATUS_OPEN:
            open_n += 1
    if open_n == 0 and judge_n == 0:
        return FitGate(True, 0, 0, True, "")
    bits = []
    if open_n:
        bits.append(f"{open_n} open ask(s)")
    if judge_n:
        bits.append(f"{judge_n} need judgment")
    return FitGate(True, open_n, judge_n, False, " · ".join(bits) + ".")


def _write(db: ExperienceJournalDB, user_key: str, journal: dict[str, Any]) -> dict[str, Any]:
    db.insert_or_update(user_key, journal)
    return journal


def _fail(message: str, next_hint: str) -> dict[str, Any]:
    return {"ok": False, "error": message, "next": next_hint}


def map_ask(ask: dict[str, Any], stickies: list[dict[str, Any]], journal: dict[str, Any]) -> dict[str, Any]:
    """Exact fingerprint may auto-reuse; near is candidates-only (Decision 0018).

    Exact 1-hit → map=reuse (may prefill draft). Exact 2+ → conflict.
    No exact + near ≥ 1 → map=miss, map_candidates ranked, **no** draft/refs from near.
    Else journal fact, else miss. Never Jaccard-auto-bind. Never hallucinate a sticky.
    """
    fp = str(ask.get("prompt_fingerprint") or fingerprint(str(ask.get("prompt_text") or "")))
    prompt = str(ask.get("prompt_text") or "")
    ask_tokens = _tokens(fp or prompt)
    _a, _s, cats = load_lists(journal)
    exact: list[dict[str, Any]] = []
    near_scored: list[tuple[float, str, dict[str, Any]]] = []
    for sty in stickies:
        sfp = str(sty.get("prompt_fingerprint") or "")
        if sfp and sfp == fp:
            exact.append(sty)
            continue
        sty_text = f"{sfp} {sty.get('prompt_text') or ''}"
        ask_text = fp or prompt
        if not is_near_candidate(ask_text, sty_text):
            continue
        score = near_rank_score(ask_text, sty_text)
        sid = str(sty.get("id") or "")
        near_scored.append((score, sid, sty))
    near_scored.sort(key=lambda row: (-row[0], row[1]))
    near = near_scored[:NEAR_CANDIDATE_CAP]

    if len(exact) >= 2:
        ask["map_status"] = MAP_CONFLICT
        ask["map_note"] = REVIEW_CONFLICT_COPY
        ask["map_candidates"] = [_candidate_dict(h, cats) for h in exact[:4]]
        ask["mapped_fact_refs"] = []
        return ask
    if len(exact) == 1:
        sty = exact[0]
        ask["map_status"] = MAP_REUSE
        ask["map_note"] = f"From store · Sticky · {_preview(str(sty.get('answer_text') or ''), 60)}"
        ask["mapped_fact_refs"] = [f"sticky:{sty.get('id')}"]
        ask["map_candidates"] = [_candidate_dict(sty, cats)]
        if not (ask.get("draft_text") or "").strip():
            ask["draft_text"] = str(sty.get("answer_text") or "")
        return ask

    if near:
        ask["map_status"] = MAP_MISS
        ask["map_note"] = NEAR_PENDING_COPY
        ask["mapped_fact_refs"] = []
        ask["map_candidates"] = [_candidate_dict(sty, cats, score=sc) for sc, _sid, sty in near]
        # Do not copy draft_text from near — Pick / --sticky-id is the bind path.
        return ask

    fact = _match_journal_fact(ask_tokens, fp, journal)
    if fact:
        ask["map_status"] = MAP_FACT
        ask["map_note"] = fact["note"]
        ask["mapped_fact_refs"] = [fact["ref"]]
        ask["map_candidates"] = []
        if not (ask.get("draft_text") or "").strip():
            ask["draft_text"] = fact["draft"]
        return ask

    ask["map_status"] = MAP_MISS
    ask["map_note"] = "Store: MISS"
    ask["mapped_fact_refs"] = []
    ask["map_candidates"] = []
    return ask


def _match_journal_fact(ask_tokens: set[str], fp: str, journal: dict[str, Any]) -> dict[str, str] | None:
    skills = journal.get("skills") or []
    for i, skill in enumerate(skills):
        name = str(skill.get("name") if isinstance(skill, dict) else skill)
        stoks = _tokens(name)
        if name and (name.lower() in fp or (stoks and stoks <= ask_tokens) or _jaccard(ask_tokens, stoks) >= 0.5):
            return {
                "ref": f"skill:{i}:{name}",
                "note": f"Draft from Skill · {name}",
                "draft": f"Yes — {name} is in the journal.",
            }
    from .draft_sources import draft_visible

    for i, exp in enumerate(journal.get("experiences") or []):
        if not isinstance(exp, dict) or not draft_visible(exp):
            continue
        blob = " ".join(
            [
                str(exp.get("title") or ""),
                str(exp.get("company") or ""),
                str(exp.get("description") or ""),
                " ".join(str(a) for a in (exp.get("achievements") or [])),
            ]
        )
        if _jaccard(ask_tokens, _tokens(blob)) >= 0.25 and ask_tokens:
            title = str(exp.get("title") or "experience")
            ach = ""
            if exp.get("achievements"):
                ach = str(exp["achievements"][0])
            draft = ach or str(exp.get("description") or title)
            return {
                "ref": f"experience:{i}:{title}",
                "note": f"Draft from Experience · {title}",
                "draft": draft,
            }
    return None


def _candidate_asks(
    job: dict[str, Any],
    *,
    score: dict[str, Any] | None = None,
    package: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    job_id = job_scope_id(job)
    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(prompt: str, source: str) -> dict[str, Any] | None:
        prompt = (prompt or "").strip()
        if not prompt:
            return None
        fp = fingerprint(prompt)
        if not fp:
            return None
        if fp in seen:
            for existing in out:
                if existing["prompt_fingerprint"] == fp:
                    return existing
            return None
        seen.add(fp)
        row = {
            "id": new_id("ask"),
            "job_id": job_id,
            "prompt_text": prompt,
            "prompt_fingerprint": fp,
            "source": source,
            "status": STATUS_OPEN,
            "mapped_fact_refs": [],
            "draft_text": "",
            "map_status": MAP_MISS,
            "map_note": "",
            "map_candidates": [],
            "updated_at": now_iso(),
        }
        out.append(row)
        return row

    missing = (score or {}).get("missing_skills") or []
    if isinstance(missing, list):
        for item in missing:
            name = str(item).strip()
            if name:
                add(f"Can you cite {name}?", SOURCE_FIT_GAP)

    gaps = (package or {}).get("gaps_and_mitigation") or (score or {}).get("gaps_and_mitigation") or []
    if isinstance(gaps, list):
        for g in gaps:
            text = str(g).strip()
            if text:
                add(text, SOURCE_FIT_GAP)

    qa = (package or {}).get("qa_answers") or []
    if isinstance(qa, list):
        for item in qa:
            prompt, draft = _qa_pair(item)
            if not prompt:
                continue
            source = SOURCE_POSTING_FORM if "why" in fingerprint(prompt) else SOURCE_BEHAVIORAL
            row = add(prompt, source)
            if row is not None and draft and not (row.get("draft_text") or "").strip():
                row["draft_text"] = draft

    blob = " ".join(
        str(x)
        for x in (
            job.get("title"),
            job.get("description"),
            job.get("requirements"),
        )
        if x
    )
    for pattern, prompt, source in _POSTING_SIGNALS:
        if re.search(pattern, blob, flags=re.I):
            add(prompt, source)

    return out


def _qa_pair(item: Any) -> tuple[str, str]:
    if isinstance(item, str):
        return _split_qa_raw(item)
    if not isinstance(item, dict):
        return "", ""
    q = str(item.get("question") or "").strip()
    a = str(item.get("answer") or "").strip()
    if q:
        return q, a
    return _split_qa_raw(str(item.get("raw") or ""))


def _split_qa_raw(raw: str) -> tuple[str, str]:
    text = (raw or "").strip()
    if not text:
        return "", ""
    m = re.match(r"Q:\s*(.*?)\s*A:\s*(.*)$", text, flags=re.I | re.S)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return text, ""


def identify(
    db: ExperienceJournalDB,
    user_key: str,
    job: dict[str, Any],
    *,
    score: dict[str, Any] | None = None,
    package: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Identify gap-driven asks for this job and upsert into the journal store."""
    try:
        journal = db.get(user_key) or {}
        asks, stickies, _cats = load_lists(journal)
        job_id = job_scope_id(job)
        incoming = _candidate_asks(job, score=score, package=package)
        index: dict[tuple[str, str], dict[str, Any]] = {}
        for a in asks:
            index[(str(a.get("job_id") or ""), str(a.get("prompt_fingerprint") or ""))] = a
        added = 0
        for cand in incoming:
            key = (job_id, str(cand["prompt_fingerprint"]))
            if key in index:
                existing = index[key]
                if cand.get("draft_text") and not (existing.get("draft_text") or "").strip():
                    existing["draft_text"] = cand["draft_text"]
                continue
            asks.append(cand)
            index[key] = cand
            added += 1
        scoped = asks_for_job(asks, job_id)
        for ask in scoped:
            if ask.get("status") == STATUS_DISMISSED:
                continue
            if should_preserve_sticky_map(ask, stickies):
                preserve_sticky_map(ask, stickies)
                continue
            sid = sticky_id_from_refs(ask.get("mapped_fact_refs"))
            if str(ask.get("status") or "") in (STATUS_FILED, STATUS_DRAFTED) and sid:
                # Sticky id recorded but gone — needs-judgment; do not wipe refs or invent.
                ask["map_status"] = MAP_MISS
                ask["map_note"] = REVIEW_MISSING_STICKY_COPY
                continue
            map_ask(ask, stickies, journal)
        journal[ASKS_KEY] = asks
        _write(db, user_key, journal)
        return {
            "ok": True,
            "job_id": job_id,
            "added": added,
            "asks": scoped,
            "counts": store_counts(journal),
        }
    except Exception as exc:
        return _fail(f"{FAIL_STORE_WRITE_COPY} ({exc})", FAIL_STORE_WRITE_NEXT)


def fill_from_store(
    db: ExperienceJournalDB,
    user_key: str,
    ask_id: str,
    *,
    sticky_id: str | None = None,
) -> dict[str, Any]:
    """Copy a mapped (or chosen) sticky into the ask draft. Does not file."""
    try:
        journal = db.get(user_key) or {}
        asks, stickies, _cats = load_lists(journal)
        ask = _find(asks, ask_id)
        if ask is None:
            return _fail(f"Ask {ask_id} not found.", "Run asks list, then fill with a known --ask-id.")
        sty = None
        if sticky_id:
            sty = _find(stickies, sticky_id)
        elif ask.get("mapped_fact_refs"):
            for ref in ask["mapped_fact_refs"]:
                if str(ref).startswith("sticky:"):
                    sty = _find(stickies, str(ref).split(":", 1)[1])
                    if sty:
                        break
        if sty is None:
            map_ask(ask, stickies, journal)
            if ask.get("map_status") == MAP_CONFLICT:
                journal[ASKS_KEY] = asks
                _write(db, user_key, journal)
                return {
                    "ok": False,
                    "error": REVIEW_CONFLICT_COPY,
                    "next": "Pick one sticky (--sticky-id) or edit.",
                    "ask": ask,
                    "needs_judgment": True,
                }
            if ask.get("map_status") == MAP_REUSE and ask.get("mapped_fact_refs"):
                ref = str(ask["mapped_fact_refs"][0])
                sty = _find(stickies, ref.split(":", 1)[1]) if ref.startswith("sticky:") else None
        if sty is None and has_near_candidates(ask):
            journal[ASKS_KEY] = asks
            _write(db, user_key, journal)
            return {
                "ok": False,
                "error": FAIL_NEAR_FILL_COPY,
                "next": FAIL_NEAR_FILL_NEXT,
                "ask": ask,
            }
        if sty is None:
            journal[ASKS_KEY] = asks
            _write(db, user_key, journal)
            return _fail("Store miss — no sticky to fill from.", "Create once and categorize, then file.")
        ask["draft_text"] = str(sty.get("answer_text") or "")
        ask["status"] = STATUS_DRAFTED
        ask["mapped_fact_refs"] = [f"sticky:{sty.get('id')}"]
        ask["map_status"] = MAP_REUSE
        ask["map_note"] = f"From store · Sticky · {_preview(str(sty.get('answer_text') or ''), 60)}"
        ask["updated_at"] = now_iso()
        journal[ASKS_KEY] = asks
        _write(db, user_key, journal)
        return {"ok": True, "ask": ask, "sticky": sty}
    except Exception as exc:
        return _fail(f"{FAIL_STORE_WRITE_COPY} ({exc})", FAIL_STORE_WRITE_NEXT)


def create_once(
    db: ExperienceJournalDB,
    user_key: str,
    *,
    answer_text: str,
    category: str,
    prompt_text: str = "",
    ask_id: str | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """Mint a sticky + category (schema may grow) and file it. Not session-only."""
    try:
        answer_text = (answer_text or "").strip()
        category_name = (category or "").strip()
        if not answer_text:
            return _fail("Answer text is empty.", "Enter an answer, then Save sticky.")
        if not category_name:
            return _fail("Category required.", "Pick or type a new category — schema grows.")
        journal = db.get(user_key) or {}
        asks, stickies, cats = load_lists(journal)
        ask = _find(asks, ask_id) if ask_id else None
        prompt = prompt_text or (str(ask.get("prompt_text") or "") if ask else "")
        if not prompt:
            return _fail("Prompt text required.", "Pass --prompt or --ask-id so the sticky can be reused.")
        cat = _category_by_name(cats, category_name)
        created_category = False
        if cat is None:
            cat = {
                "id": new_id("cat"),
                "name": category_name,
                "created_from": ask.get("id") if ask else "",
                "created_at": now_iso(),
            }
            cats.append(cat)
            created_category = True
        fp = fingerprint(prompt)
        sty = {
            "id": new_id("sty"),
            "prompt_fingerprint": fp,
            "prompt_text": prompt,
            "answer_text": answer_text,
            "category_id": cat["id"],
            "tags": [t for t in (tags or []) if t],
            "source_ask_ids": [ask["id"]] if ask else [],
            "updated_at": now_iso(),
        }
        stickies.append(sty)
        if ask:
            ask["draft_text"] = answer_text
            ask["status"] = STATUS_FILED
            ask["mapped_fact_refs"] = [f"sticky:{sty['id']}"]
            ask["map_status"] = MAP_REUSE
            ask["map_note"] = f"From store · Sticky · {category_name}"
            ask["updated_at"] = now_iso()
        journal[ASKS_KEY] = asks
        journal[STICKIES_KEY] = stickies
        journal[CATEGORIES_KEY] = cats
        _write(db, user_key, journal)
        return {
            "ok": True,
            "sticky": sty,
            "category": cat,
            "created_category": created_category,
            "ask": ask,
            "counts": store_counts(journal),
        }
    except Exception as exc:
        return _fail(f"{FAIL_STORE_WRITE_COPY} ({exc})", FAIL_STORE_WRITE_NEXT)


def file_sticky(
    db: ExperienceJournalDB,
    user_key: str,
    ask_id: str,
    *,
    answer_text: str | None = None,
) -> dict[str, Any]:
    """Persist the ask draft as a durable sticky. Fails closed if uncategorized miss."""
    try:
        journal = db.get(user_key) or {}
        asks, stickies, cats = load_lists(journal)
        ask = _find(asks, ask_id)
        if ask is None:
            return _fail(f"Ask {ask_id} not found.", "Run asks list, then file a known --ask-id.")
        text = (answer_text if answer_text is not None else str(ask.get("draft_text") or "")).strip()
        if not text:
            return _fail("Draft is empty.", "Edit the draft or create once, then file.")
        sty = None
        for ref in ask.get("mapped_fact_refs") or []:
            if str(ref).startswith("sticky:"):
                sty = _find(stickies, str(ref).split(":", 1)[1])
                if sty:
                    break
        if sty is None:
            fp = str(ask.get("prompt_fingerprint") or fingerprint(str(ask.get("prompt_text") or "")))
            matches = [s for s in stickies if str(s.get("prompt_fingerprint") or "") == fp]
            if len(matches) == 1:
                sty = matches[0]
            elif len(matches) >= 2:
                return {
                    "ok": False,
                    "error": REVIEW_CONFLICT_COPY,
                    "next": "Pick a sticky or create once.",
                    "needs_judgment": True,
                    "ask": ask,
                }
        if sty is None:
            return _fail(
                "No sticky yet for this ask.",
                "Create once and pick a category — File does not dump to raw_*.",
            )
        sty["answer_text"] = text
        sty["updated_at"] = now_iso()
        ids = list(sty.get("source_ask_ids") or [])
        if ask["id"] not in ids:
            ids.append(ask["id"])
        sty["source_ask_ids"] = ids
        ask["draft_text"] = text
        ask["status"] = STATUS_FILED
        ask["mapped_fact_refs"] = [f"sticky:{sty['id']}"]
        ask["map_status"] = MAP_REUSE
        cat_name = _category_name(cats, str(sty.get("category_id") or ""))
        ask["map_note"] = f"From store · Sticky · {cat_name or 'filed'}"
        ask["updated_at"] = now_iso()
        journal[ASKS_KEY] = asks
        journal[STICKIES_KEY] = stickies
        _write(db, user_key, journal)
        return {"ok": True, "ask": ask, "sticky": sty, "counts": store_counts(journal)}
    except Exception as exc:
        return _fail(f"{FAIL_STORE_WRITE_COPY} ({exc})", FAIL_STORE_WRITE_NEXT)


def dismiss_ask(db: ExperienceJournalDB, user_key: str, ask_id: str) -> dict[str, Any]:
    try:
        journal = db.get(user_key) or {}
        asks, _s, _c = load_lists(journal)
        ask = _find(asks, ask_id)
        if ask is None:
            return _fail(f"Ask {ask_id} not found.", "Reload the Fit panel.")
        ask["status"] = STATUS_DISMISSED
        ask["updated_at"] = now_iso()
        journal[ASKS_KEY] = asks
        _write(db, user_key, journal)
        return {"ok": True, "ask": ask}
    except Exception as exc:
        return _fail(str(exc), "Retry dismiss.")


def pick_sticky(
    db: ExperienceJournalDB,
    user_key: str,
    ask_id: str,
    sticky_id: str,
) -> dict[str, Any]:
    """Resolve needs-judgment by choosing one sticky."""
    return fill_from_store(db, user_key, ask_id, sticky_id=sticky_id)


def list_store(
    db: ExperienceJournalDB,
    user_key: str,
    *,
    job_id: str | None = None,
) -> dict[str, Any]:
    journal = db.get(user_key) or {}
    asks, stickies, cats = load_lists(journal)
    if job_id:
        asks = asks_for_job(asks, job_id)
    return {
        "ok": True,
        "asks": asks,
        "sticky_answers": stickies,
        "sticky_categories": cats,
        "counts": store_counts(journal),
    }


def _find(rows: list[dict[str, Any]], item_id: str | None) -> Optional[dict[str, Any]]:
    if not item_id:
        return None
    for row in rows:
        if str(row.get("id") or "") == item_id:
            return row
    return None


def _category_by_name(cats: list[dict[str, Any]], name: str) -> Optional[dict[str, Any]]:
    want = name.strip().lower()
    for cat in cats:
        if str(cat.get("name") or "").strip().lower() == want:
            return cat
    return None


def _category_name(cats: list[dict[str, Any]], cat_id: str) -> str:
    for cat in cats:
        if str(cat.get("id") or "") == cat_id:
            return str(cat.get("name") or "")
    return ""


def category_name_for(journal: dict[str, Any] | None, category_id: str) -> str:
    _a, _s, cats = load_lists(journal)
    return _category_name(cats, category_id)


def panel_status_line(asks: list[dict[str, Any]]) -> str:
    open_n = sum(1 for a in asks if a.get("status") == STATUS_OPEN)
    miss_n = sum(
        1
        for a in asks
        if a.get("status") == STATUS_OPEN and a.get("map_status") == MAP_MISS
    )
    reuse_n = sum(1 for a in asks if a.get("map_status") == MAP_REUSE)
    judge_n = sum(1 for a in asks if a.get("map_status") == MAP_CONFLICT and a.get("status") == STATUS_OPEN)
    filed_n = sum(1 for a in asks if a.get("status") == STATUS_FILED)
    return (
        f"{len(asks)} asks · {open_n} open · {miss_n} miss · {reuse_n} from store"
        f" · {filed_n} sticky · {judge_n} needs judgment"
    )
