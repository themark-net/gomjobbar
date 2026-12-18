# Autonomous decisions: 2026-10-21 (PR #36 fix round 3)

`choice | alternatives | why`

- guard matches on text with quotes, '+', commas, brackets, backslashes and whitespace removed | allow a longer separator run | catches joins of any length without widening matches across ordinary punctuation; 0 false positives over all tracked files
- the guard file gets only the raw check | exclude it entirely / scan it fully | it is the one sanctioned place that joins the fragments in code; a literal there would still be caught
- `gomjobbar/ats.py` em dash literal became the `"\u2014"` escape | leave it / change the split character | the character must go from PR-added lines, and behaviour must stay identical
- em dash in the `docs/TODO.md` table cell became `n/a` | `-` | reads as "none" in that column
- `docs/DECISIONS.md:618` old spelling left | rename it | already on main and a deliberate Dune reference (PM call)
- CHANGELOG review line keeps the review feature and drops only the research claim | delete the whole line | the line also lists `review`, which ships; deleting it would under-report the PR
- S1 guard also refuses non-loopback DNS (getaddrinfo) | patch connect only | a requests-based crawl must not even resolve the company host in tests
