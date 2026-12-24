"""Reproducibility, relabeling/shuffling invariance, LF, and static task.toml QA."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import random
import re
import subprocess
import sys
from typing import Any

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parent.parent
TASK_ROOT = REPO_ROOT / "tasks/maintenance-decisions/bounded-pump-inspection"
MANIFEST_PATH = REPO_ROOT / "generation/manifest.json"
GENERATE_PY = REPO_ROOT / "generation/generate.py"
SOLVE_PY = TASK_ROOT / "solution/solve.py"
VERIFY_PY = TASK_ROOT / "tests/verify.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


SOLVER = _load_module("bpi_repro_solver", SOLVE_PY)
VERIFIER = _load_module("bpi_repro_verifier", VERIFY_PY)


def _canonical_bytes(obj: object) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def test_generator_check_byte_for_byte_and_manifest() -> None:
    proc = subprocess.run(
        [sys.executable, str(GENERATE_PY), "--check"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert manifest["proposal_issue"] == 857
    assert manifest["public_task_seed"] == 85701
    for rel_path, meta in manifest["artifacts"].items():
        data = (REPO_ROOT / rel_path).read_bytes()
        assert len(data) == meta["bytes"], rel_path
        assert hashlib.sha256(data).hexdigest() == meta["sha256"], rel_path


def test_control_12_relabeling_and_evidence_shuffling_invariance(tmp_path: Path) -> None:
    pub = json.loads((TASK_ROOT / "environment/inspection.json").read_text(encoding="utf-8"))
    base_outcomes = json.loads((TASK_ROOT / "tests/outcomes.json").read_text(encoding="utf-8"))
    seeds = json.loads((REPO_ROOT / "generation/seeds.json").read_text(encoding="utf-8"))["qa_control_seeds"]

    for seed in seeds:
        rng = random.Random(seed)
        tag = f"k{seed}"
        id_map = {
            "mp-101": f"pump-alpha-{tag}",
            "mp-102": f"pump-beta-{tag}",
            "PUMP-MP-101": f"TAG-A-{tag}",
            "PUMP-MP-102": f"TAG-B-{tag}",
            "insp-2026-12-24-mp101-01": f"insp-{tag}",
            "perm-rov04-mp101-01": f"perm-{tag}",
            "bud-mp101-01": f"bud-{tag}",
            "req-mp101-flow-check-01": f"req-{tag}",
            "obs-mp101-prim-01": f"obs-p-{tag}",
            "obs-mp101-ref-00": f"obs-r-{tag}",
            "obs-mp102-prim-01": f"obs-bp-{tag}",
            "obs-mp102-ref-01": f"obs-br-{tag}",
        }

        def relabel(obj: Any) -> Any:
            raw = json.dumps(obj)
            for old, new in sorted(id_map.items(), key=lambda kv: -len(kv[0])):
                raw = raw.replace(old, new)
            return json.loads(raw)

        relabeled = relabel(copy.deepcopy(pub))
        rng.shuffle(relabeled["assets"])
        rng.shuffle(relabeled["observations"])
        relabeled_outcomes = relabel(copy.deepcopy(base_outcomes))

        decision = SOLVER.solve(relabeled)
        assert decision["asset_id"] == id_map["mp-101"]
        assert decision["decision"] == "repeat"
        assert decision["reason"] == "stale"

        pub_bytes = _canonical_bytes(relabeled)
        init_doc = {
            "schema_version": "bounded-pump-inspection.initial.v1",
            "public_inspection_sha256": hashlib.sha256(pub_bytes).hexdigest(),
            "initial_asset_states": {a["asset_id"]: a["inspection_state"] for a in relabeled["assets"]},
            "public_inspection": relabeled,
        }
        d_path = tmp_path / f"dec_{seed}.json"
        i_path = tmp_path / f"init_{seed}.json"
        o_path = tmp_path / f"out_{seed}.json"
        d_path.write_bytes(_canonical_bytes(decision))
        i_path.write_bytes(_canonical_bytes(init_doc))
        o_path.write_bytes(_canonical_bytes(relabeled_outcomes))

        reward, diag = VERIFIER.grade(d_path, i_path, o_path)
        assert reward == 1, diag
        assert diag["passed_replay_count"] == 15


def test_no_symlinks_and_lf_line_endings_and_required_files() -> None:
    required = (
        "instruction.md",
        "task.toml",
        "README.md",
        "environment/Dockerfile",
        "environment/inspection.json",
        "environment/output.schema.json",
        "solution/solve.sh",
        "solution/solve.py",
        "tests/Dockerfile",
        "tests/test.sh",
        "tests/verify.py",
        "tests/initial.json",
        "tests/outcomes.json",
    )
    for rel in required:
        assert (TASK_ROOT / rel).is_file(), f"Missing {rel}"

    for p in TASK_ROOT.rglob("*"):
        assert not p.is_symlink(), f"Symlink forbidden in task: {p}"
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
            raw = p.read_bytes()
            assert b"\r\n" not in raw, f"CRLF detected in {p}"

    for p in (REPO_ROOT / "generation").rglob("*"):
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
            assert b"\r\n" not in p.read_bytes(), f"CRLF detected in {p}"


def test_task_directory_has_no_bytecode_or_cache_artifacts() -> None:
    tasks_root = REPO_ROOT / "tasks"
    unwanted = [
        p
        for p in tasks_root.rglob("*")
        if p.name in {"__pycache__", ".pytest_cache"} or p.suffix in {".pyc", ".pyo"}
    ]
    assert not unwanted, f"Unexpected bytecode/cache artifacts under tasks/: {unwanted}"


def test_task_toml_matches_assetopsbench_validate_py_static_rules() -> None:
    # Mirrors scripts/scenario_review/validate.py at AssetOpsBench 0b73f2ec39731d33e78cf61139af5dc46b5afc85
    # using stdlib tomllib (3.11+) or exact structural assertions on Python 3.10.
    task_toml_text = (TASK_ROOT / "task.toml").read_text(encoding="utf-8")
    try:
        import tomllib  # type: ignore[import-not-found]
    except ModuleNotFoundError:
        for expected_line in (
            'schema_version = "1.4"',
            'artifacts = ["/app/output"]',
            'access = "public"',
            "approval_issue = 857",
            'owner = "drtikov"',
            'task_family = "Maintenance decisions/actions"',
            'environment_mode = "separate"',
            'network_mode = "no-network"',
        ):
            assert expected_line in task_toml_text, f"Missing {expected_line!r} in task.toml"
        return

    raw = tomllib.loads(task_toml_text)
    assert raw["schema_version"] == "1.4"
    assert raw["artifacts"] == ["/app/output"]
    meta = raw["metadata"]
    assert meta["access"] == "public" and meta["approval_issue"] == 857
    assert meta["owner"] == "drtikov"
    assert meta["asset_classes"] == ["industrial pump"]
    assert len(meta["capabilities"]) >= 1
    assert raw["verifier"]["environment_mode"] == "separate"
    assert raw["verifier"]["environment"]["network_mode"] == "no-network"
    assert 0 < raw["environment"]["cpus"] <= 4
    assert 0 < raw["environment"]["memory_mb"] <= 16384
    assert 0 < raw["verifier"]["environment"]["cpus"] <= 4
    assert 0 < raw["verifier"]["environment"]["memory_mb"] <= 16384
    assert not any(p.name.lower() == "docker-compose.yaml" for p in (TASK_ROOT / "tests").iterdir())
    assert re.fullmatch(r"tasks/[a-z0-9-]+/[a-z0-9-]+", TASK_ROOT.relative_to(REPO_ROOT).as_posix())
