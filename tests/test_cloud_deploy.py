"""Automated validation tests for the One-Click Cloud Deploy Pack."""

from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLY_TOML = ROOT / "fly.toml"
RENDER_YAML = ROOT / "render.yaml"
NGINX_CONF = ROOT / "deploy" / "nginx-tls.conf"
README_MD = ROOT / "README.md"


def test_fly_toml_manifest() -> None:
    assert FLY_TOML.is_file(), "fly.toml must exist at repository root"
    data = tomllib.loads(FLY_TOML.read_text(encoding="utf-8"))

    assert data["build"]["dockerfile"] == "deploy/Dockerfile"
    assert data["http_service"]["internal_port"] == 8765

    checks = data["http_service"]["checks"]
    assert any(c.get("path") == "/api/health" for c in checks), (
        "fly.toml must define an HTTP healthcheck for /api/health"
    )

    mounts = data["mounts"]
    assert any(m.get("destination") == "/data" for m in mounts), (
        "fly.toml must mount persistent storage at /data"
    )

    assert data["env"]["NORTH_STAR_STATE_DB"] == "/data/north_star_state.sqlite"


def test_render_yaml_blueprint() -> None:
    assert RENDER_YAML.is_file(), "render.yaml must exist at repository root"
    text = RENDER_YAML.read_text(encoding="utf-8")

    required_snippets = (
        "type: web",
        "runtime: docker",
        "dockerfilePath: ./deploy/Dockerfile",
        "healthCheckPath: /api/health",
        "mountPath: /data",
        "key: PORT",
        'value: "8765"',
        "key: NORTH_STAR_STATE_DB",
        "key: NORTH_STAR_REQUIRE_AUTH",
    )
    missing = [s for s in required_snippets if s not in text]
    assert not missing, f"render.yaml is missing required directives: {missing}"

    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError:
        return

    parsed = yaml.safe_load(text)
    assert isinstance(parsed, dict) and "services" in parsed
    svc = parsed["services"][0]
    assert svc["type"] == "web"
    assert svc["runtime"] == "docker"
    assert svc["healthCheckPath"] == "/api/health"
    assert svc["disk"]["mountPath"] == "/data"
    env_map = {item["key"]: str(item["value"]) for item in svc["envVars"]}
    assert env_map["PORT"] == "8765"
    assert env_map["NORTH_STAR_REQUIRE_AUTH"] in {"false", "true"}


def test_nginx_tls_conf() -> None:
    assert NGINX_CONF.is_file(), "deploy/nginx-tls.conf must exist"
    text = NGINX_CONF.read_text(encoding="utf-8")

    required_directives = (
        "TLSv1.3",
        "http2",
        "127.0.0.1:8765",
        "proxy_buffering off;",
        "proxy_cache off;",
        "/api/health",
        "Strict-Transport-Security",
        "X-Frame-Options",
        "X-Content-Type-Options",
    )
    missing = [d for d in required_directives if d not in text]
    assert not missing, f"deploy/nginx-tls.conf is missing directives: {missing}"


def test_readme_cloud_deploy_quickstart() -> None:
    text = README_MD.read_text(encoding="utf-8")
    required_commands = (
        "60-Second Community Quickstart & One-Click Cloud Deploy",
        "pip install -e .",
        "python quickstart.py --dry-run",
        "docker compose -f deploy/docker-compose.yml up",
        "fly launch",
        "render.yaml",
        "uvicorn asgi_app:app --workers 4",
    )
    missing = [cmd for cmd in required_commands if cmd not in text]
    assert not missing, f"README.md is missing quickstart/deploy items: {missing}"
