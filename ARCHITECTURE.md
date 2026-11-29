# Architecture

AIDO Code owns the terminal UI, command and intent routing, frontend sessions,
and loading project inputs. It parses `aido.yaml` and `ROADMAP.md`, resolves
the declared resources, and loads the global worker configuration.
The [project contract](docs/PROJECT_CONTRACT.md) defines these inputs.

`EngineClient` passes a typed `ProjectConfig` and `WorkerRegistry` to
`OrchestratorEngine`. The engine selects workers, executes and recovers
WorkItems, owns project persistence, and gates delivery on independent review,
deterministic QA and Git evidence. The frontend uses the
[public engine API](docs/ENGINE_CONTRACT.md) for facts and actions.

## Session resume vs. project run/resume

`aido resume` and `aido --continue` restore the frontend session and its
optional project binding. They produce no provider or engine execution.
`aido run` and explicit run intents call `OrchestratorEngine.run()`, which
starts or resumes the project from persisted state.

## Events and interruption

The live renderer consumes the public `on_event` callback, and the final
summary uses `RunResult`. Worker output and heartbeats report activity.
Delivery decisions come from the engine's governed results. The REPL and
CLI share interruption handling. See the [event contract](docs/ENGINE_CONTRACT.md#live-events-and-graceful-interruption-p18-done).
