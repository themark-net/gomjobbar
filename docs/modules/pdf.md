# Module: gomjobbar.pdf_render

**Architecture layer:** artifacts (local files)  
**Code:** `gomjobbar/pdf_render.py`  
**Related:** Decision 0025 (local PDF render + verify), Decision 0006 (never submit), Decision 0005 / 0014 (career-ops still owns its own PDFs and the tracker). Page-count check ported from Mads Lorentzen `tools/verify_pdf.py` (ai-job-search, MIT, commit `0f6480d`).

## Operator

### What it does

Renders `tailored_resume.md` and `cover_letter.md` to PDF and checks the page count. If the CV is longer than the target, it tightens the layout once (font 10.5pt down to 9.5pt, margins down to 12mm) and then removes the lowest-relevance bullet, up to 8 passes. Relevance is ATS keyword hits against the job (required terms weigh more than preferred) plus a small recency bonus. It never cuts a role header, the contact block, or the last bullet of a role. If the draft is still short after one looser layout, the status is `REVIEW` and no text is invented. Nothing is submitted.

```bash
uv pip install -e '.[documents,pdf]'
uv run gomjobbar pdf <user> --artifacts ./artifacts/job --job '{"title":"...","description":"..."}'
uv run gomjobbar pdf <user> --artifacts ./artifacts/job --job-url https://... --cv-pages 2 --letter-pages 1
```

Writes `cv.pdf`, `cover_letter.pdf`, `pdf_verify.json`, and `ats_text_layer.json` (the ATS text-layer check from `gomjobbar.ats`). A `*.revised.md` file is rendered only when `review.json` says that file's revision is `applied` and `verified`. Otherwise the original is rendered, and a stale revised file is logged and ignored.

`pdf_verify.json` statuses: `PASS` (page count matches), `REVIEW` (still short; a person adds real content), `FAIL` (missing file, missing dependency, or still too long).

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| `FAIL` and the install hint | `fpdf2` or `pypdf` is not installed | `uv pip install -e '.[documents,pdf]'` |
| `FAIL` names `cover_letter.md` or `tailored_resume.md` | The artifacts directory has no draft | Run `tailor --output` (it writes the resume and the letter), or add `cover_letter.md` beside the resume |
| `REVIEW` with a shortfall | The draft is shorter than the target and layout is already loose | Add real experience. Do not pad |
| `FAIL` still over the page count | Eight passes could not cut enough without eating protected lines | Shorten prose yourself, or raise `--cv-pages` / `--letter-pages` |
| Odd characters become `?` | No Unicode TTF was found | Install DejaVu Sans (the usual path is `/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf`) and re-render |
| `pdf_deny: FAIL` names a term and a page | That term is on `eligibility.deny_terms` or `--deny-term`, and pypdf found it in `cv.pdf` or `cover_letter.pdf` | Edit the draft and re-render. `--override` exits 0 and still prints the hit. Nothing was submitted |

## Configuration / variables

| Variable | Default | Effect |
|----------|---------|--------|
| `GOMJOBBAR_CV_PAGES` | `2` | Expected CV pages when `--cv-pages` is omitted |
| `GOMJOBBAR_LETTER_PAGES` | `1` | Expected letter pages when `--letter-pages` is omitted |
| `--cv-pages` / `--letter-pages` | env, then the defaults above | Override for one run |
| Unicode TTF | DejaVu Sans, else Liberation Sans | Used when the file exists. Otherwise Helvetica and a Latin-1 fold |

Optional install extra: `pdf = ["fpdf2>=2.7"]` in `pyproject.toml`. `pypdf` comes from the `documents` extra. CI installs `.[documents,ui,pdf]`.

## Agent

### Entry points

- `render_markdown(markdown, dest, *, font_pt, margin_mm) -> dict`
- `fit_markdown(markdown, dest, *, expected_pages, job, kind) -> dict`
- `verify_pages(pdf, expected) -> dict`: mismatch is `status=FAIL` (the CLI exits 1)
- `render_artifacts(directory, *, job, cv_pages, letter_pages) -> dict`
- `expected_pages(kind, override) -> int`
- CLI: `main_cli(["pdf", user, "--artifacts", dir, ...])`

### Invariants

- No submit, send, or apply path.
- Cut bullets are the lowest relevance score. A required job term adds 20, a preferred term adds 10, then recency. A bullet that contains a required job term, or the only copy of any lexicon term, is not cut. The contact block, role headers, and the last bullet of a role are not cut.
- Originals are not overwritten. The PDF is the fitted rendering.
- A missing renderer dependency is `FAIL` with the install command, never an empty success.
- Career-ops still generates its own PDFs. This module only renders the markdown Gom Jobbar already wrote.

### How this fails

A dependency gap, a missing draft, or a page count that eight passes cannot reach is `FAIL` plus a recovery string. A short draft is `REVIEW` with `shortfall`. The operator adds content or changes the page target.
