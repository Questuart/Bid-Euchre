"""Operator entry points must discover checkouts without a personal home path."""

import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    )


@pytest.fixture
def checkout(tmp_path):
    root = tmp_path / "checkout with spaces"
    root.mkdir()
    git(root, "init", "-b", "main")
    git(
        root,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.com",
        "commit",
        "--allow-empty",
        "-m",
        "initial",
    )
    return root


def test_overnight_discovers_script_checkout_before_dispatch(checkout, tmp_path):
    # Stop at first uv invocation: test discovery without running a research campaign.
    script_dir = checkout / "scripts/internal"
    script_dir.mkdir(parents=True)
    script = script_dir / "overnight_full_orchestrator.sh"
    shutil.copy(REPO / "scripts/internal/overnight_full_orchestrator.sh", script)
    source = script.read_text()
    discovery = source.split("log() {", 1)[0]
    probe = script_dir / "discovery.sh"
    probe.write_text(discovery + '\nprintf "%s\\n" "$PWD"\n')
    result = subprocess.run(
        ["bash", str(probe)], cwd=tmp_path, capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == str(checkout.resolve())
