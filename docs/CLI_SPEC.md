# CLI spec

The command/flag surface. See `ROADMAP.md` for what each milestone
delivers and its acceptance criteria.

## Binary name

**`aido ...` is the real, current command.** `aido-code
...`/`python -m aido_code ...` remain fully equivalent, kept
indefinitely as a compatibility alias — both resolve to the exact same
`aido_code.__main__:main`, never a duplicated implementation. Examples
below use `aido` by convention; substituting `aido-code` anywhere below
changes nothing. `ai-dev-orchestrator`'s own legacy CLI installs no
console script; its legacy `orchestrator.cli` module stays importable,
internal-only.

## Command reference

| Command | Status | Purpose | Provider call |
|---|---|---|---|
| `init <parent-path> <name>` | Implemented | Bootstrap a new project (manifest + `ROADMAP.md` DRAFT + `resources/` + Git) | No |
| `validate` | Implemented (CLI-level; also `/validate` in the REPL) | Manifest + roadmap + resources + AIDO registry validation | No |
| `run` | Implemented (CLI-level; also `/run` in the REPL) | Start or resume project execution, requires `Status: APPROVED` | Potentially |
| `status` | Implemented (CLI-level; also `/status` in the REPL) | Same rendering as `/status` below, one shared implementation | No |
| `reconcile <work-item-id> (--dry-run \| --reason <text>) [--requalify-with-merged-checks]` | Implemented | Record a QA-passed candidate merged by hand after a base divergence; exit 0 ready/done, 3 new QA required, 1 refused, 2 usage | No |
| `cancel <work-item-id> (--dry-run \| --reason <text>)` | Implemented | Close a WorkItem delivered or dropped outside the engine, also on a DRAFT milestone; exit 0 ready/done, 1 refused, 2 usage | No |
| `reopen <work-item-id> --reason <text>` | Implemented | Let the next `run` resume a `failed` WorkItem from its recorded work; exit 0 done, 1 refused, 2 usage | No |
| `approve-test-change <work-item-id> --file <path> --commit <full-sha> (--dry-run \| --reason <text>)` | Implemented | Approve one exact change of one protected test for one WorkItem, and print its diff; exit 0 ready/done, 1 refused, 2 usage | No |
| `campaign (post_merge \| release) [--rerun]` | Implemented | Play a test campaign on the checked-out commit (`docs/PROJECT_CONTRACT.md` §3.3); exit 0 passed, 1 not passed or refused, 2 usage, 130 interrupted | No |
| `release [--rerun]` | Implemented | Release gate on the tip of `main`, with the complete campaign; never tags, pushes or publishes; same exit codes | No |
| `version`, `v` | Implemented | Read installed AIDO Code, engine and Python versions; no project required | No |
| `status --probe` | Implemented (CLI-level; also `/status --probe` in the REPL) | Same rendering as `/status --probe` below, one shared implementation | Yes |
| `/help` | Implemented | List available commands | No |
| `/version`, `/v` | Implemented | Same installed-version output as CLI, shared renderer, no project required | No |
| `/status` | Implemented | Roadmap milestone facts + project + MVP + work items + all AIDO-configured workers | No |
| `/status --probe` | Implemented | Same, plus one real `probe_workers()` call | Yes |
| `/workers` | Implemented | AIDO's own configured workers (static view, sourced from AIDO's global config, never a project's) | No |
| `/workers --probe` | Implemented | Workers, plus live provider/quota state | Yes |
| `/config` | Implemented | Manifest + roadmap facts + loaded engine facts | No |
| `/validate` | Implemented | Same as the CLI-level `validate` above, from inside the REPL | No |
| `/run` | Implemented | Same as the CLI-level `run` above, from inside the REPL | Potentially |
| `/exit` | Implemented | Exit the REPL | No |
| `resume`, `resume <session-id>` | Implemented | Resume a frontend session by id | No |
| `--continue`/`-c` | Implemented | Resume the most recent session | No |
| `/resume` | Implemented | Resume picker, from inside the REPL | No |
| `/new` | Implemented | New frontend session | No |
| Free-form natural language | Implemented | Closed status/steering intents through the shared live run path | Depends |
| Live orchestration/output during `run` | Implemented | Public event feed and failure diagnostics | No |
| `--lang en\|fr` / `AIDO_LANG` | Implemented | Interface language, French by default; invalid value exits 2 | No |
| Textual interface (interactive TTY) | Implemented | Docked input, scrolling log, Up/Down history, Ctrl+O view toggle, Ctrl+R quota refresh, Ctrl+C interruption, execution time table | Ctrl+R: yes |
| `-p "<request>"` | Implemented | Non-interactive mode | Depends |
| `--output json`/`stream-json` | Implemented | Structured output | No |
| `doctor` | Planned | Read-only diagnostics | No |

Each command maps directly to one `OrchestratorEngine` call (see
`docs/ENGINE_CONTRACT.md`): `status`/`/status` → `.status()`, `/workers`
→ `.workers()`, `validate`/`/validate` → `.validate()`, `run`/`/run` →
`.run()`, `cancel` → `.cancel_work_item()`, `reopen` → `.reopen_work_item()`,
`approve-test-change` → `.approve_test_change()`, `campaign` → `.run_campaign()`, `release` →
`.release()`, `reconcile` → `.reconcile_delivery()` (see
`docs/CREATE_PROJECT.md`, section 6). `/config` shows the loaded manifest/roadmap facts plus
`.validate()`'s `ProjectSnapshot`, never a raw file dump. `run`/`/run`
is also how a project resumes; see "Session resume vs. project run" in
`ARCHITECTURE.md`.

`aido version` and `aido v` (also `aido-code` or `python -m aido_code`) display the actual installed package versions and active Python interpreter version. `/version` and `/v` do the same inside the REPL/Textual interface. This read-only query requires no `aido.yaml`, session, worker selection, quota probe or external CLI call. It never guesses a missing package version: `not installed` is shown instead.

With `--check`, the same commands then render `OrchestratorEngine.check_updates()`: every item with installed and latest version, status, source, observation time and the reason for `unknown`. The interactive terminal (TTY) also calls it on a daemon thread at start-up and prints at most one line, once per version and 24 hours, for `update_available` and `incompatible` only. No other command calls it. AIDO Code opens no connection itself and updates nothing.

## Autonomous AIDO project contract

Full grammar/schema: `docs/PROJECT_CONTRACT.md`.

```
aido init <parent-path> <project-name>   # scaffold a new project
aido validate                            # manifest + roadmap + resources + AIDO registry, provider-free
aido run                                 # requires the roadmap's Current milestone: Status: APPROVED
aido status                              # CLI-level parity with /status, zero provider calls
aido status --probe                      # CLI-level parity with /status --probe
```

`init`/`validate`/`run` are CLI-level subcommands (argv-based,
before the REPL starts) — real functional parity with
`ai-dev-orchestrator`'s own legacy `aido init/validate/run/status` CLI.
This parity is exactly what let the `aido` command cutover happen immediately.
`validate`/`run` also remain available
as `/validate`/`/run` from inside the REPL, delegating to the exact
same underlying logic — never a second, duplicated implementation.

A project's own `aido.yaml` no longer resembles `ai-dev-orchestrator`'s
own schema: no `workers:`/`providers:`/`models:`/`mvp:`/`work_items:`/
`qa:`. It names a project, a `ROADMAP.md`, a `resources/` directory, and
an `initial_prompt` — see `docs/PROJECT_CONTRACT.md` §2. `ROADMAP.md`
itself, parsed deterministically (§3), is the executable acceptance
contract.

`/workers`/`/status`/`/config` are otherwise unchanged commands whose
underlying data now comes from AIDO's own global worker configuration
(`docs/PROJECT_CONTRACT.md` §4) and the parsed manifest/roadmap, never
from a project-level `workers.yaml`.

## `--probe` on `/status`/`/workers`

```
/status           # project + MVP + work items + all configured workers, zero provider calls
/status --probe   # same, plus one real probe_workers() call
/workers          # static WorkerRegistry view, never a probe
/workers --probe  # same probe_workers() call and rendering as /status --probe
```

`/status` (no flags) extends the view with the same worker list
`/workers` renders, still with zero provider probes. `--probe` on
either command is the only thing here that calls
`EngineClient.probe_workers()` (a thin, direct delegation to
`OrchestratorEngine.probe_workers()`); both flags share one
probe/rendering code path. `/run` is unaffected.

## Rich provider quota status on `--probe`

`/status --probe` and `/workers --probe` keep the per-worker
`probe=...` state and, through the same shared rendering path (see
`_format_workers_section()`/`format_provider_quotas()` in `repl.py`),
now also render a `provider quotas:` section: for each provider
actually probed (once per provider, never once per worker), every
observed quota window's `window_type`, `utilization` (%), `remaining`
(%), and `reset_at`, plus any reset credits observed (`title`,
`status`, `available` count). An unknown field renders as the literal
text `unknown`, never a fabricated `0%`/`100%`/count. A provider with
no quota windows renders `quota: unknown` instead of an empty list.

`/status` and `/workers` (no flags) are entirely unaffected; `/run`
stays project start/resume, unchanged.

## Session commands and flags

Conventions deliberately close to Codex CLI/Claude Code:

```
aido resume                # interactive session picker
aido resume <session-id>   # resume a specific session

aido --continue            # continue the most recently used session
aido -c                    # short alias
```

Equivalently: `python -m aido_code resume`, `python -m aido_code
--continue`, etc.

In the REPL:

```
/resume
/new
```

Not added: `--resume`/`-r` — `resume <session-id>` already covers
that capability; a separate alias is not needed.

All of the above are session-level and **never** automatically call
`OrchestratorEngine.run()`, probe/select a worker, or otherwise touch
engine state — see "Session resume vs. project run/resume" in
`ARCHITECTURE.md`. Resuming a session only restores AIDO Code's own
minimal frontend state (and its optional project binding); advancing
the project always requires a separate, explicit `/run`.

**Works without a project (`aido.yaml`) present**: `aido` with no
project detected, `aido resume`/`--continue`/`-c`, and REPL `/new`/
`/help` all start a session with `project_path = null` rather than
failing — a project-requiring command
(`/status`, `/workers`, `/validate`, `/run`) issued from a session with
no project bound replies with a clean "no project bound" message; it
never crashes, fabricates a project, or searches for one.

## CLI-level `aido status` parity

M1.4 documented `init`/`validate`/`run`/`status` CLI-level parity, but `status` was
never actually wired as a subcommand — only the REPL's `/status`
existed. This is now fixed:

```
aido status          # same rendering as /status, zero provider calls
aido status --probe  # same rendering as /status --probe
```

`aido status`/`aido status --probe` share the exact same project-
loading path (`load_project_command_context`/`build_engine_plan`/
`EngineClient.from_config`) and the exact same rendering
(`build_status_output()` in `repl.py`) as `/status`/`/status --probe`
— never a second implementation. A missing/invalid `aido.yaml` or an
unrecognized flag fails cleanly (`Error: ...`/usage message on stderr,
non-zero exit), never a traceback.

## One-shot requests

```sh
aido -p "status"
aido -p "continue le projet"
printf '%s\n' "status" | aido -p
```

`aido-code` and `python -m aido_code` accept the same arguments. Pass one
nonempty request line as an argument or through non-terminal stdin, where
it is read to EOF. An explicit argument leaves stdin unread. A governed run
gives engine children EOF on stdin and restores the caller's descriptor
afterward. Requests use the modern `aido.yaml` in the current directory,
accept the global `--lang` option, and run without prompting or opening a
session.

`status` and `l'état du projet` use the same unprobed, read-only report as
`aido status`, including `NOT_INITIALIZED` when appropriate. Run requests
such as `continue the project` and `reprendre le projet` use the existing
milestone approval gate and governed engine. Run another request to resume
through the engine's normal recovery path.

Stdout carries the status report or final run summary with WorkItem states.
Stderr carries flushed live progress, diagnostics, errors, and interruption
notices. Ctrl+C preserves progress already written and omits the final
summary. Explicit `aido run` keeps its existing exit behavior and live stdout.

| Exit | Meaning |
| --- | --- |
| `0` | Status report produced, or every WorkItem in a nonempty final run snapshot is `completed`, including an already-completed run. |
| `1` | Project, configuration, I/O, or engine error, an empty run snapshot, an unknown state, a `failed` or `blocked` WorkItem, or another incomplete result such as cycle exhaustion. |
| `2` | Invalid usage or an unknown, ambiguous, or unsupported request. |
| `3` | At least one final WorkItem is `waiting` and all final states are known, with none `failed` or `blocked`. |
| `130` | Interrupted by Ctrl+C. An active run completes engine cleanup before returning. |

A status read can succeed while reporting waiting or failed WorkItems. Run
exit codes use the final WorkItem states. Historical waits, intermediate
diagnostics, and aggregate milestone status do not determine the outcome.
A refusal such as a diverged base is an engine error and returns exit code `1`.

## Conversational piloting and live execution

The REPL router recognizes a closed set of status/state,
waiting/blocked, workers/providers, and run/continue requests, through the
same deterministic intent router used by `-p`. Idle status questions use
fresh engine snapshots; the router never decides worker, QA, Git, or
recovery state.

During a run, the terminal renders public engine events as they
arrive: WorkItem/DEV A/DEV B/DEV FIX/QA/Git/interruption transitions,
actual `execution.output`, neutral `execution.heartbeat`, and
`execution.output_truncated`. A failed run uses
`RunResult.diagnostics` for the available phase, worker, Ralph,
business-verdict, last-output, and next-action facts. Text and metadata
are sanitized for terminal control characters; the engine only
publishes a safe public projection, never private reasoning. No provider-specific semantic activity model is inferred. `Ctrl+C`
remains subject to engine recovery on the next run. `aido resume` and
`/resume` remain session-only. The engine P21 API is a hard prerequisite
(see `docs/ENGINE_CONTRACT.md`).

## Textual interface

When stdin and stdout are terminals, `aido`, `aido resume` and
`aido --continue` open a Textual application; otherwise the classic line
interface and its output are unchanged. The input line is docked at the
bottom, the conversation and live events scroll above (PageUp/PageDown,
mouse wheel), and Up/Down recall submitted lines. Every slash command and
recognized intent goes through the same dispatcher as the classic loop;
unrecognized requests get an explanation of what is understood.

| Key | Effect |
|---|---|
| Enter | Submit the line |
| Up/Down | Recall previous lines |
| Ctrl+O | Toggle simplified/detailed view (also during a run) |
| Ctrl+R | Refresh the AI plan quota panel (one `probe_workers()` call) |
| Ctrl+C | During a run: request the engine interruption once and wait; idle: clear a non-empty input, then press twice within 2 s to quit |
| Ctrl+D, `/exit`, `/quit` | Quit (during a run: interrupt first and wait) |
| F10 | Emergency quit that does not depend on Ctrl (interrupts a run first) |
| `/export` | Write every displayed message and the detailed event history to `$XDG_STATE_HOME/aido/exports/` (never in the project) |
| Shift+drag | The terminal's own text selection while the mouse is captured |

The simplified view shows short sentences built from real engine events
("Alice développe…", "Tests validés", "Tâche terminée"); the detailed view
shows the technical events, worker output and diagnostics from a bounded
in-memory history. The quota panel is filled once at start, in the
background, then only on Ctrl+R. After each run, a table shows the AI
execution time per provider for the current milestone, read from
`OrchestratorEngine.execution_times()`.

Workers never receive the terminal: while the interface runs, Textual reads
the terminal on a private descriptor and fd 0 points to `/dev/null`, so a
worker or a tool it starts cannot change the terminal mode or read keystrokes.
The terminal state is restored on every exit. Closing the terminal window (SIGHUP) or SIGTERM during a run
requests the engine interruption and waits for it before exiting.

## Structured output

```
--output text          # default, human-readable
--output json
--output stream-json
```

The `json`/`stream-json` shapes are `OrchestratorEngine`'s own snapshot
dataclasses, serialized directly (see `docs/ENGINE_CONTRACT.md`): a
stable API contract a script can depend on, never a parse of the
human-readable terminal rendering.

## `aido doctor` (planned, not implemented)

Purpose: diagnose whether AIDO can safely start or resume governed work. It
is not an alternative to `status`, `validate`, QA or a full provider test.

Proposed scope:

- **Installation:** installed AIDO Code, engine, Python and Ralph versions;
  dependency compatibility and availability of required executables.
- **Configuration and state:** readable global worker registry, valid worker
  profiles, accessible state stores, and relevant permission settings. An
  inaccessible or unverified component is `UNKNOWN`, not healthy by default.
- **Workers:** enabled/disabled state, declared capability and model,
  executable/authentication prerequisites, eligibility and provider state.
  Report observable quota and reset only when the provider exposes them.
- **Project (optional):** local manifest, roadmap and resources, Git state,
  active WorkItem and configured QA prerequisites. Do not execute QA or modify
  a WorkItem to diagnose it.
- **Updates:** reuse the engine's existing `check_updates()` report; never
  implement an independent updater.

Default execution should be read-only and local, with no paid model call or
worker execution. An explicit `--probe` is proposed to opt into bounded live
provider checks using the existing probing API. A project-specific mode may
be considered if a real use case requires one. Results should distinguish
`OK`, `WARNING`, `ERROR` and `UNKNOWN`, with the observed cause and a
suggested operator action. An untested model must not be reported as healthy.

Do not repair automatically, download, install, alter configuration, change
Git or update SQLite. Probe effects, cost and timeouts must be explicit.
These are proposed requirements, not flags or behavior available today. The
engine owns the underlying diagnostic facts; AIDO Code only renders its
public results. Implementation requires a separately approved milestone.

## Future commands

Only as real needs are established: background jobs, attach, logs,
stop, respawn, MCP, hooks, plugins. None of these are scoped or
designed yet.