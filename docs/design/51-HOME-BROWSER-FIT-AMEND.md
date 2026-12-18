# Home / browser / fit — pack amend (PR #34)

**Status:** Design amend — AUTHORIZES already-landed chrome for Tester+Reviewer re-gate  
**Not Feature GO.** Feature STAND BY. Squash-merge only on Tester PASS + Reviewer PASS.  
**PR:** https://github.com/themark-net/gomjobbar/pull/34 · branch `bot/reconcile-0925-ui`  
**Tip cited:** `c337521` (`c33752109d58be9afd10499526c703f0692a5a86`)  
**Decisions:** **0022** (Home + Admin auto-run; ask only on real failure), **0023** (browser field memory — fills / pins / tracked apps). Also cite **0006** (never auto-submit), **0024** (ask only for journal gaps — extension).  
**Slice:** Reconcile of 09-25 UI onto origin/main. **Not** ATS-GAP Feature GO. Packs **46–50** stay ATS-only.

---

## Why this amend

Packs **01–45** and README still lock the eight-place Streamlit shell (“do not redesign shell”). Decision **0022** and PR **#34** land a different operator chrome: **one column, two rooms (Home + Admin)**. Without this amend, Reviewer correctly treats that chrome as out of pack. This slice **authorizes that landed chrome** and keeps everything else frozen.

---

## IA (binding)

```
Operator UI (./run.sh → simple.py)
├── Home     — drop / Check mail → auto-run → fit + materials + advisory send-check
└── Admin    — user key, LM/IMAP retest, saved fills list, CLI snippets
```

| Room | Owns | Does not own |
|------|------|--------------|
| **Home** | Land, classify, latest job, score/tailor, fit + matched roles, add-role when none, resume preview, local artifact paths, advisory send-check | User-key quiz, stage nav, Fit/Tailor approve gates, job-picker list, scraper boards |
| **Admin** | Knobs: user key, DB path, fills inventory, Retest LM/IMAP, CLI power path | Daily apply loop |

**Browser companion** (`gomjobbar/browser/`, Decision **0023** / **0024**): sits on the company application page — save/pre-fill fields, skill pins for gaps only, track application. Talks to `capture serve`. **Never submits.** Home does not re-ask about fills.

**Pipeline thesis unchanged:** Capture → Process → Distill/Apply → latest job → Fit → Tailor → local handoff. Home **runs** that sequence; it does not paint eight sidebar places.

---

## North-star journeys

### 1. Home auto-run + advisory resume send-check (0022)

1. Operator opens Home. User is picked (seeded journal / `GOMJOBBAR_USER`) — **never** strand on empty `default` when another journal is ready.
2. Drop a note/file **or** Check mail. Inbound classified: job → lead; experience → journal. No bucket quiz.
3. Sequence runs: process → apply → distill → load **latest** job → tailor → write local consumables.
4. Ask **once** only when posting retrieve fails **and** stored text is too thin → paste posting → Continue.
5. Result shows job label, Fit (when roles match), matched-roles caption, resume excerpt, local paths (“Local files only. You submit.”), and **advisory** send-check (`Sendable (n/m). You still submit.` / `Not sendable yet…`). Never a submit control.

### 2. Browser: save fills, skill pins, tracked apps (0023)

1. On a company form, operator clicks the extension while `capture serve` runs.
2. Exact identity pre-fills; close label may pre-fill as **assumed** (visible). Edit of assumption → new field identity; source untouched. Identical field → update value + versions.
3. Dropdowns / selects store and show **human words**, not opaque Workday-style ids (`opaque_value` / content.js option text).
4. Panel asks only gaps: unknown skill pin, missing description, track job, mark submitted (local stage). Known skills = count, not checklist.
5. Tracked applications leave inbox and keep fill-page memory. **No submit click.**

### 3. Fit score + matched roles + add role when none

1. Fit number is evidence **only** when matching journal roles exist (`matched_roles` / `matched_roles_caption`).
2. Matched roles render **under** the Fit metric.
3. If no role matches: **no Fit metric as evidence** — caption + **Add role** form (title/company) on Home → re-prepare. Do not invent a score from unmatched employers.

### 4. Intake score/tailor; tailor from matching roles/answers

1. Saved / latest posting is what scores and tailors — no second “pick a job” interrogation.
2. Draft context (`draft_sources`) uses **matching roles + saved answers (+ matching skills)** only — not the whole journal dump.
3. Assessment scores only that focused context.

### 5. Dropdown fills use words, not internal ids

Fills commit/read path rejects opaque hex ids; UI and extension prefer option **labels**. FAIL = silently storing an id the operator never saw.

---

## Iron (contextual levers)

- **Never ask what we know** — operator, journal, current/latest job, known skills, saved fills, filed experience.
- Levers stay on **Home** or the **current posting / form page** (extension). Admin for knobs only.
- No “is this ok?” approve gates on Fit/Tailor. No stage sidebar.
- Operate-or-FAIL: mail fail, prepare fail, thin posting, opaque fill — show FAIL + next in place.

---

## SHELL LOCK

### This amend AUTHORIZES (landed on #34 / `c337521`)

- Home + Admin one-column chrome (`gomjobbar/ui/simple.py` + `autorun.py`) per Decision **0022**
- Home auto-run, paste-only-on-thin-posting, advisory send-check
- Browser fills / skill pins / tracked applications per **0023** / **0024** (extension + `field_fills` + Admin fills list)
- Fit from matching roles; matched-roles under score; Add role on Home when none match
- Intake score/tailor of saved posting; tailor draft from matching roles/answers
- Human-readable dropdown fill labels (words, not opaque ids)
- Streamlit remains the **lab/operator host** for this chrome (engine may stay; this is not “Streamlit-as-product expansion” of PR #1 ATS FAIL)

### Remains FROZEN (unchanged by this amend)

- Full **new** shell redesign beyond Home+Admin (no Flutter/FastAPI/TS resurrection; no second app)
- Scraper / JobSpy / niche-board **chrome** (board scrapers stay unbuilt; **0023** is field memory, not scrape)
- ATS-GAP **operator chrome** MERGE-CLEAR still waits on packs **46–50** (engine may stay)
- Auto-submit / Easy Apply (Decision **0006**)
- Payment, Leasegrid / Practice Minder / pfy chrome
- Silent Jaccard bind inside Asks/packs (Decision **0018** — assumption is browser-only)
- Treating eight-place sidebar + approve gates as the product again
- The owner's dirty WIP under `jobbar-master/current` (not in this PR)

**Relationship to 01–45:** Phase C–I store/miss-path/packs/phone-land **contracts** still bind. The **nav metaphor** for daily operate is superseded by **0022** (Home+Admin). Do not revive eight-place chrome as a regression “fix.”

---

## Tests (Trophy)

Prefer E2E / operate-or-FAIL. No tautological unit sprawl.

| Risk | How it fails | Recover |
|------|--------------|---------|
| Home asks user key / stage / approve when journal+job known | Operator quiz on first paint | Assert Home has no key field; Admin only; auto-run loads latest lead |
| Fit shown with zero matched roles | Fake evidence | No Fit metric; Add role form; after append, matched caption + Fit |
| Tailor uses whole journal / unmatched employers | Inflated draft | Draft/assessment inputs ⊆ matching roles+answers |
| Dropdown stores opaque id | Fill shows garbage next time | `opaque_value` / option text path; E2E commit+match shows words |
| Extension or Home submits | Violates 0006 | No submit control; send-check advisory only; mark-submitted = local stage |
| Thin posting with no paste path | Stuck spinner / silent skip | `need_paste` warning + Continue with pasted text |
| Empty `default` preferred over seeded `sim` | First-run FAIL (T-0049) | `pick_operator_user` picks seeded journal |
| Scraper chrome appears on Home | Scope creep | Assert no JobSpy/board controls on Home |

---

## DevBot handoff

**Do not implement product code in this amend.** Docs only.

1. Copy into repo on `bot/reconcile-0925-ui` (#34) **or** a tiny docs-only PR that folds into #34:
   - `docs/design/51-HOME-BROWSER-FIT-AMEND.md` (this file)
   - README index rows (see `README-INDEX-SNIPPET.md`)
2. **Do not** touch the owner's WIP under `~/DEVELOP/jobbar-master/current`.
3. **Do not** merge. After docs land, Design tips Grok Bot the **new tip SHA** for Tester + Reviewer re-gate. Squash-merge **only** on double PASS. Not Feature GO.
4. Optional: mirror into the local `jobbar-master/design/` after merge — not blocking.

**Suggested commit message:**

```
docs(design): amend 51 — authorize Home/browser/fit chrome (0022/0023, PR #34)
```

---

## Ambiguity resolved here

- **One file (51)** not 51–53 — amend is authorize-landed, not a phase redesign.
- **0024** cited as extension iron companion; PM asked 0022/0023 as anchors.
- **Streamlit host OK** for this chrome; **ATS Streamlit FAIL (46–50)** unchanged for keyword-gap product layout.
