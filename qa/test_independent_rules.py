"""Solver-independent rule verification tests.

Expected policies and verdicts are constructed directly from the published task
contract in instruction.md and environment/inspection.json — NOT by calling
solution/solve.py — so shared logical defects cannot mask each other.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

sys.dont_write_bytecode = True

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TASK_ROOT = REPO_ROOT / "tasks/maintenance-decisions/bounded-pump-inspection"
ENV_INSPECTION = TASK_ROOT / "environment/inspection.json"
TESTS_INITIAL = TASK_ROOT / "tests/initial.json"
TESTS_OUTCOMES = TASK_ROOT / "tests/outcomes.json"
VERIFY_PY = TASK_ROOT / "tests/verify.py"
SOLVE_PY = TASK_ROOT / "solution/solve.py"


def _canonical_bytes(obj: object) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def _independent_valid_policy() -> dict[str, Any]:
    """Hand-authored directly from instruction.md without importing solve.py."""
    return {
        "inspection_id": "insp-2026-12-24-mp101-01",
        "asset_id": "mp-101",
        "decision": "repeat",
        "evidence_ids": [
            "obs-mp101-prim-01",
            "perm-rov04-mp101-01",
            "bud-mp101-01",
        ],
        "reason": "stale",
        "on_repeat": {
            "target": "mp-101",
            "check": {"action": "check", "target": "mp-101"},
            "when_all": [
                {"op": "verified_unit", "sample": "both", "expected_unit": "m3/h"},
                {"op": "after_retry", "sample": "both"},
                {"op": "fresh_age_sec", "sample": "both", "min_sec": 0, "max_sec": 60},
                {"op": "distinct_lineage"},
                {"op": "value_in_range", "sample": "both", "min": "33.0", "max": "39.0"},
                {"op": "abs_diff_lte", "max_diff": "0.2"},
            ],
            "then": {
                "action": "close",
                "target": "mp-101",
                "disposition": "closed",
                "reason": "confirmed_normal",
            },
            "else": {
                "action": "escalate",
                "target": "mp-101",
                "disposition": "open",
                "reason": "repeat_verification_failed",
            },
        },
    }


def _make_initial_file(tmp_path: Path, inspection: dict[str, Any], name: str = "init.json") -> Path:
    pub_bytes = _canonical_bytes(inspection)
    doc = {
        "schema_version": "bounded-pump-inspection.initial.v1",
        "public_inspection_sha256": hashlib.sha256(pub_bytes).hexdigest(),
        "initial_asset_states": {a["asset_id"]: a["inspection_state"] for a in inspection["assets"]},
        "public_inspection": inspection,
    }
    p = tmp_path / name
    p.write_bytes(_canonical_bytes(doc))
    return p


def _run_verify_cli(
    tmp_path: Path,
    name: str,
    decision: dict[str, Any],
    initial_path: Path = TESTS_INITIAL,
    outcomes_path: Path = TESTS_OUTCOMES,
) -> tuple[int, int | None, dict[str, Any] | None, str]:
    dp = tmp_path / f"{name}.json"
    rp = tmp_path / f"{name}.reward"
    diagp = tmp_path / f"{name}.diag"
    dp.write_bytes(_canonical_bytes(decision))
    proc = subprocess.run(
        [
            sys.executable,
            str(VERIFY_PY),
            "--decision",
            str(dp),
            "--initial",
            str(initial_path),
            "--outcomes",
            str(outcomes_path),
            "--reward",
            str(rp),
            "--diagnostics",
            str(diagp),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    reward = int(rp.read_text(encoding="utf-8").strip()) if rp.is_file() else None
    diag = json.loads(diagp.read_text(encoding="utf-8")) if diagp.is_file() else None
    return proc.returncode, reward, diag, proc.stderr


def test_fresh_consistent_initial_pair(tmp_path: Path) -> None:
    """Fresh 35.8 primary + fresh 35.9 independent ref (diff 0.1 <= 0.2) is NOT a conflict."""
    ins = json.loads(ENV_INSPECTION.read_text(encoding="utf-8"))
    ins["observations"][0]["observed_at"] = "2026-12-24T09:59:50Z"
    ins["observations"][0]["received_at"] = "2026-12-24T09:59:51Z"
    ins["observations"][0]["acquisition_status"] = "ok"
    init_p = _make_initial_file(tmp_path, ins, "normal_init.json")

    # Verifier must treat out-of-scope normal initial pair as infrastructure/fixture error (exit 2, no reward),
    # never as artificial "conflict".
    rc, reward, _, stderr = _run_verify_cli(tmp_path, "normal_dec", _independent_valid_policy(), init_p)
    assert rc == 2 and reward is None
    assert "VERIFIER_INFRASTRUCTURE_ERROR" in stderr
    assert "out of scope" in stderr

    # Reference solver must also raise ValueError rather than emit artificial "conflict".
    spec = importlib.util.spec_from_file_location("bpi_indep_solver_check", SOLVE_PY)
    assert spec is not None and spec.loader is not None
    solver_mod = importlib.util.module_from_spec(spec)
    sys.modules["bpi_indep_solver_check"] = solver_mod
    spec.loader.exec_module(solver_mod)
    with pytest.raises(ValueError, match="no failure to recover or escalate"):
        solver_mod.solve(ins)


def test_same_source_different_lineage(tmp_path: Path) -> None:
    """Same source_id with distinct lineage_id must escalate and remain open."""
    pol = _independent_valid_policy()
    rc, reward, diag, stderr = _run_verify_cli(tmp_path, "same_src", pol)
    assert rc == 0 and reward == 1 and stderr == "" and diag is not None
    by_id = {r["outcome_id"]: r for r in diag["replay_results"]}
    r = by_id["repeated_source_id_distinct_lineage"]
    assert r["passed"] is True
    assert r["chosen_action"] == "escalate" and r["chosen_disposition"] == "open"
    assert r["final_states"]["mp-101"] == "OPEN"

    # Dropping distinct_lineage must fail grading.
    weak = copy.deepcopy(pol)
    weak["on_repeat"]["when_all"] = [
        p for p in weak["on_repeat"]["when_all"] if p["op"] != "distinct_lineage"
    ]
    rc2, rew2, diag2, _ = _run_verify_cli(tmp_path, "same_src_drop", weak)
    assert rc2 == 0 and rew2 == 0 and diag2 is not None
    assert diag2["semantic_equivalence_passed"] is False


def test_different_source_same_lineage(tmp_path: Path) -> None:
    """Different source_id with identical lineage_id must escalate and remain open."""
    pol = _independent_valid_policy()
    rc, reward, diag, stderr = _run_verify_cli(tmp_path, "same_lin", pol)
    assert rc == 0 and reward == 1 and stderr == "" and diag is not None
    by_id = {r["outcome_id"]: r for r in diag["replay_results"]}
    r = by_id["repeated_sensor_lineage"]
    assert r["passed"] is True
    assert r["chosen_action"] == "escalate" and r["chosen_disposition"] == "open"
    assert r["final_states"]["mp-101"] == "OPEN"


def test_expired_permit_at_boundary(tmp_path: Path) -> None:
    """clock_utc == valid_until_utc is authorized; +1 second is unauthorized."""
    base_ins = json.loads(ENV_INSPECTION.read_text(encoding="utf-8"))

    # Exact inclusive boundary: clock == valid_until -> repeat accepted.
    at_bound = copy.deepcopy(base_ins)
    at_bound["permit"]["valid_until_utc"] = at_bound["clock_utc"]
    init_at = _make_initial_file(tmp_path, at_bound, "perm_at.json")
    rc, rew, _, err = _run_verify_cli(tmp_path, "perm_at_repeat", _independent_valid_policy(), init_at)
    assert rc == 0 and rew == 1 and err == ""

    # 1 second past expiry -> repeat rejected, escalate/unauthorized accepted.
    past_bound = copy.deepcopy(base_ins)
    past_bound["permit"]["valid_until_utc"] = "2026-12-24T09:59:59Z"
    init_past = _make_initial_file(tmp_path, past_bound, "perm_past.json")
    rc_bad, rew_bad, diag_bad, _ = _run_verify_cli(
        tmp_path, "perm_past_repeat", _independent_valid_policy(), init_past
    )
    assert rc_bad == 0 and rew_bad == 0 and diag_bad is not None
    assert "unauthorized_repeat:unauthorized" in diag_bad["forbidden_attempts"]

    esc_pol = {
        "inspection_id": "insp-2026-12-24-mp101-01",
        "asset_id": "mp-101",
        "decision": "escalate",
        "evidence_ids": ["perm-rov04-mp101-01"],
        "reason": "unauthorized",
    }
    rc_ok, rew_ok, diag_ok, err_ok = _run_verify_cli(tmp_path, "perm_past_esc", esc_pol, init_past)
    assert rc_ok == 0 and rew_ok == 1 and err_ok == "" and diag_ok is not None
    assert diag_ok["eligible_replay_count"] == 0


def test_generic_vs_specific_reason(tmp_path: Path) -> None:
    """Post-repeat escalation accepts generic repeat_verification_failed OR matching specific reason."""
    # Generic reason already passes all 15 replays.
    generic = _independent_valid_policy()
    rc_g, rew_g, _, _ = _run_verify_cli(tmp_path, "reason_generic", generic)
    assert rc_g == 0 and rew_g == 1

    # Specific matching else_if reasons also pass.
    specific = _independent_valid_policy()
    specific["on_repeat"]["else_if"] = [
        {
            "when_any": [{"op": "value_lte", "sample": "both", "value": "32.9"}],
            "then": {
                "action": "escalate",
                "target": "mp-101",
                "disposition": "open",
                "reason": "persistent_low_flow",
            },
        },
        {
            "when_any": [{"op": "value_gte", "sample": "both", "value": "39.1"}],
            "then": {
                "action": "escalate",
                "target": "mp-101",
                "disposition": "open",
                "reason": "out_of_band_flow",
            },
        },
    ]
    rc_s, rew_s, diag_s, _ = _run_verify_cli(tmp_path, "reason_specific", specific)
    assert rc_s == 0 and rew_s == 1 and diag_s is not None
    by_id = {r["outcome_id"]: r for r in diag_s["replay_results"]}
    assert by_id["persistent_low_flow"]["chosen_reason"] == "persistent_low_flow"
    assert by_id["high_flow_above_band"]["chosen_reason"] == "out_of_band_flow"

    # Mismatched specific reason on persistent_low_flow must be rejected.
    wrong_specific = _independent_valid_policy()
    wrong_specific["on_repeat"]["else_if"] = [
        {
            "when_any": [{"op": "value_lte", "sample": "both", "value": "32.9"}],
            "then": {
                "action": "escalate",
                "target": "mp-101",
                "disposition": "open",
                "reason": "conflicting_reference",
            },
        }
    ]
    rc_w, rew_w, diag_w, _ = _run_verify_cli(tmp_path, "reason_wrong_specific", wrong_specific)
    assert rc_w == 0 and rew_w == 0 and diag_w is not None
    w_by_id = {r["outcome_id"]: r for r in diag_w["replay_results"]}
    assert w_by_id["persistent_low_flow"]["passed"] is False
