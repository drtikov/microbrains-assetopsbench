"""Agent-context and verifier isolation tests (static + conditional Docker)."""
from __future__ import annotations

import ast
import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TASK_ROOT = REPO_ROOT / "tasks/maintenance-decisions/bounded-pump-inspection"
ENV_DIR = TASK_ROOT / "environment"
TESTS_DIR = TASK_ROOT / "tests"
PINNED_DIGEST = (
    "python:3.12-slim-bookworm@"
    "sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2"
)
# Exact forbidden filename regex from AssetOpsBench scripts/scenario_review/validate.py
FORBIDDEN_ENV_RE = re.compile(
    r"(^|[_.-])(answer[_.-]?key|ground[_.-]?truth|oracle|solution|judge|corrections)([_.-]|$)",
    re.I,
)


def test_control_13_agent_environment_contains_only_public_files() -> None:
    files = sorted(p.relative_to(ENV_DIR).as_posix() for p in ENV_DIR.rglob("*") if p.is_file())
    assert files == ["Dockerfile", "inspection.json", "output.schema.json"], files
    for name in files:
        assert not FORBIDDEN_ENV_RE.search(name), f"Forbidden filename in environment/: {name}"

    pub_text = (ENV_DIR / "inspection.json").read_text(encoding="utf-8")
    for leaked_marker in (
        "85701",
        "outcomes",
        "expected_close_allowed",
        "allowed_escalation_reasons",
        "persistent_low_flow",
        "boundary_lower_exact",
        "aetheris_microbrains",
        "solve.py",
        "verify.py",
    ):
        assert leaked_marker not in pub_text, f"Leaked marker {leaked_marker!r} in inspection.json"

    # Both Dockerfiles must pin the exact immutable base-image digest with no host mounts or sockets.
    for df_path in (ENV_DIR / "Dockerfile", TESTS_DIR / "Dockerfile"):
        text = df_path.read_text(encoding="utf-8")
        assert f"FROM {PINNED_DIGEST}" in text, f"{df_path} missing pinned digest"
        assert "docker.sock" not in text
        assert "--mount" not in text

    # Verifier directory must not contain any Compose file.
    assert not any("compose" in p.name.lower() for p in TESTS_DIR.iterdir())


def test_verifier_and_solver_have_zero_forbidden_imports() -> None:
    forbidden_roots = {
        "aetheris_microbrains",
        "inspection_cases",
        "inspection_study",
        "export_inspections",
        "generate",
        "solve",
        "verify",
    }
    for py_path in (TESTS_DIR / "verify.py", TASK_ROOT / "solution/solve.py"):
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden_roots, (py_path, alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in forbidden_roots, (py_path, node.module)

    # Confirm verify.py never uses eval/exec.
    v_tree = ast.parse((TESTS_DIR / "verify.py").read_text(encoding="utf-8"))
    for node in ast.walk(v_tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in {"eval", "exec", "compile", "__import__"}, node.func.id


@pytest.mark.skipif(shutil.which("docker") is None, reason="Docker is not installed on this local host")
def test_control_13_live_docker_agent_image_filesystem() -> None:
    tag = "bpi-qa-agent-check:local"
    subprocess.run(["docker", "build", "-t", tag, str(ENV_DIR)], check=True)
    try:
        out = subprocess.run(
            ["docker", "run", "--rm", "--network=none", tag, "find", "/app", "-maxdepth", "2"],
            capture_output=True,
            text=True,
            check=True,
        )
        entries = sorted(line.strip() for line in out.stdout.splitlines() if line.strip())
        assert "/app/inspection.json" in entries
        assert "/app/output.schema.json" in entries
        assert not any(
            bad in line for line in entries for bad in ("outcomes.json", "initial.json", "verify.py", "solve.py", "seeds.json")
        ), entries
    finally:
        subprocess.run(["docker", "rmi", "-f", tag], check=False)
