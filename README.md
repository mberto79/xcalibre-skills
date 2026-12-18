# XCALibre Skills

Reusable agent skills for developing, configuring, validating and documenting computational fluid dynamics workflows with [XCALibre.jl](https://github.com/Multiphysics-Flow-Solvers/XCALibre.jl).

The repository is packaged as one marketplace plugin for Claude Code and Codex. Both platforms load the same platform-neutral skill sources.

## Quick start

Install the plugin (see below), then talk to your agent normally. You do not need to name a skill.

| You say | What happens | Skill |
|---|---|---|
| "I'm starting a new feature in XCALibre.jl that adds…" | Creates a feature branch, sets up a status file and a short journal in `dev/`, then gets on with the work under the project's commit and comment rules. | `xcalibre-dev` |
| "Pick up where we left off." | Reads the status file, the journal and Git state, and continues from the recorded next step. | `xcalibre-dev` |
| "The feature is done, wrap it up." | Tidies examples, comments and leftovers, archives the journal and runs the full test gate. | `xcalibre-close` |
| "Open a PR for this feature." | Checks the branch against the project's PR rules, fixes or reports what is missing, and opens the PR from your GitHub account. | `xcalibre-pr` |
| "Review PR 123." | Checks the PR rules and reviews the code for architecture, CPU/GPU/MPI coverage, performance and correctness, then posts the required changes inline from your GitHub account once you confirm. | `xcalibre-review` |

You can still call a skill by name, for example `/xcalibre-skills:xcalibre-pr` in Claude Code or `$xcalibre-pr` in Codex. Commits, pushes, pull requests and review comments are always made from your own GitHub account, and only with your go-ahead.

## How the skills work

### `xcalibre-dev`: development sessions

Keeps a development session recoverable if it crashes or the machine restarts, and carries the project rules every contributor's agent must follow.

- **Two small files in `dev/`**, never committed (`dev/` is added to `.git/info/exclude`):
  - `STATUS.md`: goal, what is happening now, the exact next step and questions for you. Rewritten in place, at most 40 lines. Read this to see where things stand.
  - `journal.md`: one timestamped line per event, such as a direction chosen, a dead end with the number that killed it, or a commit landed.
- **Design principles:** every layer, framework included, reads like the maths it implements (one concept per function, compositions instead of compound names, no formula written twice); each concern has one home (geometry, field algebra, matrices, IO, ...) whose operations everything else composes; the framework handles boundary types, backends and distribution, not model code; variation is carried by types and one generic operation, not by functions named after each case; causes are fixed, not symptoms; findings are handled in proportion.
- **One theme per branch**, so the PR's one-theme check rarely has anything to catch.
- **Your commits:** every commit is made under your own Git identity, never an agent's, with no AI co-author lines.
- **Comments:** one line each, only where the reason is not obvious; no narration or step ids.
- **Propagation:** fixes and features reach every place that shares the behaviour, as `xcalibre-pr` checks.

### `xcalibre-pr`: pull requests

Prepares a PR that meets the XCALibre.jl rules, using a preflight script that reports each check as pass, fail or needs review.

- **One theme per PR.** Unrelated changes are split into separate PRs.
- **Changelog:** never edit `CHANGELOG.md`. Add one file per PR, `changelog/unreleased/<branch-name>.md`, with lines such as `* fixed: Corrects the wall-flux sign in the energy equation.` Each item is at most two sentences and 30 words; the PR description carries the detail.
- **Self-contained:** descriptions, docs and comments justify a change by its mathematics or measured performance, never by what another code does. They cite no case, data or hardware outside XCALibre.jl.
- **Complete:** a fix or feature reaches every solver, backend and code path that shares the behaviour; it comes with tests, docs and an example where needed, and a passing `Pkg.test()`.
- **Staged migrations:** a large change planned by the maintainers may land in stages. A stage may leave named sites on the old path only when they cite an open GitHub issue labelled `migration`, which only maintainers can label; the exception ends when the issue closes.
- **Short descriptions:** a fixed template (Summary, Changes, Mathematics only when the numerics change, Verification) and at most 200 words outside the Mathematics section and code or equation blocks.
- **Authorship:** the PR is opened from the contributor's own account and ends with an AI-assistance line.

### `xcalibre-review`: reviews

A review posted from your own GitHub account; a maintainer still does the final review and merge.

1. **PR rules:** runs the `xcalibre-pr` preflight; if the PR mixes themes, it proposes a split instead of reviewing.
2. **Code:** checks that the change follows the existing XCALibre.jl API and architecture, works on CPU, GPU and MPI-distributed meshes, and has no obvious performance problems: allocations in solver loops (costly on GPU), type instability, temporary arrays, extra kernel launches or host–GPU transfers. It also points out clear chances to cut allocations or time.
3. **Post:** each required change goes inline on the lines it concerns, plus a short summary ending with an AI-assistance line. Everything is posted as you, never as a bot or AI account, and only after you confirm.

### `xcalibre-close`: wrapping up a feature

Before the PR, it turns the dev journal into a short archive note (what was built, what failed), rewrites examples so they read as examples, trims comments, deletes leftovers and runs the full test gate. It then hands over to `xcalibre-pr`.

### Guidance skills

These load on their own when the work needs them:

| Skill | Use |
|---|---|
| `xcalibre-skills` | Umbrella entry point that routes to the right skill. |
| `julia-benchmarking` | Measuring Julia performance, separating compilation, allocation, data movement and runtime. |
| `julia-type-stability` | Keeping hot code type-stable across float and integer types. |

## Requirements

| Tool | Needed for |
|---|---|
| Python ≥ 3.9 | The workflow skill scripts. |
| Git | The project repository. |
| GitHub CLI (`gh`), signed in | Opening PRs and the authorship checks. |
| Julia | Running `Pkg.test()` before a PR. |

## Install in Claude Code

Add the GitHub repository as a marketplace:

```text
/plugin marketplace add mberto79/xcalibre-skills
```

Install the plugin:

```text
/plugin install xcalibre-skills@xcalibre-skills
```

Skills are picked up from what you ask (see **Quick start**). To call one by name, prefix it with the plugin name, for example `/xcalibre-skills:xcalibre-pr`.

Use `/plugin` to inspect installed plugins and marketplace updates.

## Install in Codex

Add the GitHub repository as a marketplace:

```bash
codex plugin marketplace add mberto79/xcalibre-skills --ref main
```

Install the plugin:

```bash
codex plugin add xcalibre-skills@xcalibre-skills
```

Restart Codex if the new skills do not appear immediately. Skills are picked up from what you ask; to call one by name, use `$xcalibre-pr` and so on.

## Update an existing installation

Refresh the marketplace, apply the latest plugin package, then reload it using the instructions for the relevant provider.

**Claude Code**

```text
/plugin marketplace update xcalibre-skills
/plugin update xcalibre-skills@xcalibre-skills
/reload-plugins
```

**Codex**

```bash
codex plugin marketplace upgrade xcalibre-skills
codex plugin add xcalibre-skills@xcalibre-skills
```

Claude Code can perform updates automatically when marketplace auto-update is enabled. Start a new Codex thread after updating so the revised skills are loaded.

An update is offered only when the plugin version has increased, so every release raises it (see [Versioning](#versioning)).

## Development installation

Clone the repository only when editing or validating the skill collection locally:

```bash
git clone https://github.com/mberto79/xcalibre-skills.git
cd xcalibre-skills
```

Claude Code can add the local checkout through `/plugin marketplace add /path/to/xcalibre-skills`. Codex can add it from the repository root with:

```bash
codex plugin marketplace add .
codex plugin add xcalibre-skills@xcalibre-skills
```

## Repository structure

```text
xcalibre-skills/
|-- .agents/
|   `-- plugins/
|       `-- marketplace.json
|-- .claude-plugin/
|   `-- marketplace.json
|-- plugins/
|   `-- xcalibre-skills/
|       |-- .claude-plugin/
|       |   `-- plugin.json
|       |-- .codex-plugin/
|       |   `-- plugin.json
|       `-- skills/
|           |-- xcalibre-skills/
|           |-- julia-benchmarking/
|           |-- julia-type-stability/
|           |-- xcalibre-close/
|           |-- xcalibre-dev/
|           |-- xcalibre-pr/
|           `-- xcalibre-review/
|-- scripts/
|   `-- check_plugin_version.py
`-- README.md
```

- `.claude-plugin/marketplace.json` is the Claude Code marketplace catalogue.
- `.agents/plugins/marketplace.json` is the Codex marketplace catalogue.
- `plugins/xcalibre-skills/` is the shared plugin payload.
- Each directory under `plugins/xcalibre-skills/skills/` is an independently selectable skill.
- `scripts/check_plugin_version.py` checks the plugin version; the `Plugin version` GitHub check runs it on every pull request.

A `src/` directory is not required. These packages are declarative skills rather than a compiled library, and both plugin formats expect their distributable skill content inside the plugin directory.

## Versioning

The plugin follows [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html). The version is set in both `plugins/xcalibre-skills/.claude-plugin/plugin.json` and `plugins/xcalibre-skills/.codex-plugin/plugin.json`, and the two must match.

Every pull request that changes `plugins/` raises the version once: PATCH for fixes and wording, MINOR for new skills or compatible new behaviour, MAJOR for breaking changes (MINOR while the version is 0.x). Check it before opening a pull request:

```bash
python3 scripts/check_plugin_version.py origin/main
```

The full rule is in `AGENTS.md`.

## Development principles

- Keep shared routing and essential constraints in the umbrella skill.
- Keep each specialist skill focused on one identifiable workflow.
- Keep detailed guidance and deterministic scripts with the specialist skill that uses them.
- Validate technical claims against the relevant XCALibre.jl source and documentation.
- Maintain one canonical skill tree for Claude Code and Codex.
- Commit marketplace-ready changes under the human contributor's identity.

## Platform documentation

- [Claude Code plugin marketplaces](https://code.claude.com/docs/en/plugin-marketplaces)
- [Claude Code plugin discovery and installation](https://code.claude.com/docs/en/discover-plugins)
- [Codex skills](https://developers.openai.com/codex/skills)
