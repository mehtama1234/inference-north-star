"""Documentation sync tests for Inference North Star v11.0.0."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README_PATH = ROOT / "README.md"
CHANGELOG_PATH = ROOT / "CHANGELOG.md"

REQUIRED_V11_REFERENCES = (
    "/ops.html",
    "/api-docs.html",
    "deploy/helm",
    "deploy/terraform",
    "deploy/monitoring",
    "north_star_sdk.py",
    "north_star_client.mjs",
    "v11.0.0",
)


def test_docs_files_exist() -> None:
    assert README_PATH.is_file(), "README.md must exist at repository root"
    assert CHANGELOG_PATH.is_file(), "CHANGELOG.md must exist at repository root"


def test_readme_references_all_v11_entrypoints() -> None:
    content = README_PATH.read_text(encoding="utf-8")
    missing = [ref for ref in REQUIRED_V11_REFERENCES if ref not in content]
    assert not missing, f"README.md is missing v11.0.0 references: {missing}"


def test_readme_epistemic_honesty_boundary() -> None:
    content = README_PATH.read_text(encoding="utf-8")
    assert "gateway_http_measured_locally: true" in content
    assert "measured_on_silicon: false" in content


def test_changelog_covers_v1_through_v11() -> None:
    content = CHANGELOG_PATH.read_text(encoding="utf-8")
    for major in range(1, 12):
        tag = f"v{major}.0.0"
        assert tag in content, f"CHANGELOG.md must document release {tag}"


def test_changelog_references_all_v11_entrypoints() -> None:
    content = CHANGELOG_PATH.read_text(encoding="utf-8")
    missing = [ref for ref in REQUIRED_V11_REFERENCES if ref not in content]
    assert not missing, f"CHANGELOG.md is missing v11.0.0 references: {missing}"
