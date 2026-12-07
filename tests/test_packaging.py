"""Re-verifies M1.1's WI-M1.1-01 packaging acceptance criteria
as part of this WorkItem's (WI-M1.1-04) own QA gate: the engine
dependency is declared against the renamed ``ai-dev-orchestrator``
distribution, never the old ``orchestrator`` PyPI name.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

from packaging.requirements import Requirement

import aido_code

with (Path(__file__).resolve().parent.parent / "pyproject.toml").open("rb") as pyproject_file:
    PROJECT_METADATA = tomllib.load(pyproject_file)["project"]


def test_package_version_and_python_requirement() -> None:
    assert PROJECT_METADATA["version"] == "0.2.6"
    assert aido_code.__version__ == PROJECT_METADATA["version"]
    assert PROJECT_METADATA["requires-python"] == ">=3.14,<3.15"


def test_depends_on_the_compatible_engine() -> None:
    requirements = map(Requirement, PROJECT_METADATA["dependencies"])
    dependencies = {requirement.name: requirement.specifier for requirement in requirements}
    assert "orchestrator" not in dependencies
    assert dependencies["ai-dev-orchestrator"] == ">=0.2.6,<0.2.7"
