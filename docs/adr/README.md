# Architecture Decision Index

**Canonical store:** all full decision text lives in **[`docs/DECISIONS.md`](../DECISIONS.md)** (Decision 0011).  
Do **not** create parallel `docs/adr/NNNN-*.md` files unless a new decision migrates the store.

**Process:** portable Grok skill `/adr` (user scope: `~/.grok/skills/adr/`).  
**Related:** open questions → [`docs/OPEN_QUESTIONS.md`](../OPEN_QUESTIONS.md); actionable backlog → [`docs/TODO.md`](../TODO.md).

## Index

| ID | Title | Status | Date |
|----|-------|--------|------|
| [0001](../DECISIONS.md#decision-0001-single-file-gom_jobbarpy-module-for-all-phase-0-logic-2026-05-23) | Single-file `gom_jobbar.py` for Phase 0 | Superseded by 0010 | 2026-05-23 |
| [0002](../DECISIONS.md#decision-0002-store-raw-caller-provided-json-payloads-in-the-journal-table-exact-round-trip-2026-05-23) | Raw JSON journal round-trip | Accepted | 2026-05-23 |
| [0003](../DECISIONS.md#decision-0003-heuristic-stub-in-assess_job_fit-for-the-entire-phase-0-2026-05-23) | Heuristic `assess_job_fit` Phase 0 stub | Superseded by 0010 (heuristic = fallback only) | 2026-05-23 |
| [0004](../DECISIONS.md#decision-0004-lazy-lm-configuration--only-materialize-when-a-scoring-path-is-actually-taken-2026-05-23) | Lazy LM configuration | Accepted | 2026-05-23 |
| [0005](../DECISIONS.md#decision-0005-loose-file-level-interoperability-with-sibling-career-ops-rather-than-tight-coupling-2026-05-23) | Loose career-ops interop | Accepted | 2026-05-23 |
| [0006](../DECISIONS.md#decision-0006-never-auto-submit-job-applications-on-the-users-behalf-2026-05-23) | Never auto-submit applications | Accepted (non-negotiable) | 2026-05-23 |
| [0007](../DECISIONS.md#decision-0007-pydantic-models-exist-for-business-logic-and-future-dspy-structured-output-not-for-the-persistence-layer-in-phase-0-2026-05-23) | Pydantic for logic, not DB write path | Accepted | 2026-05-23 |
| — | *(0008 unused / skipped)* | — | — |
| [0009](../DECISIONS.md#decision-0009-importer-design--broad-format-support-with-graceful-optional-deps-and-heuristic--raw-text-strategy-2026-05-23) | Importer design (multi-format, optional deps) | Accepted | 2026-05-23 |
| [0010](../DECISIONS.md#decision-0010-package-refactor-superseding-0001-and-prioritized-path-to-tailored-application-artifacts-2026-06-15) | Package refactor + tailored application artifacts | Accepted | 2026-06-15 |
| [0011](../DECISIONS.md#decision-0011-portable-adr--open-questions--docs-agent-skills-keep-single-file-decisionsmd-2026-07-10) | Portable ADR/OQ/Docs skills; DECISIONS.md canonical | Accepted | 2026-07-10 |
| [0012](../DECISIONS.md#decision-0012-prefer-local-ci-before-github-actions-2026-07-10) | Prefer local CI before GitHub Actions | Accepted | 2026-07-10 |
| [0013](../DECISIONS.md#decision-0013-pipeline-is-the-product-ui-is-the-default-operator-surface-cli-remains-a-first-class-option-2026-09-16) | Pipeline is the product; UI default; CLI first-class | Accepted (places/approve gates → 0022) | 2026-09-16 |
| [0014](../DECISIONS.md#decision-0014-keep-career-ops-as-an-optional-third-party-complement-2026-09-16) | Keep career-ops as optional third-party complement | Accepted | 2026-09-16 |
| [0015](../DECISIONS.md#decision-0015-sticky-application-prompt-answers-live-in-journal-json-keys-2026-09-16) | Sticky application-prompt answers live in journal JSON keys | Accepted | 2026-09-16 |
| [0016](../DECISIONS.md#decision-0016-mailbox--journal-job_leads-are-a-first-class-jobs-source-2026-09-16) | Mailbox / journal `job_leads` are a first-class Jobs source | Accepted | 2026-09-16 |
| [0017](../DECISIONS.md#decision-0017-asksticky-linkage-is-a-stateid-map-miss-path-is-pick--create--continue-warn-2026-09-18) | Ask↔sticky linkage is a state/id map; miss-path is Pick / Create / Continue-warn | Accepted (near auto-reuse amended by 0018) | 2026-09-18 |
| [0018](../DECISIONS.md#decision-0018-near-stickies-are-pick-candidates-jaccard-never-auto-binds-2026-09-18) | Near stickies are Pick candidates; Jaccard never auto-binds | Accepted | 2026-09-18 |
| [0019](../DECISIONS.md#decision-0019-unified-capture-inbox-lives-on-the-journal-catch-reshapes-to-capturehome-2026-09-18) | Unified capture inbox (`capture_items`) is the intake home | Accepted | 2026-09-18 |
| [0020](../DECISIONS.md#decision-0020-fill-packs-live-on-the-journal-ats-schemas-grow-as-pack-modules-2026-09-18) | Fill packs live on the journal; ATS schemas grow as pack modules | Accepted (scraper freeze narrowed in part by 0025) | 2026-09-18 |
| [0021](../DECISIONS.md#decision-0021-phone-is-a-capture-thin-pwa-land-modality-into-the-phase-g-store-2026-09-19) | Phone is a capture-thin PWA land modality into the Phase G store | Accepted | 2026-09-19 |
| [0022](../DECISIONS.md#decision-0022-one-surface-auto-run-ask-only-on-real-failure-2026-09-20) | One-surface auto-run; ask only on real failure | Accepted (scraper freeze narrowed in part by 0025) | 2026-09-20 |
| [0023](../DECISIONS.md#decision-0023-browser-field-memory-not-board-scrapers-2026-09-25) | Browser field memory, not board scrapers | Accepted (scraper freeze narrowed in part by 0025) | 2026-09-25 |
| [0024](../DECISIONS.md#decision-0024-ask-only-for-information-the-journal-does-not-have-2026-09-25) | Ask only for information the journal does not have | Accepted | 2026-09-25 |
| [0025](../DECISIONS.md#decision-0025-operator-directed-ai-job-search-port-2026-10-19) | Operator-directed ai-job-search port | Accepted | 2026-10-19 |
| [0026](../DECISIONS.md#decision-0026-portfolio-site-template-moved-to-its-own-repo-2026-11-20) | Portfolio site template moved to its own repo | Accepted | 2026-11-20 |
| [0027](../DECISIONS.md#decision-0027-fail-closed-on-restricted-drafts-2026-11-24) | Fail closed on restricted drafts | Accepted | 2026-11-24 |
| [0028](../DECISIONS.md#decision-0028-defer-redirect-and-private-address-checks-on-job-fetch-2026-11-24) | Defer redirect and private-address checks on job fetch | Accepted (deferred) | 2026-11-24 |
| [0029](../DECISIONS.md#decision-0029-normalize-draft-scans-and-count-follow-up-days-locally-2026-11-24) | Normalize draft scans and count follow-up days locally | Accepted | 2026-11-24 |
| [0030](../DECISIONS.md#decision-0030-structural-b2-after-rc-3-denylist-kept-only-as-a-backstop-2026-11-24) | Structural B2 after rc-3; denylist kept only as a backstop | Accepted | 2026-11-24 |
| [0031](../DECISIONS.md#decision-0031-freeze-the-privacy-gate-at-rc-10-2026-11-24) | Freeze the privacy gate at rc-10 | Accepted | 2026-11-24 |
| [0032](../DECISIONS.md#decision-0032-experience-graph-is-an-optional-layer-on-the-journal-2026-11-25) | Experience graph is an optional layer on the journal | Accepted | 2026-11-25 |
| [0033](../DECISIONS.md#decision-0033-deterministic-eligibility-gates-before-tailor-and-handoff-2026-12-17) | Deterministic eligibility gates before tailor and handoff | Accepted | 2026-12-17 |
| [0034](../DECISIONS.md#decision-0034-private-means-private-2026-12-30) | Private means private | Accepted | 2026-12-30 |

## How to add a decision

1. Prefer `/adr` (appends to `docs/DECISIONS.md`).
2. Update **this index table** with the new ID, title, status, date.
3. If superseding, update the old row’s Status and the old entry’s body.
