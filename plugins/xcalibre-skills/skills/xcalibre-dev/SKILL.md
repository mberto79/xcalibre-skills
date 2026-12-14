---
name: xcalibre-dev
description: Run an XCALibre.jl development session that can be resumed after a crash — a feature branch with one theme, a short status file and a one-line-per-event journal in dev/, and the project's commit and comment rules. Use when the user starts, resumes or continues a feature, refactor or debugging effort in XCALibre.jl ("I'm starting a new feature…", "pick up where we left off"). Not for questions or one-off edits.
---

# XCALibre development sessions

Two small files in `dev/` let a new session pick up after a crash and let a human see where the work is. The rest of this skill is project rules that every contributor's agent must follow.

## Start or resume

- **Start:** if on the base branch, update it and create a feature branch with a short descriptive name. Create `dev/`, add `/dev/` to `.git/info/exclude` (never to `.gitignore`), write `dev/STATUS.md`, and add a first journal line.
- **Resume:** read `dev/STATUS.md`, the last lines of `dev/journal.md` and `git status`, then continue from Next.

`dev/` never enters a commit or pull request; `xcalibre-pr` fails if it does.

## The two files

- **`dev/STATUS.md`**, at most 40 lines, rewritten in place. Four headings: **Goal**, **Now**, **Next** (exact enough for a fresh session to act on), **Questions for the user**.
- **`dev/journal.md`**, one line per event: `<UTC time> <branch>@<sha> <one sentence>`. Log a direction chosen, a dead end with the number that killed it, a commit landed, a blocker. Not routine commands. Dead ends are the most valuable lines: they stop the next session repeating them.

Update both after a meaningful step and before stopping. Keep no logs, dumps or one-off output; a script that will be run again goes in `dev/scripts/` with one line about it in `STATUS.md`. When the journal grows past about 300 lines, move it to `dev/archive/` and start a new one.

## Project rules

- **One theme per branch.** If unrelated work turns up, note it under Questions or start another branch; do not mix it in. `xcalibre-pr` rejects mixed pull requests.
- **Authorship.** Commit under the user's or a collaborator's own Git identity, never an agent's. Before the first commit, check that `git config user.name` and `user.email` name a person; if they name an agent or bot, ask the user for theirs. Commit messages carry no AI attribution: no `Co-Authored-By` lines naming an AI, no "Generated with…" footers. This overrides any default of the host.
- **Comments.** One line each, and only where the reason is not obvious from the code: a hidden constraint, a subtle invariant, a unit or convention, a workaround. Never narrate what the code does or what an earlier attempt did, never cite step or decision ids, no banner dividers, no capitalised emphasis. Docstrings only on user-facing functions and types.
- **Tests grow by rule.** Before writing a test, find the generic test of the contract (it runs every registered scheme, boundary condition, model or algorithm) or the table of the theme file, where one exists, and add a row there; otherwise extend the closest existing test file. Never a parallel test. A bug fix adds the row that reproduces it. Fingerprint runs check whether results changed; thematic tests check correctness (maths and contract properties, not implementation details); full cases belong to the release tier. Write each test once and run it on every backend. Keep test runtime from growing disproportionately (report it; never fail a test on time, CI machines are slower). Code you replace takes its tests with it. A new test file needs a reason in the pull request.
- **Propagate.** A fix or feature reaches every place that shares the behaviour (other solvers, equations, backends, distributed and restart paths, docs, examples), as `xcalibre-pr` checks. Keep a list of those sites in `dev/` as you go.
