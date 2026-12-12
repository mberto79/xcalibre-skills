---
name: xcalibre-close
description: Wrap up a finished XCALibre.jl feature before its pull request — consolidate the dev journal, tidy examples, comments and leftovers, and run the close gate. Use when the user says a feature is done, or asks to wrap up or tidy before merging. Hands off to xcalibre-pr; it does not commit or open the pull request.
---

# Feature close

During development, `xcalibre-dev` keeps a journal so a crashed session can resume. Close is for the next reader, a human with none of that context, so closing is mostly deletion. The test for every line kept: would someone starting fresh next month be worse off without it? If not, git already has it.

Two things are never deleted: the shipped code, and the record of what was tried and failed, which stops the next piece of work repeating a dead end.

Close never commits, pushes or opens the pull request.

`<slug>` = the feature name.

## 1. Preconditions
Working tree clean, no open question in `dev/STATUS.md`, the last full test run green, and `git ls-files dev` prints nothing (else `git rm -r --cached dev`). If any of these is untrue, ask the user before closing. Never close to tidy a red.

## 2. Consolidate the record into `dev/archive/<slug>/`
From `dev/STATUS.md` and `dev/journal.md`, write:

- **`README.md`** (at most 80 lines): what was built, in plain sentences; the layout as built, naming real files; one working API snippet; what it does not do; and the closing SHA.
- **`FAILED.md`** (at most 40 lines): what was measured dead, one line each with the number that killed it, so the idea is recognised if it comes up again.

Then move `journal.md` into `dev/archive/<slug>/` and reset `dev/STATUS.md` for whatever comes next.

## 3. Examples read as examples
A test harness and an example are different things, and during a build the harness wins. Invert it: an example is read by a user who wants to know how to drive the API.
- Each example is a self-contained script read top to bottom (build the input, configure, run, inspect) with the API calls visible, not behind a helper taking a case name.
- Shared machinery that deserves to stay shared (fixture inputs, a report printer, an output writer) goes in one support file, and it must be the boring part. Nothing showing the API's shape lives there.
- Every example runs from the repo root with one documented command and says in two lines what it demonstrates and what it writes.
- A case list the test gate iterates is a test concern: move it under the test tree.

## 4. Purge the comments
The build loop writes comments that argue with a reviewer; a shipped codebase has none.
- **Delete:** every decision, requirement or step id in a comment (the reader cannot resolve them); narration (what a step did, what it used to do, what a previous attempt got wrong); capitalised emphasis; comments arguing the code is correct; comments restating the code; banner dividers.
- **Keep, one line each:** why a non-obvious choice was made, a constraint not visible locally, a unit or convention, a known ceiling and its upgrade path.
- **Docstrings** only on user-facing functions and types: what the function takes, returns and guarantees, not why it was built that way. Every other comment block is at most three lines.

Work largest comment count first, and rewrite by line range off a comment-block dump (`scripts/comment_blocks.py <file> --over 3`) rather than reading whole files. A mechanical sweep for id parentheticals is cheap; read back what it leaves, since stripping an id mid-sentence can leave prose that no longer parses. After each file, confirm only comments moved:
`git diff -U0 -- <file> | grep -E '^[+-]' | grep -vE '^[+-]\s*#|^[+-]{3}'`.

## 5. Delete the generated leftovers
Logs, evidence dumps, replay fixtures, probe output, meshes, screenshots, one-shot scripts whose question is answered. Keep only scripts that will be run again (the gate, a benchmark, a comparison harness), each renamed off any step id, and reusable fixture inputs. Check the ignore rules still cover what the tooling regenerates. Nothing under `dev/` goes into a project commit.

## 6. Gate and hand off
- Run the full test suite once, now, after the clean-up: the clean-up touched comments and examples, so an earlier green does not count.
- Confirm `git status --porcelain` and `git diff --name-only <base>...HEAD` list nothing under `dev/`.
- Read `../xcalibre-pr/SKILL.md`, run its preflight and report every open item. When the checks pass, tell the user to invoke `xcalibre-pr` to commit and open the pull request.

## Close report
Verdict first, then: the test result, what `dev/archive/<slug>/` contains, the counts (files deleted, comment lines removed, examples rewritten), anything deliberately kept that looked deletable, and the preflight result with its open items. No essay.
