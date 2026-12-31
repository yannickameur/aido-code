"""AIDO Code's process entry point."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from pathlib import Path

from aido_code.engine_client import EngineClient, EngineError, RunResult, WorkItemStatus
from aido_code.engine_plan import EnginePlanError, build_engine_plan
from aido_code.intent import Intent, interpret
from aido_code.project_command import load_project_command_context
from aido_code.project_init import (
    flutter_tracked_conflict,
    run_init,
)
from aido_code.project_manifest import ProjectManifestError
from aido_code.project_resources import ProjectResourcesError
from aido_code.readiness import ReadinessError, evaluate_readiness, load_readiness_record
from aido_code.roadmap import RoadmapError
from aido_code.i18n import LanguageError, reset_interactive_lang, resolve_lang, set_interactive_lang, t
from aido_code.live_run import INTERRUPTED_NOTICE, LiveRunRenderer, format_diagnostics, run_interruptibly
from aido_code.repl import (
    build_status_output,
    format_campaign,
    format_release,
    format_run,
    run,
    sanitize_for_terminal,
)
from aido_code.session import SessionError, SessionStore
from aido_code.session_commands import pick_session, resume_selected
from aido_code.update_view import checked_lines
from aido_code.version_info import format_versions
from orchestrator.worker_registry import WorkerRegistryError


@contextmanager
def _isolated_stdin() -> Iterator[None]:
    """Give engine children EOF on fd 0 and restore the caller's descriptor."""
    inheritable = os.get_inheritable(0)
    original = os.dup(0)
    try:
        with open(os.devnull, "rb") as empty:
            try:
                os.dup2(empty.fileno(), 0)
                yield
            finally:
                os.dup2(original, 0, inheritable=inheritable)
    finally:
        os.close(original)


def _report_prompt_run(result: RunResult, *, lang: str) -> int:
    print(format_run(result, include_events=False, include_diagnostics=False, lang=lang))
    diagnostics = format_diagnostics(
        result.diagnostics, checks=getattr(result, "check_diagnostics", ()), lang=lang,
    )
    if diagnostics:
        print(diagnostics, file=sys.stderr)

    statuses = {item.status for item in result.work_items}
    if not statuses:
        print("Error: run returned no WorkItems.", file=sys.stderr)
        return 1
    # A cancelled WorkItem is closed on purpose: it does not fail the run.
    if statuses <= {WorkItemStatus.COMPLETED, WorkItemStatus.CANCELLED}:
        return _post_merge_exit_code(result)

    incomplete = ", ".join(
        f"{sanitize_for_terminal(item.work_item_id)}={sanitize_for_terminal(item.status)}"
        + (f" ({sanitize_for_terminal(item.blocked_reason)})" if item.blocked_reason else "")
        for item in result.work_items
        if item.status not in (WorkItemStatus.COMPLETED, WorkItemStatus.CANCELLED)
    )
    if (WorkItemStatus.WAITING in statuses and statuses <= set(WorkItemStatus)
            and not statuses & {WorkItemStatus.FAILED, WorkItemStatus.BLOCKED}):
        print(f"Run waiting: {incomplete}", file=sys.stderr)
        return 3

    limit = " (cycle limit reached)" if result.reached_max_cycles else ""
    print(f"Error: run incomplete{limit}: {incomplete}", file=sys.stderr)
    return 1


def _post_merge_exit_code(result: RunResult) -> int:
    """A failed smoke campaign is a defect on the base branch: the run says so."""
    post_merge = getattr(result, "post_merge", None)
    return 1 if post_merge is not None and not post_merge.passed else 0


def _project_command(command: str, *, prompt: bool = False, lang: str = "en") -> int:
    try:
        context = load_project_command_context("aido.yaml")
        if context.manifest is not None and context.manifest.resources is not None:
            record = load_readiness_record(context.manifest.resources)
            evaluate_readiness(context, record, lang=lang)
        # Flutter pre-check (shared with the TUI): centralised detection, never
        # touches the index, generic projects not scanned. The refusal and the
        # diagnostic are identical for aido run, aido -p run and /run.
        _flutter_conflict = None
        if context.manifest is not None:
            _flutter_conflict = flutter_tracked_conflict(context.manifest.project.workspace)
        if command == "validate":
            if _flutter_conflict is not None:
                # Blocked by a tracked Flutter cache: do not announce VALID
                # or executable, only the diagnostic refusal.
                print(f"Current milestone: {context.roadmap.milestone.status}")
                print("Not executable.")
                paths = "\n".join(f"  {p}" for p in _flutter_conflict)
                print(
                    t("flutter.conflict.validate", lang=lang, paths=paths),
                    file=sys.stderr,
                )
            else:
                print("VALID")
                print(f"Current milestone: {context.roadmap.milestone.status}")
                print(
                    "Executable."
                    if context.roadmap.milestone.is_executable
                    else "Not executable."
                )
                if context.manifest is not None:
                    budget = context.manifest.dev_budget
                    print(t(
                        "validate.dev_budget" if budget.max_extensions else "validate.dev_budget_fixed",
                        lang=lang, timeout=budget.timeout_seconds, step=budget.extension_seconds,
                        count=budget.max_extensions, ceiling=budget.ceiling_seconds,
                    ))
                stages = [qa.stage for qa in context.roadmap.milestone.qa_commands]
                if any(stage != "workitem" for stage in stages):
                    print(t(
                        "validate.campaigns", lang=lang, workitem=stages.count("workitem"),
                        post_merge=stages.count("post_merge"), release=stages.count("release"),
                    ))
            return 0
        if not context.roadmap.milestone.is_executable:
            print("Error: Current milestone is DRAFT. Not executable.", file=sys.stderr)
            return 1
        if _flutter_conflict is not None:
            paths = "\n".join(f"  {p}" for p in _flutter_conflict)
            print(
                t("flutter.conflict.run", lang=lang, paths=paths),
                file=sys.stderr,
            )
            return 1
        plan = build_engine_plan(context.manifest, context.roadmap, context.resources)
        stdin = _isolated_stdin() if prompt else nullcontext()
        progress = sys.stderr if prompt else sys.stdout
        with stdin, EngineClient.from_config(plan, worker_registry=context.worker_registry) as client:
            result: RunResult | None = run_interruptibly(client, LiveRunRenderer(progress, lang=lang))
            if result is None:
                print(INTERRUPTED_NOTICE, file=sys.stderr)
                return 130
            if not prompt:
                print(format_run(result, include_events=False, lang=lang))
        return _report_prompt_run(result, lang=lang) if prompt else _post_merge_exit_code(result)
    except (ProjectManifestError, RoadmapError, ProjectResourcesError,
            WorkerRegistryError, EnginePlanError, EngineError, ReadinessError,
            OSError, ValueError) as exc:
        print(f"Error: {sanitize_for_terminal(exc) if prompt else exc}", file=sys.stderr)
        return 1


_RECONCILE_USAGE = (
    "reconcile <work-item-id> (--dry-run | --reason <text>) [--requalify-with-merged-checks]"
)


def _parse_reconcile(args: list[str]) -> dict | None:
    """``None`` for any usage error."""
    options: dict = {"reason": None, "dry_run": False, "requalify_with_merged_checks": False}
    ids: list[str] = []
    rest = list(args)
    while rest:
        arg = rest.pop(0)
        if arg in ("--dry-run", "--requalify-with-merged-checks"):
            options[arg[2:].replace("-", "_")] = True
        elif arg == "--reason" and rest and not rest[0].startswith("-"):
            options["reason"] = rest.pop(0)
        elif arg.startswith("--reason="):
            options["reason"] = arg[len("--reason="):]
        elif arg.startswith("-"):
            return None
        else:
            ids.append(arg)
    if len(ids) != 1 or not (options["dry_run"] or (options["reason"] or "").strip()):
        return None
    return {"work_item_id": ids[0], **options}


def _reconcile_command(*, work_item_id: str, **options) -> int:
    """Records a delivery merged outside the engine. Never launches a worker."""
    try:
        context = load_project_command_context("aido.yaml")
        if not context.roadmap.milestone.is_executable:
            print("Error: Current milestone is DRAFT. Not executable.", file=sys.stderr)
            return 1
        plan = build_engine_plan(context.manifest, context.roadmap, context.resources)
        with EngineClient.from_config(plan, worker_registry=context.worker_registry) as client:
            result = client.reconcile_delivery(work_item_id, **options)
    except (ProjectManifestError, RoadmapError, ProjectResourcesError,
            WorkerRegistryError, EnginePlanError, EngineError, OSError, ValueError) as exc:
        print(f"Error: {sanitize_for_terminal(exc)}", file=sys.stderr)
        return 1

    safe = sanitize_for_terminal
    print(f"{safe(result.work_item_id)}: {result.outcome}")
    print(f"  evaluated candidate: {safe(result.candidate_sha)}")
    print(f"  integrated commit:   {safe(result.integrated_sha)}")
    if result.qa_sha:
        print(f"  QA PASS recorded on: {safe(result.qa_sha)}")
    if result.incident:
        print(f"  recorded incident:   {safe(result.incident)}")
    if result.differing_files:
        print(f"  differs from candidate: {', '.join(safe(f) for f in result.differing_files)}")
    if result.outcome == "requalification_required":
        print("A new QA run on the integrated commit is required. Review these files, "
              "then use --requalify-with-merged-checks.")
        return 3
    if options["dry_run"]:
        print("Preflight only: nothing was written.")
    return 0


_CANCEL_USAGE = "cancel <work-item-id> (--dry-run | --reason <text>)"


def _parse_cancel(args: list[str]) -> dict | None:
    """Same arguments as ``reconcile``, without its QA option."""
    parsed = _parse_reconcile(args)
    if parsed is None or parsed.pop("requalify_with_merged_checks"):
        return None
    return parsed


def _cancel_command(*, work_item_id: str, **options) -> int:
    """Closes a WorkItem that must not run again. Never launches a worker.
    Accepted on a DRAFT milestone: closing a lot is when it gets drafted."""
    try:
        context = load_project_command_context("aido.yaml")
        plan = build_engine_plan(context.manifest, context.roadmap, context.resources)
        with EngineClient.from_config(plan, worker_registry=context.worker_registry) as client:
            result = client.cancel_work_item(work_item_id, **options)
    except (ProjectManifestError, RoadmapError, ProjectResourcesError,
            WorkerRegistryError, EnginePlanError, EngineError, OSError, ValueError) as exc:
        print(f"Error: {sanitize_for_terminal(exc)}", file=sys.stderr)
        return 1

    safe = sanitize_for_terminal
    print(f"{safe(result.work_item_id)}: {result.outcome}")
    if result.outcome == "already_cancelled":
        return 0
    print(f"  previous status: {safe(result.previous_status)}")
    print(f"  open records:    {result.executions_closed} execution(s), "
          f"{result.qa_runs_closed} QA run(s), {result.waits_closed} wait(s)")
    if result.work_branch:
        print(f"  work branch:     {safe(result.work_branch)} (Git left untouched)")
    if options["dry_run"]:
        print("Preflight only: nothing was written.")
    return 0


_REOPEN_USAGE = "reopen <work-item-id> --reason <text>"


def _parse_reopen(args: list[str]) -> dict | None:
    parsed = _parse_cancel(args)
    if parsed is None or parsed.pop("dry_run"):
        return None
    return parsed


def _reopen_command(*, work_item_id: str, reason: str) -> int:
    """Lets the next run resume a failed WorkItem. Never launches a worker."""
    try:
        context = load_project_command_context("aido.yaml")
        if not context.roadmap.milestone.is_executable:
            print("Error: Current milestone is DRAFT. Not executable.", file=sys.stderr)
            return 1
        plan = build_engine_plan(context.manifest, context.roadmap, context.resources)
        with EngineClient.from_config(plan, worker_registry=context.worker_registry) as client:
            result = client.reopen_work_item(work_item_id, reason=reason)
    except (ProjectManifestError, RoadmapError, ProjectResourcesError,
            WorkerRegistryError, EnginePlanError, EngineError, OSError, ValueError) as exc:
        print(f"Error: {sanitize_for_terminal(exc)}", file=sys.stderr)
        return 1
    print(f"{sanitize_for_terminal(result.work_item_id)}: {sanitize_for_terminal(result.status)}")
    print("The next run resumes it from its recorded work.")
    return 0


_APPROVE_USAGE = (
    "approve-test-change <work-item-id> --file <path> --commit <full-sha> (--dry-run | --reason <text>)"
)


def _parse_approve(args: list[str]) -> dict | None:
    """``cancel`` arguments plus exactly one ``--file`` and one ``--commit``."""
    found: dict[str, str] = {}
    rest: list[str] = []
    pending = list(args)
    while pending:
        arg = pending.pop(0)
        if arg == "--reason" and pending:
            rest += [arg, pending.pop(0)]
        elif arg in ("--file", "--commit"):
            if arg in found or not pending or pending[0].startswith("-"):
                return None
            found[arg] = pending.pop(0)
        else:
            rest.append(arg)
    parsed = _parse_cancel(rest)
    if parsed is None or len(found) != 2:
        return None
    return {**parsed, "path": found["--file"], "commit_sha": found["--commit"]}


def _approve_command(*, work_item_id: str, **options) -> int:
    """Approves one exact change of one protected test. Never launches a worker."""
    try:
        context = load_project_command_context("aido.yaml")
        if not context.roadmap.milestone.is_executable:
            print("Error: Current milestone is DRAFT. Not executable.", file=sys.stderr)
            return 1
        plan = build_engine_plan(context.manifest, context.roadmap, context.resources)
        with EngineClient.from_config(plan, worker_registry=context.worker_registry) as client:
            result = client.approve_test_change(work_item_id, **options)
    except (ProjectManifestError, RoadmapError, ProjectResourcesError,
            WorkerRegistryError, EnginePlanError, EngineError, OSError, ValueError) as exc:
        print(f"Error: {sanitize_for_terminal(exc)}", file=sys.stderr)
        return 1

    safe = sanitize_for_terminal
    print(f"{safe(result.work_item_id)}: {result.outcome}")
    print(f"  file:          {safe(result.path)}")
    print(f"  base commit:   {safe(result.base_sha)}")
    print(f"  commit:        {safe(result.commit_sha)}")
    print(f"  sha256 before: {result.digest_before}")
    print(f"  sha256 after:  {result.digest_after}")
    for line in result.diff.splitlines():
        print(safe(line))
    if options["dry_run"]:
        print("Preflight only: nothing was written.")
    return 0


_CAMPAIGN_USAGE = "campaign (post_merge | release) [--rerun]"
_RELEASE_USAGE = "release [--rerun]"


def _campaign_command(*, stage: str | None, rerun: bool, lang: str) -> int:
    """Plays a campaign (``stage``) or the release gate (``None``) on the
    checked-out commit. Never launches a worker, tags or pushes."""
    try:
        context = load_project_command_context("aido.yaml")
        if not context.roadmap.milestone.is_executable:
            print("Error: Current milestone is DRAFT. Not executable.", file=sys.stderr)
            return 1
        plan = build_engine_plan(context.manifest, context.roadmap, context.resources)
        renderer = LiveRunRenderer(sys.stdout, lang=lang)
        with EngineClient.from_config(plan, worker_registry=context.worker_registry) as client:
            if stage is None:
                release = client.release(rerun=rerun, on_event=renderer)
                print(format_release(release, lang=lang))
                return 0 if release.passed else 1
            report = client.run_campaign(stage, rerun=rerun, on_event=renderer)
            print(format_campaign(report, lang=lang))
            return 0 if report.passed else 1
    except KeyboardInterrupt:
        print(t("campaign.interrupted", lang), file=sys.stderr)
        return 130
    except (ProjectManifestError, RoadmapError, ProjectResourcesError,
            WorkerRegistryError, EnginePlanError, EngineError, OSError, ValueError) as exc:
        print(f"Error: {sanitize_for_terminal(exc)}", file=sys.stderr)
        return 1


def _status_command(*, probe: bool, lang: str = "en") -> int:
    try:
        print(build_status_output("aido.yaml", probe=probe, lang=lang))
        return 0
    except (ProjectManifestError, RoadmapError, ProjectResourcesError,
            WorkerRegistryError, EnginePlanError, EngineError, OSError, ValueError) as exc:
        print(f"Error: {sanitize_for_terminal(exc)}", file=sys.stderr)
        return 1


def _program_name() -> str:
    return Path(sys.argv[0]).name or "aido"


def _extract_lang(argv: list[str]) -> tuple[list[str], str | None]:
    """Removes ``--lang <value>`` / ``--lang=<value>`` wherever it appears;
    the last occurrence wins. A bare trailing ``--lang`` yields ``""``
    (an invalid value)."""
    rest: list[str] = []
    value: str | None = None
    index = 0
    while index < len(argv):
        arg = argv[index]
        if arg == "--lang":
            value = argv[index + 1] if index + 1 < len(argv) else ""
            index += 2
            continue
        if arg.startswith("--lang="):
            value = arg[len("--lang="):]
        else:
            rest.append(arg)
        index += 1
    return rest, value


def _interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def _run_interactive(session, store, lang: str) -> None:
    """Textual app on a TTY; the classic loop otherwise (Textual is then
    never imported)."""
    token = set_interactive_lang(lang)
    try:
        if _interactive():
            from aido_code.repl import ReplState
            from aido_code.tui import run_tui

            run_tui(ReplState(session=session, store=store), lang)
        else:
            run(sys.stdin, sys.stdout, session=session, session_store=store)
    finally:
        reset_interactive_lang(token)


def _prompt_command(request: str, lang: str) -> int:
    intent = interpret(request, noninteractive=True).intent
    if intent is Intent.STATUS:
        return _status_command(probe=False, lang=lang)
    if intent is Intent.RUN:
        return _project_command("run", prompt=True, lang=lang)
    print(f"Error: unsupported request: {sanitize_for_terminal(request)}", file=sys.stderr)
    return 2


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]

    prog = _program_name()

    argv, lang_arg = _extract_lang(list(argv))
    try:
        # An unqualified CLI invocation keeps its established English output.
        # Catalog lookup itself defaults to French; explicit CLI/environment
        # selection controls the interactive language.
        interface = (not argv or argv[0] in ("resume", "--continue", "-c")) and _interactive()
        default = "fr" if interface else "en"
        lang = resolve_lang(lang_arg, {"AIDO_LANG": os.environ.get("AIDO_LANG", default)})
    except LanguageError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if argv and argv[0] == "-p":
        if len(argv) > 2 or (len(argv) == 2 and argv[1].startswith("-")):
            print(f"Error: usage: {prog} -p [request]", file=sys.stderr)
            return 2
        if len(argv) == 2:
            request = argv[1]
        else:
            try:
                if sys.stdin.isatty():
                    print(f"Error: usage: {prog} -p [request]", file=sys.stderr)
                    return 2
                request = sys.stdin.read()
            except KeyboardInterrupt:
                print(INTERRUPTED_NOTICE, file=sys.stderr)
                return 130
            except (OSError, UnicodeError, ValueError) as exc:
                print(f"Error: could not read request: {sanitize_for_terminal(exc)}", file=sys.stderr)
                return 1
        request = request.strip()
        if not request or len(request.splitlines()) != 1:
            print(f"Error: usage: {prog} -p [request]", file=sys.stderr)
            return 2
        try:
            return _prompt_command(request, lang)
        except KeyboardInterrupt:
            print(INTERRUPTED_NOTICE, file=sys.stderr)
            return 130

    if argv and argv[0] in ("version", "v"):
        if argv[1:] not in ([], ["--check"]):
            print(f"Error: usage: {prog} {argv[0]} [--check]", file=sys.stderr)
            return 2
        print(format_versions())
        if argv[1:]:
            print("\n".join(map(sanitize_for_terminal, checked_lines(lang=lang))))
        return 0

    if argv and argv[0] == "init":
        flutter = False
        args = argv[1:]
        if "--flutter" in args:
            flutter = True
            args.remove("--flutter")
        if len(args) != 2:
            print(
                f"Error: usage: {prog} init [--flutter] <parent-path> <project-name>",
                file=sys.stderr,
            )
            return 2
        try:
            if flutter:
                return run_init(args[0], args[1], flutter=True)
            return run_init(args[0], args[1])
        except (OSError, ValueError) as exc:
            print(f"Error: could not initialize project: {exc}", file=sys.stderr)
            return 1

    if argv and argv[0] in ("validate", "run"):
        if len(argv) != 1:
            print(f"Error: usage: {prog} {argv[0]}", file=sys.stderr)
            return 2
        return _project_command(argv[0], lang=lang)

    if argv and argv[0] == "reconcile":
        parsed = _parse_reconcile(argv[1:])
        if parsed is None:
            print(f"Error: usage: {prog} {_RECONCILE_USAGE}", file=sys.stderr)
            return 2
        return _reconcile_command(**parsed)

    if argv and argv[0] == "cancel":
        parsed = _parse_cancel(argv[1:])
        if parsed is None:
            print(f"Error: usage: {prog} {_CANCEL_USAGE}", file=sys.stderr)
            return 2
        return _cancel_command(**parsed)

    if argv and argv[0] == "reopen":
        parsed = _parse_reopen(argv[1:])
        if parsed is None:
            print(f"Error: usage: {prog} {_REOPEN_USAGE}", file=sys.stderr)
            return 2
        return _reopen_command(**parsed)

    if argv and argv[0] == "approve-test-change":
        parsed = _parse_approve(argv[1:])
        if parsed is None:
            print(f"Error: usage: {prog} {_APPROVE_USAGE}", file=sys.stderr)
            return 2
        return _approve_command(**parsed)

    if argv and argv[0] in ("campaign", "release"):
        args = argv[1:]
        rerun = "--rerun" in args
        args = [arg for arg in args if arg != "--rerun"]
        if argv[0] == "release":
            if args:
                print(f"Error: usage: {prog} {_RELEASE_USAGE}", file=sys.stderr)
                return 2
            return _campaign_command(stage=None, rerun=rerun, lang=lang)
        if args not in (["post_merge"], ["release"]):
            print(f"Error: usage: {prog} {_CAMPAIGN_USAGE}", file=sys.stderr)
            return 2
        return _campaign_command(stage=args[0], rerun=rerun, lang=lang)

    if argv and argv[0] == "status":
        if len(argv) == 1:
            return _status_command(probe=False, lang=lang)
        if len(argv) == 2 and argv[1] == "--probe":
            return _status_command(probe=True, lang=lang)
        print(f"Error: usage: {prog} status [--probe]", file=sys.stderr)
        return 2

    if argv and (argv[0] == "resume" or argv[0] in ("--continue", "-c")):
        if (argv[0] == "resume" and len(argv) > 2) or (argv[0] != "resume" and len(argv) != 1):
            print(f"Error: usage: {prog} resume [session-id] | {prog} --continue", file=sys.stderr)
            return 2
        store = SessionStore()
        try:
            if argv[0] == "resume":
                session_id = argv[1] if len(argv) == 2 else pick_session(store, sys.stdin, sys.stdout, lang=lang)
                if session_id is None:
                    return 0
            else:
                latest = store.latest()
                if latest is None:
                    print("Error: no sessions found to continue.", file=sys.stderr)
                    return 1
                session_id = latest.session_id
            session = resume_selected(store, session_id)
        except (SessionError, OSError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(t("session.resumed", lang, session_id=session.session_id))
        _run_interactive(session, store, lang)
        return 0

    if argv:
        print(
            "Error: unrecognized argument(s): "
            f"{' '.join(argv)}. {prog} only accepts "
            "'-p [request]', 'init <parent-path> <project-name>', 'validate', 'run', 'reconcile <work-item-id>', 'cancel <work-item-id>', "
            "'reopen <work-item-id>', 'approve-test-change <work-item-id>', "
            "'campaign <post_merge|release>', 'release', "
            "'status [--probe]', "
            "'resume', 'version [--check]', 'v', or '--continue'; "
            "run it with none to start the REPL.",
            file=sys.stderr,
        )
        return 2

    project_path = None
    if Path("aido.yaml").is_file():
        try:
            load_project_command_context("aido.yaml")
        except (ProjectManifestError, RoadmapError, ProjectResourcesError,
                WorkerRegistryError, OSError, ValueError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        project_path = Path.cwd()
    store = SessionStore()
    try:
        session = store.create(project_path)
    except (SessionError, OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    _run_interactive(session, store, lang)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
