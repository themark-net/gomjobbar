# Module: gomjobbar.importers

**Architecture layer:** Integrations (raw capture / journal seed)  
**Code:** `gomjobbar/importers.py`  
**Related ADR / Decisions:** 0002, 0007, 0009

## Operator

### What it does

Loads professional history from LinkedIn JSON exports, PDF/DOCX resumes, plain text/Markdown, or career-ops `cv.md` (+ optional profile.yml) into a journal-shaped dict. Always keeps substantial raw text for later refinement.

### How to run

```bash
# documents extra for PDF/DOCX/YAML
uv pip install -e '.[documents]'

uv run gomjobbar import <user> --file path/to/export.json --format linkedin
uv run gomjobbar import <user> --file resume.pdf --format pdf
uv run gomjobbar import <user> --file ../career-ops/cv.md --format career-ops
uv run gomjobbar import <user> --file resume.md --merge   # merge into existing journal
```

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| Missing pypdf/python-docx/yaml | extras not installed | `pip/uv install -e '.[documents]'` |
| Sparse experiences from PDF | Heuristic section split limits | Prefer LinkedIn/career-ops md; keep raw_text; distill later |
| Wrong title/company on roles | nonstandard formatting | Prefer `**Title**` then `*Company* \| location \| dates` (career-ops style); raw_text still stored |
| Overwrote journal | forgot `--merge` | Re-import from source; restore DB backup if any |

## Configuration / variables

| Name | Where | Purpose |
|------|-------|---------|
| Optional deps | `pyproject.toml` `[documents]` | pypdf, python-docx, pyyaml |
| `CAREER_OPS_PATH` | CONFIG | Used when resolving career-ops profile next to cv.md |

No dedicated importer env vars beyond format detection and paths passed on CLI.

## Agent

### Entry points

- `load_journal_from(source, format="auto")` — public
- `_parse_linkedin_export`, `_parse_pdf_resume`, `_parse_docx_resume`, `_parse_text_resume`, `_parse_career_ops_sources`
- `GomJobbar.import_journal` wraps load + optional merge + DB write

### Data shapes

Output dict roughly aligns with `JournalData`: `name`, `skills`, `experiences`, `education`, `raw_text` / `raw_source`, optional `raw_linkedin`.

### Callers / callees

CLI `import` → `GomJobbar.import_journal` → `load_journal_from`.

### Invariants

- Graceful optional deps with clear install hints (0009).
- Prefer raw preservation over perfect structure.
- career-ops paths are **read-only**.

### Extension points

- Optional LLM “smart parse” flag (OQ-0005)
- More LinkedIn export layouts

### Do not

- Require heavy document deps in core install
- Mutate career-ops files during import
