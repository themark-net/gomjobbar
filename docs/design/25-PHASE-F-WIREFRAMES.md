# Phase F — Wireframes (near sticky picker + bolted empty/error)

**Status:** Design DoD 2026-09-18 PT  
**Streamlit-mappable.** Extend Fit+Tailor Asks panels; no new sidebar.

---

## 1. Ask row — exact reuse (unchanged happy path)

```
┌─ Asks for this job ─────────────────────────────────────────┐
│ Can you cite Go?                                            │
│ fit_gap · drafted · From store · Sticky · …                 │
│ [chip] From store · Sticky · Go systems work…               │
│ [ Use this ]  [ Edit draft ]  [ Create different… ]         │
└─────────────────────────────────────────────────────────────┘
```

Exact fingerprint (or preserved sticky:{id}) only.

---

## 2. Ask row — near stickies (Phase F primary)

Exact miss; ≥1 near candidate. **No** “From store” chip until after Pick.

```
┌─ Asks for this job ─────────────────────────────────────────┐
│ Can you cite Go?                                            │
│ fit_gap · open · Store: MISS                                │
│                                                             │
│ Near stickies — pick one to bind (not auto-filled).         │
│ ┌─────────────────────────────────────────────────────────┐ │
│ │ ○ sty_abc · Skills · “Production Go services…”  ~0.72   │ │
│ │ ○ sty_def · Skills · “Golang ownership…”        ~0.61   │ │
│ └─────────────────────────────────────────────────────────┘ │
│ [ Pick selected ]←primary   [ Full sticky list… ]           │
│ [ Create once… ]  [ Dismiss ask ]                           │
└─────────────────────────────────────────────────────────────┘
```

**Rules**

- Primary: **Pick selected** (disabled until a radio/row chosen) **or** first near button “Pick A / Pick B” pattern like conflict.  
- Selecting does **not** fill draft until confirm (same as Phase E Pick dialog).  
- Score optional in UI (caption); id + preview + category required.  
- Secondary: Full sticky list (opens Phase E Pick dialog), Create once, Dismiss.  
- One primary style.

---

## 3. Near → after explicit Pick

```
│ [chip] From store · Sticky · Production Go services…        │
│ drafted · sticky:sty_abc                                    │
│ [ Use this ]  [ Edit draft ]  [ Create different… ]         │
```

---

## 4. Miss — no near, stickies exist (Phase E)

```
│ Store: MISS                                                 │
│ [ Pick sticky ]←primary   [ Create once… ]  [ Dismiss ]     │
```

Full picker lists all stickies by id (Phase E wireframe 20).

---

## 5. Miss — store empty (Phase E)

```
│ Store: MISS                                                 │
│ [ Create once… ]←primary   [ Dismiss ask ]                  │
```

---

## 6. Pick sticky dialog — near-aware (optional sort)

```
┌─ Pick sticky ───────────────────────────────────┐
│ Bind by sticky id — not fuzzy text match.       │
│ Near for this ask (optional section):           │
│  ● sty_abc · Skills · Production Go…            │
│ All stickies:                                   │
│  ○ sty_abc · …                                  │
│  ○ sty_xyz · Why-us · …                         │
│ [ Use selected sticky ]←primary  [ Cancel ]     │
└─────────────────────────────────────────────────┘
```

DevBot may keep a single flat list with near sorted first — OK if caption states near-first.

---

## 7. Conflict (exact 2+) — unchanged

```
│ REVIEW — two stickies match this ask. Pick one or edit.     │
│ [ Pick A — … ]  [ Pick B — … ]  [ Edit / create different…] │
```

---

## 8. Bolted empty / error copy

### 8a. User-space home

**Today (unseeded) — tighten if path/home unclear:**

```
│ Nothing seeded.                                             │
│ User-space home: journal at JOURNAL_DB_PATH / <path>        │
│ [ Set up & seed journal ]←primary                           │
```

**FAIL — home missing / unwritable:**

```
│ FAIL user-space home — cannot open journal at <path>.       │
│ Next: fix JOURNAL_DB_PATH or permissions, then Retest on    │
│       Setup. Prior drafts elsewhere are unchanged.          │
│ [ Open Setup ]←primary                                      │
```

### 8b. Store writes

On Create / File / Identify / Fill write failure (beyond Phase E strings):

```
│ FAIL store write — could not save sticky/asks to journal.   │
│ Next: retry; check disk space and journal path; ask not     │
│       marked filed.                                         │
```

Reuse `FAIL_FILE_COPY` / `FAIL_LINK_COPY` where equivalent; unify caption to include **store write** wording when the failure is persistence.

### 8c. Compute tier

On Fit score / Tailor generate when smoke, budget, or timeout blocks:

```
│ FAIL compute tier — LM call blocked (smoke mode / budget /  │
│ timeout).                                                   │
│ Next: Setup → Retest; unset GOMJOBBAR_SMOKE / raise         │
│       LLM_MAX_CALLS or LLM_TIMEOUT_SEC; or continue with    │
│       offline stub where allowed (Tailor).                  │
│ [ Open Setup ]←primary                                      │
```

If heuristic/offline stub still produces artifacts (Phase E offline resume): REVIEW caption “offline / compute-limited stub — not full LM quality” + allow approve with judgment — do not silent-pass as full tier.

### 8d. Asks no job (Phase E — keep)

```
│ No job in scope. Load a mailbox lead (Jobs) — or Poll→Distill│
│ on Catch.                                                   │
│ [ Go to Jobs ]←primary   [ Go to Catch ]                    │
```

---

## 9. CLI parity sketches

```text
$ uv run gomjobbar asks identify USER --job-url '…'
ask_01  MISS  near: sty_abc(~0.72), sty_def(~0.61)
  → fill with --sticky-id to bind (no auto-fill)

$ uv run gomjobbar asks fill USER --ask-id ask_01
FAIL — near candidates only; pass --sticky-id or create.

$ uv run gomjobbar asks fill USER --ask-id ask_01 --sticky-id sty_abc
PASS  drafted  sticky:sty_abc
```

---

## Binding UI rules

1. Near strip must not look like a reuse chip.  
2. One primary CTA per row.  
3. Pick always binds by sticky id.  
4. Empty / loading / error / needs-judgment remain explicit.  
5. Product copy only — no design-lecture in the window.
