"""Opt-in launch-preflight readiness checks (WI-ONB-02).

A small, versioned readiness record lives in a project's ``resources/``
directory (``resources/readiness.yaml``). Its presence opts the project
into pre-launch readiness evaluation: declared language expectation,
visual review requirements/references for UI, and required test commands
in the existing ROADMAP QA format.

The shared evaluation runs before any engine construction or provider
contact, across CLI validate/run, ``-p`` run, and interactive
validate/run. It requires reachable declared references, required QA for
an opted-in project, and distinct eligible development/review candidates
(using released engine APIs via the AIDO ``WorkerRegistry`` — never a
competing worker selector, never picking a worker). For a required
visual review, since the engine cannot guarantee automated assignment to
a reviewer who can inspect a PNG, an explicit independent manual
reviewer/evidence path is required or the project blocks; a registry
label or plain text result is not proof of vision.

Existing projects without the record retain the legacy exit status and
output contract. Unknown or invalid opt-in settings fail clearly, never
silently default.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import yaml

if TYPE_CHECKING:
    from aido_code.project_command import ProjectCommandContext


class ReadinessError(Exception):
    """A readiness blocker: a clear reason plus a remedy for the operator."""


@dataclass(frozen=True, slots=True)
class ReadinessBlocker:
    """One documented blocker: why the project is not ready and how to fix it."""

    reason: str
    remedy: str


@dataclass(frozen=True, slots=True)
class VisualReview:
    """Visual review requirements for a UI project."""

    required: bool
    references: tuple[str, ...]
    manual_reviewer: str | None
    evidence: str | None


@dataclass(frozen=True, slots=True)
class ReadinessQA:
    """One required test command, in the existing ROADMAP QA format."""

    kind: str
    required: bool
    timeout: int | None
    argv: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ReadinessRecord:
    """A versioned readiness record (schema_version == 1)."""

    schema_version: int
    language: str | None
    visual_review: VisualReview | None
    qa: tuple[ReadinessQA, ...]


_READINESS_FILENAME = "readiness.yaml"
_SUPPORTED_SCHEMA_VERSION = 1
_LANGUAGES = ("fr", "en")
_DEVELOPMENT_CAPABILITY = "development"
_REVIEW_CAPABILITY = "review"


def load_readiness_record(resources_dir: Path) -> ReadinessRecord | None:
    """Discover the versioned readiness record at ``resources/readiness.yaml``,
    safely confined within the workspace (``resources_dir`` is already
    confined by manifest parsing).

    Returns ``None`` when absent — legacy project, no readiness checks,
    legacy exit status and output contract unchanged.
    """
    record_path = resources_dir / _READINESS_FILENAME
    if not record_path.is_file():
        return None
    try:
        text = record_path.read_text()
    except OSError as exc:
        raise ReadinessError(f"could not read readiness record {record_path}: {exc}") from exc
    try:
        document = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ReadinessError(f"invalid readiness record YAML: {exc}") from exc
    return _parse_readiness_record(document)


def _parse_readiness_record(document: object) -> ReadinessRecord:
    if not isinstance(document, dict):
        raise ReadinessError("readiness record must be a YAML mapping")
    unknown = set(document) - {"schema_version", "language", "visual_review", "qa"}
    if unknown:
        raise ReadinessError(
            "unknown readiness record field(s): "
            f"{sorted(map(str, unknown))!r} — allowed: schema_version, language, visual_review, qa"
        )
    schema_version = document.get("schema_version")
    if type(schema_version) is not int or schema_version != _SUPPORTED_SCHEMA_VERSION:
        raise ReadinessError(
            f"unsupported readiness record schema_version {schema_version!r} — this version of "
            f"AIDO only supports {_SUPPORTED_SCHEMA_VERSION}"
        )
    language = document.get("language")
    if language is not None:
        if not isinstance(language, str) or language not in _LANGUAGES:
            raise ReadinessError(
                f"invalid language {language!r} — expected one of: {', '.join(_LANGUAGES)}"
            )
    visual_review = _parse_visual_review(document.get("visual_review"))
    qa = _parse_qa(document.get("qa"))
    return ReadinessRecord(
        schema_version=schema_version,
        language=language,
        visual_review=visual_review,
        qa=qa,
    )


def _parse_visual_review(value: object) -> VisualReview | None:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ReadinessError("visual_review must be a mapping")
    unknown = set(value) - {"required", "references", "manual_reviewer", "evidence"}
    if unknown:
        raise ReadinessError(
            f"unknown visual_review field(s): {sorted(map(str, unknown))!r}"
        )
    required = value.get("required", False)
    if not isinstance(required, bool):
        raise ReadinessError(
            f"visual_review.required must be a boolean, got {required!r}"
        )
    references_raw = value.get("references", ())
    if not isinstance(references_raw, list) or not all(
        isinstance(r, str) and r.strip() for r in references_raw
    ):
        raise ReadinessError("visual_review.references must be a list of non-empty strings")
    references = tuple(references_raw)
    manual_reviewer = value.get("manual_reviewer")
    if manual_reviewer is not None and (
        not isinstance(manual_reviewer, str) or not manual_reviewer.strip()
    ):
        raise ReadinessError("visual_review.manual_reviewer must be a non-empty string")
    evidence = value.get("evidence")
    if evidence is not None and (
        not isinstance(evidence, str) or not evidence.strip()
    ):
        raise ReadinessError("visual_review.evidence must be a non-empty string")
    return VisualReview(
        required=required,
        references=references,
        manual_reviewer=manual_reviewer,
        evidence=evidence,
    )


def _parse_qa(value: object) -> tuple[ReadinessQA, ...]:
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ReadinessError("qa must be a list")
    items: list[ReadinessQA] = []
    for index, entry in enumerate(value):
        context = f"qa[{index}]"
        if not isinstance(entry, dict):
            raise ReadinessError(f"{context} must be a mapping")
        unknown = set(entry) - {"kind", "required", "timeout", "argv"}
        if unknown:
            raise ReadinessError(
                f"{context}: unknown field(s) {sorted(map(str, unknown))!r}"
            )
        kind = _require_str(entry, "kind", context)
        required_raw = entry.get("required", False)
        if not isinstance(required_raw, bool):
            raise ReadinessError(
                f"{context}: 'required' must be a boolean, got {required_raw!r}"
            )
        timeout = entry.get("timeout")
        if timeout is not None and (
            not isinstance(timeout, int) or isinstance(timeout, bool) or timeout <= 0
        ):
            raise ReadinessError(
                f"{context}: 'timeout' must be a positive integer, got {timeout!r}"
            )
        argv_raw = entry.get("argv", ())
        if not isinstance(argv_raw, list) or not all(
            isinstance(a, str) and a.strip() for a in argv_raw
        ):
            raise ReadinessError(f"{context}: 'argv' must be a list of non-empty strings")
        items.append(
            ReadinessQA(
                kind=kind,
                required=required_raw,
                timeout=timeout,
                argv=tuple(argv_raw),
            )
        )
    return tuple(items)


def _require_str(data: dict, key: str, context: str) -> str:
    if key not in data:
        raise ReadinessError(f"{context}: missing required field {key!r}")
    value = data[key]
    if not isinstance(value, str) or not value.strip():
        raise ReadinessError(
            f"{context}: field {key!r} must be a non-empty string, got {value!r}"
        )
    return value


def evaluate_readiness(
    context: "ProjectCommandContext",
    record: ReadinessRecord | None,
    *,
    lang: str | None = None,
) -> None:
    """Shared local readiness evaluation for an opted-in project.

    Runs before any engine construction or provider contact. Raises
    ``ReadinessError`` with a reason/remedy for each blocker. When
    ``record`` is ``None`` (no readiness record — legacy project), this
    is a no-op: legacy exit status and output contract unchanged.
    """
    if record is None:
        return

    blockers: list[ReadinessBlocker] = []

    # 1. Language expectation vs the effective CLI/environment language.
    if record.language is not None and lang is not None and lang != record.language:
        blockers.append(
            ReadinessBlocker(
                reason=(
                    f"readiness record expects launch language {record.language!r} but the "
                    f"effective language is {lang!r}"
                ),
                remedy=(
                    f"re-run with --lang {record.language} or set AIDO_LANG={record.language}"
                ),
            )
        )

    # 2. Required QA for an opted-in project.
    if not context.roadmap.milestone.qa_commands:
        blockers.append(
            ReadinessBlocker(
                reason="opted-in project declares no QA commands in ROADMAP.md",
                remedy=(
                    "add a ### QA section to ROADMAP.md with at least one required test command"
                ),
            )
        )

    # 3. Distinct eligible development/review candidates, using released
    #    engine API (WorkerRegistry.enabled_workers() -> Worker.capabilities).
    #    No WorkerSelector import, no worker selection — existence only.
    workers = context.worker_registry.enabled_workers()
    dev_workers = [w for w in workers if _DEVELOPMENT_CAPABILITY in w.capabilities]
    review_workers = [w for w in workers if _REVIEW_CAPABILITY in w.capabilities]
    distinct = any(
        d.worker_id != r.worker_id for d in dev_workers for r in review_workers
    )
    if not dev_workers:
        blockers.append(
            ReadinessBlocker(
                reason="no enabled worker declares the 'development' capability",
                remedy=(
                    "configure an enabled worker with capability 'development' in AIDO's "
                    "worker registry"
                ),
            )
        )
    if not review_workers:
        blockers.append(
            ReadinessBlocker(
                reason="no enabled worker declares the 'review' capability",
                remedy=(
                    "configure an enabled worker with capability 'review' in AIDO's "
                    "worker registry"
                ),
            )
        )
    elif dev_workers and review_workers and not distinct:
        blockers.append(
            ReadinessBlocker(
                reason="development and review candidates are not distinct workers",
                remedy=(
                    "configure at least two distinct enabled workers: one for development, "
                    "a different one for review"
                ),
            )
        )

    # 4. Visual review: reachable declared references + independent manual path.
    workspace = context.manifest.project.workspace
    if record.visual_review is not None:
        for ref in record.visual_review.references:
            candidate = _resolve_confined(ref, workspace=workspace)
            if not candidate.is_file():
                blockers.append(
                    ReadinessBlocker(
                        reason=f"declared visual review reference {ref!r} is not reachable",
                        remedy=(
                            f"add {ref!r} to the project and declare it in ROADMAP.md ## Sources"
                        ),
                    )
                )
        if record.visual_review.required:
            # The engine cannot guarantee automated assignment to a reviewer who
            # can inspect a PNG; a registry label is not proof of vision.
            if not record.visual_review.manual_reviewer or not record.visual_review.evidence:
                blockers.append(
                    ReadinessBlocker(
                        reason=(
                            "visual review is required but no independent manual reviewer/evidence "
                            "path is documented"
                        ),
                        remedy=(
                            "add manual_reviewer (independent operator) and evidence (verification "
                            "protocol) to the readiness record's visual_review section, or set "
                            "visual_review.required: false"
                        ),
                    )
                )

    if blockers:
        detail = "\n".join(f"- {b.reason}  Remedy: {b.remedy}" for b in blockers)
        raise ReadinessError(f"project is not ready to launch:\n{detail}")


def _resolve_confined(raw: str, *, workspace: Path) -> Path:
    """Resolve a workspace-relative path, confined within workspace."""
    source = Path(raw)
    if source.is_absolute() or ".." in source.parts:
        raise ReadinessError(
            f"{raw!r} must be a workspace-relative path without '..' traversal"
        )
    candidate = workspace / source
    resolved = candidate.resolve()
    if resolved != workspace and workspace not in resolved.parents:
        raise ReadinessError(
            f"{raw!r} resolves outside workspace {workspace} — no '..' traversal or "
            "symlink escape is allowed"
        )
    return resolved
