# ROADMAP — AIDO Code

AIDO Code is the interactive terminal frontend (`aido`) for AI Dev
Orchestrator: the terminal UI, commands and routing that drive governed
project execution in the engine. Orchestration, worker selection, QA and
Git decisions belong to the engine; AIDO Code only renders public engine
facts. See `README.md` for usage and `ARCHITECTURE.md` for the boundary
it never crosses. Past governed runs, incidents and detailed milestone
records live in Git history (`git log -p -- ROADMAP.md`), not here.

## Priorités de pilotage

La revue des priorités du moteur fait foi dans [sa roadmap](https://github.com/yannickameur/ai-dev-orchestrator/blob/main/ROADMAP.md#priorités-à-préparer). AIDO Code n'ajoute pas de logique d'orchestration : il expose les opérations et résultats du moteur.

- **P0 — Reprise** : conserver les commandes explicites `aido reconcile` et `aido cancel` comme solutions de secours après intervention manuelle, avec prévol, justification et vérification de l'état.
- **P1 — QA** : exposer les diagnostics sans confondre dette préexistante, régression et preuve manquante. Les règles propres à un projet restent dans ce projet.
- **P2 — UX/UI** : documenter le chargement conditionnel des guides et les références visuelles explicites, sans prétendre injecter automatiquement des skills ou découvrir les maquettes.
- **P3 — Efficacité** : réutiliser les événements et les états existants avant d'ajouter un affichage ou une mesure.
- **P4 — Updates** : conserver `updates-frontend` DRAFT, après la dépendance moteur ; aucune mise à jour automatique.
- **P5 — Diagnostics et sorties structurées** : à examiner après les besoins concrets, sans activation.

Cette section n'autorise aucun nouveau WorkItem. Le passage au prochain milestone nécessite une validation de son périmètre.

## Current milestone

Status: APPROVED

### ID

instructions-frontend

### Objective

Describe the current AIDO Code system in its documentation: the frontend half of the engine's Instructions cycle (specification: `docs/INSTRUCTIONS_CYCLE.md` in the engine repository). AIDO Code changes no code in this milestone and a WorkItem of the engine never edits this repository.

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

## Future work

### Beyond Updates

- M5 — Structured output (`text`/`json`/`stream-json`, built directly from `OrchestratorEngine` snapshot dataclasses): `À VOTER`.
- M6 — `aido doctor` (read-only diagnostics): `À VOTER`.
- M9+: only per real, demonstrated need: `À VOTER`.
