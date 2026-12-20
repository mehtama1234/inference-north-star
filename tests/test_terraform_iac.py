"""Validation tests for the Inference North Star Terraform IaC module."""

from pathlib import Path
import re

import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent
TF_DIR = REPO_ROOT / "deploy" / "terraform"
REQUIRED_FILES = [
    "variables.tf",
    "main.tf",
    "outputs.tf",
    "README.md",
]


def _strip_hcl_comments(text: str) -> str:
    """Remove single-line (# and //) comments for structural HCL checks."""
    cleaned_lines = []
    for line in text.splitlines():
        stripped = line.lstrip()
        if stripped.startswith("#") or stripped.startswith("//"):
            continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def _assert_balanced_braces(text: str, filename: str) -> None:
    """Verify that curly braces in an HCL file are strictly balanced."""
    depth = 0
    in_string = False
    escaped = False
    for ch in text:
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_string:
            escaped = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            assert depth >= 0, f"Unmatched closing brace in {filename}"
    assert depth == 0, f"Unbalanced braces in {filename}: remaining depth={depth}"


@pytest.mark.parametrize("filename", REQUIRED_FILES)
def test_terraform_files_exist(filename: str) -> None:
    path = TF_DIR / filename
    assert path.is_file(), f"Expected Terraform file to exist: {path}"
    assert path.read_text(encoding="utf-8").strip(), f"File is empty: {path}"


@pytest.mark.parametrize("filename", ["variables.tf", "main.tf", "outputs.tf"])
def test_hcl_braces_balanced(filename: str) -> None:
    content = (TF_DIR / filename).read_text(encoding="utf-8")
    _assert_balanced_braces(_strip_hcl_comments(content), filename)


def test_variables_defined() -> None:
    content = (TF_DIR / "variables.tf").read_text(encoding="utf-8")
    for var_name in ("region", "vpc_cidr", "air_gapped_mode", "environment", "cluster_name"):
        assert f'variable "{var_name}"' in content
    assert '"10.42.0.0/16"' in content
    assert '"prod"' in content
    assert '"inference-north-star"' in content


def test_private_subnets_disable_public_ip() -> None:
    content = (TF_DIR / "main.tf").read_text(encoding="utf-8")
    assert 'resource "aws_vpc" "north_star"' in content
    assert 'resource "aws_subnet" "private_a"' in content
    assert 'resource "aws_subnet" "private_b"' in content
    matches = re.findall(r"map_public_ip_on_launch\s*=\s*false", content)
    assert len(matches) >= 2, "Both private subnets must set map_public_ip_on_launch = false"


def test_kms_key_rotation_enabled() -> None:
    content = (TF_DIR / "main.tf").read_text(encoding="utf-8")
    assert 'resource "aws_kms_key" "evidence_store"' in content
    assert re.search(r"enable_key_rotation\s*=\s*true", content), (
        "aws_kms_key.evidence_store must set enable_key_rotation = true"
    )


def test_gateway_security_group_port_8765_and_zero_public_egress() -> None:
    content = (TF_DIR / "main.tf").read_text(encoding="utf-8")
    assert 'resource "aws_security_group" "gateway_sg"' in content
    assert re.search(r"from_port\s*=\s*8765", content)
    assert re.search(r"to_port\s*=\s*8765", content)
    assert "0.0.0.0/0" not in content, "main.tf must contain zero 0.0.0.0/0 egress rules"


def test_vpc_interface_endpoints_defined() -> None:
    content = (TF_DIR / "main.tf").read_text(encoding="utf-8")
    assert "com.amazonaws.${var.region}.ecr.api" in content
    assert "com.amazonaws.${var.region}.s3" in content
    assert 'vpc_endpoint_type   = "Interface"' in content or re.search(
        r'vpc_endpoint_type\s*=\s*"Interface"', content
    )


def test_outputs_defined() -> None:
    content = (TF_DIR / "outputs.tf").read_text(encoding="utf-8")
    for output_name in (
        "vpc_id",
        "private_subnet_ids",
        "gateway_security_group_id",
        "kms_key_arn",
    ):
        assert f'output "{output_name}"' in content
