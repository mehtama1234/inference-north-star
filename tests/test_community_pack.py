"""Tests verifying the Community Launch Pack deliverables."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_license_is_apache_2_0() -> None:
    license_path = REPO_ROOT / "LICENSE"
    assert license_path.exists(), "Missing LICENSE file"
    text = license_path.read_text(encoding="utf-8")
    assert "Apache License" in text
    assert "Version 2.0, January 2004" in text
    assert "http://www.apache.org/licenses/" in text


def test_contributing_guide_plain_english_and_complete() -> None:
    contributing_path = REPO_ROOT / "CONTRIBUTING.md"
    assert contributing_path.exists(), "Missing CONTRIBUTING.md"
    text = contributing_path.read_text(encoding="utf-8")
    lower = text.lower()

    # Required sections / instructions
    assert "pytest -q" in text
    assert "TARGET_PRESETS" in text
    assert "Coffee & Cream" in text
    assert "Zero green" in text or "zero green" in lower
    assert "pull request" in lower
    assert "Apache License 2.0" in text

    # Zero clichés, analogies, or hype words
    banned_phrases = [
        "game-changer",
        "game changer",
        "silver bullet",
        "magic",
        "under the hood",
        "out of the box",
        "seamless",
        "synergy",
        "cutting-edge",
        "cutting edge",
        "paradigm",
        "supercharge",
        "revolutionize",
        "delve",
        "think of it as",
        "like a ",
        "holy grail",
        "secret sauce",
    ]
    for phrase in banned_phrases:
        assert re.search(re.escape(phrase), lower) is None, (
            f"Banned phrase found in CONTRIBUTING.md: {phrase!r}"
        )


def test_github_actions_ci_workflow_structure() -> None:
    ci_path = REPO_ROOT / ".github" / "workflows" / "ci.yml"
    assert ci_path.exists(), "Missing .github/workflows/ci.yml"
    text = ci_path.read_text(encoding="utf-8")

    assert "on:" in text
    assert "push:" in text
    assert "pull_request:" in text
    assert "main" in text
    assert "master" in text
    assert 'python-version: "3.12"' in text
    assert "pytest -q" in text
    assert "python -m py_compile server.py north_star_cli.py" in text


def test_pyproject_metadata_scripts_and_pytest_settings() -> None:
    pyproject_path = REPO_ROOT / "pyproject.toml"
    assert pyproject_path.exists(), "Missing pyproject.toml"
    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))

    assert "setuptools" in " ".join(data["build-system"]["requires"])
    project = data["project"]
    assert project["name"] == "inference-north-star"
    assert project["version"] == "19.0.0"
    assert project["requires-python"] == ">=3.11"
    assert project["license"] == {"text": "Apache-2.0"}
    assert project["scripts"]["north-star"] == "north_star_cli:main"

    # Preserved pytest settings
    pytest_opts = data["tool"]["pytest"]["ini_options"]
    assert pytest_opts["pythonpath"] == ["."]
    assert pytest_opts["testpaths"] == ["tests"]


def test_quickstart_dry_run_exits_zero_with_valid_json() -> None:
    quickstart_path = REPO_ROOT / "quickstart.py"
    assert quickstart_path.exists(), "Missing quickstart.py"

    clean_env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"OPENAI_API_KEY", "ANTHROPIC_API_KEY", "VLLM_BASE_URL", "OLLAMA_HOST"}
    }
    proc = subprocess.run(
        [sys.executable, str(quickstart_path), "--dry-run"],
        capture_output=True,
        text=True,
        env=clean_env,
        timeout=10,
        check=False,
    )
    assert proc.returncode == 0, f"quickstart.py failed: {proc.stderr}"
    payload = json.loads(proc.stdout)
    assert payload["dry_run"] is True
    assert payload["detected_providers"] == []
    assert payload["provider_status"]["ollama"]["probe_skipped_in_dry_run"] is True
    assert payload["recommended_router_config"]["routing_mode"] == "local_simulation"
    assert "curl" in payload["snippets"]["curl_one_liner"]
    assert "OpenAI" in payload["snippets"]["python_one_liner"]


def test_quickstart_dry_run_detects_configured_upstreams() -> None:
    quickstart_path = REPO_ROOT / "quickstart.py"
    env = dict(os.environ)
    env["OPENAI_API_KEY"] = "sk-test-placeholder"
    env["ANTHROPIC_API_KEY"] = "sk-ant-test-placeholder"
    env["VLLM_BASE_URL"] = "http://127.0.0.1:8000/v1"

    proc = subprocess.run(
        [sys.executable, str(quickstart_path), "--dry-run"],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
        check=False,
    )
    assert proc.returncode == 0, f"quickstart.py failed: {proc.stderr}"
    payload = json.loads(proc.stdout)
    providers = {p["provider"] for p in payload["detected_providers"]}
    assert {"openai", "anthropic", "vllm"}.issubset(providers)
    assert payload["recommended_router_config"]["routing_mode"] == "live_upstream"
    assert len(payload["recommended_router_config"]["upstreams"]) >= 3
