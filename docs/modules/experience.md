# Experience documents

Optional experience-graph fields on the Experience Journal (Decision 0032). Persistence is still raw JSON (Decision 0002). Skill evidence still lives on the skill record (D-0004).

The three vectors are:

- Skills: reusable capabilities, with optional layer, depths and years, scope, integration role, adjacency, evidence, and visibility.
- Projects: bounded bodies of work that point at skills, contexts, and experiences.
- Contexts: environments or constraints (air-gapped, bare metal, a lab).

Closed lists live in `gomjobbar/experience_schema.py`. Existing journals without these fields still load through `JournalData.from_dict`.

## Cover-letter story (optional)

Experiences and projects may carry three optional strings: `situation`, `action`, and `outcome`. Experiences may also carry `visibility` (`public`, `resume`, `journal`, or `private`), the same closed list skills and projects already use. Empty strings mean that part was not recorded.

The offline cover letter uses a story only when all three strings are present and visibility is `resume`, `public`, or unset. `journal` and `private` stay out of the letter. A missing outcome is named as a question. The letter does not invent one, and it does not paste achievement bullets. Metrics stay on the resume unless the stored outcome already states that number.

The same visibility rule covers every draft, not only the letter (Decision 0034). `journal` and `private` experiences and projects stay stored on the journal. They are left out of the tailored resume, fact sheet, ATS evidence, synthesis `matched_roles` and `draft_roles`, review evidence, ask drafts, and any tailor or review model call. Unset and empty visibility stay visible, so a journal with no visibility fields still drafts. A matching project with no visibility field is a `## Projects` section in `tailored_resume.md`, and its name, summary, and story text can appear in `fact_sheet.md`. Surrounding space and letter case do not matter (` Public ` is public). A non-string visibility is hidden when drafting. `journal --set`, `journal --merge`, and `experience load` fold a known value to lowercase and refuse an unknown or non-string value without writing. Hidden roles are dropped before the six-role cap, so a private role cannot crowd out a visible one. The restricted-input scan still reads every matching hidden role and project, so a private record that contains a restricted term blocks the draft and no model is called.

`JournalData` keeps these fields because they are declared on `Experience` and `Project`. Pydantic's default is `extra="ignore"` (unlike `JobPosting`, which sets `extra="allow"`), so an undeclared key on an experience is still dropped on `from_dict` / `to_dict`. Raw journal JSON keeps whatever was stored until something rewrites the blob through `JournalData`. No new top-level key was added. `gomjobbar.experience/v1` stays a closed top-level set. Old documents still validate.

```bash
gomjobbar experience validate PATH/to/document.json
```

The command checks the schema and runs the frozen privacy scan. It does not write the journal and does not submit. The capture skill is `skills/experience-capture/`. Personal data does not belong in this repository.

## Structured references (optional)

A `references` list can sit at the top level of the document, or on any skill, project, or experience. Each entry is an object:

| Field | Required | Meaning |
| --- | --- | --- |
| `type` | yes | One of `pr`, `repo`, `readme`, `release`, `doc`, `url` |
| `title` | yes | Short name of the reference |
| `url` | yes | `http` or `https` URL |
| `handle` | no | Author handle the reference is under, for example when it differs from the usual account |
| `version` | no | Release or version the reference belongs to |
| `summary` | no | What the reference shows |
| `date` | no | Date of the reference |

Unknown keys are errors. `evidence` stays as it was; `references` is the place for links that explain the work further (pull requests, repositories, READMEs, release notes, docs). Documents without `references` still validate.
