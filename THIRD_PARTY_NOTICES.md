# Third-party notices

Gom Jobbar ports selected ideas and text from [ai-job-search](https://github.com/MadsLorentzen/ai-job-search) by Mads Lorentzen. Upstream commit: `0f6480d`. License: MIT. Copyright (c) 2026 Mads Lorentzen.

The port is operator-directed (Decision 0025, 2026-10-19). Nothing in that port submits an application, sends mail, or clicks apply (Decision 0006).

## What was ported

| Upstream path | Our path | Notes |
|---------------|----------|-------|
| `.claude/skills/job-application-assistant/07-interview-prep.md` | `docs/third_party/ai-job-search/07-interview-prep.md` | Verbatim body. Attribution header added. Not wired into the product. |
| `.claude/commands/interview.md` | `docs/third_party/ai-job-search/interview.md` | Verbatim body (mock-interview command). Attribution header added. Not wired. |
| `.claude/skills/job-application-assistant/07-interview-prep.md` (STAR Format section) | `docs/third_party/ai-job-search/star-protocol.md` | Section extracted. Not a separate upstream file. Not wired. |
| `tools/verify_pdf.py` | `gomjobbar/pdf_render.py` (`verify_pages`) | Idea ported: page count must match or the check fails. Rendering is fpdf2, not LaTeX. |
| `.claude/commands/apply.md` (Step 3) | `gomjobbar/review.py` | Edit shape `{file, old_string, new_string, reason}` plus narrative notes. Fresh context. No submit step. |
| `tools/robots_check.py` | not adopted | Decision 0025 does not authorise a company-site fetch, so this PR does not call robots.txt. |
| `.agents/skills/linkedin-search/` (`url-reference.md`, `cli/src/helpers.ts`) | `gomjobbar/portals.py` | Guest search URL, `f_WT=2`, card split on `urn:li:jobPosting`. No login. |
| `.agents/skills/freehire-search/` (`url-reference.md`, `cli/src/helpers.ts`) | `gomjobbar/portals.py` | `GET /api/v1/agent/jobs/search` envelope `{data, meta, error}`. |
| `tools/job_key.py` | `gomjobbar/portals.py` (`lead_keys`) | Idea ported: identity is the portal id, otherwise a normalized URL. |
| `tools/rank_state.py` | `gomjobbar/rank.py` | Idea ported: skip a lead already scored when its job key and text are unchanged. No sweep, no apply. |

Later ajs-port commits append rows when code is ported (PDF verify, robots check, job key, rank state, LinkedIn guest search, freehire search).

## MIT License

```
MIT License

Copyright (c) 2026 Mads Lorentzen

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
