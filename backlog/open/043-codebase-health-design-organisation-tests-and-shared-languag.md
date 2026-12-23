+++
title = "Codebase health: design, organisation, tests and shared language ahead of growth"
type = "task"
origin = "manual"
created = 2026-12-12
labels = ["enhancement"]
github = 99
+++

## Context and goal

The Python package is about to grow: runtime dependencies, a web UI, a checks framework, alerts, restore, updates, more site kinds. Before or while that happens, the code, the Nix modules and the test suite need a deliberate pass on design and organisation, so the new features do not pile up on a structure that was sized for a much smaller package.

A first exploratory analysis was done (see the comments below). It is **input, not a plan**: it was not verified line by line and it will be stale by the time this is picked up.

This is a cross-cutting task, not a phase of the roadmap ([[032]]). It has no "blocked by" relations on purpose: the order is not decided.

## Areas to look at

- **Python package**: module organisation, layering and coupling between modules, domain model, error handling, logging, on-disk state and its evolution.
- **Nix modules**: directory and module organisation, option design, the contract between the Nix config and the Python package, service hardening, packaging once there are runtime dependencies.
- **Tests**: speed and structure of the VM tests, the Python test pyramid, layers that may be missing (integration, contract, compatibility between versions), CI time.
- **Shared language**: a glossary of the project's terms, and naming consistency across code, CLI, Nix options and docs.
- **Harness**: mechanical checks that keep conventions from drifting, and guidance for agents working in the repo.

## Not decided

Everything about how: which of these areas to tackle, in which order, with which patterns or tools, whether to split this into several issues, and whether any of it should wait for a given roadmap phase.

Roadmap phases that add a lot of new Python code or dependencies ([[020]], [[025]], [[002]]) are the natural point of contact, but whether this goes before, alongside or after them is a decision for when this starts.

## When starting this issue

- [ ] Refresh the analysis against the code as it is then, and look for newer patterns and tools.
- [ ] Decide scope and order **with the maintainer**; record the decisions (an ADR where it fits) and split into sub-issues.
- [ ] Review ADR 0001 (decoupling) and `docs/src/explanation/host-contract.md`: does this change what the module assumes about the host?
- [ ] Check the interaction with the open roadmap phases and update [[032]] if the order changes.

## Comments

### 2026-12-12T19:25:54Z

#### Exploratory findings (snapshot, 2026-12-12)

Result of a read-only pass over the Python package, the Nix modules and the tests, done by reading code and running pytest with coverage. **Not verified line by line, no `nix flake check` or VM test was run, and the code will have moved on.** Treat each item as a lead to confirm, not as a fact. Nothing here is a decision.

#### Python package (`src/muelle`)

State: ~33 flat modules, ~5k lines, stdlib only. Frozen dataclasses and some `Protocol`s already exist (`executor`, `store`, `previewd.Host`), `cache` and `agent` take an injectable clock.

- **Layering and coupling**
  - `worker` is a large module that others import for small things (`log`, `preview_slots`, `teardown`): `cli`, `prune`, `inventory`.
  - `config` imports a concrete kind (`wordpress`) and lists kinds by hand.
  - `backup` and `backup_inventory` import each other; the cycle is avoided with imports inside functions.
  - Subprocess calls without an injectable seam in `wordpress`, `preview_steps`, `certs`, `previewd` (`BorgStore.run` is the one existing pattern).
- **Domain model**
  - "Job" names three different things (`worker.Job`, `index.Job`, the dicts from `StateDir.jobs()`), plus the executor's `JobStore` with a different state vocabulary.
  - `env`, `slot`, `site`, `sha`, job ids are plain `str`; there are three different rules for what a valid job id is. `Slot`, `Release`, `Backup` are not types (the on-disk layout is rebuilt in several modules).
  - Four time representations (UTC string, `datetime`, epoch float, epoch int) and three copies of the same `strptime`.
- **Errors and logging**: ~15 exception classes without a common base, `SystemExit` raised from `Config.load()`, exit codes without a contract, no `logging` (59 `print` calls; the CLI captures output by redirecting stdout).
- **On-disk state**: only the cache is versioned; other JSON records degrade silently if their shape changes. `JobStore.update` is read-modify-write without a lock; two different lock mechanisms without timeouts; listings re-parse every status file; no retention for status/jobs/logs/spool.
- **Naming**: "preview" means both a branch preview and a backup preview; `env` and `slot` are close to synonyms; `kind`, `capabilities` and optional components are three ways to specialise a site; `state`/`Entry` are overloaded.
- **Boundaries to keep in mind**: `client` and `protocol` must stay stdlib-only because the composite action runs them from the checkout. The CLI imports many sibling modules at the top, which matters once dependencies are heavy. `except A, B:` syntax (PEP 758) needs tooling that supports Python 3.14.

#### Nix modules

Organisation is already sound in broad terms: the registry works as a port between core and kinds, removed options use `mkRemovedOptionModule`, and there are eval tests and a config parity check.

- `core/` is accumulating features that are not core (backups, previews, executors, helper); `previews.nix` is the largest file and embeds a JS banner in a string. `wordpress/php.nix` and `db.nix` are almost reusable components but are wired to WordPress sites.
- The Nix→Python config JSON has no schema version, and the parity check compares key sets, not types or enum values.
- `package` is `internal` and `readOnly`, built from the host's nixpkgs; no `overlays.default`.
- systemd hardening differs a lot between units (four hand-copied profiles), and the unit that faces requests is not the most hardened one. Constants such as user, group and paths are repeated as literals. `ci` and `settings` registry fields are untyped attribute sets.
- `python314` is spelled in several places; `pyproject.toml`, `uv.lock` and `package.nix` will be three sources for dependencies once there are runtime ones.

#### Tests

- Python: 404 tests in ~13 s, 88 % line coverage. Boundary fakes are injected rather than mocked, which should survive a refactor. About half of the runtime is `server.shutdown()` waiting the default `serve_forever` poll interval.
- Lowest coverage is in process entry points and wiring (`preview_steps` 0 %, `agentd` 46 %, `previewd` 76 %).
- Missing layers: tests with real processes but no VM, golden payloads per protocol version, CLI output snapshots, contract tests between fakes and real adapters, stateful property tests, a coverage threshold in CI.
- Some tests depend on wall-clock time or on other test files.
- `tests/eval.nix` is a single ~2000-line file with repeated site definitions and failures reported as one pretty-printed list.
- VM tests: one large single-node test with ~27 chained subtests, and a second two-node one; both contain a `sleep(62)` for the same TTL behaviour. Whole `nix flake check` was ~5 min in a CI run, with no binary cache.
- Not covered by the VM tests: a real WordPress flow beyond startup, content check after restoring a backup, upgrade from the previous release, `systemd-analyze` checks, isolation between several sites, failure injection.

### 2026-12-12T19:25:55Z

#### Tools and external references (snapshot, 2026-12-12)

Notes from a web search pass plus a short local trial. **Sources were mostly search results; only a couple of pages were read in full, and several topics had no source.** Versions and claims (including the Starlette advisory below) must be re-checked before relying on them. These are candidates to evaluate, not choices.

#### Enforcing structure mechanically

- **import-linter**: contracts `layers`, `forbidden`, `independence`; `exhaustive = true` fails when a module is not assigned to a layer. Alternatives seen: `tach` (Rust, public-interface rules, less mature), `pytest-archon` (rules as tests).
- **ruff `TID251` (banned-api)** with per-file ignores per layer, for things like "no `subprocess` outside adapters".
- **ast-grep** (binary is `ast-grep`; `sg` clashes with shadow-utils): YAML rules with `files`/`ignores`, `ast-grep test` for rule snapshots, usable as a check and as a hook. A quick trial on `src/muelle`: found the `subprocess.*` calls and the `print()` calls; the bundled Python grammar parses the PEP 758 `except A, B:` syntax without errors (matched with `kind` + `regex`, not with a pattern); a Nix grammar is bundled and found a `with pkgs;`. For moving modules and rewriting imports, `rope` or `LibCST` are better suited than a structural search.
- **Nix**: `statix`, `deadnix`, `nixf-tidy`/`nixf-diagnose`; `nil`/`nixd` as language servers.
- Architecture references: Cosmic Python (ports, composition root; its unit of work, message bus and CQRS are probably too much here), Ousterhout's "deep modules".

#### State, packaging, testing

- Atomic JSON writes (temp file, fsync, `os.replace`) are enough with one writer; with several processes writing, SQLite (stdlib, WAL, `PRAGMA user_version` for migrations) was the usual advice. Public JSON served by nginx can stay as a projection.
- Packaging with runtime dependencies: `buildPythonApplication` with nixpkgs packages (simple, versions follow nixpkgs, `uv.lock` only for development) vs `uv2nix` (one source of truth in `uv.lock`, needs build-system overrides for sdists).
- NixOS VM tests: `testers.runNixOSTest`; `node.pkgsReadOnly`, `virtualisation.useNixStoreImage`, per-node cores and memory; splitting tests so they run in parallel and cache separately; a binary cache in CI; `systemd-analyze security` with a per-unit threshold (a score of 0 is not a goal).
- Test tooling to evaluate: `syrupy` or similar snapshots, Hypothesis `RuleBasedStateMachine`, `mutmut` / `cosmic-ray` (best run on a schedule, on the pure parts), `nix-unit` for eval tests.

#### If a web UI is added

- Candidates with few dependencies: Starlette (+ Jinja2 + uvicorn), FastAPI, Litestar.
- Trusted-header auth: the proxy must always overwrite the identity headers; over a unix socket the socket permissions are the only barrier; duplicate headers need normalising.
- CSRF: token vs checking `Sec-Fetch-Site` and `Origin`.
- A Starlette advisory (CVE-2026-48710, Host-header handling that can bypass path-based auth middleware) was mentioned in one source; unverified here.

#### Not covered

Layout of well-known NixOS module libraries, `flake-parts`, `treefmt-nix`, `git-hooks.nix`, RFC 166, `skipLint` and VM test structure in the manual, Playwright with server-rendered UIs, pydantic vs msgspec vs dataclasses, structured logging.

### 2026-12-12T19:25:56Z

#### Shared language and agent harness (snapshot, 2026-12-12)

Notes on how others approach shared vocabulary and agent guidance, and what an environment pass could look at. **Ideas to evaluate when this is picked up, not decisions.** Based on reading the README and several `SKILL.md` files of `mattpocock/skills` (MIT); the claims about what the practices achieve are the author's, not independently verified.

#### Shared language

- A project glossary (`GLOSSARY.md`, domain terms only, no implementation detail) built and updated while designing, as a ubiquitous language in the Domain-Driven Design sense. The stated benefits: shorter agent output, consistent names for variables, functions and files, easier navigation.
- The `domain-modeling` skill: challenge terms against the glossary, sharpen vague terms, test relationships with concrete scenarios, check statements against the code, update the glossary as terms are resolved, and propose an ADR only when a decision is hard to reverse, surprising and a real trade-off.
- `codebase-design` fixes a closed vocabulary (module, interface, depth, seam, adapter, leverage, locality) and forbids near-synonyms; useful principles: the deletion test, "the interface is the test surface", "one adapter is a hypothetical seam, two are a real one".
- `writing-for-agents`: "leading words" (concepts the model already knows, reused as a single token across prompts, docs and code), context pointers whose wording decides when material is loaded, progressive disclosure, completion criteria that are checkable.
- Terms in this repo that looked ambiguous in the analysis (candidates for a glossary): preview (branch vs backup), env vs slot, job, kind vs capability, release, site.

#### Process and harness ideas seen

- A grilling interview before design (`grill-me`, `grill-with-docs`); a review split into "standards" and "spec" run by separate agents; `improve-codebase-architecture` (survey for shallow modules, informed by recent history); `retro` (after a session, suggest improvements to the agent's environment: navigation, automated checks, coding standards, tool economy).
- Principle in `retro`: a rule that can be checked mechanically (banned API, import shape, file location) should be a deterministic check (linter rule, hook, CI job), and prose standards kept for judgement calls; keep `AGENTS.md`/`CLAUDE.md` short, mostly pointers.
- Hooks: formatter/linter on edit (`PostToolUse` on `Edit|Write`), a quicker suite on `Stop`; hooks always run, while guidance in `AGENTS.md` is advisory.
- Mutation testing as a guard against weak tests written by agents; a language server plugin for diagnostics after edits.
- Overlap to keep in mind: this environment already uses other skill packs, so adopting these wholesale would duplicate; copying and adapting individual ones is an option.

### 2026-12-17T09:34:39Z

Cleanups and renames found while checking the specs against the code are now captured as separate items: Python and Nix duplication and dead code in [[060]], operator-visible vocabulary in [[059]]; related bug clusters that touch the same files: [[045]], [[046]], [[047]], [[048]], [[050]], [[051]]. The specs use today's words; the glossary corrections proposed by the audit are listed with the change.
