---
name: xcalibre-pr
description: Prepare, check and open an XCALibre.jl pull request under the project rules — one theme per PR, a short changelog entry file, tests, docs, self-contained descriptions and authorship. Use when the user asks to open, prepare, check or submit a pull request for XCALibre.jl work.
---

# XCALibre Pull Requests

Prepare a focused, current, tested pull request that follows XCALibre.jl contribution conventions.

When the user asks to open a PR, run the preflight, fix or report what it finds (see **Open items and consent**), and open the pull request through the contributor's account once nothing is left open.

## Checklist

1. From the skill directory, run `python scripts/xcalibre_pr.py preflight --repository <checkout>`, adding `--feature` for new functionality. Supply `--description-file <path>` until an assigned pull-request number lets the description be read from GitHub. When source under `src/` changes, also supply `--propagation-file <path>` (see **Propagation gate**).
2. Confirm the feature branch contains the current base branch and exactly matches its remote tracking branch; resolve any divergence before submission.
3. Confirm no development-journal file (anything under `dev/`) is in the pull request; preflight fails when one is. Untrack it with `git rm -r --cached dev`, keep `/dev/` in `.git/info/exclude` rather than the project's `.gitignore`, and never stage it.
4. Review the reported commits and changed files. Pass the single-theme check only when every change serves one coherent purpose; otherwise split the work into separate branches and pull requests.
5. Check every changed source line against the design principles in [xcalibre-dev](../xcalibre-dev/SKILL.md#design-principles) before submission: every layer written as a composition of generic operations (no compound names, no formula written twice), each concern in its one home, variation carried by types and one generic operation, causes fixed rather than symptoms, the simplest complete solution. Rework what does not follow them; this is a judgment check that preflight cannot make.
6. Use the actual assigned pull-request number for the final description check. `next-number` is only a prediction: GitHub issues and pull requests share a sequence, and concurrent activity can claim that number.
7. Never edit `CHANGELOG.md`. Add one file per pull request, `changelog/unreleased/<branch-name>.md`, with one line per change: `* <category>: text`, where category is `added`, `changed`, `fixed`, `breaking`, `deprecated` or `removed`. Keep each item to at most two sentences and 30 words: the changelog is a ledger of changes, not documentation, and the pull-request description carries the details. The release script adds the `[#<number>](@ref)` link. Preflight fails on an edited `CHANGELOG.md`, an invalid category or an item over two sentences or 30 words. A change users would not notice may skip the entry; confirm with `--confirm changelog`.
8. For new functionality, require relevant tests, documentation following the existing project convention, and a minimal example under `examples/`. Prefer an existing grid; accept a new one only when necessary and very small. Tests follow the test rules: extend the generic test of the contract or a row of the theme file's table rather than adding a parallel test; check correctness, not implementation details; run on every backend; remove the tests of replaced code. Preflight lists added test files; each needs a reason in the description (no existing theme file or contract test fits); confirm with `--confirm tests`.
9. Require a successful local `Pkg.test()` run before submission. Exit code `0` means all automated checks passed; `1` means failure; `2` means a review or skipped test remains unresolved.
10. Write the pull-request description to the template in **Pull-request description**. Preflight fails a description over 200 words outside the Mathematics section and code or equation blocks.
11. Keep the pull request self-contained: its description and every added source line, comment, docstring, documentation page and changelog entry. Justify every change by its mathematics or its measured performance, never by what another code does: for numerics, state the equation or discretised term being changed, the method, and the mathematical reason (stability, accuracy, consistency or boundedness); for performance, state the measured gain. Do not cite OpenFOAM or any other code (Fluent, STAR-CCM+, SU2, ...) as justification, and use no OpenFOAM lingo (solver, dictionary, keyword, boundary-condition or scheme names such as `fvSchemes`, `nCorrectors`, `omegaWallFunction`, `div(phi,U)`); naming XCALibre.jl's own OpenFOAM-format features (`FOAM3D_mesh`, `OpenFOAM()` output) is fine. Cite no case, run, figure or data the XCALibre.jl code base does not ship: describe a benchmark by its type and size ("steady RANS case, 10M cells"), not by a case name. Describe hardware generically (sockets, cores, NUMA domains, GPU class), never by CPU or GPU model, cluster, partition, node, job or local path. Preflight flags likely OpenFOAM terms, other code names and appeals to them, case names absent from the repository, hardware models, scheduler and node names, and local paths, in the description and in added `.jl` and `.md` lines; confirm with `--confirm self-contained`.
12. Permit docstrings only for user-level API functions. Use comments for internal implementation details and keep every comment block to no more than three lines.
13. When a dependency is added, require the pull-request description to list it and state its licence explicitly.
14. Propagate every fix and every feature through the whole code base before submission. This is a hard gate, not a review item; see **Propagation gate**.
15. Open the pull request through the human contributor's authenticated GitHub account. Never use an agent or bot identity as the pull-request author. Pass the contributor's GitHub login with `--expected-author`, then verify the assigned pull request reports that login as its author.
16. Add a short final line to the pull-request description in the form `AI assistance: <vendor>, <model>.` Pass the same values with `--ai-vendor` and `--ai-model`. Use the vendor and model the host reports; do not guess. This disclosure does not make the AI an author or co-author.

Use `python scripts/xcalibre_pr.py next-number --repository <checkout>` when a provisional number is needed. Re-run preflight with `--pr-number <actual-number>` after GitHub assigns the pull-request number. Record completed semantic reviews by repeating `--confirm <review>`, using the review names reported by `--help`.

## Pull-request description

A maintainer reads every description. Make it short and specific: what changed, why, and how it was verified.

Use these headings in this order. Leave out any heading with nothing under it.

- **Summary:** one or two sentences: what changes and why.
- **Changes:** at most about five bullets, one line each, on behaviour and API. Not a file-by-file list.
- **Mathematics:** only when the numerics change. The term or equation before and after, the method, and the reason (stability, accuracy, consistency or boundedness), as equations and short bullets. This section may be as long as the mathematics needs and does not count towards the limit.
- **Verification:** the tests added and the measured numbers (order of accuracy, speed-up, memory), one line each.
- **Breaking changes**, **Dependencies** (with licence): only if there are any.
- The final `AI assistance:` line.

Limit: 200 words, not counting the Mathematics section, code or equation blocks, or the AI line.

Leave out: how the work was built or what was tried along the way; repetition of the diff, the changelog or the docstrings; test logs; generic claims ("improves robustness", "comprehensive", "ensures", "seamless"); an opening "This PR…".

Example (illustrative):

```markdown
**Summary**
`boundary_average` now weights faces by area, so patch averages are correct on non-uniform boundary meshes.

**Changes**
- `boundary_average` returns the area-weighted mean of a field over a patch; its docstring states the definition.

**Mathematics**
- Before: $\bar\phi = \frac{1}{N_f}\sum_f \phi_f$. After: $\bar\phi = \sum_f \phi_f |S_f| \,/\, \sum_f |S_f|$.
- The area-weighted mean is the discrete form of $\frac{1}{|A|}\int_A \phi \, dA$; the face-count mean is biased towards regions of small faces.

**Verification**
- Unit test: linear field on a graded patch; the mean matches the exact integral to round-off.

**Breaking changes**
- `boundary_average` results change on patches with non-uniform faces.

AI assistance: <vendor>, <model>.
```

## Propagation gate

A bug fix or a feature is complete only when it reaches every place in the code base that shares the changed behaviour. A local change that leaves parallel code paths with the old behaviour is not ready for a pull request.

1. List what the change touches: functions, methods, types, dispatch types (for example a scheme in `Time{...}` or `Divergence{...}`), conventions (time level, sign, units, storage layout) and assumptions.
2. Find every site that shares it. Preflight lists candidates automatically: references to the changed symbols in `src/`, `test/`, `docs/` and `examples/`, plus the sibling source files of each changed file. Name-based search cannot see parallel implementations, so also check by hand:
   - every solver that implements the same algorithm (incompressible and compressible, steady and transient, multiphase, explicit and implicit);
   - every equation that goes through the changed path (momentum, pressure, energy, turbulence and other scalar transport);
   - every solve path (Krylov, mixed precision, AMG, distributed linear solves), smoothers and relaxation;
   - CPU and GPU backends, serial and distributed meshes (halo exchanges), restart, and adaptive time stepping;
   - user documentation, examples, tests and test cases that describe or exercise the behaviour.
3. Apply the change at every affected site, with tests that show it works at each site (for numerics, an accuracy or order check, not only finite values).
4. Write a propagation manifest outside the repository, one row per candidate and per hand-found site:

   | site | status | reason |
   |---|---|---|
   | src/Solvers/Solvers_2_CPISO.jl | fixed | same restructuring as the incompressible solver; order test added |
   | src/Solvers/Solvers_4_Godunov.jl | not-affected | explicit density-based solver; no implicit time term |

   The status is exactly `fixed`, `not-affected` or `staged` (see **Staged migrations**), and every `not-affected` row gives a reason. Pass the manifest with `--propagation-file`; the `propagation-manifest` review then asks you to confirm the reasons hold.
5. Preflight fails when a candidate is missing from the manifest, when a row has any other status, when a `fixed` row names a file the diff does not change, when the manifest is committed, and when the description or a changelog entry defers affected work ("limitations", "not covered by this fix", "follow-up", "future PR", "still uses", "TODO"). Never list affected-but-unchanged code as a limitation: implement it. Propagation is part of the requested change and needs no separate consent. If a site genuinely cannot be changed (for example it needs a design decision), stop and ask the user before opening the pull request.

### Staged migrations

A large change planned by the maintainers can land in stages, each a pull request that leaves named sites on the old path until a later stage. This is the only exception to the gate, and only a maintainer can grant it.

- The maintainers open one GitHub issue per stage, labelled `migration`, listing that stage's planned exceptions. Only people with triage or write access can add the label. Preflight looks the issue up on the upstream repository (the parent, when the checkout's remote is a fork), so a fork's own issues never count.
- A manifest row may use status `staged` when its reason cites that issue: `| src/.../periodic.jl | staged | #312, stage 12: periodic patches become connections |`. Preflight fails a `staged` row that cites no issue, or whose issues are all closed, unlabelled or pull requests.
- A deferral phrase in the description or changelog passes only on a line that cites an open `migration` issue ("Periodic keeps today's bodies until stage 12 (#312)."). Everywhere else it still fails.
- Within a stage, everything the stage converts is converted everywhere; `staged` is only for the sites its issue names. When the issue closes, its `staged` rows stop passing.
- Never open or label a `migration` issue to get past the gate; ask the user.

## Open items and consent

- Collect every failed, skipped, and unresolved review item into one list.
- Ask the user to implement each open item or explicitly authorise the agent to implement it. Do not amend the contribution without that consent. Propagation of the requested fix or feature is the exception: it is part of the request, so carry it out.
- If no open item remains, continue with the submission only when submission was included in the user's request.
- Remind the contributor, as a courtesy, to confirm whether the proposed change has already been discussed with the XCALibre.jl development team.

## Implementation

- Put repeatable checks and actions in cross-platform scripts under `scripts/`.
- Prefer Python's standard library and avoid shell-specific behaviour, so the same implementation runs on Linux, macOS, and Windows.
- Resolve paths from the repository root; do not rely on a particular checkout location.
- Make read-only checks the default. Perform commits, pushes, pull-request creation, or other external changes only when included in the user's request.
- Report every check as passed, failed, skipped, or requiring review. Do not treat a heuristic as proof.
