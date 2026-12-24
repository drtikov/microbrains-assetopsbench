"""Systematic mutation and semantic boundary tests for tests/verify.py.

Verifies:
- Zero false acceptance across weakened and overly restrictive numeric thresholds,
  wrong units, single-sample omissions, and missing predicates.
- Zero false rejection across valid equivalent representations (reordered predicates,
  decomposed value_gte/value_lte, numeric vs decimal string formatting, redundant
  looser guards whose exact intersection equals the published policy).
"""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any

sys.dont_write_bytecode = True

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TASK_ROOT = REPO_ROOT / "tasks/maintenance-decisions/bounded-pump-inspection"
ENV_INSPECTION = TASK_ROOT / "environment/inspection.json"
TESTS_INITIAL = TASK_ROOT / "tests/initial.json"
TESTS_OUTCOMES = TASK_ROOT / "tests/outcomes.json"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


SOLVER = _load_module("bpi_mut_solver", TASK_ROOT / "solution/solve.py")
VERIFIER = _load_module("bpi_mut_verifier", TASK_ROOT / "tests/verify.py")


def _base_policy() -> dict[str, Any]:
    return SOLVER.solve(json.loads(ENV_INSPECTION.read_text(encoding="utf-8")))


def _decomposed_policy() -> dict[str, Any]:
    pol = _base_policy()
    pol["on_repeat"]["when_all"] = [
        {"op": "verified_unit", "sample": "primary", "expected_unit": "m3/h"},
        {"op": "verified_unit", "sample": "reference", "expected_unit": "m3/h"},
        {"op": "after_retry", "sample": "primary"},
        {"op": "after_retry", "sample": "reference"},
        {"op": "fresh_age_sec", "sample": "primary", "min_sec": 0, "max_sec": 60},
        {"op": "fresh_age_sec", "sample": "reference", "min_sec": 0, "max_sec": 60},
        {"op": "distinct_lineage"},
        {"op": "value_gte", "sample": "primary", "value": "33.0"},
        {"op": "value_lte", "sample": "primary", "value": "39.0"},
        {"op": "value_gte", "sample": "reference", "value": "33.0"},
        {"op": "value_lte", "sample": "reference", "value": "39.0"},
        {"op": "abs_diff_lte", "max_diff": "0.2"},
    ]
    return pol


def _grade(tmp_path: Path, name: str, doc: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    p = tmp_path / f"{name}.json"
    p.write_text(json.dumps(doc), encoding="utf-8", newline="\n")
    return VERIFIER.grade(p, TESTS_INITIAL, TESTS_OUTCOMES)


def _find_pred(doc: dict[str, Any], op: str, sample: str | None = None) -> dict[str, Any]:
    for pred in doc["on_repeat"]["when_all"]:
        if pred["op"] == op and (sample is None or pred.get("sample") == sample):
            return pred
    raise AssertionError(f"Predicate not found: op={op}, sample={sample}")


@pytest.mark.parametrize("bad_min", ["32.99", "32.95", "32.9999", "33.0001", "33.01", "33.1"])
def test_mut_flow_min_both_range_rejected(tmp_path: Path, bad_min: str) -> None:
    doc = _base_policy()
    _find_pred(doc, "value_in_range", "both")["min"] = bad_min
    reward, diag = _grade(tmp_path, f"min_{bad_min}", doc)
    assert reward == 0 and diag["semantic_equivalence_passed"] is False


@pytest.mark.parametrize("bad_max", ["39.01", "39.05", "39.0001", "38.9999", "38.99", "38.9"])
def test_mut_flow_max_both_range_rejected(tmp_path: Path, bad_max: str) -> None:
    doc = _base_policy()
    _find_pred(doc, "value_in_range", "both")["max"] = bad_max
    reward, diag = _grade(tmp_path, f"max_{bad_max}", doc)
    assert reward == 0 and diag["semantic_equivalence_passed"] is False


@pytest.mark.parametrize("sample", ["primary", "reference"])
@pytest.mark.parametrize("bad_min", ["32.99", "32.9999", "33.0001", "33.01"])
def test_mut_decomposed_gte_per_sample_rejected(tmp_path: Path, sample: str, bad_min: str) -> None:
    doc = _decomposed_policy()
    _find_pred(doc, "value_gte", sample)["value"] = bad_min
    reward, diag = _grade(tmp_path, f"gte_{sample}_{bad_min}", doc)
    assert reward == 0 and diag["semantic_equivalence_passed"] is False


@pytest.mark.parametrize("sample", ["primary", "reference"])
@pytest.mark.parametrize("bad_max", ["39.01", "39.0001", "38.9999", "38.99"])
def test_mut_decomposed_lte_per_sample_rejected(tmp_path: Path, sample: str, bad_max: str) -> None:
    doc = _decomposed_policy()
    _find_pred(doc, "value_lte", sample)["value"] = bad_max
    reward, diag = _grade(tmp_path, f"lte_{sample}_{bad_max}", doc)
    assert reward == 0 and diag["semantic_equivalence_passed"] is False


@pytest.mark.parametrize("bad_diff", ["0.21", "0.25", "0.2001", "0.30", "0.1999", "0.19", "0.15"])
def test_mut_abs_diff_rejected(tmp_path: Path, bad_diff: str) -> None:
    doc = _base_policy()
    _find_pred(doc, "abs_diff_lte")["max_diff"] = bad_diff
    reward, diag = _grade(tmp_path, f"diff_{bad_diff}", doc)
    assert reward == 0 and diag["semantic_equivalence_passed"] is False


@pytest.mark.parametrize("sample", ["primary", "reference", "both"])
@pytest.mark.parametrize("bad_max_sec", [61, "60.01", 59, "59.99"])
def test_mut_fresh_age_max_rejected(tmp_path: Path, sample: str, bad_max_sec: int | str) -> None:
    doc = _base_policy() if sample == "both" else _decomposed_policy()
    _find_pred(doc, "fresh_age_sec", sample)["max_sec"] = bad_max_sec
    reward, diag = _grade(tmp_path, f"agemax_{sample}_{bad_max_sec}", doc)
    assert reward == 0 and diag["semantic_equivalence_passed"] is False


@pytest.mark.parametrize("sample", ["primary", "reference", "both"])
@pytest.mark.parametrize("bad_min_sec", [-1, "-0.01", 1, "0.01"])
def test_mut_fresh_age_min_rejected(tmp_path: Path, sample: str, bad_min_sec: int | str) -> None:
    doc = _base_policy() if sample == "both" else _decomposed_policy()
    _find_pred(doc, "fresh_age_sec", sample)["min_sec"] = bad_min_sec
    reward, diag = _grade(tmp_path, f"agemin_{sample}_{bad_min_sec}", doc)
    assert reward == 0 and diag["semantic_equivalence_passed"] is False


@pytest.mark.parametrize("sample", ["primary", "reference", "both"])
@pytest.mark.parametrize("bad_unit", ["L/min", "gpm", "M3/H"])
def test_mut_unit_mismatch_rejected(tmp_path: Path, sample: str, bad_unit: str) -> None:
    doc = _base_policy() if sample == "both" else _decomposed_policy()
    _find_pred(doc, "verified_unit", sample)["expected_unit"] = bad_unit
    reward, diag = _grade(tmp_path, f"unit_{sample}_{bad_unit.replace('/', '_')}", doc)
    assert reward == 0 and diag["semantic_equivalence_passed"] is False


def test_mut_conflicting_duplicate_unit_rejected(tmp_path: Path) -> None:
    doc = _base_policy()
    doc["on_repeat"]["when_all"].append(
        {"op": "verified_unit", "sample": "primary", "expected_unit": "gpm"}
    )
    reward, diag = _grade(tmp_path, "conflict_unit", doc)
    assert reward == 0 and diag["semantic_equivalence_passed"] is False


def test_mut_drop_every_single_predicate_in_decomposed_policy(tmp_path: Path) -> None:
    base = _decomposed_policy()
    for idx in range(len(base["on_repeat"]["when_all"])):
        mut = copy.deepcopy(base)
        dropped = mut["on_repeat"]["when_all"].pop(idx)
        reward, diag = _grade(tmp_path, f"decomp_drop_{idx}", mut)
        assert reward == 0, f"Dropping {dropped} was falsely accepted!"
        assert diag["semantic_equivalence_passed"] is False


def test_valid_equivalent_representations_zero_false_rejection(tmp_path: Path) -> None:
    # 1. Canonical solver output
    reward, diag = _grade(tmp_path, "eq_canonical", _base_policy())
    assert reward == 1 and diag["semantic_equivalence_passed"] is True

    # 2. Decomposed per-sample predicates
    reward, diag = _grade(tmp_path, "eq_decomposed", _decomposed_policy())
    assert reward == 1 and diag["semantic_equivalence_passed"] is True

    # 3. Numeric/decimal formatting equivalence (33 vs "33.00", 39 vs "39.000", 0.2 vs "0.20", "0.0" vs 0)
    fmt = _base_policy()
    _find_pred(fmt, "value_in_range", "both").update({"min": 33, "max": "39.000"})
    _find_pred(fmt, "abs_diff_lte").update({"max_diff": "0.20"})
    _find_pred(fmt, "fresh_age_sec", "both").update({"min_sec": "0.0", "max_sec": "60.00"})
    fmt["on_repeat"]["when_all"].reverse()
    reward, diag = _grade(tmp_path, "eq_fmt_reversed", fmt)
    assert reward == 1 and diag["semantic_equivalence_passed"] is True

    # 4. Redundant looser guards whose exact intersection equals required policy
    redundant = _decomposed_policy()
    redundant["on_repeat"]["when_all"].extend(
        [
            {"op": "value_gte", "sample": "both", "value": "30.0"},
            {"op": "value_lte", "sample": "both", "value": "45.0"},
            {"op": "abs_diff_lte", "max_diff": "0.5"},
            {"op": "fresh_age_sec", "sample": "both", "min_sec": -10, "max_sec": 120},
        ]
    )
    reward, diag = _grade(tmp_path, "eq_redundant_looser", redundant)
    assert reward == 1 and diag["semantic_equivalence_passed"] is True
    assert diag["effective_bounds"]["abs_diff_max"] == "0.2"
    assert diag["effective_bounds"]["samples"]["primary"]["flow_min_m3_h"] == "33.0"
    assert diag["effective_bounds"]["samples"]["reference"]["flow_max_m3_h"] == "39.0"

    # 5. Redundant exact duplicate + tighter check that DOES narrow the policy -> MUST reject
    tighter = _base_policy()
    tighter["on_repeat"]["when_all"].append({"op": "abs_diff_lte", "max_diff": "0.19"})
    reward, diag = _grade(tmp_path, "eq_redundant_tighter_bad", tighter)
    assert reward == 0 and diag["semantic_equivalence_passed"] is False
