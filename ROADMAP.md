# ROADMAP — AIDO Code

## Livré

- v0.2.4 sur `893aff5`, avec le moteur v0.2.3 sous Python 3.14 et Ralph 2.12.0.
- Interface interactive REPL/Textual, consultation du projet et des workers,
  validation et pilotage des exécutions et reprises via le moteur.
- M4 livré et validé par QA gouvernée. `aido -p` accepte une requête en
  argument ou sur stdin et sépare résultat, progression et diagnostics.
  Les codes de sortie font partie du [contrat CLI](docs/CLI_SPEC.md).
- [Release et CI](https://github.com/yannickameur/aido-code/releases/tag/v0.2.4)
  · [Preuves M3.6](docs/M36_ACCEPTANCE.json)
  · [Roadmap historique](https://github.com/yannickameur/aido-code/blob/893aff5/ROADMAP.md).

## Règles et état persistant

REUSE FIRST, KISS, YAGNI. Le moteur décide et AIDO Code affiche les résultats
via le contrat existant. Une seule couche d’orchestration. HA-AI reste hors
périmètre.

SQLite conserve les données nécessaires pour reprendre au bon point et prouver
les décisions de gouvernance : états et attentes, exécutions et passations,
résultats de revue et de QA, et SHA soumis aux contrôles et à l’intégration.
Les récits et synthèses d’audit restent consultables dans Git et les releases.
Cette mise à jour documentaire laisse les bases intactes.

## Ordre des travaux approuvés

Les cycles ci-dessous sont approuvés pour la roadmap. Leur exécution attend la
validation de cette roadmap et une activation explicite compatible avec l’état
persisté. Le bloc `Current milestone` demeure le contrat actif. La mise à jour
documentaire ne déclenche ni développement, ni fusion, ni déploiement.

### Cycle 1 — Affichage de l’éligibilité locale — APPROUVÉ

| WorkItem proposé | Dépendances | Critères d’acceptation |
|---|---|---|
| WI-C1-CLI — Finaliser l’affichage Ollama ([PR #27](https://github.com/yannickameur/aido-code/pull/27)) | WI-C1-ENG et contrat de sonde de la PR moteur #77 | Afficher séparément la disponibilité du fournisseur et l’éligibilité de chaque worker selon le moteur. Vérifier les cas fournisseur détecté sans modèle éligible, Gemma prioritaire, Qwen3.6 alternatif et fallback cloud avec la configuration effective. Garder la sortie sans sonde et le contrat de `aido -p` compatibles. |

### Cycle 2 — Recette de supervision — APPROUVÉ

| WorkItem proposé | Dépendances | Critères d’acceptation |
|---|---|---|
| WI-C2-CLI — Vérifier le contrat CLI de supervision | Cycle 1 clôturé et WI-C2-ENG validé ([PR moteur #78](https://github.com/yannickameur/ai-dev-orchestrator/pull/78)) | Vérifier hors ligne que la CLI montre les diagnostics de progression, stagnation et plafond fournis par le moteur, avec les flux et codes de sortie existants. La décision d’échéance reste dans le moteur. Ce WorkItem est une recette de compatibilité. |

## Backlog approuvé

- Au démarrage, afficher une notification non bloquante à partir des résultats
  du moteur sur les releases AIDO Code et moteur, l’inventaire des modèles
  locaux et les mises à jour vérifiées. Une source inaccessible ne bloque pas
  la CLI. Aucune mise à jour automatique. Pour `aido -p`, préserver stdout
  pour les résultats, utiliser stderr si une notification est émise et garder
  les codes de sortie inchangés.
- Participer à l’évaluation isolée de Ponytail, Token Skill / compression de
  contexte et Graphify définie par la roadmap moteur. Privilégier les fonctions
  natives de Codex, Ralph et des fournisseurs. Mesurer le gain réel avant
  intégration. Aucune installation globale par défaut ni injection permanente
  dans les prompts.

## Current milestone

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

### QA

#### QA-M4-01 — Full offline frontend suite

Kind: unit_test
Required: true
Timeout: 600
Argv: [".venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

### Out of scope

- Engine, SQLite and MVP lifecycle changes, Qwen registry or service changes, parallel execution, and direct calls to Ralph or providers.
- M5 JSON/stream-json, M6 Doctor, P11 roadmap automation, UI redesign, new frameworks or dependencies, and release publication in the preparation step.
