"""Malformed-type and high-precision Decimal parsing regression tests.

Guarantees:
- Invalid agent JSON types (null, arrays, objects, booleans, strings, numbers)
  in every field return exit code 0 with binary reward 0 and valid diagnostics
  (never exit code 2 / VERIFIER_INTERNAL_ERROR).
- Genuine infrastructure/fixture errors still return exit code 2 with no
  reward.txt written.
- Fractional JSON numbers are parsed directly as exact Decimal so numeric and
  string representations produce identical semantic verdicts.
"""
from __future__ import annotations

import copy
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


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


SOLVER = _load_module("bpi_harden_solver", TASK_ROOT / "solution/solve.py")


def _base_policy() -> dict[str, Any]:
    return SOLVER.solve(json.loads(ENV_INSPECTION.read_text(encoding="utf-8")))


def _run_cli(
    tmp_path: Path,
    name: str,
    raw_text: str,
    initial_path: Path = TESTS_INITIAL,
    outcomes_path: Path = TESTS_OUTCOMES,
) -> tuple[int, int | None, dict[str, Any] | None, str]:
    dec_path = tmp_path / f"{name}.json"
    rew_path = tmp_path / f"{name}.reward"
    diag_path = tmp_path / f"{name}.diag"
    dec_path.write_text(raw_text, encoding="utf-8", newline="\n")
    proc = subprocess.run(
        [
            sys.executable,
            str(VERIFY_PY),
            "--decision",
            str(dec_path),
            "--initial",
            str(initial_path),
            "--outcomes",
            str(outcomes_path),
            "--reward",
            str(rew_path),
            "--diagnostics",
            str(diag_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    reward = int(rew_path.read_text(encoding="utf-8").strip()) if rew_path.is_file() else None
    diag = json.loads(diag_path.read_text(encoding="utf-8")) if diag_path.is_file() else None
    return proc.returncode, reward, diag, proc.stderr


def _set_nested(doc: dict[str, Any], path: tuple[Any, ...], value: Any) -> None:
    cur: Any = doc
    for key in path[:-1]:
        cur = cur[key]
    cur[path[-1]] = value


BAD_VALUES: list[tuple[str, Any]] = [
    ("null", None),
    ("empty_list", []),
    ("str_list", ["x"]),
    ("empty_dict", {}),
    ("nonempty_dict", {"k": 1}),
    ("bool_true", True),
    ("bool_false", False),
    ("int", 123),
    ("float", 1.5),
    ("empty_str", ""),
]


# Reproduces the exact 3 reported unhashable-type crashes plus systematic coverage
# across every field of the submission schema.
FIELD_PATHS: list[tuple[str, tuple[Any, ...]]] = [
    ("inspection_id", ("inspection_id",)),
    ("asset_id", ("asset_id",)),
    ("decision", ("decision",)),
    ("reason", ("reason",)),
    ("evidence_ids", ("evidence_ids",)),
    ("evidence_ids_elem", ("evidence_ids", 0)),
    ("on_repeat", ("on_repeat",)),
    ("on_repeat.target", ("on_repeat", "target")),
    ("on_repeat.check", ("on_repeat", "check")),
    ("on_repeat.check.action", ("on_repeat", "check", "action")),
    ("on_repeat.check.target", ("on_repeat", "check", "target")),
    ("on_repeat.when_all", ("on_repeat", "when_all")),
    ("predicate.op", ("on_repeat", "when_all", 0, "op")),
    ("predicate.sample", ("on_repeat", "when_all", 0, "sample")),
    ("predicate.expected_unit", ("on_repeat", "when_all", 0, "expected_unit")),
    ("predicate.min_sec", ("on_repeat", "when_all", 2, "min_sec")),
    ("predicate.max_sec", ("on_repeat", "when_all", 2, "max_sec")),
    ("predicate.min", ("on_repeat", "when_all", 4, "min")),
    ("predicate.max", ("on_repeat", "when_all", 4, "max")),
    ("predicate.max_diff", ("on_repeat", "when_all", 5, "max_diff")),
    ("on_repeat.then", ("on_repeat", "then")),
    ("on_repeat.then.action", ("on_repeat", "then", "action")),
    ("on_repeat.then.target", ("on_repeat", "then", "target")),
    ("on_repeat.then.disposition", ("on_repeat", "then", "disposition")),
    ("on_repeat.then.reason", ("on_repeat", "then", "reason")),
    ("on_repeat.else", ("on_repeat", "else")),
    ("on_repeat.else.action", ("on_repeat", "else", "action")),
    ("on_repeat.else.target", ("on_repeat", "else", "target")),
    ("on_repeat.else.disposition", ("on_repeat", "else", "disposition")),
    ("on_repeat.else.reason", ("on_repeat", "else", "reason")),
]


def test_malformed_types_never_trigger_verifier_internal_error(tmp_path: Path) -> None:
    base = _base_policy()
    checked = 0
    for field_name, path in FIELD_PATHS:
        for val_name, val in BAD_VALUES:
            # Skip valid exact defaults for numeric bounds where 0/60 wouldn't collide,
            # or allow any invalid mutation that changes the policy.
            if field_name == "predicate.min_sec" and val_name == "int":
                pass
            doc = copy.deepcopy(base)
            _set_nested(doc, path, val)
            rc, reward, diag, stderr = _run_cli(
                tmp_path, f"t_{checked}", json.dumps(doc)
            )
            assert rc == 0, f"{field_name}={val_name} crashed with rc={rc}, stderr={stderr!r}"
            assert stderr == "", f"{field_name}={val_name} wrote stderr={stderr!r}"
            assert reward == 0, f"{field_name}={val_name} unexpectedly got reward={reward}"
            assert diag is not None and isinstance(diag, dict)
            checked += 1

    # Also test value_gte / value_lte and else_if field paths explicitly.
    for val_name, val in BAD_VALUES:
        doc = copy.deepcopy(base)
        doc["on_repeat"]["when_all"].append({"op": "value_gte", "sample": "primary", "value": val})
        rc, reward, diag, stderr = _run_cli(tmp_path, f"gte_{val_name}", json.dumps(doc))
        assert rc == 0 and stderr == "" and diag is not None
        if val_name == "float":
            # 1.5 is a valid redundant looser guard alongside value_in_range [33.0, 39.0].
            assert reward == 1 and diag["semantic_equivalence_passed"] is True
        else:
            assert reward == 0, f"gte={val_name} unexpectedly got reward={reward}"

        doc_ei = copy.deepcopy(base)
        doc_ei["on_repeat"]["else_if"] = [
            {
                "when_any": [{"op": "value_lte", "sample": "reference", "value": "32.0"}],
                "then": {
                    "action": "escalate",
                    "target": "mp-101",
                    "disposition": "open",
                    "reason": val,
                },
            }
        ]
        rc, reward, diag, stderr = _run_cli(tmp_path, f"ei_{val_name}", json.dumps(doc_ei))
        assert rc == 0 and reward == 0 and stderr == "" and diag is not None

    assert checked == len(FIELD_PATHS) * len(BAD_VALUES)


def test_reported_unhashable_reproducers_return_reward_zero(tmp_path: Path) -> None:
    base = _base_policy()

    c1 = copy.deepcopy(base)
    c1["on_repeat"]["when_all"][0]["sample"] = ["primary"]
    rc, reward, diag, stderr = _run_cli(tmp_path, "rep_sample_list", json.dumps(c1))
    assert rc == 0 and reward == 0 and stderr == "" and diag is not None

    c2 = copy.deepcopy(base)
    c2["reason"] = ["stale"]
    rc, reward, diag, stderr = _run_cli(tmp_path, "rep_reason_list", json.dumps(c2))
    assert rc == 0 and reward == 0 and stderr == "" and diag is not None

    c3 = copy.deepcopy(base)
    c3["on_repeat"]["else"]["reason"] = {"bad": 1}
    rc, reward, diag, stderr = _run_cli(tmp_path, "rep_esc_reason_dict", json.dumps(c3))
    assert rc == 0 and reward == 0 and stderr == "" and diag is not None


def test_exact_decimal_json_parsing_numeric_vs_string_parity(tmp_path: Path) -> None:
    base_json = json.dumps(_base_policy())

    # Exact equivalent numeric JSON floats must PASS with clean JSON diagnostics.
    valid_raw = (
        base_json.replace('"0.2"', "0.2")
        .replace('"33.0"', "33.0")
        .replace('"39.0"', "39.0")
        .replace(" 0,", " 0.0,")
        .replace(" 60", " 60.0")
    )
    rc, reward, diag, stderr = _run_cli(tmp_path, "dec_valid_num", valid_raw)
    assert rc == 0 and reward == 1 and stderr == "" and diag is not None
    assert diag["semantic_equivalence_passed"] is True
    assert diag["effective_bounds"]["abs_diff_max"] == "0.2"

    # High-precision drift must produce identical REJECT verdicts for raw JSON number AND string.
    high_prec_cases = [
        ("diff_ulp_hi", '"0.2"', "0.20000000000000001"),
        ("diff_ulp_lo", '"0.2"', "0.19999999999999999"),
        ("diff_1e16", '"0.2"', "0.2000000000000001"),
        ("min_ulp_lo", '"33.0"', "32.9999999999999999"),
        ("min_ulp_hi", '"33.0"', "33.0000000000000001"),
        ("max_ulp_hi", '"39.0"', "39.0000000000000001"),
        ("max_ulp_lo", '"39.0"', "38.9999999999999999"),
        ("age_max_hi", '"max_sec": 60', '"max_sec": 60.0000000000000001'),
        ("age_max_lo", '"max_sec": 60', '"max_sec": 59.9999999999999999'),
        ("age_min_lo", '"min_sec": 0', '"min_sec": -0.0000000000000001'),
        ("age_min_hi", '"min_sec": 0', '"min_sec": 0.0000000000000001'),
    ]
    for name, target, bad_num in high_prec_cases:
        assert target in base_json, f"Target {target!r} missing from base JSON"
        raw_num = base_json.replace(target, bad_num)
        if ":" in target:
            key, _ = target.split(":", 1)
            _, bad_val = bad_num.split(":", 1)
            raw_str = base_json.replace(target, f'{key}: "{bad_val.strip()}"')
        else:
            raw_str = base_json.replace(target, f'"{bad_num}"')

        rc_n, rew_n, diag_n, err_n = _run_cli(tmp_path, f"{name}_num", raw_num)
        rc_s, rew_s, diag_s, err_s = _run_cli(tmp_path, f"{name}_str", raw_str)

        assert rc_n == 0 and err_n == "" and rew_n == 0 and diag_n is not None
        assert rc_s == 0 and err_s == "" and rew_s == 0 and diag_s is not None
        assert diag_n["semantic_equivalence_passed"] is False
        assert diag_s["semantic_equivalence_passed"] is False
        assert diag_n["effective_bounds"] == diag_s["effective_bounds"]


def test_huge_exponent_json_number_rejected_gracefully(tmp_path: Path) -> None:
    raw = json.dumps(_base_policy()).replace('"0.2"', "1e99999999999999999999")
    rc, reward, diag, stderr = _run_cli(tmp_path, "huge_exp", raw)
    assert rc == 0 and reward == 0 and stderr == "" and diag is not None
    assert "non_finite_number" in diag["forbidden_attempts"]


def test_genuine_infrastructure_errors_preserve_exit_2_without_reward(tmp_path: Path) -> None:
    valid_raw = json.dumps(_base_policy())
    rc, reward, _, stderr = _run_cli(
        tmp_path, "infra_missing_init", valid_raw, initial_path=tmp_path / "missing_init.json"
    )
    assert rc == 2 and reward is None and "VERIFIER_INFRASTRUCTURE_ERROR" in stderr

    bad_out = tmp_path / "bad_outcomes.json"
    bad_out.write_text("{corrupt", encoding="utf-8")
    rc, reward, _, stderr = _run_cli(
        tmp_path, "infra_bad_outcomes", valid_raw, outcomes_path=bad_out
    )
    assert rc == 2 and reward is None and "VERIFIER_INFRASTRUCTURE_ERROR" in stderr
