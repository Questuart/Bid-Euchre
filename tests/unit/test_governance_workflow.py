"""Regression tests for the governance workflow structure."""

from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
GOVERNANCE_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "governance.yml"


class TestGovernanceWorkflowStructure:
    """Validate governance required-check behavior for dashboard chores."""

    def setup_method(self) -> None:
        self.workflow = yaml.safe_load(GOVERNANCE_WORKFLOW.read_text())

    def test_governance_job_always_runs(self) -> None:
        """`governance` is a required check, so it must report on every PR."""
        assert "if" not in self.workflow["jobs"]["governance"]
