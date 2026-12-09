# ROADMAP — AIDO Code

AIDO Code is the interactive terminal frontend (`aido`) for AI Dev
Orchestrator. See `README.md` for usage, `ARCHITECTURE.md` for the hard
rules it never crosses, `docs/ENGINE_CONTRACT.md` for the engine API it
consumes and `docs/PROJECT_CONTRACT.md` for the manifest and this file's
grammar. Past governed runs, incidents and detailed milestone records
live in Git history (`git log -p -- ROADMAP.md`), not here.

## Vision

A developer drives a governed project from one terminal: ask what the
project is doing, start or continue a run, watch real worker activity
live, interrupt safely, and get a clear final result. AIDO Code only
renders public engine facts; every orchestration, worker, QA and Git
decision belongs to the engine.

## Principles

- Frontend only: never call Ralph or a provider, read engine stores or
  `.ralph` files, scrape Git, or make orchestration decisions.
- One shared live run path for `aido run`, REPL `/run` and a recognized
  run/continue request.
- Show only facts the engine states; never fabricate tool/command
  activity, never display private reasoning.
- All tests and QA are offline; real providers are used only by the
  governed WorkItem Flow driving development.
- Every functional change goes through the governed flow
  (`CONTRIBUTING.md`). REUSE FIRST, KISS, YAGNI.
- This file's `## Current milestone` block follows the deterministic
  grammar of `docs/PROJECT_CONTRACT.md` §3: exactly one such section,
  `Status: APPROVED` or `Status: DRAFT`. Its content must match the
  engine's persisted MVP for that milestone.

## Where we stand

| Milestone | Status |
|---|---|
| M1 — Minimal interactive shell | `DONE` |
| M1.1 — CLI conventions and standalone install | `DONE` |
| M1.2 — Rich provider quota status | `DONE` |
| M1.3 — Audit hardening | `DONE` |
| M1.4 — Autonomous AIDO project contract | `DONE` |
| M8 — `aido` command cutover (`aido-code` kept as alias) | `DONE` |
| M2 — Sessions and resume | `DONE` |
| M2.1 — Graceful interactive interruption | `DONE` |
| M2.2 — CLI-level `aido status` parity | `DONE` |
| Read-only `aido version` / `aido v` and `/version` / `/v` | `DONE` (released in v0.2.2) |
| M2.3 — Worker pool aligned with validated providers | `DONE` |
| M3 — Conversational piloting and live execution | `PARTIAL` (historical outcome, see below) |
| M3.1 — Live operational UX and conversational completion | `DONE` (governed acceptance 2026-10-10) |
| M3.2 — Conversational terminal interface (Textual, French by default) | `DONE` (2026-10-10) |
| M3.3 — Simplified interface display with on-demand details | `DONE` (2026-10-10) |
| M3.4 — AI plan quotas and execution time summary (engine P14 simplified) | `DONE` (2026-10-10) |
| Release v0.2.0 (GitHub Release, engine v0.2.0) | `DONE` (2026-10-10) |
| M3.5 — Terminal reliability fix (workers isolated from the terminal, reliable exits, /export) | `DONE` (2026-10-10) |
| Release v0.2.1 (corrective, M3.5 only; engine stays v0.2.0) | `DONE` (2026-10-10) |
| Release v0.2.2 (`aido version` / `aido v`, `/version` / `/v`; engine v0.2.1) | `DONE` (2026-10-11) |
| M3.6 — Two priority local Qwen workers (BMAX / Ollama / Ralph) | `DONE` (2026-11-02) — WI-M3.6-01/02 completed; 461 tests, real Qwen acceptance, CI and deployment PASS |
| Release v0.2.3 (engine v0.2.2, BMAX deployment and tested rollback) | `DONE` (2026-11-02) |
| M4 — Non-interactive mode | `DONE` — governed acceptance PASS; released in v0.2.4 (2026-11-30). The persisted MVP `m4` still reads `running` with its five WorkItems `completed` (see below) |
| Releases v0.2.4 to v0.2.10 | `DONE` — stable pair AIDO Code v0.2.10 with engine v0.2.16 (2026-12-09) |
| M5 — Structured output | `À VOTER` |
| M6 — Doctor/diagnostics | `À VOTER` |
| M9+ | `À VOTER`, only per real, demonstrated need |

M7 was folded into M3/M3.1 (live timeline). M3's governed run
(2026-10-06) ended `PARTIAL`: WI-M3-03 (deterministic intent router)
completed; WI-M3-01 failed and WI-M3-02/04 were blocked. Those persisted
statuses are never reopened; the unfinished scope was delivered by M3.1.

M3.1 acceptance: all three WorkItems completed through the governed
flow; engine P21.1 closed the private-reasoning display defect
(`wi-acc-01` `COMPLETED`, governed QA PASS on engine `f1e28f8d`, 1441
engine and 311 AIDO Code tests PASS, governed merge and tag, real Ctrl+C
and resume PASS on `p211-live7`). No non-empty real `thinking` text was
observed; suppression is proven by deterministic synthetic tests.

## Future work

### M4 — Non-interactive mode

See the [current milestone](#current-milestone) for the `-p` contract,
acceptance tests and governed WorkItems.

### Cycle Updates — specified, not activated

AIDO Code shows the update facts the engine verifies; it never opens a network
connection for them and never updates anything. Full specification and data
contract (engine `docs/UPDATES_CYCLE.md`, engine repository) with the
validated decisions: interactive start-up check enabled by default, 24 h cache,
explicit opt-out, short timeout that never blocks the terminal, complete
silence in non-interactive mode, no LLM, no download, cloud deferred.

**WI-UPD-05 — Notifications and commands.** Depends on the engine's
`check_updates()` (WI-UPD-04) being **published** and required in
`pyproject.toml`. Acceptance: a daemon thread calls `check_updates()` at
interactive start-up and the terminal never waits; nothing is printed under
`aido -p`, non-TTY input or any non-interactive command; one line per version,
only for `UPDATE_AVAILABLE` and `INCOMPATIBLE`, and "modification détectée"
(never "update available") for a changed Ollama digest; `aido version --check`
and `/version --check` list every item with provenance and the reason for
`UNKNOWN`, while plain `version` stays offline; the frontend passes its own
name, version and engine range read from its installed metadata. Offline tests
cover TTY and non-TTY, `-p`, opt-out, engine errors and the four states.

M6 (`aido doctor`) will reuse the engine's `check_updates()`.

### M5 — Structured output

`text`/`json`/`stream-json`, built directly from `OrchestratorEngine`
snapshot dataclasses: a stable contract a script can depend on, never a
terminal-output parser.

### M6 — Doctor/diagnostics

`aido doctor`: engine, config, project, Git, Ralph, providers, workers,
observable quota, QA, permissions; read-only wherever the underlying
fact genuinely is.

### Optional project skill — UI UX Pro Max (`À VOTER`)

**Objective / value.** Let a project's prompt explicitly request
[UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill)
(NextLevelBuilder, open-source MIT) for user journeys, visual direction,
design systems, typography/colors/spacing, accessibility, platform-specific
UI design and review of implemented interfaces. Support any relevant web,
mobile or business application; do not specialize for the Morpion project.

**Functional scope.**

- Activate only when the user explicitly asks for **UI UX Pro Max** in
  that project's prompt, and only for relevant UX/UI tasks. A generic
  UI request alone must not activate it. Other projects remain unchanged.
- Verify real availability, an approved pinned version and compatibility
  with the selected provider before use. Missing/unsupported means a
  clear limitation, not simulated skill execution.
- Preserve useful design artifacts in the project, available to the
  development agents and an actual UX/UI review of implemented screens.
  Keep existing independent DEV B, deterministic QA, Git governance and
  permissions intact.

**Integration study required before a separate implementation GO.**

- Review existing `aido.yaml` `initial_prompt`, `ROADMAP.md` and
  `resources/` (`docs/PROJECT_CONTRACT.md`), agent selection and
  public engine boundary (`ARCHITECTURE.md`, `docs/ENGINE_CONTRACT.md`).
  REUSE FIRST, KISS, YAGNI: no new generic skills framework or second
  orchestrator unless an evidenced gap warrants it.
- Check native project-scoped Claude Code and Codex skill mechanisms.
  Upstream documents both and provides `uipro init --ai claude` and
  `--ai codex`, but this is evidence to study, **not** an instruction
  to install now. Its default auto-activation for generic UI/UX prompts
  must not violate AIDO's stricter explicit opt-in policy.
- Upstream MIT license verified. Its search scripts require Python 3
  (standard library); its optional installer is a Node/npm CLI. Audit
  source, third-party instructions, scripts, dependencies, side effects
  and permissions. Pin the verified release/commit and record actual
  origin/version for each activation; skill and CLI versions may differ.
- Prefer native providers and existing project/task configuration over
  installing globally or fetching floating latest assets. Never copy
  the skill logic into AIDO. No required Figma, Mobbin or paid service.

**Acceptance criteria (future, not yet approved for execution).**

- Explicit opt-in demonstrated with at least one supported LLM provider;
  no implicit activation, even on UI/UX work, without opt-in.
- Scoped activation, reproducible version and traceable origin; honest
  errors for missing/incompatible skills or providers.
- Useful UX/UI design artifacts consumed by developers and independent
  review of actually implemented screens.
- Tests prove both opt-in and opt-out, safety boundaries and no
  regression for ordinary projects.

**Suggested future slices, subject to validation:** (1) scoped ecosystem,
security and integration study; (2) minimal optional provider handoff;
(3) design artifact/review flow and regression/acceptance tests. Keep this
proposal `À VOTER`; do not install the skill, change production code,
create a new agent, launch a development cycle, or reorder M4-M6 now.

### Known constraints

- The stable pair is AIDO Code v0.2.10 with engine v0.2.16, both published as
  GitHub Releases. The M3.6 pair (engine v0.2.2, AIDO Code v0.2.3) and its
  BMAX activation and rollback remain recorded in
  [deployment evidence](docs/M36_ACCEPTANCE.json).
  PyPI publication remains a separate, undecided step.

## Current status and next step

M3.6 is shipped with two local workers, cloud fallback and an exercised
rollback. See the [deployment evidence](docs/BMAX_DEPLOYMENT.md) and the
[archived milestone](#archived-milestone-m36).

All three M4 WorkItems completed with independent review, SHA-bound QA,
and governed merges. WI-M4-01 used `3f62412`, WI-M4-02 used `4eb88f6`,
and WI-M4-03 used `ca4f8e1`. With Ralph 2.12.0 and Python 3.14.4, DEV A
`victor` and DEV B `oscar` each emitted a verified Ralph business verdict
for WI-M4-03. QA-M4-01 passed on the reviewed SHA. The engine reported
`integration_pending` after QA and recorded the same SHA as merged before
reporting `completed`. A real `aido -p "continue le projet"` returned `0`
after delivery. The tracked M4 contract below remains compatible with
its persisted state.

Python 3.14 is the sole interpreter for current tests and CI. The published
M4 criteria below retain the historical baseline used by persisted state.
Follow [issue #23](https://github.com/yannickameur/aido-code/issues/23) for
the release gate.

**Reconciliation (2026-12-09).** M4 shipped in v0.2.4, so "release publication
pending" no longer applies. Its persisted MVP `m4` reads `running` with five
`completed` WorkItems, as do all 19 MVPs of this project: none was ever closed,
because the engine's release gate is not wired into the product. That stored
value is historical and is not edited. The `m4` block is archived below and the
`Current milestone` is `instructions-frontend`, `Status: DRAFT` (validates, refused
by `run`); `updates-frontend` follows it, intact. Activation of the latter is
flipping it to `APPROVED`, after the engine release that contains
`check_updates()`. Nothing historical is rewritten.

## Routage dynamique — LIVRÉ côté moteur (v0.2.5), recette frontend

Les PR #77 (moteur) et #27 sont fusionnées. WI-ROUTING-01 et WI-ROUTING-02 sont
livrés côté moteur (v0.2.5).
Pour la recette frontend de WI-ROUTING-02, réutiliser l’affichage de #27
pour distinguer fournisseur joignable, modèle installé et profil éligible.
Afficher les refus mémoire, contexte ou qualification, les données inconnues
et le repli lorsque le moteur les fournit. La réserve et la qualification
relèvent du moteur. Vérifier les affichages sans sonde et préserver
stdout, stderr et les codes de sortie de `aido -p`.

## Consignes multi-rôles — APPROUVÉ POUR RÉALISATION

Le cycle est approuvé pour le WorkItem Flow. L’activation utilise des
checkouts de réalisation séparés, un contrôleur stable et des jalons propres.
Le jalon courant de ce checkout reste le contrat actif.

Le dossier `docs/MULTI_ROLE_GUIDANCE.md` du moteur décrit le contrat.

| WorkItem proposé | Dépendances | Critères d’acceptation |
|---|---|---|
| WI-ROLES-02 — Transport du périmètre de consignes | Contrat moteur de WI-ROLES-01 disponible dans l’environnement de test | Parser `Instruction scope:` et transmettre la valeur optionnelle au moteur. Tester les deux valeurs, le champ absent et les entrées invalides. Garder les sorties normales et la sélection côté moteur. |
| WI-ROLES-03 — Déclaration des tests protégés | WI-ROLES-02 | Acheminer les chemins de tests explicitement approuvés du jalon vers `ProjectConfig.qa_protected_paths`. Réutiliser la baseline et le verdict existants. Tester le chemin moderne et le comportement historique sans déclaration. Ne protéger que les chemins déclarés. |

AIDO Code charge et valide la roadmap puis transmet le plan. Le moteur
sélectionne les consignes, contrôle les permissions et produit les preuves.
La qualification finale du pilote relève de WI-ROLES-04 côté moteur.

## Current milestone

Status: DRAFT

### ID

instructions-frontend

### Objective

Describe the current AIDO Code system in its documentation: the frontend half of the engine's `instructions-engine` cycle (specification: `docs/INSTRUCTIONS_CYCLE.md` in the engine repository). AIDO Code changes no code in this milestone and a WorkItem of the engine never edits this repository. DRAFT until the operator approves and an independent worker pair is available; flipping this line to APPROVED is the activation. updates-frontend follows, unchanged.

### Acceptance criteria

- Documentation describes the current system only. Git keeps the history.
- Each document has one type: development instructions (AGENTS.md), usage, API contracts, plan (ROADMAP.md), evidence.
- Migration, rollback and compatibility constraints that still apply are kept. No code is deleted.

### WorkItems

#### WI-DOC-02 — Current documentation of AIDO Code

Dependencies: none
Capabilities: development

Acceptance criteria:

- Remove historical narratives, banners and obsolete studies from README.md, docs/ and ROADMAP.md; ROADMAP.md keeps only the current milestone and future work. Review docs/BMAX_DEPLOYMENT.md, docs/CLI_SPEC.md, docs/ENGINE_CONTRACT.md, docs/PROJECT_CONTRACT.md and AGENTS.md against the code, and distinguish AIDO Code development from engine development and from usage documentation.
- Keep rollback procedures and compatibility constraints that still apply. Do not touch the engine repository and do not delete code.
- Run the full offline suite unchanged.

### QA

#### QA-INSTR-FRONTEND — Full offline frontend suite

Kind: unit_test
Required: true
Timeout: 600
Argv: [".venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

### Out of scope

- Any code change, any engine change, and the Updates cycle.

## Next milestone — Updates (updates-frontend)

Status: DRAFT

### ID

updates-frontend

### Objective

Show the update facts the engine verifies, at interactive start-up and through `aido version --check`. AIDO Code never opens a network connection for this, never updates anything and decides nothing: it presents what the engine's `check_updates()` returns. Specification and data contract: `docs/UPDATES_CYCLE.md` in the engine repository. Depends on an engine release that contains `check_updates()` (engine WI-UPD-04) and on this repository requiring it. DRAFT until the operator approves and that engine release is published; flipping this line to APPROVED is the activation.

### Acceptance criteria

- At interactive start-up a daemon thread calls `check_updates()` and the terminal never waits for it. Nothing is printed under `aido -p`, with non-TTY input or output, or for any non-interactive command.
- One line per version, only for UPDATE_AVAILABLE and INCOMPATIBLE, shown at most once per version and cache period. A changed Ollama digest reads as a detected change, never as an available update.
- `aido version --check` and `/version --check` list every item with its provenance and the reason for UNKNOWN. Plain `version` stays offline as today.
- Historical state and delivery evidence are never rewritten. Existing independent review, SHA-bound QA, Git governance, permissions and routing are unchanged.

### WorkItems

#### WI-UPD-05 — Update notifications and the --check command

Dependencies: none
Capabilities: development

Acceptance criteria:

- Require the engine release that contains `check_updates()` in `pyproject.toml` before using it. Call it on a daemon thread at interactive start-up. A slow or failing engine call never delays or breaks start-up and prints nothing.
- Pass the engine this frontend's own name, version and engine range, read from its installed metadata. Never import engine private helpers and never read engine stores.
- Render the four states. A line only for UPDATE_AVAILABLE and INCOMPATIBLE, once per version and cache period. Digest changes use the wording "modification détectée". Honour the engine opt-out.
- Extend `aido version` and `/version` with `--check`, listing every item with source and reason. Without `--check` the commands stay offline and unchanged.
- Offline tests with a simulated engine for TTY and non-TTY, `-p`, opt-out, engine errors and the four states, plus `--check` with and without a result. No network and no provider call in tests.

### QA

#### QA-UPD-FRONTEND — Full offline frontend suite

Kind: unit_test
Required: true
Timeout: 600
Argv: [".venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

### Out of scope

- Any network access from AIDO Code, any automatic update or installation.
- The engine side (WI-UPD-01 to 04), the doctor command and cloud checks.

## Archived milestone M4

M4 shipped in v0.2.4 (2026-11-30). Its persisted MVP `m4` still reads `running` with five completed WorkItems, like every earlier MVP of this project: no MVP was ever closed because the engine's release gate is not wired into the product. The state is kept as is and kept as the historical contract.

Status: APPROVED

### ID

m4

### Objective

Accept one request per `aido -p` invocation to read project status or
start or resume governed project execution. Scope is AIDO Code, with
indicative target v0.2.4 and engine v0.2.2. Use the existing CLI, intent
router and public engine client. Apply REUSE FIRST, KISS and YAGNI.

### Acceptance criteria

- `aido -p "status"`, `aido -p "continue le projet"` and `echo "status" | aido -p` work with the modern `aido.yaml` in the current directory. `aido-code` and `python -m aido_code` exercise the same entry point.
- Status uses the existing unprobed, read-only snapshot, including `NOT_INITIALIZED` when appropriate. Run uses the existing approval gate and engine run/recovery path. The engine retains worker selection, independent corrective review, QA and Git decisions.
- stdout carries the status report or final text run summary with WorkItem states. stderr carries flushed public progress events, diagnostics, usage errors and the interruption notice. There are no prompts or terminal controls. Automation uses the exit code.
- For `-p`, exit `0` means a status report was produced or the nonempty run snapshot contains only `completed` WorkItems, including an already-completed run. Exit `1` means a project, configuration, I/O or engine error, a `failed` or `blocked` WorkItem, or an incomplete result other than the waiting case below. Exit `2` means invalid usage or an unknown, ambiguous or unsupported request. Exit `3` means a run has a `waiting` WorkItem, with no `failed` or `blocked` WorkItem and no unknown status. Exit `130` means interruption by Ctrl+C, after engine cleanup when a run was active.
- Decide the run outcome from final WorkItem states. Fail closed for empty results or unknown statuses and report other incomplete results, including cycle exhaustion without completion or waiting, with code `1`. A final `failed` or `blocked` state takes precedence over `waiting`. Neither `all_terminal` nor an exception-free call establishes success. Historical wait records, intermediate diagnostics and aggregate MVP `running` are not final WorkItem states.
- Keep the existing command behavior, including the exit semantics and live stdout of explicit `aido run`. The status report itself may include failed or waiting WorkItems and still return `0` when the read succeeds. Offline QA and CI pass on Python 3.10 and 3.12.

### WorkItems

#### WI-M4-01 — CLI entry point and stdin

Dependencies: none
Capabilities: development

Acceptance criteria:

- Recognize `-p` in the existing CLI before session, REPL or Textual setup. Accept either exactly one request argument or, when the argument is omitted, one request read to EOF from non-TTY stdin. An explicit argument takes precedence and stdin is left unread. Preserve the existing global `--lang` handling.
- Trim surrounding whitespace and accept one nonempty line. Empty, whitespace-only, multiline, extra arguments, unsupported flags after `-p` and bare `-p` with TTY stdin are usage errors (`2`, stderr, empty stdout). A stdin read or decoding error is an I/O error (`1`, stderr, empty stdout).
- Test argument/piped input, surrounding whitespace, argument precedence, empty/EOF and multiline input, TTY refusal, extra arguments and read errors. Check that this entry point never starts Textual or creates, loads or updates a session.

#### WI-M4-02 — Intent dispatch and governed execution

Dependencies: WI-M4-01
Capabilities: development

Acceptance criteria:

- Reuse `interpret()` for `STATUS` and `RUN`. Cover documented English requests such as `status` and `continue the project` and explicitly recognize French `continue le projet`, `lancer le projet`, `continuer le projet`, `démarrer le projet`, `reprendre le projet` and `l'état du projet` in the same deterministic router. Cover case, surrounding whitespace and terminal punctuation, including a typographic apostrophe in the French status phrase.
- Treat negations, mixed intents and unrecognized requests as unsupported. Keep `workers` and `why_waiting` in the interactive interface. Test that rejected requests and a run against a `DRAFT` plan do not reach engine execution or any provider.
- Reuse `build_status_output()` with probing disabled and keep the existing modern run path shared with explicit `aido run`. Use `load_project_command_context()`, the typed engine plan, `EngineClient.from_config()` and `run_interruptibly()`. Retain typed `RunResult` through the CLI decision. Interactive REPL/session behavior remains compatible.
- The v0.2.2 worker and QA launchers inherit fd 0. For `-p` runs, isolate it in the CLI once the request is read so child processes see EOF instead of the caller's TTY or pipe. Use the existing `/dev/null` approach and restore the descriptor on return, error and interruption. Verify EOF and restoration in an offline test.
- Test status parity with `aido status` and correct project selection from the current directory. Test that a run dispatches once through the typed engine client, including a second invocation that uses the same engine recovery path. No direct Ralph/provider calls, second orchestrator or new natural-language engine.

#### WI-M4-03 — Output, exit codes and regression coverage

Dependencies: WI-M4-02
Capabilities: development

Acceptance criteria:

- Reuse sanitized live event rendering, final summary and typed diagnostics. Route them to the specified streams. Report the reason for nonzero results on stderr, without tracebacks for expected errors or success wording for an incomplete run. On Ctrl+C, preserve already emitted progress and omit the final run summary.
- Test `0`, `1`, `2`, `3` and `130`, including all-completed with zero new work, `NOT_INITIALIZED`, a successful status read showing `waiting`, real `WAITING` from a scripted offline fixture, mixed waiting/failed and waiting/blocked, terminal failure, QA/Git refusal, cycle exhaustion, `recovery_required`, empty or unknown result, and interruption during stdin read or run.
- Use disposable Git repositories, isolated state and existing provider and subprocess doubles. Exercise DEV A, a different DEV B, required QA bound to the reviewed SHA and the governed merge. A failing QA or Git gate must prevent delivery and a success exit. Verify interrupt/recovery through the same engine entry point.
- Update `docs/CLI_SPEC.md` and run the full offline suite. Keep regression coverage for `init`, `validate`, `status [--probe]`, `run`, `version`/`v`, `resume`, `--continue`/`-c`, the default REPL/Textual path and existing aliases. Use the existing Python 3.10 and 3.12 CI matrix with the released v0.2.2 engine.

#### WI-ROLES-02 — Transport du périmètre de consignes

Dependencies: none
Capabilities: development

Acceptance criteria:

- Parser `Instruction scope:` et transmettre la valeur optionnelle au moteur.
- Tester les deux valeurs, le champ absent et les entrées invalides.
- Garder les sorties normales et la sélection côté moteur.

#### WI-ROLES-03 — Déclaration des tests protégés

Dependencies: WI-ROLES-02
Capabilities: development

Acceptance criteria:

- Acheminer les chemins de tests explicitement approuvés du jalon vers `ProjectConfig.qa_protected_paths`.
- Réutiliser la baseline et le verdict existants.
- Tester le chemin moderne et le comportement historique sans déclaration.
- Ne protéger que les chemins déclarés.

### QA

#### QA-M4-01 — Full offline frontend suite

Kind: unit_test
Required: true
Timeout: 600
Argv: [".venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

### Out of scope

- Engine, SQLite and MVP lifecycle changes, Qwen registry or service changes, parallel execution, and direct calls to Ralph or providers.
- M5 JSON/stream-json, M6 Doctor, P11 roadmap automation, UI redesign, new frameworks or dependencies, and release publication in the preparation step.

## Archived milestone M3.6

Status: APPROVED

### ID

m3.6

### Objective

Implement the approved M3.6 global opt-in Qwen configuration after engine P2 compatibility is validated. Preserve the public engine boundary, cloud fallback, independent corrective review, offline QA and governed merge. Work only in this checkout. Do not modify installed environments or services, publish releases, push, or launch nested AIDO runs. Manual live acceptance and release publication are operator steps; never claim them without evidence.

### Acceptance criteria

- Two explicitly enabled local Qwen workers take priority only with global opt-in, using the engine selection policy.
- Existing cloud behavior and the full offline suite remain passing.
- Release requires real BMAX two-session Qwen acceptance and green CI.

### WorkItems

#### WI-M3.6-01 — Global Qwen workers and opt-in local-first wiring

Dependencies: none
Capabilities: development

Acceptance criteria:

- Use the existing schema and loading path; add/document two distinct Ollama worker identities with priority over cloud only in explicit BMAX configuration; no globally enabled Ollama for users who did not opt in.
- Reuse the engine's local-first selection policy once delivered; do not rebuild `WorkerSelector`, `QuotaManager`, or model detection inside the frontend.
- Offline tests cover global registry, two identities, precedence vs cloud, fallback, validation and unchanged behavior for non-opt-in installations.

#### WI-M3.6-02 — Integrate and verify BMAX release

Dependencies: WI-M3.6-01
Capabilities: development

Acceptance criteria:

- Verify compatible engine release is installed in a separate stable venv; never edit the active venv in place or import the editable checkout being modified as controller.
- Test existing frontend commands `/workers`, `/status`, `/status --probe`, `aido version`/`aido v`, plus full offline CI.
- Run real BMAX AIDO→Ralph→Qwen DEV A→different Qwen DEV B→deterministic QA PASS→governed Git merge on a disposable Git project. Verify BMAX/Ollama is the actual inference source; no false success.
- Publish only with passing tests, governed acceptance and documented rollback. Indicative target `v0.2.3` after engine v0.2.2 (confirm actual tags); GitHub wheel, sdist, checksums; no PyPI.

### QA

#### QA-M3.6-01 — Full offline frontend suite

Kind: unit_test
Required: true
Timeout: 600
Argv: [".venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

### Out of scope

- UI redesign, project worker selection, service changes, PyPI.
