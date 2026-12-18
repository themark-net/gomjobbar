# Portal fixtures

Copied for the Decision 0025 read-only search port. Upstream: [ai-job-search](https://github.com/MadsLorentzen/ai-job-search) commit `0f6480d`, MIT, Copyright (c) 2026 Mads Lorentzen.

| File | Upstream | Edit |
|------|----------|------|
| `linkedin-search-cards.json` | `.agents/skills/linkedin-search/cli/tests/fixtures/search-cards.json` | None. Bytes copied. |
| `linkedin-search-cards.provenance.md` | same directory, `search-cards.provenance.md` | Attribution header added. |
| `freehire-envelope.json` | Shape from `.agents/skills/freehire-search/url-reference.md` and the sample job in `cli/tests/parsing.test.ts` | Written here. Not a live capture. |

Personal use, low volume. These files are test doubles. Tests must not call the live portals unless `GOMJOBBAR_LIVE=1`.
