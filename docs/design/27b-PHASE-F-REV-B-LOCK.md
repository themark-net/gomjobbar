# Phase F Design rev b LOCK (2026-09-18)

Fold into implement against issue #7 / handoff 27.

## Acceptance (must PASS in tests)

Identify ask prompt: `Work authorization / visa?`
Only sticky in store (paraphrase, different fingerprint): `Are you authorized to work remotely…`
→ Result: **near candidates** (or reachable Pick), **NOT** silent auto-fill / map=reuse without Pick.
→ Explicit **Pick** binds `sticky:{id}` (drafted, map=reuse).
→ Fuzzy Expansion stays PARK (no silent Jaccard auto-bind).

## GUI

Fit+Tailor near strip must show the same candidates the library API emits (`map_candidates`).
UI-only dogfood prove = Tester after tip green.
