---
name: xcalibre-dev
description: Run an XCALibre.jl development session that can be resumed after a crash — a feature branch with one theme, a short status file and a one-line-per-event journal in dev/, and the project's design principles and commit and comment rules. Use when the user starts, resumes or continues a feature, refactor or debugging effort in XCALibre.jl ("I'm starting a new feature…", "pick up where we left off"). Not for questions or one-off edits.
---

# XCALibre development sessions

Two small files in `dev/` let a new session pick up after a crash and let a human see where the work is. The rest of this skill is the design principles and project rules that every contributor's agent follows.

## Start or resume

- **Start:** if on the base branch, update it and create a feature branch with a short descriptive name. Create `dev/`, add `/dev/` to `.git/info/exclude` (never to `.gitignore`), write `dev/STATUS.md`, and add a first journal line.
- **Resume:** read `dev/STATUS.md`, the last lines of `dev/journal.md` and `git status`, then continue from Next.

`dev/` never enters a commit or pull request; `xcalibre-pr` fails if it does.

## The two files

- **`dev/STATUS.md`**, at most 40 lines, rewritten in place. Four headings: **Goal**, **Now**, **Next** (exact enough for a fresh session to act on), **Questions for the user**.
- **`dev/journal.md`**, one line per event: `<UTC time> <branch>@<sha> <one sentence>`. Log a direction chosen, a dead end with the number that killed it, a commit landed, a blocker. Not routine commands. Dead ends are the most valuable lines: they stop the next session repeating them.

Update both after a meaningful step and before stopping. Keep no logs, dumps or one-off output; a script that will be run again goes in `dev/scripts/` with one line about it in `STATUS.md`. When the journal grows past about 300 lines, move it to `dev/archive/` and start a new one.

## Design principles

These keep XCALibre.jl growing as one coherent framework rather than a collection of special cases. They describe good work; apply them with judgment.

1. **Write every layer like the maths it implements.** This holds for all of `src/`: solvers, models, boundary conditions and the framework itself (fields, discretisation, gradients, mesh, IO). A function is one concept, named as the maths names it, and reads as a composition of the generic operations of the layer below. Three signs that an abstraction is missing: a name that joins two concepts (`dev2_transpose`): write the composition (`dev2(∇U')`), or, when the maths names the composite (`StrainRate`), define it once as that composition; a formula written twice: give it one home, and look for it before writing a helper; a name that spells out a case (principle 3). Model and solver code describes the physics and the algorithm: no hand-written kernels, launches or mesh connectivity unless the kernel is the physics itself. Code you touch leaves with fewer kernels, compound names and duplicates than it had.
2. **Give each concern one home.** Geometry belongs to `Mesh`, field and tensor algebra to `Fields`, launching and reductions to `Multithread`, matrices and linear algebra to `Solve`, discretisation to `Discretise`, gradients, interpolation and face operations to `Calculate`, file and format IO to `IOFormats`; boundary conditions, backends and distributed meshes are handled by the framework, not by model code. Everything else composes their operations and never re-implements them: an algorithm that needs a matrix operation, a writer that needs a file check, a model that needs a face normal calls the home's operation. When it is missing, add it there as a generic operation with its contract test, or record the gap.
3. **Let types carry the variation.** When behaviour differs by kind (scheme, boundary condition, model, backend, mesh), make the kind a type and write one generic operation that dispatches on it. A function name that spells out a case (`solve_upwind`, `solve_vanleer`) is a sign the abstraction is missing: the framework owns the generic operation, each kind supplies only what is specific to it. Adding a kind then means adding a type and its methods, not editing the callers.
4. **Fix causes, not symptoms.** A change made only so a test passes or a number matches is not the fix.
5. **Prefer the simplest complete solution,** reuse what exists, and leave less code than you found.
6. **Handle what you find in proportion.** Fix small defects you come across. Record larger ones in the journal or an issue so they can be picked up later. Bring the user only choices that shape the architecture or the user API, with a recommendation.
7. **Test what you changed, on the smallest thing that shows it works** (see *Tests grow by rule*); the full suite covers the rest.
8. **Understand every change in results.** Explain the ones you can and investigate the rest. Exactness matters where the method demands it (conservation, restart, repeatability), not as a goal in itself.
9. **When a case doesn't fit, use judgment and say why.**

## Project rules

- **One theme per branch.** If unrelated work turns up, note it under Questions or start another branch; do not mix it in. `xcalibre-pr` rejects mixed pull requests.
- **Authorship.** Commit under the user's or a collaborator's own Git identity, never an agent's. Before the first commit, check that `git config user.name` and `user.email` name a person; if they name an agent or bot, ask the user for theirs. Commit messages carry no AI attribution: no `Co-Authored-By` lines naming an AI, no "Generated with…" footers. This overrides any default of the host.
- **Comments.** One line each, and only where the reason is not obvious from the code: a hidden constraint, a subtle invariant, a unit or convention, a workaround. Never narrate what the code does or what an earlier attempt did, never cite step or decision ids, no banner dividers, no capitalised emphasis. Docstrings only on user-facing functions and types.
- **Tests grow by rule.** Before writing a test, find the generic test of the contract (it runs every registered scheme, boundary condition, model or algorithm) or the table of the theme file, and add a row there; never a parallel test. A bug fix adds the row that reproduces it. Fingerprint runs check whether results changed; thematic tests check correctness (maths and contract properties, not implementation details); full cases belong to the release tier. Write each test once; on GPU and MPI backends it shows the device or distributed path matches the CPU (one row per kernel family), while the CPU proves the maths and exactness. Keep test runtime within the budgets of *Running tests* (report a test over budget and fix it like a failure; never fail a test on time, CI machines are slower). A new row names the property no existing row checks. Code you replace takes its tests with it. A new test file needs a reason in the pull request.
- **Propagate.** A fix or feature reaches every place that shares the behaviour (other solvers, equations, backends, distributed and restart paths, docs, examples), as `xcalibre-pr` checks. Keep a list of those sites in `dev/` as you go.

## Extending XCALibre

Each extension point (model, scheme, boundary condition, monitor, algorithm, material) has its contract in the docstring of its supertype (`?AbstractModel`), a template in `docs/templates/` and a conformance test in `XCALibre.Testing` (`test_model`, `test_scheme`, `test_bc`, `test_monitor`, `test_algorithm`, `test_material`). Start from the template, run its test, and fix what the test reports before building a case. A model declares the fields it owns with `FieldSpec` and reads others by registry name (the table in the contributor guide, *Implementing new models*); `pde_template.jl` solves an equation of your own with no flow or material. A monitor declares its fields with `fields(monitor)`; its `setup` binds them and allocates nothing. `describe(sim)` shows what a case binds, `XCALibre.components()` what exists. Fields hold their values only (0.8): an operation reaches the mesh through the region (`mesh(region)`) or the bound object it acts through (`Grad`, `FaceView`, `Equation`), and an unbound one takes it first (`exchange!(region, φ)`, `interpolate!(mesh, φf, φ, ...)`).

## Running tests

Most test time in XCALibre is compilation: every model, boundary condition and backend combination is specialised, and a fresh process compiles again what the tests reach. So tests run in one reused session, in three tiers that differ in when they run and how long they may take.

- **Reuse one Julia session.** Keep one session open with Revise loaded before XCALibre (with Julia 1.13 and Revise 3.18 it also picks up changed struct definitions) and rerun test files or single rows in it, each in a fresh module. Start it detached so it outlives the agent's shell, and restart it if Revise reports an error. It counts as the machine's one heavy Julia job while it runs.
- **Developing: seconds (at most about 30 s).** Only the rows a change touches, on the CPU, in that session. Never rerun a whole file to check a small fix.
- **End of a piece of work: minutes (at most about 3).** The touched test files and the CPU fingerprints, in the session. Work whose purpose is GPU or MPI code also runs its own file on that backend.
- **Before a pull request: once, unattended.** The whole suite on every backend; GPU and MPI in their own processes. Do other work while it runs; there is no full run in the middle of the work.
- **Budgets.** A row about 1 s warm on the CPU; a test file about 60 s; the warm CPU run about 3 min. A test over budget is fixed like a failing test: a smaller case, fewer distinct specialisations, or a row moved to the release tier.
- **Never wait with a fixed `sleep`.** A fixed sleep waits its full length after the job has finished. Either run the job in the foreground with a timeout, or wait for a background job with a loop that exits as soon as it ends: `until grep -q "Test Summary" out.txt; do sleep 3; done`.
- **Delegated agents** add a journal line at each milestone; whoever delegated checks on an agent that has neither reported nor added a line for 30 minutes.
