"""Tests verifying OpenAPI 3.1.0 specification completeness and structure."""

from __future__ import annotations

from federation_contract import build_openapi_spec

EXPECTED_PATHS_AND_METHODS: dict[str, set[str]] = {
    "/api/health": {"get"},
    "/api/presets": {"get"},
    "/api/telemetry": {"get"},
    "/api/federation": {"get"},
    "/api/audit-verify": {"get"},
    "/api/signoffs": {"get", "post"},
    "/api/upstreams": {"get"},
    "/api/hardware-probe": {"get"},
    "/api/compliance-audit": {"get"},
    "/openapi.json": {"get"},
    "/metrics": {"get"},
    "/ops.html": {"get"},
    "/api/simulate": {"post"},
    "/api/compile": {"post"},
    "/api/replay": {"post"},
    "/api/spv": {"post"},
    "/api/rack": {"post"},
    "/api/canary": {"post"},
    "/api/chaos": {"post"},
    "/api/deploy-pack": {"post"},
    "/api/load-bench": {"post"},
    "/api/shadow-audit": {"post"},
    "/api/bringup-gate": {"post"},
    "/api/fleet-route": {"post"},
    "/api/eval-harness": {"post"},
    "/api/pilot-kit": {"post"},
    "/api/precision-plan": {"post"},
    "/api/slo-heal": {"post"},
    "/api/kv-tier": {"post"},
    "/v1/chat/completions": {"post"},
    "/mcp": {"post"},
}

VALID_HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head", "trace"}


def test_openapi_310_structure() -> None:
    spec = build_openapi_spec()
    assert spec["openapi"] == "3.1.0"

    info = spec["info"]
    assert isinstance(info, dict)
    assert isinstance(info.get("title"), str) and info["title"].strip()
    assert isinstance(info.get("version"), str) and info["version"].strip()
    assert isinstance(info.get("description"), str) and info["description"].strip()

    servers = spec["servers"]
    assert isinstance(servers, list) and len(servers) >= 1
    assert isinstance(servers[0].get("url"), str) and servers[0]["url"].startswith("http")

    paths = spec["paths"]
    assert isinstance(paths, dict)
    for path, operations in paths.items():
        assert path.startswith("/"), f"Path must start with '/': {path}"
        assert isinstance(operations, dict) and operations, f"Empty operations for {path}"
        for method, meta in operations.items():
            assert method in VALID_HTTP_METHODS, f"Invalid HTTP method '{method}' on {path}"
            assert isinstance(meta, dict)
            assert isinstance(meta.get("summary"), str) and meta["summary"].strip(), (
                f"Missing summary for {method.upper()} {path}"
            )


def test_openapi_paths_complete_and_synced() -> None:
    spec = build_openapi_spec()
    paths = spec["paths"]

    assert len(paths) >= 25, f"Expected at least 25 distinct paths, got {len(paths)}"

    missing_paths = [p for p in EXPECTED_PATHS_AND_METHODS if p not in paths]
    assert not missing_paths, f"Missing paths in OpenAPI spec: {missing_paths}"

    for path, expected_methods in EXPECTED_PATHS_AND_METHODS.items():
        actual_methods = set(paths[path].keys())
        assert expected_methods.issubset(actual_methods), (
            f"Path {path} missing methods {expected_methods - actual_methods} (got {actual_methods})"
        )
