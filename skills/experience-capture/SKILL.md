---
name: gomjobbar-experience-capture
description: Interview a user about work experience, tag it by layer and depth, and write a schema-valid Gom Jobbar experience document after a privacy scan.
---

# Gom Jobbar experience capture

Use this when an agent should help a user capture professional experience into a Gom Jobbar experience JSON document, so later matching can use depth, layer, evidence, and adjacency that a casual resume parser would miss.

This skill writes a local JSON file. It does not submit an application. It does not invent work the user did not state.

## Why this exists

Job postings often treat a missing keyword as a dealbreaker. Real work sits in layers (hardware, storage, filesystem, scheduler, platform, identity, middleware, app, people) and at different depths (used, configured, supported, designed, built, owned end to end). Adjacent experience can show that a gap is surmountable (for example, years of NFS support next to an enterprise NAS ask). The document is the skills database for that matching, not a resume.

## Rules

- Record only what the user said, plus follow-up answers they confirmed. Do not invent years, tools, scale, employers, or evidence.
- If a claim is vague ("I worked on X"), ask whether they used, configured, supported, designed, built, or owned it end to end, and for how many years at each depth.
- Ask for scope or scale only when they can give it (cluster size, node types, environment). Leave it blank if they cannot.
- Ask who they coordinated with when the work crossed teams. Put that in `integration_role`.
- Ask for evidence when they mention a change: a PR, commit, link, or artifact. Empty evidence fields stay empty strings. Do not invent a URL or commit.
- Propose adjacency tags (gap-bridging) as suggestions. Write one only after the user agrees, for example `NFS -> enterprise NAS`.
- Use the closed lists in `gomjobbar/experience_schema.py` for `layers`, `depths`, `visibility`, and evidence `kind`.
- The document must be valid `gomjobbar.experience/v1`. It is journal-shaped: `skills`, optional `projects`, optional `contexts`, and the existing `experiences` / `education` lists.
- Visibility defaults to `journal`. Use `resume` only for facts the user is willing to put on a resume, and `private` for notes that must not be drafted into applications.
- Do not write a certification status, level terms, pay figures, secrets, private keys, tokens, or personal contact details except a name the user wants in the file.
- Spell it Gom Jobbar. Do not use em dashes.

## Flow

1. Interview one cluster of facts at a time (one system, project, or environment).
2. For each named tool or practice, fill layer, depths with years, scope, integration role, and evidence.
3. When a fact might answer a common posting gap, propose an adjacency tag and wait for a yes.
4. Merge the new facts into the existing document. Do not drop earlier facts. Do not rewrite employment dates the user did not change.
5. Write the JSON to a working file, then run:

```bash
gomjobbar experience validate PATH
```

Save only when the command exits 0. If it exits non-zero, fix schema errors or blocked wording (or ask the user) and validate again. Warnings may be shown to the user; they do not block a save the way a blocked term does. Nothing is submitted.

A small fixture with fake data is in `skills/experience-capture/fixtures/example.json`. Use it to check the shape. Do not copy it into a real user's document.

The prompt template is `skills/experience-capture/PROMPT.md`.

## References

When the user points at something that explains the work further (a pull request, repository, README, release notes, doc, or URL), add it to `references` on that skill, project, or experience, or at the top level for document-wide items such as open-source contributions. Each entry needs `type` (pr, repo, readme, release, doc, url), `title`, and `url`. Optional: `handle` (the author handle it is under), `version`, `summary`, `date`. Only record a URL the user gave or that you checked. Validate as above.
