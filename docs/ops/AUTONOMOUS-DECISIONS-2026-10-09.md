# Autonomous decisions — 2026-10-09 (`build/gom-1009`)

choice | alternatives | why

Home selected user is `at.session_state["gj_user_key"] == "sim"`, and the rendered title comes from `pick_latest_lead` on the seeded journal | Assert the substring `sim` in Home markdown, or click Admin to read the user-key field | Home does not paint the user key (Admin does). `sim` is a substring of "simulation" in the sim posting, so a text search would pass for the wrong reason. Session state is what `pick_operator_user` writes. Returning `default` unconditionally fails this test.

Include `tests/test_cli_entry.py::test_console_script_help_beside_interpreter`, located with `shutil.which("gomjobbar", path=dirname(sys.executable))` and no `realpath` | Skip the console script and log it as a PATH artifact | `.venv-ci/bin/gomjobbar --help` exited 0 here. `which` next to the unresolved venv `sys.executable` finds that script. `realpath` follows the symlink to the uv base Python and misses it. `./scripts/ci-local.sh` activates `.venv-ci`.

Home smoke `chdir`s to `tmp_path` before `AppTest.run` | Let auto-run write `artifacts/ui-handoff/` in the repo | Home writes consumables relative to cwd. The temp dir keeps this worktree clean.

One Home test, not two | Split "title rendered" and "user is sim" | Both fail together when the selected user is `default`. One AppTest boot is the sociable check.

`AppTest.run(timeout=60)` | Streamlit's default 3s | A probe of this Home auto-run finished in about 0.1s. 3s is a tight cap if the offline tailor slows down. 60s is the hang cap.

Assert the visible text contains `offline stub` | Assert only `not at.exception` | Home auto-runs tailor. The stub line is the operate-or-FAIL proof that the run stayed offline.

No edit to `AGENTS.md`, `docs/modules/cli.md`, or anything under `gomjobbar/` | Update the CLI module doc because a help test was added | No new verb and no product change. `--help` text is unchanged.

Left the T-0049 task row in `docs/PENDING-HANDOFF.md` and added one line that TODO already marks it done | Delete the P0 row, or re-open T-0049 | The row is the freeze anchor (scrapers, JobSpy, T-0025/T-0027/T-0028). TODO on `00faa55` already says done. This slice does not declare a new dogfood pass.

Closed-PR table keeps #34 as merged history, not in the open table | Leave #34 in the open table with a merged note | The open table must list only draft #33. The DoD grep treats `| [#34](...) | `bot/reconcile` as a present-tense open claim.

Two small PRs instead of an orchestrator run | orchestrator run; hold | backlog <5 qualifying items, run overhead not worth it

Worktree at ~/DEVELOP/jobbar-master/tmp/gom-1009 (umbrella tmp/) | current/tmp/gom-1009 inside the owner's checkout | current/ is the owner's dirty tree; the umbrella tmp/ is where earlier org worktrees already live

Leave Build's .project-map/ artifact uncommitted | commit it; add to .gitignore | tool scratch, not product; a .gitignore change is out of scope for this PR
