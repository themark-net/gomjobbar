# Autonomous decisions: 2026-10-20 (PR #36 fix round 2)

`choice | alternatives | why`

- removed --research from PR #36 | amend Decision 0025 / keep opt-in | 0025 does not authorise company-site research; future option needs a Decision 0025 amendment first
- LinkedIn guest search that parses 0 leads is FAIL | WARN with 0 leads | a PASS with an empty list reads as "no jobs" when the body was an authwall or garbage
- freehire empty `data` list stays PASS | fail that envelope too | an empty list is a parsed search result; LinkedIn's failure is an unparsed body
- javascript LinkedIn href falls back to the https jobs/view URL for that id | drop the card | the card still has a portal id; the non-http href is not stored
- freehire non-http URL drops the row | keep the row with an empty URL | a lead with no http(s) URL is not a lead
- non-string freehire fields are missing | stringify them | a list or dict must not become the title or company text
- a bullet with a required job term, or the only copy of a lexicon term, is not cut | cut by recency only | the ATS check diffs the markdown against the PDF, so cutting the only copy fails the text layer
- rank --fetch allow-list is the LinkedIn guest detail endpoint and freehire API paths under `/api/` | robots.txt then any host | Decision 0025 names those two endpoints
- failed LinkedIn detail stamps the clock | keep the previous stamp | the next GET must still wait the gap
- rank Ollama runs under dspy.context, and the timeout worker copies that context | set the process-wide LM | the score runs on a worker thread; a process-wide configure would leak into other calls
- a heuristic fallback refunds the LLM charge | keep the charge | the call did not return a model score
- revision.verified is a disk re-read | copy of applied | a write that does not contain the edit must not count as verified
- LITELLM_LOCAL_MODEL_COST_MAP=True before a local LM is built | leave the fetch | DSPy otherwise downloads the price map
- added rank --fetch failure stamping (PortalError.requested) | leave rank as Build left it | reviewer R-B2 E2E was on rank; discover-only fix left it reproducing
- CI installs poppler-utils; pdftotext test skips visibly when absent | silent early return | T-B1 asks for a pdftotext test; it must actually run on GHA
