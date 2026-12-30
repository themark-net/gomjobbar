# Module: gomjobbar.ats

**Architecture layer:** Intelligence (deterministic, no LLM)  
**Code:** `gomjobbar/ats.py`  
**Related:** T-0026, `docs/TOP_GITHUB_JOB_TOOLS_STRATEGY.md` (Resume-Matcher parity)

## Operator

### What it does

Keyword/ATS coverage of a job posting against the Experience Journal. Additive to the Gom-Jabbar 0-100 qualitative score. Never fabricates missing terms. Evidence comes from visible experiences and projects (`resume`, `public`, or unset). Records marked `journal` or `private` are not quoted. A job term that appears only on a hidden record is still listed as missing, without that hidden text.

```bash
uv run gomjobbar ats-audit <user> --job-url https://...
uv run gomjobbar ats-audit <user> --job '{"title":"...","description":"...","requirements":"..."}' --output ./artifacts/job
uv run gomjobbar ats-audit <user> --job '{"title":"...","description":"..."}' --pdf ./artifacts/job/cv.pdf --markdown ./artifacts/job/tailored_resume.md
```

`score` / `tailor` attach the same report as `ats_audit` (and `ats_audit.md` next to tailored resume artifacts).

`ats-audit --pdf` checks the PDF text layer an ATS parser would read (Decision 0025). `gomjobbar pdf` runs the same check and writes `ats_text_layer.json`. Contact (email, phone, name, links) must stay on one line. Section headings from the markdown must appear in that order. A keyword that is in the markdown and missing from the extracted text is `drift`. An empty or image-only text layer is FAIL.

### Failure modes

| Symptom | Likely cause | Recovery |
|---------|--------------|----------|
| ats_score 0, no terms | JD has no lexicon tech terms | Paste full requirements JSON; lexicon is precision-first |
| False miss (you have the skill) | Alias not in lexicon / not in journal text | Add the skill to the journal, or extend `_TERMS` in `ats.py` |
| False hit | Short alias (rare) | File a term/alias fix; do not lower precision with embeddings yet |
| `FAIL` field `email` (or phone, name, links) | The text layer split the contact across lines | Re-render with `gomjobbar pdf`. Keep each contact value on one line |
| `drift` lists a term | The markdown has the word and the PDF text layer does not | Re-render. Do not ship a PDF that dropped a keyword |
| empty / garbled text layer | Image-only PDF, or pypdf and pdftotext both failed | Re-render with `gomjobbar pdf`. Install `.[documents,pdf]` if pypdf is missing |

## Agent

- `audit_job_against_journal(job, journal) -> dict`
- `audit_pdf_text_layer(pdf_path, job, journal, *, expected_contact, markdown="") -> dict`
- `extract_pdf_text(pdf_path) -> (text, method)`: pypdf, then `pdftotext -layout` if the layer is thin
- `contact_from_markdown(markdown, journal=None) -> dict`
- `format_ats_markdown(audit) -> str`
- `format_ats_prompt_suffix(audit) -> str` (appended to DSPy fit_assessment)
- Required terms weight 2× preferred (split on “Nice to have” / “Preferred” markers)
- Do not replace `overall_score`. Do not auto-submit. Do not invent missing keywords in tailored MD.
