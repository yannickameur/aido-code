# BMAX deployment and rollback

## Compatibility

This checkout targets AIDO Code v0.2.13 and requires
`ai-dev-orchestrator>=0.2.22,<0.3`, both published as GitHub Releases.

## Current local workers

The global registry on the reference host declares four local workers
(`provider: ollama`, `development` capability only): Quentin (`qwen3.5:4b`),
Gemma (`gemma4:26b-a4b`), Léo (`lfm2.5:24b`) and Lina (`lfm3:1.7b`).

- None has a `local_qualification`, so none is admitted for a governed run yet,
  and local inference also needs the engine's supervised launch. Selection
  falls back to the other providers.
- Two workers on the same model are not an independent review.
- Local workers use the host's single Ollama service (`ollama.service`); the
  former dedicated `aido-ollama.service` was removed on 2026-12-18.
- `examples/bmax-workers.yaml` is the historical M3.6 example (two Qwen
  workers). It is kept because tests load it; do not copy it as the current
  registry.

## Local configuration (reference example)

Copy the [BMAX registry example](../examples/bmax-workers.yaml) to
`$XDG_CONFIG_HOME/aido/workers.yaml`, or `~/.config/aido/workers.yaml`
when `XDG_CONFIG_HOME` is unset.

The example declares two enabled Ollama/Codex Qwen workers with distinct
`worker_id` values. Its `selection.preferred_provider: ollama` is parsed by
the same `WorkerRegistry.load` path and passed to the engine's
`WorkerSelector`; availability, capability, and author/reviewer exclusion
still govern selection. The packaged default has no local preference or
Ollama workers.

The BMAX deployment retains the operator's previous cloud configuration,
including disabled Mistral workers after noninteractive approval stalls.
Packaged defaults retain their original cloud pool.

The local endpoint is the host's main Ollama service. Its model store, context
and GPU settings are those of the system unit and its drop-ins.

The `aido` and `aido-code` launchers set `CODEX_OSS_BASE_URL` to this
endpoint's `/v1` URL unless explicitly overridden. The service may listen on
the host address only, so do not assume the loopback address answers. The
engine's supervised local launch (when `AIDO_LOCAL_INFERENCE_CONFIG` is set)
separately requires a loopback inventory endpoint. Check `/api/tags` for the
registry's models, then use `aido validate` and `aido status --probe` to verify
the project and provider.

## Worker activity versus terminal heartbeat

The frontend displays `execution.heartbeat` as “still running”. It is
informational and does not extend any deadline. Worker supervision belongs
to the installed engine. On engines with the scoped OpenAI/Codex activity
bridge, progress attributable to the current execution can renew the
360-second inactivity window even when Ralph is quiet. The absolute request
limit (900 seconds by default) does not change.

Reinstall both packages together in a fresh environment when qualifying
this change, and check both `aido version` and `aido-code version`.
Record the exact wheel sources or commits, since the frontend can remain
unchanged when only the engine behavior changes. An offline run with a fake
Codex is sufficient to check supervision; it does not certify a work item.

## Inference failure and recovery

For an Ollama `prediction aborted, token repeat limit reached` failure:
interrupt through AIDO, verify no worker remains, restart only
`sudo systemctl restart ollama.service`, check the endpoint and model,
then resume through `aido run`. Never edit SQLite or fabricate business events.

## Upgrade and rollback

1. Check that no `aido run` is active.
2. Install both release wheels in a new versioned environment and check
   `aido version`, `aido reconcile` and `aido cancel` usage there.
3. Copy the `aido` and `aido-code` launchers to a rollback directory, then
   change only the environment path in them. Keep their `PATH` and
   `CODEX_OSS_BASE_URL` lines.
4. To roll back, stop any run, then restore both copied launchers. The previous
   environment is left untouched; never downgrade packages inside one.

Engine 0.2.22 adds the `cancelled` WorkItem status: once a WorkItem is
cancelled, an older engine can no longer read that project's state.

Engine 0.2.21 adds no database schema change. A reconciliation already recorded
stays valid for older engines.
