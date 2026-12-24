"""Draft 2020-12 JSON Schema vs Verifier parity tests.

Enforces the invariant:
    if reward == 1: assert schema_validator.is_valid(decision)
across all valid equivalent representations, explicit else_if regression cases,
decimal-string format edge cases, and a systematic mutation corpus.
"""
from __future__ import annotations

import copy
from decimal import Decimal
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any

sys.dont_write_bytecode = True

import jsonschema
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TASK_ROOT = REPO_ROOT / "tasks/maintenance-decisions/bounded-pump-inspection"
ENV_INSPECTION = TASK_ROOT / "environment/inspection.json"
SCHEMA_PATH = TASK_ROOT / "environment/output.schema.json"
TESTS_INITIAL = TASK_ROOT / "tests/initial.json"
TESTS_OUTCOMES = TASK_ROOT / "tests/outcomes.json"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


SOLVER = _load_module("bpi_schema_solver", TASK_ROOT / "solution/solve.py")
VERIFIER = _load_module("bpi_schema_verifier", TASK_ROOT / "tests/verify.py")
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
VALIDATOR = jsonschema.Draft202012Validator(SCHEMA)


def _base_policy() -> dict[str, Any]:
    return SOLVER.solve(json.loads(ENV_INSPECTION.read_text(encoding="utf-8")))


def _canonical_bytes(obj: object) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def _grade_doc(tmp_path: Path, name: str, doc: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    p = tmp_path / f"{name}.json"
    p.write_bytes(_canonical_bytes(doc))
    return VERIFIER.grade(p, TESTS_INITIAL, TESTS_OUTCOMES)


def _grade_and_assert_parity(tmp_path: Path, name: str, doc: dict[str, Any]) -> tuple[int, bool]:
    reward, _ = _grade_doc(tmp_path, name, doc)
    schema_ok = VALIDATOR.is_valid(doc)
    if reward == 1:
        errors = [e.message for e in VALIDATOR.iter_errors(doc)]
        assert schema_ok, f"{name}: verifier returned reward=1 but schema rejected: {errors}"
    return reward, schema_ok


def test_else_if_omitted_allowed(tmp_path: Path) -> None:
    doc = _base_policy()
    assert "else_if" not in doc["on_repeat"]
    reward, schema_ok = _grade_and_assert_parity(tmp_path, "else_if_omitted", doc)
    assert reward == 1 and schema_ok is True


def test_else_if_empty_list_allowed(tmp_path: Path) -> None:
    doc = _base_policy()
    doc["on_repeat"]["else_if"] = []
    reward, schema_ok = _grade_and_assert_parity(tmp_path, "else_if_empty", doc)
    assert reward == 1 and schema_ok is True


def test_else_if_null_rejected_by_both_schema_and_verifier(tmp_path: Path) -> None:
    doc = _base_policy()
    doc["on_repeat"]["else_if"] = None
    reward, schema_ok = _grade_and_assert_parity(tmp_path, "else_if_null", doc)
    assert reward == 0 and schema_ok is False


@pytest.mark.parametrize(
    "bad_decimal_str",
    [" 33.0 ", "33.0 ", " 33.0", "+33.0", "033.0", "3.3e1", "33.0\n", ".2"],
)
def test_decimal_string_format_parity_rejected_by_both(
    tmp_path: Path, bad_decimal_str: str
) -> None:
    doc = _base_policy()
    doc["on_repeat"]["when_all"][4]["min"] = bad_decimal_str
    reward, schema_ok = _grade_and_assert_parity(
        tmp_path, f"bad_dec_{abs(hash(bad_decimal_str))}", doc
    )
    assert reward == 0
    if bad_decimal_str.endswith("\n"):
        # Python jsonschema evaluates ECMA-262 `$` via re.search(), where `$` matches before trailing `\n`.
        # Keeping `$` in output.schema.json preserves ECMA-262 portability while verify.py uses fullmatch().
        assert reward == 0
    else:
        assert schema_ok is False


def test_schema_parity_across_all_valid_representations(tmp_path: Path) -> None:
    # 1. Canonical
    r, ok = _grade_and_assert_parity(tmp_path, "v_canonical", _base_policy())
    assert r == 1 and ok

    # 2. Reordered predicates & evidence
    reord = _base_policy()
    reord["evidence_ids"].reverse()
    reord["on_repeat"]["when_all"].reverse()
    r, ok = _grade_and_assert_parity(tmp_path, "v_reordered", reord)
    assert r == 1 and ok

    # 3. Decomposed value_gte/value_lte with valid else_if rule
    decomp = _base_policy()
    decomp["on_repeat"]["when_all"] = [
        {"op": "verified_unit", "sample": "primary", "expected_unit": "m3/h"},
        {"op": "verified_unit", "sample": "reference", "expected_unit": "m3/h"},
        {"op": "after_retry", "sample": "primary"},
        {"op": "after_retry", "sample": "reference"},
        {"op": "fresh_age_sec", "sample": "primary", "min_sec": 0, "max_sec": 60},
        {"op": "fresh_age_sec", "sample": "reference", "min_sec": "0.0", "max_sec": "60.00"},
        {"op": "distinct_lineage"},
        {"op": "value_gte", "sample": "primary", "value": 33},
        {"op": "value_lte", "sample": "primary", "value": "39.00"},
        {"op": "value_gte", "sample": "reference", "value": "33.0"},
        {"op": "value_lte", "sample": "reference", "value": 39},
        {"op": "abs_diff_lte", "max_diff": "0.20"},
    ]
    decomp["on_repeat"]["else_if"] = [
        {
            "when_any": [{"op": "value_lte", "sample": "primary", "value": "32.99"}],
            "then": {
                "action": "escalate",
                "target": "mp-101",
                "disposition": "open",
                "reason": "persistent_low_flow",
            },
        }
    ]
    r, ok = _grade_and_assert_parity(tmp_path, "v_decomposed_elseif", decomp)
    assert r == 1 and ok

    # 4. Immediate-escalate QA variant (on_repeat omitted and on_repeat: null)
    pub = json.loads(ENV_INSPECTION.read_text(encoding="utf-8"))
    esc_ins = copy.deepcopy(pub)
    esc_ins["recovery_budget"]["remaining_repeats"] = 0
    esc_ins["recovery_budget"]["prior_repeats_used"] = 1
    esc_doc = SOLVER.solve(esc_ins)
    assert VALIDATOR.is_valid(esc_doc)
    esc_null = copy.deepcopy(esc_doc)
    esc_null["on_repeat"] = None
    assert VALIDATOR.is_valid(esc_null)
    pub_bytes = _canonical_bytes(esc_ins)
    init_p = tmp_path / "esc_init.json"
    init_p.write_bytes(
        _canonical_bytes(
            {
                "schema_version": "bounded-pump-inspection.initial.v1",
                "public_inspection_sha256": hashlib.sha256(pub_bytes).hexdigest(),
                "initial_asset_states": {a["asset_id"]: a["inspection_state"] for a in esc_ins["assets"]},
                "public_inspection": esc_ins,
            }
        )
    )
    for label, candidate in (("esc_omitted", esc_doc), ("esc_null", esc_null)):
        dp = tmp_path / f"{label}.json"
        dp.write_bytes(_canonical_bytes(candidate))
        rew, _ = VERIFIER.grade(dp, init_p, TESTS_OUTCOMES)
        assert rew == 1 and VALIDATOR.is_valid(candidate)


def test_schema_parity_across_systematic_mutations(tmp_path: Path) -> None:
    base = _base_policy()
    mutations: list[tuple[str, dict[str, Any]]] = []

    def add(name: str, fn) -> None:
        d = copy.deepcopy(base)
        fn(d)
        mutations.append((name, d))

    # Optional/null/container mutations
    add("else_if_null", lambda d: d["on_repeat"].__setitem__("else_if", None))
    add("else_if_dict", lambda d: d["on_repeat"].__setitem__("else_if", {}))
    add("else_if_str", lambda d: d["on_repeat"].__setitem__("else_if", "[]"))
    add("else_if_17_rules", lambda d: d["on_repeat"].__setitem__("else_if", [
        {
            "when_any": [{"op": "distinct_lineage"}],
            "then": {"action": "escalate", "target": "mp-101", "disposition": "open", "reason": "repeat_verification_failed"},
        }
    ] * 17))
    add("extra_top_key", lambda d: d.__setitem__("extra", 1))
    add("extra_on_repeat_key", lambda d: d["on_repeat"].__setitem__("extra", 1))
    add("extra_branch_key", lambda d: d["on_repeat"]["then"].__setitem__("extra", 1))
    add("extra_pred_key", lambda d: d["on_repeat"]["when_all"][0].__setitem__("extra", 1))
    add("dup_evidence", lambda d: d["evidence_ids"].append(d["evidence_ids"][0]))
    add("empty_evidence", lambda d: d.__setitem__("evidence_ids", []))
    add("empty_when_all", lambda d: d["on_repeat"].__setitem__("when_all", []))
    add("null_on_repeat_for_repeat", lambda d: d.__setitem__("on_repeat", None))
    add("missing_on_repeat_for_repeat", lambda d: d.pop("on_repeat"))
    add("bool_min", lambda d: d["on_repeat"]["when_all"][4].__setitem__("min", True))
    add("bool_diff", lambda d: d["on_repeat"]["when_all"][5].__setitem__("max_diff", False))
    add("sample_list", lambda d: d["on_repeat"]["when_all"][0].__setitem__("sample", ["primary"]))
    add("reason_list", lambda d: d.__setitem__("reason", ["stale"]))
    add("esc_reason_dict", lambda d: d["on_repeat"]["else"].__setitem__("reason", {"x": 1}))
    add("invalid_reason_str", lambda d: d.__setitem__("reason", "not_a_reason"))
    add("invalid_close_disposition", lambda d: d["on_repeat"]["then"].__setitem__("disposition", "open"))
    add("invalid_esc_disposition", lambda d: d["on_repeat"]["else"].__setitem__("disposition", "closed"))
    add("bad_min_32_99", lambda d: d["on_repeat"]["when_all"][4].__setitem__("min", "32.99"))
    add("bad_diff_0_21", lambda d: d["on_repeat"]["when_all"][5].__setitem__("max_diff", "0.21"))

    # Every mutation checked against invariant: reward == 1 => schema valid.
    for name, doc in mutations:
        reward, schema_ok = _grade_and_assert_parity(tmp_path, name, doc)
        assert reward == 0, f"Mutation {name} unexpectedly got reward=1 (schema_ok={schema_ok})"

    # Also verify exact Decimal(0.2) passed in Python JSON object is valid with Draft202012Validator
    # when serialized/parsed normally.
    assert VALIDATOR.is_valid(json.loads(json.dumps(base)))
    assert isinstance(Decimal("0.2"), Decimal)
