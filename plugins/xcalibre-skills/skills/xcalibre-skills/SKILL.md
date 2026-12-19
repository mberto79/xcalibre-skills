---
name: xcalibre-skills
description: Support XCALibre.jl computational fluid dynamics and aerodynamics workflows. Use for XCALibre.jl setup, modelling, simulation, validation, post-processing, or technical guidance.
---

# XCALibre Skills

Shared entry point for XCALibre.jl workflows.

## Scope

- Preserve the user's stated technical objective and constraints.
- Base technical claims on the available XCALibre.jl source, documentation, or supplied evidence.
- Use British English in explanations and generated material.

## Case scripts

From XCALibre 0.8 a case has three parts: `Physics` describes the physics (`flow`, `material`, `turbulence`, `energy`, `sources`) with parameters only; `Configuration` gives the numerics per field (`algorithm`, `schemes`, `solvers`, `boundaries`, `initial`); `sim = run!(Simulation(model, config; runtime, output, monitors))` binds and runs them. Read results from the simulation: `sim[:U]`, `sim.log`, `forces(sim, :wall)`. Monitors name fields (`FieldAverage(:U)`, `Probe(:p, x)`). For a 0.7 script (`Fluid{...}`, `RANS{...}`, `assign`, `run!(model, config)`), follow `docs/src/migration_0.8.md` or run `scripts/migrate_0.8.jl`; every removed 0.7 call raises an error naming its replacement. `describe(sim)` shows what a case binds, `XCALibre.components()` what exists.

## Sub-skill routing

When a task matches a specialised sibling skill, read its `SKILL.md` and apply its instructions; use only the sub-skills relevant to the task.

- `../julia-benchmarking/`: isolate and measure Julia performance accurately.
- `../julia-type-stability/`: keep hot code type-stable across float and integer types.

Workflow skills, selected by what the user asks for:

- `../xcalibre-dev/`: starting, resuming or continuing a feature, refactor or debugging effort.
- `../xcalibre-close/`: wrapping up a finished feature before its pull request.
- `../xcalibre-pr/`: opening, preparing or checking a pull request.
- `../xcalibre-review/`: reviewing a pull request, branch or diff.

Commits, pushes, pull requests and posted comments still need the user's authorisation.

## Resources

Use the selected specialist skill's references and scripts only when that skill requires them.
