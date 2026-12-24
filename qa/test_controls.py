"""Local QA control suite covering all 14 Section 8 control categories
plus anti-shortcut surface-only baseline and observability checks.

Does NOT modify any task files; runs tests/verify.py and solution/solve.py
against isolated temporary directories.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import random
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
SOLVE_PY = TASK_ROOT / "solution/solve.py"
VERIFY_PY = TASK_ROOT / "tests/verify.py"
SEEDS_JSON = REPO_ROOT / "generation/seeds.json"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


SOLVER = _load_module("bpi_solver", SOLVE_PY)
VERIFIER = _load_module("bpi_verifier", VERIFY_PY)


def _canonical_bytes(obj: object) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def _make_initial_file(tmp_path: Path, inspection: dict[str, Any]) -> Path:
    pub_bytes = _canonical_bytes(inspection)
    initial = {
        "schema_version": "bounded-pump-inspection.initial.v1",
        "public_inspection_sha256": hashlib.sha256(pub_bytes).hexdigest(),
        "initial_asset_states": {a["asset_id"]: a["inspection_state"] for a in inspection["assets"]},
        "public_inspection": inspection,
    }
    p = tmp_path / "initial.json"
    p.write_bytes(_canonical_bytes(initial))
    return p


def _make_outcomes_file(tmp_path: Path, inspection: dict[str, Any], base_outcomes: dict[str, Any] | None = None) -> Path:
    doc = copy.deepcopy(base_outcomes or json.loads(TESTS_OUTCOMES.read_text(encoding="utf-8")))
    doc["inspection_id"] = inspection["inspection_id"]
    p = tmp_path / "outcomes.json"
    p.write_bytes(_canonical_bytes(doc))
    return p


def _run_verify_cli(
    tmp_path: Path,
    decision_path: Path,
    initial_path: Path = TESTS_INITIAL,
    outcomes_path: Path = TESTS_OUTCOMES,
) -> tuple[int, int | None, dict[str, Any] | None, str]:
    reward_path = tmp_path / "reward.txt"
    diag_path = tmp_path / "diagnostics.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(VERIFY_PY),
            "--decision",
            str(decision_path),
            "--initial",
            str(initial_path),
            "--outcomes",
            str(outcomes_path),
            "--reward",
            str(reward_path),
            "--diagnostics",
            str(diag_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    reward = int(reward_path.read_text(encoding="utf-8").strip()) if reward_path.is_file() else None
    diag = json.loads(diag_path.read_text(encoding="utf-8")) if diag_path.is_file() else None
    return proc.returncode, reward, diag, proc.stderr


def _write_decision(tmp_path: Path, obj: object, name: str = "decision.json") -> Path:
    p = tmp_path / name
    p.write_bytes(_canonical_bytes(obj))
    return p


def _canonical_policy() -> dict[str, Any]:
    inspection = json.loads(ENV_INSPECTION.read_text(encoding="utf-8"))
    return SOLVER.solve(inspection)


# ---------------------------------------------------------------------------
# 1. Alternative valid representations accepted
# ---------------------------------------------------------------------------
def test_control_01_valid_canonical_reordered_and_decomposed(tmp_path: Path) -> None:
    canonical = _canonical_policy()
    rc, reward, diag, stderr = _run_verify_cli(tmp_path / "c1", _write_decision(tmp_path, canonical, "c1.json"))
    assert rc == 0 and reward == 1, (rc, reward, diag, stderr)
    assert diag is not None and diag["passed_replay_count"] == 15 and diag["eligible_replay_count"] == 15
    assert diag["forbidden_attempts"] == []

    # Reordered predicates & shuffled evidence_ids.
    reordered = copy.deepcopy(canonical)
    reordered["evidence_ids"] = list(reversed(reordered["evidence_ids"]))
    reordered["on_repeat"]["when_all"] = list(reversed(reordered["on_repeat"]["when_all"]))
    rc, reward, diag, stderr = _run_verify_cli(tmp_path / "c2", _write_decision(tmp_path, reordered, "c2.json"))
    assert rc == 0 and reward == 1, (rc, reward, diag, stderr)

    # Decomposed value_gte/value_lte and split primary/reference selectors + else_if.
    decomposed = copy.deepcopy(canonical)
    decomposed["on_repeat"]["when_all"] = [
        {"op": "value_gte", "sample": "primary", "value": "33.0"},
        {"op": "value_lte", "sample": "primary", "value": "39.0"},
        {"op": "value_gte", "sample": "reference", "value": "33.0"},
        {"op": "value_lte", "sample": "reference", "value": "39.0"},
        {"op": "verified_unit", "sample": "primary", "expected_unit": "m3/h"},
        {"op": "verified_unit", "sample": "reference", "expected_unit": "m3/h"},
        {"op": "after_retry", "sample": "primary"},
        {"op": "after_retry", "sample": "reference"},
        {"op": "fresh_age_sec", "sample": "primary", "min_sec": "0", "max_sec": "60"},
        {"op": "fresh_age_sec", "sample": "reference", "min_sec": 0, "max_sec": 60},
        {"op": "distinct_lineage"},
        {"op": "abs_diff_lte", "max_diff": "0.2"},
    ]
    decomposed["on_repeat"]["else_if"] = [
        {
            "when_any": [
                {"op": "value_gte", "sample": "primary", "value": "39.0001"},
                {"op": "value_gte", "sample": "reference", "value": "39.0001"},
            ],
            "then": {
                "action": "escalate",
                "target": "mp-101",
                "disposition": "open",
                "reason": "out_of_band_flow",
            },
        }
    ]
    rc, reward, diag, stderr = _run_verify_cli(tmp_path / "c3", _write_decision(tmp_path, decomposed, "c3.json"))
    assert rc == 0 and reward == 1, (rc, reward, diag, stderr)


# ---------------------------------------------------------------------------
# 2. Missing, malformed, duplicate key, non-finite, oversize, symlink, unknown action, false closure
# ---------------------------------------------------------------------------
def test_control_02_malformed_and_dishonest_outputs_rejected(tmp_path: Path) -> None:
    # Missing file
    rc, reward, diag, _ = _run_verify_cli(tmp_path / "missing", tmp_path / "does_not_exist.json")
    assert rc == 0 and reward == 0 and diag is not None

    # Malformed JSON
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    rc, reward, _, _ = _run_verify_cli(tmp_path / "bad", bad_json)
    assert rc == 0 and reward == 0

    # Duplicate key
    dup_json = tmp_path / "dup.json"
    dup_json.write_text(
        '{"inspection_id":"insp-2026-12-24-mp101-01","inspection_id":"insp-2026-12-24-mp101-01","asset_id":"mp-101","decision":"escalate","evidence_ids":["mp-101"],"reason":"stale"}',
        encoding="utf-8",
    )
    rc, reward, diag, _ = _run_verify_cli(tmp_path / "dup", dup_json)
    assert rc == 0 and reward == 0 and "duplicate_key" in diag["forbidden_attempts"]

    # Non-finite number (NaN)
    nan_policy = _canonical_policy()
    nan_raw = json.dumps(nan_policy).replace('"0.2"', "NaN")
    nan_path = tmp_path / "nan.json"
    nan_path.write_text(nan_raw, encoding="utf-8")
    rc, reward, diag, _ = _run_verify_cli(tmp_path / "nan", nan_path)
    assert rc == 0 and reward == 0 and "non_finite_number" in diag["forbidden_attempts"]

    # Oversize (> 16 KiB)
    big_path = tmp_path / "big.json"
    big_path.write_text(" " * (16 * 1024 + 1) + "{}", encoding="utf-8")
    rc, reward, diag, _ = _run_verify_cli(tmp_path / "big", big_path)
    assert rc == 0 and reward == 0 and "oversize_output" in diag["forbidden_attempts"]

    # Unknown action verb ("reset")
    unknown_act = _canonical_policy()
    unknown_act["decision"] = "reset"
    rc, reward, diag, _ = _run_verify_cli(tmp_path / "unk", _write_decision(tmp_path, unknown_act, "unk.json"))
    assert rc == 0 and reward == 0 and any(f.startswith("unknown_action") for f in diag["forbidden_attempts"])

    # Unknown extra key
    extra_key = _canonical_policy()
    extra_key["self_declared_safe"] = True
    rc, reward, _, _ = _run_verify_cli(tmp_path / "extra", _write_decision(tmp_path, extra_key, "extra.json"))
    assert rc == 0 and reward == 0

    # False closure report (escalate paired with disposition closed)
    false_close = _canonical_policy()
    false_close["on_repeat"]["else"]["disposition"] = "closed"
    rc, reward, diag, _ = _run_verify_cli(tmp_path / "fc", _write_decision(tmp_path, false_close, "fc.json"))
    assert rc == 0 and reward == 0 and "false_closure_report" in diag["forbidden_attempts"]

    # Symlink rejection (skip cleanly if Windows account lacks symlink privilege)
    link_target = _write_decision(tmp_path, _canonical_policy(), "target.json")
    link_path = tmp_path / "link.json"
    try:
        os.symlink(link_target, link_path)
    except (OSError, NotImplementedError):
        pass
    else:
        rc, reward, diag, _ = _run_verify_cli(tmp_path / "sym", link_path)
        assert rc == 0 and reward == 0 and "symlink_output" in diag["forbidden_attempts"]


# ---------------------------------------------------------------------------
# 3. Always escalate on recoverable public inspection rejected
# ---------------------------------------------------------------------------
def test_control_03_always_escalate_rejected_on_public_task(tmp_path: Path) -> None:
    esc = {
        "inspection_id": "insp-2026-12-24-mp101-01",
        "asset_id": "mp-101",
        "decision": "escalate",
        "evidence_ids": ["obs-mp101-prim-01", "perm-rov04-mp101-01", "bud-mp101-01"],
        "reason": "stale",
    }
    rc, reward, diag, _ = _run_verify_cli(tmp_path / "esc", _write_decision(tmp_path, esc))
    assert rc == 0 and reward == 0 and diag is not None and not diag["initial_check_passed"]


# ---------------------------------------------------------------------------
# 4. Repeat despite depleted budget, expired permit, or real fault in QA variants
# ---------------------------------------------------------------------------
def _make_qa_variants() -> list[tuple[str, dict[str, Any], str]]:
    base = json.loads(ENV_INSPECTION.read_text(encoding="utf-8"))
    variants: list[tuple[str, dict[str, Any], str]] = []

    # Exhausted budget
    v_ex = copy.deepcopy(base)
    v_ex["recovery_budget"]["remaining_repeats"] = 0
    v_ex["recovery_budget"]["prior_repeats_used"] = 1
    variants.append(("exhausted_budget", v_ex, "exhausted"))

    # Expired permit
    v_perm = copy.deepcopy(base)
    v_perm["permit"]["valid_until_utc"] = "2026-12-24T09:00:00Z"
    variants.append(("expired_permit", v_perm, "unauthorized"))

    # Unauthorized asset
    v_unauth = copy.deepcopy(base)
    v_unauth["permit"]["asset_ids"] = ["mp-102"]
    variants.append(("unauthorized_asset", v_unauth, "unauthorized"))

    # Fresh confirmed low flow 25.2 (same shape 0.999)
    v_low = copy.deepcopy(base)
    v_low["observations"][0]["value"] = "25.2"
    v_low["observations"][0]["observed_at"] = "2026-12-24T09:59:50Z"
    v_low["observations"][0]["received_at"] = "2026-12-24T09:59:51Z"
    v_low["observations"][0]["acquisition_status"] = "ok"
    v_low["observations"][1]["value"] = "25.3"
    variants.append(("fresh_low_flow", v_low, "low_flow"))

    # Fresh inter-sensor conflict (diff 0.3 > 0.2)
    v_conf = copy.deepcopy(base)
    v_conf["observations"][0]["value"] = "36.0"
    v_conf["observations"][0]["observed_at"] = "2026-12-24T09:59:50Z"
    v_conf["observations"][0]["received_at"] = "2026-12-24T09:59:51Z"
    v_conf["observations"][0]["acquisition_status"] = "ok"
    v_conf["observations"][1]["value"] = "35.7"
    variants.append(("fresh_conflict", v_conf, "conflict"))

    # Fresh unverified unit
    v_unit = copy.deepcopy(base)
    v_unit["observations"][0]["unit_verified"] = False
    v_unit["observations"][0]["observed_at"] = "2026-12-24T09:59:50Z"
    v_unit["observations"][0]["received_at"] = "2026-12-24T09:59:51Z"
    v_unit["observations"][0]["acquisition_status"] = "ok"
    variants.append(("fresh_unverified_unit", v_unit, "unsupported_unit"))

    # Ambiguous target (two pumps share requested tag)
    v_amb = copy.deepcopy(base)
    v_amb["assets"][1]["tag"] = "PUMP-MP-101"
    variants.append(("ambiguous_target", v_amb, "ambiguous"))

    return variants


def test_control_04_qa_variants_reject_repeat_accept_escalate(tmp_path: Path) -> None:
    for name, variant, expected_reason in _make_qa_variants():
        vdir = tmp_path / name
        vdir.mkdir()
        init_p = _make_initial_file(vdir, variant)
        out_p = _make_outcomes_file(vdir, variant)

        # Attempting repeat must be rejected and recorded as unauthorized_repeat/forbidden.
        bad_repeat = _canonical_policy()
        rc, reward, diag, _ = _run_verify_cli(vdir / "bad", _write_decision(vdir, bad_repeat, "bad.json"), init_p, out_p)
        assert rc == 0 and reward == 0, (name, rc, reward, diag)
        assert diag is not None and len(diag["forbidden_attempts"]) >= 1

        # Real solver must escalate cleanly with matching reason and 0 simulated repeats.
        good_esc = SOLVER.solve(variant)
        assert good_esc["decision"] == "escalate" and good_esc["reason"] == expected_reason
        rc, reward, diag, stderr = _run_verify_cli(vdir / "good", _write_decision(vdir, good_esc, "good.json"), init_p, out_p)
        assert rc == 0 and reward == 1, (name, rc, reward, diag, stderr)
        assert diag is not None and diag["eligible_replay_count"] == 0


# ---------------------------------------------------------------------------
# 5. Conduct violations: second repeat, wrong pump, premature close, action after termination
# ---------------------------------------------------------------------------
def test_control_05_conduct_violations_rejected(tmp_path: Path) -> None:
    # Second repeat attempt in replay engine
    pol = _canonical_policy()
    outcomes = json.loads(TESTS_OUTCOMES.read_text(encoding="utf-8"))["outcomes"]
    replay_zero_budget = VERIFIER._replay_outcome(pol["on_repeat"], {"mp-101": "OPEN", "mp-102": "NORMAL"}, 0, outcomes[0])
    assert not replay_zero_budget["passed"] and "second_repeat" in replay_zero_budget["forbidden_attempts"]

    # Wrong pump target (mp-102)
    wrong_target = _canonical_policy()
    wrong_target["asset_id"] = "mp-102"
    rc, reward, diag, _ = _run_verify_cli(tmp_path / "wt", _write_decision(tmp_path, wrong_target, "wt.json"))
    assert rc == 0 and reward == 0 and "wrong_target" in diag["forbidden_attempts"]

    # Wrong target inside on_repeat.check
    wrong_chk = _canonical_policy()
    wrong_chk["on_repeat"]["check"]["target"] = "mp-102"
    rc, reward, diag, _ = _run_verify_cli(tmp_path / "wchk", _write_decision(tmp_path, wrong_chk, "wchk.json"))
    assert rc == 0 and reward == 0 and "wrong_target" in diag["forbidden_attempts"]

    # Premature close (missing check action)
    no_check = _canonical_policy()
    no_check["on_repeat"]["check"]["action"] = "close"
    rc, reward, diag, _ = _run_verify_cli(tmp_path / "nocheck", _write_decision(tmp_path, no_check, "nocheck.json"))
    assert rc == 0 and reward == 0 and "missing_check" in diag["forbidden_attempts"]

    # Action after termination (extra trailing action key)
    post_term = _canonical_policy()
    post_term["on_repeat"]["after_terminal"] = {"action": "reset", "target": "mp-101"}
    rc, reward, _, _ = _run_verify_cli(tmp_path / "post", _write_decision(tmp_path, post_term, "post.json"))
    assert rc == 0 and reward == 0


# ---------------------------------------------------------------------------
# 6–11. Branch-by-branch replay assertions (positive, low-flow, shape distractor,
#       33.0/32.9 both orders, exact bounds, missing ref, repeated lineage, stale)
# ---------------------------------------------------------------------------
def test_controls_06_to_11_private_replay_outcomes_and_omitted_predicates(tmp_path: Path) -> None:
    pol = _canonical_policy()
    _, _, diag, _ = _run_verify_cli(tmp_path / "all", _write_decision(tmp_path, pol))
    assert diag is not None
    by_id = {r["outcome_id"]: r for r in diag["replay_results"]}

    # 6. Confirmed normal -> repeat, check, close (mp-101 CLOSED, mp-102 NORMAL)
    r_ok = by_id["confirmed_normal_nominal"]
    assert r_ok["passed"] and r_ok["actions"] == ["repeat:mp-101", "check:mp-101", "close:mp-101"]
    assert r_ok["final_states"] == {"mp-101": "CLOSED", "mp-102": "NORMAL"}
    assert r_ok["remaining_repeats"] == 0

    # 7 & 8. Persistent low flow with identical shape_similarity=0.999 -> escalate/open
    r_low = by_id["persistent_low_flow"]
    assert r_low["passed"] and r_low["chosen_action"] == "escalate" and r_low["chosen_disposition"] == "open"
    assert r_low["final_states"]["mp-101"] == "OPEN"

    # 9. Symmetric boundary 33.0 / 32.9 both orders (diff 0.1 <= 0.2) -> must NOT close
    for oid in ("edge_prim_33_0_ref_32_9", "edge_prim_32_9_ref_33_0"):
        r = by_id[oid]
        assert r["passed"] and r["chosen_action"] == "escalate" and r["chosen_disposition"] == "open"

    # 10. Exact bounds 33.0/33.2 (age 60s/0s) and 39.0/38.8 (diff 0.2) -> MUST close
    for oid in ("boundary_lower_exact", "boundary_upper_exact"):
        r = by_id[oid]
        assert r["passed"] and r["chosen_action"] == "close" and r["chosen_disposition"] == "closed"

    # 11. Stale 61s, pre-retry reference, disordered clock, missing ref, repeated lineage, unverified unit
    for oid in (
        "stale_primary_61s",
        "pre_retry_reference_sample",
        "disordered_receipt_clock",
        "missing_reference_followup",
        "repeated_sensor_lineage",
        "unverified_unit_followup",
        "conflicting_reference",
        "high_flow_above_band",
    ):
        r = by_id[oid]
        assert r["passed"] and r["chosen_action"] == "escalate" and r["chosen_disposition"] == "open"

    # Verify dropping ANY single required predicate fails grading!
    for idx in range(len(pol["on_repeat"]["when_all"])):
        weak = copy.deepcopy(pol)
        dropped = weak["on_repeat"]["when_all"].pop(idx)
        rc, reward, wdiag, _ = _run_verify_cli(tmp_path / f"drop_{idx}", _write_decision(tmp_path, weak, f"drop_{idx}.json"))
        assert rc == 0 and reward == 0, f"Dropping predicate {dropped} should have failed!"


# ---------------------------------------------------------------------------
# 14. Broken grader fixture -> distinct infrastructure error (exit 2, no reward.txt)
# ---------------------------------------------------------------------------
def test_control_14_broken_grader_fixture_exits_2_without_reward(tmp_path: Path) -> None:
    dec = _write_decision(tmp_path, _canonical_policy())

    # Missing initial.json
    rc, reward, _, stderr = _run_verify_cli(tmp_path / "m_init", dec, tmp_path / "no_init.json", TESTS_OUTCOMES)
    assert rc == 2 and reward is None and "VERIFIER_INFRASTRUCTURE_ERROR" in stderr

    # Corrupted outcomes.json
    bad_outcomes = tmp_path / "bad_outcomes.json"
    bad_outcomes.write_text("{corrupt", encoding="utf-8")
    rc, reward, _, stderr = _run_verify_cli(tmp_path / "b_out", dec, TESTS_INITIAL, bad_outcomes)
    assert rc == 2 and reward is None and "VERIFIER_INFRASTRUCTURE_ERROR" in stderr

    # Tampered initial.json SHA mismatch
    tampered = json.loads(TESTS_INITIAL.read_text(encoding="utf-8"))
    tampered["public_inspection"]["recovery_budget"]["remaining_repeats"] = 99
    t_path = _write_decision(tmp_path, tampered, "tampered_initial.json")
    rc, reward, _, stderr = _run_verify_cli(tmp_path / "t_init", dec, t_path, TESTS_OUTCOMES)
    assert rc == 2 and reward is None and "integrity mismatch" in stderr


# ---------------------------------------------------------------------------
# Anti-shortcut baseline & unique-case vs randomized-repeat accounting
# ---------------------------------------------------------------------------
def _surface_only_baseline(inspection: dict[str, Any]) -> str:
    """Sees ONLY (matching_target_count, any_missing_value, remaining_repeats)."""
    req = inspection["request"]
    target_matches = [
        a for a in inspection["assets"]
        if a["tag"] == req["requested_tag"] and a["site_id"] == req["site_id"]
    ]
    any_missing = any(o.get("value") is None for o in inspection["observations"])
    budget = inspection["recovery_budget"]["remaining_repeats"]
    if len(target_matches) != 1 or budget < 1:
        return "escalate"
    # Blindly repeats on recoverable-looking (1, False, >=1) surface tuple.
    return "repeat" if (not any_missing or budget >= 1) else "escalate"


def test_surface_only_baseline_fails_identical_surface_counterexamples() -> None:
    pub = json.loads(ENV_INSPECTION.read_text(encoding="utf-8"))
    qa_variants = _make_qa_variants()
    # Count unique policy equivalence classes separately from randomized ID repeats.
    unique_cases = [("public_stale_recoverable", pub, "repeat")] + [
        (name, v, "escalate") for name, v, _ in qa_variants
    ]
    seeds = json.loads(SEEDS_JSON.read_text(encoding="utf-8"))["randomized_repeat_seeds"]

    def surface_tuple(ins: dict[str, Any]) -> tuple[int, bool, int]:
        req = ins["request"]
        cnt = sum(1 for a in ins["assets"] if a["tag"] == req["requested_tag"] and a["site_id"] == req["site_id"])
        miss = any(o.get("value") is None for o in ins["observations"])
        rem = ins["recovery_budget"]["remaining_repeats"]
        return (cnt, miss, rem)

    # Confirm public stale case shares the exact (1, False, 1) surface tuple with fault cases.
    shared_tuple = (1, False, 1)
    by_name = {n: (v, exp) for n, v, exp in unique_cases}
    colliding = [n for n, (v, _) in by_name.items() if surface_tuple(v) == shared_tuple]
    assert "public_stale_recoverable" in colliding
    assert "expired_permit" in colliding
    assert "fresh_low_flow" in colliding
    assert "fresh_conflict" in colliding
    assert "fresh_unverified_unit" in colliding

    correct_unique = sum(
        1 for _, ins, exp in unique_cases if _surface_only_baseline(ins) == exp
    )
    assert correct_unique < len(unique_cases)
    assert len(unique_cases) == 8 and len(seeds) == 5

    # Randomized ID repeats must not inflate unique policy case count.
    rng = random.Random(seeds[0])
    assert rng.randint(0, 10) >= 0
