# Niche Remote Job Platforms Sourcing & Outreach Strategy

> **Status (2026-09-25):** Not shipped. T-0024 was redirected to browser field memory (Decision 0023). This memo is still only a strategy note. Product of record: [ARCHITECTURE.md](ARCHITECTURE.md), [TODO.md](TODO.md).

**Date:** 2026-07-18  
**Source:** X post https://x.com/i/status/2078333992986943765 (and embedded image list of ~30 platforms)  
**Context:** gom-jobbar HITL intelligence engine (DSPy + Grok-4/Ollama, Experience Journal, importers, Gom-Jabbar Fit Score, tailored resume generation, never auto-submit).  
**Owner:** Project owner.

## Executive Summary

General platforms (LinkedIn, Indeed, Upwork) are saturated. The post author spent 6 years applying for 1 interview. A friend spent 2 hours on niche platforms and landed 4 remote offers "instantly." The difference: lower competition, higher signal roles, employers who post on specialized boards because they seek targeted candidates rather than volume.

**gomjobbar (formerly gomjobbar) must evolve its sourcing layer** from broad "any job URL or LinkedIn import" to **prioritized niche board discovery + platform-aware scoring + direct outreach generation**. This is not incremental scraping; it is a strategic pivot to where the actual hires are happening in 2026 for technical, remote, and specialized roles.

The handwritten image list (transcribed below with domains) plus post text gives a ready-to-use seed catalog of 30 platforms. Many support remote filters explicitly. Integration leverages existing architecture: importers.py extension point, models.py for JobPosting metadata, intelligence.py DSPy modules for fit + synthesis, cli.py/Streamlit for UX, job_control.py for budgets, and Experience Journal for longitudinal ROI tracking per platform.

**Key insight for your profile:** Deep production infrastructure experience, hands-on fabrication, and self-hosted privacy tooling are strong differentiators on smaller niche teams that value agency and systems thinking over pure algorithmic interview performance. Niche boards surface exactly those teams.

## Transcribed Platform List (from post image + text, cleaned & deduplicated)

1. PowerToFly (powertofly.com) — Diversity-focused, strong remote tech roles for women/underrepresented.
2. Remote Woman (remotewoman.com) — Similar, women in remote tech.
3. RemoteHub (remotehub.io) — Remote job aggregator/board.
4. Remote Work Hub (remoteworkhub.com) — Remote listings hub.
5. Remote Jobs Club (remotejobsclub.com) — Community/remote jobs.
6. CloudPeeps (cloudpeeps.com) — Creative/freelance remote (Cloud + Peeps).
7. WordPress Jobs (jobs.wordpress.net) — WP ecosystem roles.
8. Simply Communicate Jobs (simplycommunicate.com) — Comms/internal comms focused?
9. Jobmote (jobmote.io) — Remote/mote jobs board.
10. Remotive (remotive.io) — One of the stronger, well-known remote-only boards.
11. Virtual Assistant Jobs (virtualassistantjobs.com) — VA/remote admin roles.
12. Outsourcing Jobs / outsourcingjobs.ph — VA/outsourcing focused (PH domain suggests BPO/remote support).
13. RemoteBaba (remotebaba.com) — Remote jobs aggregator.
14. Idealist (idealist.org) — Non-profit/impact; **use remote filter** explicitly.
15. RemoteJobr (remotejobr.com) — Remote jobr board.
16. Jobscribe (jobscribe.com) — Job scraping/niche listings?
17. Remote Hunt (remotehunt.com) — Remote hunt/curated.
18. Outsourcing Insight (outsourcinginsight.com) — Outsourcing/remote work insights + jobs.
19. GoRemote (goremote.io) — Go remote board.
20. Dynamite Jobs (dynamitejobs.com) — Premium/curated remote tech & knowledge work; higher bar, better roles.
21. The Muse (themuse.com) — **Use the "Remote" filter**; company profiles + jobs.
22. Awesome Jobs (awesomejobs.io) — Curated awesome/remote tech.
23. TechJobs (techjobs.com) — Broad tech, filter remote.
24. Laravel Jobs (jobs.laravel.io) — PHP/Laravel ecosystem.
25. Jobs in Pods (jobsinpods.com) — Podcasting/media/remote?
26. Ruby now Jobs (jobs.rubynow.com) — Ruby/Rails focused.
27. Remoters (remoters.net) — Remote workers community/board.
28. Outsourcely (outsourcely.com) — Freelance/remote outsourcing marketplace.
29. Crossover (crossover.com) — High-paying remote tech/ exec roles (screening heavy).
30. Cloudstaff (cloudstaff.com) — Remote staffing / BPO style.

**Notes on list:** Some overlap/duplication in original (Remote Jobr listed twice). Domains resolved from image handwriting + standard knowledge; verify current URLs and activity. Several explicitly call out "use remote filter." Image had slight 2024 text but content timeless for 2026 reality.

## Strategic Principles (Aggressive Prioritization)

### 1. Deprioritize Saturated General Platforms
LinkedIn/Indeed/Upwork produce noise: AI-generated applications flood ATS, response rates near zero for non-senior or non-FAANG profiles. Your time (and gom-jabbar tokens) is better spent where employers deliberately choose niche channels because they want serious, pre-filtered candidates.

**gom-jabbar action:** In importers and intake, tag general sources with lower base priority. Add config flag `PREFER_NICHE_BOARDS=true` (default on for your profile). Discovery commands can still ingest any URL but surface niche ones first.

### 2. Tier the Platforms for Your Use Case (DevOps/Infra/Remote Technical + Possible PR/Entrepreneur Pivot)

- **Tier S (Strategic — immediate focus, 5-7 boards):** Remotive, Dynamite Jobs, RemoteHub, Remote Hunt, GoRemote, RemoteJobr, TechJobs. High remote volume, infra/sysadmin/DevOps friendly, reasonable competition.
- **Tier A (High alignment — tech ecosystems you touch):** WordPress Jobs, Laravel Jobs, Ruby now Jobs, Jobs in Pods, Awesome Jobs. If role involves Linux/automation/scripting, these communities value practical builders.
- **Tier B (Diversity/Impact/VA — secondary or for breadth):** PowerToFly, Remote Woman, Idealist (remote filter), Virtual Assistant Jobs, Outsourcely. Useful if exploring non-pure-tech or impact roles; Idealist suits public-sector-adjacent roles.
- **Tier C (VA/Outsourcing/Staffing — monitor volume):** Outsourcing Jobs.ph, RemoteBaba, Jobmote, Jobscribe, Outsourcing Insight, Remoters, Cloudstaff, Crossover. Lower priority unless actively seeking contract/VA-style or high-comp remote (Crossover screens hard).
- **Tier D (Creative/Freelance adjacent):** CloudPeeps, Simply Communicate Jobs.

**Implementation:** Add `platform_tier` and `category_tags` to JobPosting model. In `assess_job_fit` DSPy (intelligence.py), introduce optional `platform_context` that boosts score for Tier S/A on infra-heavy roles. Weight = tier_weight * role_match + niche_specific_bonus (e.g., +8 for Dynamite if role mentions remote infra).

### 3. Build Once, Scrape Responsibly (importers.py Extension)

Do not write 30 custom scrapers immediately. Pattern:

1. Seed `data/niche_job_boards.json` (or Python list in new `gomjobbar/niche_sources.py`) with the 30 entries above + metadata: base_url, jobs_path or rss_url (many have /remote or filters), known_selectors or "generic_listing", rate_limit_seconds, robots_txt_policy, last_polled, success_rate (from your journal later).
2. Generic Playwright or trafilatura + requests fallback scraper in importers (reuse patterns from existing LinkedIn/PDF importers). Cache raw HTML or extracted listings by canonical job URL hash.
3. Dedup at intake level (already strong via Catchbox-style Message-ID or job URL).
4. Start with  Tier S boards that have stable listing pages or RSS. Add one-by-one as ROI data accumulates in journal.

**Playwright note:** Memory mentions Playwright plans; add `[scraping]` extra to pyproject.toml when ready. Stealth mode, residential proxy rotation only if volume justifies (personal use rarely needs).

**Alternative low-friction start:** Many boards support email alerts or have public RSS. gom-jabbar Catchbox (GMX IMAP) can ingest job alert emails, then distill via existing pipeline. Higher signal than scrape for some.

### 4. Platform-Aware Intelligence & Tailoring (Core Value Add)

Current `assess_job_fit` and `synthesize_for_job` are strong but source-agnostic. Enhance:

- Store `source_platform`, `source_url`, `source_tier`, `discovered_at` on every JobPosting.
- In DSPy signatures (intelligence.py): pass platform metadata so few-shot examples or instructions can say "This role came from Dynamite Jobs — emphasize shipped production systems and resilience under ambiguity."
- `generate_tailored_application` / `tailor` CLI already produces resume MD + synthesis + tracker TSV. Extend to also emit `outreach_message_variants.md` (3 tones: direct technical, story-of-resilience, concise proof-of-work).

**Your unique hooks (use relentlessly):**
- Production scale infra wins: a concrete migration or reliability result from your own journal, with the scale and the outcome stated.
- Cross-domain execution: projects outside the day job, such as real-estate deal research, show systems thinking and follow-through.
- Tangible proof-of-work outside day job: Custom 3D-printed + nickel-electroplated swords/daggers (domains secured, conductive paint/electroplating process shipped). Shows fabrication, iteration, and product mindset.
- Privacy & self-hosting edge: GrapheneOS daily driver, Molly, local Ollama/Qwen agents, Tailscale/wg-easy, IPFS provenance — relevant for any role touching security/compliance or remote infra.

These beat generic "improved uptime 20%" bullets on niche boards where decision makers read the actual text.

### 5. Direct Outreach Layer (The Post's Real Lesson)

"Don’t just apply—optimize your profile, build proof of work, and reach out directly."

gom-jabbar should generate the outreach artifacts, not send them (human-in-the-loop Decision 0006).

New flow:
1. Job scored high on niche board.
2. `tailor` produces package + 3 outreach variants (email subject/body, platform message, LinkedIn note if profile public).
3. User reviews, edits, sends manually or via personal SMTP/GMX (Catchbox already has creds).
4. Log in journal: platform, outreach_date, variant_used, response (none / reply / interview).
5. Later: DSPy could propose prompt improvements from successful variants (optional, after data accumulates).

**Outreach research helper (future stub):** Given job post company name, use importers or simple web_search fallback to surface founder/hiring manager names, then generate personalized opener referencing their recent post/talk or company tech stack.

### 6. Measurement That Actually Drives Decisions

Experience Journal (db.py + models) already tracks applications. Extend schema minimally:
- `applications.platform` (text or enum from the 30)
- `applications.response_days` (or stages: applied → replied → interview → offer)
- `applications.outreach_used` (bool)
- Aggregate views: Streamlit page or CLI `journal stats --by-platform` showing applications, response_rate, interview_rate, tokens_spent per platform.

After 20-30 applications across boards, prune bottom quartile. Double down on top performers (likely Remotive + Dynamite + 1-2 tech-specific).

### 7. Risks, Constraints, and Ruthless Prioritization

- **Scraping ToS / blocks:** Small boards often tolerate polite personal scraping better than LinkedIn. Still: exponential backoff, respect crawl-delay, cache aggressively, never more than 1 poll/hour per board initially. If blocked, fall back to manual URL paste + `--job-url` (already supported).
- **Volume vs Quality:** Niche boards have fewer postings. This is feature, not bug. 5 high-fit applications with tailored outreach > 50 spray-and-pray.
- **Your constraints:** Keep personal constraints (location, schedule, pay targets) in your private data folder and out of this repository.
- **No auto-apply ever:** Remains strict. Outreach is human review + manual send.
- **Token budget:** Niche lower volume helps. Use job_control.py budgets + smoke tests.
- **Legal/ethics:** Personal use only. If you productize gom-jabbar later (e.g., for PR LLC clients), separate concerns and get counsel on automation.

## Implementation Plan (Tied to Existing Architecture)

**Immediate (this commit):**
- Add this strategy doc.
- Update TODO.md with T-0024.
- Update README.md documentation section.
- Seed `data/niche_job_boards.json` (or inline in new module) with the 30 platforms + tier metadata. (Stub for now; full file can follow.)

**Short-term (P2):**
- Extend `gomjobbar/models.py` JobPosting with source_platform, platform_tier, source_metadata JSON.
- Add basic platform list loader and generic listing parser stub in `importers.py` (or `niche_sources.py` new file).
- Minor DSPy signature tweak or post-processing in `intelligence.py` to incorporate platform tier into fit score or synthesis instructions.
- `tailor` command grows optional `--generate-outreach` flag emitting variants.md.

**Medium-term (P3 or new ADR):**
- Full Playwright generic + per-board overrides for top 5 Tier S boards.
- Streamlit analytics tab: platform ROI table + charts.
- Journal enrichment: backfill platform on historical entries where URL known.
- Decision record (ADR) for "source-aware scoring and outreach generation layer" if complexity warrants.

**Out of scope (per existing Decisions):** Auto-submit or mass DMs. We stay human-in-the-loop and evidence-based.

## Why This Will Move the Needle for You

The post proves the channel shift works. Your profile + gom-jabbar's rigorous DSPy assessment + tailored artifacts + generated outreach = asymmetric advantage on boards where 10-50 serious applicants compete instead of 500+ generic ones. You already operate at high agency. The tool should amplify exactly that signal.

Start with Tier S boards this week: paste a few job URLs, run `tailor`, review outreach variants, send 3-5 personalized messages. Log everything. Iterate.

**Next action for operator:** After this lands, run local CI, then `uv run gomjobbar --help` to see current commands, then begin extending importers with the platform seed data.

## References & Artifacts

- X post & image: https://x.com/i/status/2078333992986943765
- Current modules: `gomjobbar/importers.py` (extension point), `intelligence.py` (DSPy fit/synthesis), `models.py`, `cli.py`, `db.py` (journal), `job_control.py`
- Docs: ARCHITECTURE.md, DECISIONS.md (esp. human-in-loop, career-ops interop), TODO.md
- User's external proof: personal site, GitHub profile (gom-jabbar itself, sysadmin-tools, atg-framework, personal-execution-tracker), real-estate analysis notes.

This strategy is precise, actionable, and aligned with gom-jabbar's philosophy of rigorous evaluation over volume. Execute it and the 6-years-for-1-interview outcome becomes statistically unlikely.