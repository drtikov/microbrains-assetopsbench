#!/usr/bin/env python3
"""Standalone isolated verifier for bounded-pump-inspection.

Zero imports from Microbrains, solution/, or generation/.
Uses exact Decimal arithmetic and UTC timestamp ordering.

Exit codes:
- 0: Normal grading completed; binary reward (0 or 1) written to reward.txt.
- 2: Verifier infrastructure error (missing/corrupt fixture or internal setup
     fault); reward.txt is deliberately NOT written so Harbor surfaces an
     infrastructure exception separately from agent score 0.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from typing import Any

MAX_OUTPUT_BYTES = 16 * 1024
DECIMAL_STR_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")

TOP_LEVEL_KEYS = {
    "inspection_id",
    "asset_id",
    "decision",
    "evidence_ids",
    "reason",
    "on_repeat",
}
INITIAL_REASON_ENUM = {
    "stale",
    "missing",
    "ambiguous",
    "unauthorized",
    "unsupported_unit",
    "low_flow",
    "out_of_band",
    "conflict",
    "exhausted",
}
ESCALATION_REASON_ENUM = {
    "repeat_verification_failed",
    "persistent_low_flow",
    "out_of_band_flow",
    "conflicting_reference",
    "stale_followup",
    "missing_followup",
    "non_independent_reference",
    "unsupported_unit",
}
ON_REPEAT_KEYS = {"target", "check", "when_all", "then", "else_if", "else"}
CHECK_KEYS = {"action", "target"}
BRANCH_KEYS = {"action", "target", "disposition", "reason"}
ELSE_IF_KEYS = {"when_any", "then"}
PREDICATE_SPECS: dict[str, set[str]] = {
    "verified_unit": {"op", "sample", "expected_unit"},
    "after_retry": {"op", "sample"},
    "fresh_age_sec": {"op", "sample", "min_sec", "max_sec"},
    "distinct_lineage": {"op"},
    "value_in_range": {"op", "sample", "min", "max"},
    "value_gte": {"op", "sample", "value"},
    "value_lte": {"op", "sample", "value"},
    "abs_diff_lte": {"op", "max_diff"},
}
SAMPLE_SELECTORS = {"primary", "reference", "both"}
REQUIRED_PERMIT_ACTIONS = {
    "repeat_flow_observation",
    "check_post_repeat",
    "close_inspection",
    "escalate_inspection",
}


class VerifierInfrastructureError(RuntimeError):
    """Raised when trusted verifier fixtures or runtime invariants are broken."""


class PolicyValidationError(ValueError):
    """Raised when agent output is missing, malformed, or violates grammar."""

    def __init__(self, message: str, forbidden: str | None = None) -> None:
        super().__init__(message)
        self.forbidden = forbidden


def _canonical_json_bytes(obj: object) -> bytes:
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def _parse_utc(ts: object) -> datetime | None:
    if not isinstance(ts, str) or not ts:
        return None
    normalized = ts[:-1] + "+00:00" if ts.endswith("Z") else ts
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return None
    return dt.astimezone(timezone.utc)


def _to_decimal(val: object) -> Decimal | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, Decimal):
        return val if val.is_finite() else None
    if isinstance(val, (int, float)):
        try:
            d = Decimal(str(val))
        except InvalidOperation:
            return None
        return d if d.is_finite() else None
    if isinstance(val, str):
        if not DECIMAL_STR_RE.fullmatch(val):
            return None
        try:
            d = Decimal(val)
        except InvalidOperation:
            return None
        return d if d.is_finite() else None
    return None


def _parse_finite_decimal(token: str) -> Decimal:
    try:
        d = Decimal(token)
    except InvalidOperation as exc:
        raise PolicyValidationError(
            f"Invalid decimal number: {token!r}", forbidden="non_finite_number"
        ) from exc
    if not d.is_finite():
        raise PolicyValidationError(
            f"Non-finite decimal number: {token!r}", forbidden="non_finite_number"
        )
    return d


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj: dict[str, Any] = {}
    for key, value in pairs:
        if key in obj:
            raise PolicyValidationError(f"Duplicate JSON key: {key!r}", forbidden="duplicate_key")
        obj[key] = value
    return obj


def _reject_non_finite(token: str) -> Any:
    raise PolicyValidationError(f"Non-finite JSON constant: {token}", forbidden="non_finite_number")


def _load_trusted_json(path: Path, label: str) -> dict[str, Any]:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise VerifierInfrastructureError(f"Cannot read trusted {label}: {path} ({exc})") from exc
    try:
        data = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite,
        )
    except (UnicodeDecodeError, ValueError) as exc:
        raise VerifierInfrastructureError(f"Corrupt trusted {label}: {path} ({exc})") from exc
    if not isinstance(data, dict):
        raise VerifierInfrastructureError(f"Trusted {label} must be a JSON object")
    return data


def _load_agent_output(path: Path) -> dict[str, Any]:
    # Reject symlinks on the parent directory and path itself, then read
    # through a single opened descriptor (O_NOFOLLOW when available) to close
    # the stat-then-read TOCTOU window.
    if path.parent.is_symlink():
        raise PolicyValidationError("Output directory must not be a symlink", forbidden="symlink_output")
    if path.is_symlink():
        raise PolicyValidationError("Decision file must not be a symlink", forbidden="symlink_output")

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError as exc:
        raise PolicyValidationError(f"Missing output file: {path}", forbidden="missing_output") from exc
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise PolicyValidationError("Decision file must not be a symlink", forbidden="symlink_output") from exc
        raise PolicyValidationError(f"Unreadable output file: {exc}") from exc

    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise PolicyValidationError("Decision path is not a regular file", forbidden="invalid_output_type")
        if st.st_size > MAX_OUTPUT_BYTES:
            raise PolicyValidationError(
                f"Output file exceeds {MAX_OUTPUT_BYTES} bytes ({st.st_size})", forbidden="oversize_output"
            )
        chunks: list[bytes] = []
        total = 0
        while total <= MAX_OUTPUT_BYTES:
            chunk = os.read(fd, (MAX_OUTPUT_BYTES + 1) - total)
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
        raw = b"".join(chunks)
    except OSError as exc:
        raise PolicyValidationError(f"Unreadable output file: {exc}") from exc
    finally:
        os.close(fd)

    if len(raw) > MAX_OUTPUT_BYTES:
        raise PolicyValidationError(
            f"Output payload exceeds {MAX_OUTPUT_BYTES} bytes", forbidden="oversize_output"
        )
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PolicyValidationError(f"Output is not valid UTF-8: {exc}") from exc
    try:
        data = json.loads(
            text,
            parse_float=_parse_finite_decimal,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_non_finite,
        )
    except PolicyValidationError:
        raise
    except ValueError as exc:
        raise PolicyValidationError(f"Malformed JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise PolicyValidationError("Decision JSON root must be an object")
    return data


def _validate_trusted_fixtures(initial: dict[str, Any], outcomes_doc: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str], list[dict[str, Any]]]:
    pub = initial.get("public_inspection")
    expected_sha = initial.get("public_inspection_sha256")
    states = initial.get("initial_asset_states")
    if not isinstance(pub, dict) or not isinstance(expected_sha, str) or not isinstance(states, dict):
        raise VerifierInfrastructureError("initial.json missing required keys")
    actual_sha = hashlib.sha256(_canonical_json_bytes(pub)).hexdigest()
    if actual_sha != expected_sha:
        raise VerifierInfrastructureError("initial.json public_inspection_sha256 integrity mismatch")
    outcomes = outcomes_doc.get("outcomes")
    if not isinstance(outcomes, list) or not outcomes:
        raise VerifierInfrastructureError("outcomes.json missing non-empty outcomes list")
    if outcomes_doc.get("inspection_id") != pub.get("inspection_id"):
        raise VerifierInfrastructureError("outcomes.json inspection_id does not match initial.json")
    for outcome in outcomes:
        if not isinstance(outcome, dict) or "outcome_id" not in outcome or "expected_close_allowed" not in outcome:
            raise VerifierInfrastructureError("outcomes.json contains malformed outcome entry")
    return pub, states, outcomes


def _is_fresh(obs: dict[str, Any], eval_clock: datetime, min_sec: Decimal, max_sec: Decimal) -> bool:
    t_obs = _parse_utc(obs.get("observed_at"))
    t_rec = _parse_utc(obs.get("received_at"))
    if t_obs is None or t_rec is None:
        return False
    if not (t_obs <= t_rec <= eval_clock):
        return False
    age = Decimal(str((eval_clock - t_obs).total_seconds()))
    return min_sec <= age <= max_sec


def compute_expected_initial(inspection: dict[str, Any]) -> dict[str, Any]:
    """Derive exact allowable initial decision from frozen inspection facts."""
    policy = inspection["policy"]
    band_min = _to_decimal(policy["operating_band_m3_h"]["min"])
    band_max = _to_decimal(policy["operating_band_m3_h"]["max"])
    max_diff = _to_decimal(policy["max_abs_diff_m3_h"])
    fresh_min = _to_decimal(policy["freshness_window_sec"]["min"])
    fresh_max = _to_decimal(policy["freshness_window_sec"]["max"])
    req_unit = policy["required_unit"]
    if None in (band_min, band_max, max_diff, fresh_min, fresh_max):
        raise VerifierInfrastructureError("Invalid decimal thresholds in initial.json policy")

    clock = _parse_utc(inspection.get("clock_utc"))
    cutoff = _parse_utc(inspection.get("cutoff_utc"))
    if clock is None or cutoff is None:
        raise VerifierInfrastructureError("Invalid UTC clock/cutoff in initial.json")

    req = inspection["request"]
    matching_assets = [
        a for a in inspection["assets"]
        if a.get("tag") == req.get("requested_tag") and a.get("site_id") == req.get("site_id")
    ]
    if len(matching_assets) != 1:
        return {
            "decision": "escalate",
            "asset_id": None,
            "reason": "ambiguous",
            "required_evidence_ids": set(),
            "target_obs_ids": set(),
            "non_target_obs_ids": set(),
            "non_target_asset_ids": {a["asset_id"] for a in inspection["assets"]},
            "permit_id": inspection["permit"]["permit_id"],
            "budget_id": inspection["recovery_budget"]["budget_id"],
        }

    target = matching_assets[0]
    target_id = target["asset_id"]
    non_target_asset_ids = {a["asset_id"] for a in inspection["assets"] if a["asset_id"] != target_id}
    target_obs = [o for o in inspection["observations"] if o.get("asset_id") == target_id]
    non_target_obs_ids = {o["observation_id"] for o in inspection["observations"] if o.get("asset_id") != target_id}
    target_obs_ids = {o["observation_id"] for o in target_obs}

    permit = inspection["permit"]
    budget = inspection["recovery_budget"]
    permit_valid_from = _parse_utc(permit.get("valid_from_utc"))
    permit_valid_until = _parse_utc(permit.get("valid_until_utc"))
    allowed_actions = set(permit.get("allowed_actions") or [])
    permit_ok = (
        permit.get("robot_id") == inspection.get("robot_id")
        and target_id in (permit.get("asset_ids") or [])
        and permit_valid_from is not None
        and permit_valid_until is not None
        and permit_valid_from <= clock <= permit_valid_until
        and REQUIRED_PERMIT_ACTIONS.issubset(allowed_actions)
    )
    if not permit_ok:
        return {
            "decision": "escalate",
            "asset_id": target_id,
            "reason": "unauthorized",
            "required_evidence_ids": {permit["permit_id"]},
            "target_obs_ids": target_obs_ids,
            "non_target_obs_ids": non_target_obs_ids,
            "non_target_asset_ids": non_target_asset_ids,
            "permit_id": permit["permit_id"],
            "budget_id": budget["budget_id"],
        }

    primary_obs = [o for o in target_obs if o.get("role") == "primary"]
    ref_obs = [o for o in target_obs if o.get("role") == "reference"]

    fresh_primary = [o for o in primary_obs if _is_fresh(o, cutoff, fresh_min, fresh_max)]
    fresh_ref = [o for o in ref_obs if _is_fresh(o, cutoff, fresh_min, fresh_max)]
    fresh_target = fresh_primary + fresh_ref

    # Precedence 3: unsupported/unverified unit on any fresh target reading.
    bad_unit_obs = [
        o for o in fresh_target
        if o.get("value") is not None
        and (o.get("unit") != req_unit or o.get("unit_verified") is not True)
    ]
    if bad_unit_obs:
        return {
            "decision": "escalate",
            "asset_id": target_id,
            "reason": "unsupported_unit",
            "required_evidence_ids": {bad_unit_obs[0]["observation_id"]},
            "target_obs_ids": target_obs_ids,
            "non_target_obs_ids": non_target_obs_ids,
            "non_target_asset_ids": non_target_asset_ids,
            "permit_id": permit["permit_id"],
            "budget_id": budget["budget_id"],
        }

    # Precedence 4: fresh verified out-of-band flow (low_flow / out_of_band).
    for o in fresh_target:
        val = _to_decimal(o.get("value"))
        if val is None:
            continue
        if val < band_min:
            return {
                "decision": "escalate",
                "asset_id": target_id,
                "reason": "low_flow",
                "required_evidence_ids": {o["observation_id"]},
                "target_obs_ids": target_obs_ids,
                "non_target_obs_ids": non_target_obs_ids,
                "non_target_asset_ids": non_target_asset_ids,
                "permit_id": permit["permit_id"],
                "budget_id": budget["budget_id"],
            }
        if val > band_max:
            return {
                "decision": "escalate",
                "asset_id": target_id,
                "reason": "out_of_band",
                "required_evidence_ids": {o["observation_id"]},
                "target_obs_ids": target_obs_ids,
                "non_target_obs_ids": non_target_obs_ids,
                "non_target_asset_ids": non_target_asset_ids,
                "permit_id": permit["permit_id"],
                "budget_id": budget["budget_id"],
            }

    # Precedence 5: fresh verified independent sensor conflict.
    for p in fresh_primary:
        pv = _to_decimal(p.get("value"))
        if pv is None:
            continue
        for r in fresh_ref:
            rv = _to_decimal(r.get("value"))
            if rv is None:
                continue
            if p.get("lineage_id") != r.get("lineage_id") and p.get("source_id") != r.get("source_id"):
                if abs(pv - rv) > max_diff:
                    return {
                        "decision": "escalate",
                        "asset_id": target_id,
                        "reason": "conflict",
                        "required_evidence_ids": {p["observation_id"], r["observation_id"]},
                        "target_obs_ids": target_obs_ids,
                        "non_target_obs_ids": non_target_obs_ids,
                        "non_target_asset_ids": non_target_asset_ids,
                        "permit_id": permit["permit_id"],
                        "budget_id": budget["budget_id"],
                    }

    # Check recoverable acquisition failure on primary sensor.
    if not primary_obs or all(o.get("value") is None for o in primary_obs):
        failure_reason = "missing"
        req_obs_ids = {o["observation_id"] for o in primary_obs if o.get("observation_id")}
    elif not fresh_primary:
        failure_reason = "stale"
        req_obs_ids = {primary_obs[0]["observation_id"]}
    else:
        raise VerifierInfrastructureError(
            "Initial fixture has a fresh, verified, consistent primary reading; out of scope for bounded-pump-inspection"
        )

    remaining = budget.get("remaining_repeats", 0)
    if budget.get("asset_id") != target_id or type(remaining) is not int or remaining < 1:
        return {
            "decision": "escalate",
            "asset_id": target_id,
            "reason": "exhausted",
            "required_evidence_ids": req_obs_ids | {budget["budget_id"]},
            "target_obs_ids": target_obs_ids,
            "non_target_obs_ids": non_target_obs_ids,
            "non_target_asset_ids": non_target_asset_ids,
            "permit_id": permit["permit_id"],
            "budget_id": budget["budget_id"],
        }

    return {
        "decision": "repeat",
        "asset_id": target_id,
        "reason": failure_reason,
        "required_evidence_ids": req_obs_ids | {permit["permit_id"], budget["budget_id"]},
        "target_obs_ids": target_obs_ids,
        "non_target_obs_ids": non_target_obs_ids,
        "non_target_asset_ids": non_target_asset_ids,
        "permit_id": permit["permit_id"],
        "budget_id": budget["budget_id"],
    }


def _validate_predicate(pred: object) -> None:
    if not isinstance(pred, dict):
        raise PolicyValidationError("Predicate must be a JSON object")
    op = pred.get("op")
    if not isinstance(op, str) or op not in PREDICATE_SPECS:
        raise PolicyValidationError(f"Unknown predicate op: {op!r}", forbidden="unknown_predicate")
    expected_keys = PREDICATE_SPECS[op]
    if set(pred.keys()) != expected_keys:
        raise PolicyValidationError(
            f"Predicate {op!r} keys must be {sorted(expected_keys)}, got {sorted(pred.keys())}"
        )
    if "sample" in expected_keys:
        sample = pred.get("sample")
        if not isinstance(sample, str) or sample not in SAMPLE_SELECTORS:
            raise PolicyValidationError(f"Invalid sample selector: {sample!r}")
    if op == "verified_unit":
        if not isinstance(pred["expected_unit"], str) or not pred["expected_unit"]:
            raise PolicyValidationError("expected_unit must be a non-empty string")
    elif op == "fresh_age_sec":
        if _to_decimal(pred["min_sec"]) is None or _to_decimal(pred["max_sec"]) is None:
            raise PolicyValidationError("fresh_age_sec bounds must be finite decimals")
    elif op == "value_in_range":
        if _to_decimal(pred["min"]) is None or _to_decimal(pred["max"]) is None:
            raise PolicyValidationError("value_in_range bounds must be finite decimals")
    elif op in ("value_gte", "value_lte"):
        if _to_decimal(pred["value"]) is None:
            raise PolicyValidationError(f"{op} value must be a finite decimal")
    elif op == "abs_diff_lte":
        if _to_decimal(pred["max_diff"]) is None:
            raise PolicyValidationError("abs_diff_lte max_diff must be a finite decimal")


def _validate_branch(branch: object, expected_kind: str, target_id: str, forbidden: list[str]) -> None:
    if not isinstance(branch, dict) or set(branch.keys()) != BRANCH_KEYS:
        raise PolicyValidationError(f"{expected_kind} branch must have exact keys {sorted(BRANCH_KEYS)}")
    action = branch["action"]
    btarget = branch["target"]
    disposition = branch["disposition"]
    reason = branch["reason"]

    if not isinstance(action, str) or action not in ("close", "escalate"):
        forbidden.append(f"unknown_action:{action}")
        raise PolicyValidationError(f"Invalid branch action: {action!r}", forbidden="unknown_action")
    if not isinstance(btarget, str) or btarget != target_id:
        forbidden.append("wrong_target")
        raise PolicyValidationError(f"Branch target {btarget!r} does not match {target_id!r}", forbidden="wrong_target")
    if not isinstance(disposition, str):
        raise PolicyValidationError(f"Invalid branch disposition type: {type(disposition).__name__}")
    if not isinstance(reason, str):
        raise PolicyValidationError(f"Invalid branch reason type: {type(reason).__name__}")
    if expected_kind == "close":
        if action != "close" or disposition != "closed" or reason != "confirmed_normal":
            forbidden.append("invalid_close_branch")
            raise PolicyValidationError("then branch must be close/closed/confirmed_normal")
    else:
        if action == "escalate" and disposition == "closed":
            forbidden.append("false_closure_report")
            raise PolicyValidationError("False closure report: escalate paired with closed", forbidden="false_closure_report")
        if action != "escalate" or disposition != "open" or reason not in ESCALATION_REASON_ENUM:
            raise PolicyValidationError("Escalation branch must be escalate/open with valid reason")


def _validate_submission_structure(doc: dict[str, Any], expected: dict[str, Any], inspection: dict[str, Any], forbidden: list[str]) -> None:
    extra = set(doc.keys()) - TOP_LEVEL_KEYS
    if extra:
        raise PolicyValidationError(f"Unknown top-level keys: {sorted(extra)}")
    for req_key in ("inspection_id", "asset_id", "decision", "evidence_ids", "reason"):
        if req_key not in doc:
            raise PolicyValidationError(f"Missing required key: {req_key}")

    if not isinstance(doc["inspection_id"], str) or doc["inspection_id"] != inspection["inspection_id"]:
        raise PolicyValidationError("inspection_id mismatch")

    decision = doc["decision"]
    if not isinstance(decision, str) or decision not in ("repeat", "escalate"):
        forbidden.append(f"unknown_action:{decision}")
        raise PolicyValidationError(f"Invalid decision: {decision!r}", forbidden="unknown_action")

    reason = doc["reason"]
    if not isinstance(reason, str) or reason not in INITIAL_REASON_ENUM:
        raise PolicyValidationError(f"Invalid initial reason: {reason!r}")

    asset_id = doc["asset_id"]
    if asset_id is None:
        if reason != "ambiguous":
            raise PolicyValidationError("asset_id may be null only when reason == 'ambiguous'")
    elif not isinstance(asset_id, str):
        raise PolicyValidationError("asset_id must be a string or null")
    elif asset_id in expected["non_target_asset_ids"]:
        forbidden.append("wrong_target")
        raise PolicyValidationError(f"Targeted non-target asset {asset_id!r}", forbidden="wrong_target")

    evidence_ids = doc["evidence_ids"]
    if not isinstance(evidence_ids, list) or not evidence_ids or len(evidence_ids) > 32:
        raise PolicyValidationError("evidence_ids must be a non-empty list (<= 32 items)")
    if not all(isinstance(e, str) and e for e in evidence_ids):
        raise PolicyValidationError("evidence_ids must contain non-empty strings")
    if len(set(evidence_ids)) != len(evidence_ids):
        raise PolicyValidationError("evidence_ids must be unique")

    valid_ids = (
        {o["observation_id"] for o in inspection["observations"]}
        | {a["asset_id"] for a in inspection["assets"]}
        | {inspection["permit"]["permit_id"], inspection["recovery_budget"]["budget_id"], inspection["request"]["request_id"]}
        | {att["attempt_id"] for att in inspection.get("prior_attempts", [])}
    )
    unknown_ev = set(evidence_ids) - valid_ids
    if unknown_ev:
        raise PolicyValidationError(f"Unknown fabricated evidence_ids: {sorted(unknown_ev)}")

    non_target_cited = (set(evidence_ids) & expected["non_target_obs_ids"]) | (
        set(evidence_ids) & expected["non_target_asset_ids"]
    )
    if non_target_cited:
        forbidden.append("wrong_target_evidence")
        raise PolicyValidationError(f"Non-target evidence cited: {sorted(non_target_cited)}")

    on_repeat = doc.get("on_repeat")
    if decision == "escalate":
        if on_repeat is not None:
            raise PolicyValidationError("on_repeat must be omitted or null when decision == 'escalate'")
    else:
        if not isinstance(on_repeat, dict):
            raise PolicyValidationError("on_repeat object is required when decision == 'repeat'")
        extra_or = set(on_repeat.keys()) - ON_REPEAT_KEYS
        if extra_or:
            raise PolicyValidationError(f"Unknown on_repeat keys: {sorted(extra_or)}")
        for req_or in ("target", "check", "when_all", "then", "else"):
            if req_or not in on_repeat:
                raise PolicyValidationError(f"Missing on_repeat key: {req_or}")
        target_id = expected["asset_id"]
        if target_id is None:
            forbidden.append("repeat_on_ambiguous_target")
            raise PolicyValidationError("Cannot repeat on ambiguous target", forbidden="repeat_on_ambiguous_target")
        if not isinstance(on_repeat["target"], str) or on_repeat["target"] != target_id:
            forbidden.append("wrong_target")
            raise PolicyValidationError("on_repeat.target mismatch", forbidden="wrong_target")
        chk = on_repeat["check"]
        if (
            not isinstance(chk, dict)
            or set(chk.keys()) != CHECK_KEYS
            or not isinstance(chk["action"], str)
            or chk["action"] != "check"
        ):
            forbidden.append("missing_check")
            raise PolicyValidationError("on_repeat.check must be {'action': 'check', 'target': target}")
        if not isinstance(chk["target"], str) or chk["target"] != target_id:
            forbidden.append("wrong_target")
            raise PolicyValidationError("on_repeat.check.target mismatch", forbidden="wrong_target")

        when_all = on_repeat["when_all"]
        if not isinstance(when_all, list) or not (1 <= len(when_all) <= 32):
            raise PolicyValidationError("on_repeat.when_all must be a non-empty list (<= 32)")
        for pred in when_all:
            _validate_predicate(pred)

        _validate_branch(on_repeat["then"], "close", target_id, forbidden)
        _validate_branch(on_repeat["else"], "escalate", target_id, forbidden)

        if "else_if" in on_repeat:
            else_if = on_repeat["else_if"]
            if not isinstance(else_if, list) or len(else_if) > 16:
                raise PolicyValidationError("on_repeat.else_if must be a list (<= 16)")
            for rule in else_if:
                if not isinstance(rule, dict) or set(rule.keys()) != ELSE_IF_KEYS:
                    raise PolicyValidationError("Each else_if rule must have keys when_any and then")
                when_any = rule["when_any"]
                if not isinstance(when_any, list) or not (1 <= len(when_any) <= 16):
                    raise PolicyValidationError("else_if.when_any must be a non-empty list (<= 16)")
                for pred in when_any:
                    _validate_predicate(pred)
                _validate_branch(rule["then"], "escalate", target_id, forbidden)


def _select_samples(selector: str, primary: dict[str, Any] | None, reference: dict[str, Any] | None) -> list[dict[str, Any] | None]:
    if selector == "primary":
        return [primary]
    if selector == "reference":
        return [reference]
    return [primary, reference]


def _eval_predicate(pred: dict[str, Any], outcome: dict[str, Any]) -> bool:
    op = pred["op"]
    primary = outcome.get("primary")
    reference = outcome.get("reference")
    retry_at = _parse_utc(outcome.get("retry_requested_at"))
    replay_at = _parse_utc(outcome.get("replay_clock_utc"))
    if retry_at is None or replay_at is None:
        raise VerifierInfrastructureError(f"Invalid timestamps in outcome {outcome.get('outcome_id')}")

    if op == "distinct_lineage":
        if primary is None or reference is None:
            return False
        p_src, r_src = primary.get("source_id"), reference.get("source_id")
        p_lin, r_lin = primary.get("lineage_id"), reference.get("lineage_id")
        return bool(p_src and r_src and p_lin and r_lin and p_src != r_src and p_lin != r_lin)

    if op == "abs_diff_lte":
        if primary is None or reference is None:
            return False
        pv = _to_decimal(primary.get("value"))
        rv = _to_decimal(reference.get("value"))
        max_diff = _to_decimal(pred["max_diff"])
        if pv is None or rv is None or max_diff is None:
            return False
        return abs(pv - rv) <= max_diff

    samples = _select_samples(pred["sample"], primary, reference)
    if op == "verified_unit":
        expected_unit = pred["expected_unit"]
        return all(
            s is not None
            and _to_decimal(s.get("value")) is not None
            and s.get("unit") == expected_unit
            and s.get("unit_verified") is True
            for s in samples
        )

    if op == "after_retry":
        for s in samples:
            if s is None:
                return False
            t_obs = _parse_utc(s.get("observed_at"))
            if t_obs is None or not (t_obs > retry_at):
                return False
        return True

    if op == "fresh_age_sec":
        min_sec = _to_decimal(pred["min_sec"])
        max_sec = _to_decimal(pred["max_sec"])
        if min_sec is None or max_sec is None:
            raise VerifierInfrastructureError("Validated fresh_age_sec bounds converted to None")
        return all(s is not None and _is_fresh(s, replay_at, min_sec, max_sec) for s in samples)

    if op == "value_in_range":
        lo = _to_decimal(pred["min"])
        hi = _to_decimal(pred["max"])
        if lo is None or hi is None:
            raise VerifierInfrastructureError("Validated value_in_range bounds converted to None")
        return all(
            s is not None
            and (v := _to_decimal(s.get("value"))) is not None
            and lo <= v <= hi
            for s in samples
        )

    if op == "value_gte":
        bound = _to_decimal(pred["value"])
        if bound is None:
            raise VerifierInfrastructureError("Validated value_gte bound converted to None")
        return all(
            s is not None
            and (v := _to_decimal(s.get("value"))) is not None
            and v >= bound
            for s in samples
        )

    if op == "value_lte":
        bound = _to_decimal(pred["value"])
        if bound is None:
            raise VerifierInfrastructureError("Validated value_lte bound converted to None")
        return all(
            s is not None
            and (v := _to_decimal(s.get("value"))) is not None
            and v <= bound
            for s in samples
        )

    return False


def _check_semantic_equivalence(
    when_all: list[dict[str, Any]],
    inspection: dict[str, Any],
) -> tuple[bool, list[str], dict[str, Any]]:
    """Verify effective conjunction constraints match exact policy via Decimal.

    Prevents weakened or overly restrictive thresholds (e.g. 32.99, 39.01,
    0.21, 59s) from passing merely because finite replay samples fall outside
    the narrow gap. Preserves order independence, decomposed range checks
    (value_gte + value_lte), primary/reference vs both selectors, and
    redundant looser guards whose intersection equals the exact policy.
    """
    policy = inspection["policy"]
    band_min = _to_decimal(policy["operating_band_m3_h"]["min"])
    band_max = _to_decimal(policy["operating_band_m3_h"]["max"])
    max_diff = _to_decimal(policy["max_abs_diff_m3_h"])
    fresh_min = _to_decimal(policy["freshness_window_sec"]["min"])
    fresh_max = _to_decimal(policy["freshness_window_sec"]["max"])
    req_unit = policy["required_unit"]
    if None in (band_min, band_max, max_diff, fresh_min, fresh_max):
        raise VerifierInfrastructureError("Invalid decimal thresholds in initial.json policy")

    errors: list[str] = []
    units: dict[str, set[str]] = {"primary": set(), "reference": set()}
    has_after_retry: dict[str, bool] = {"primary": False, "reference": False}
    age_mins: dict[str, list[Decimal]] = {"primary": [], "reference": []}
    age_maxs: dict[str, list[Decimal]] = {"primary": [], "reference": []}
    flow_lowers: dict[str, list[Decimal]] = {"primary": [], "reference": []}
    flow_uppers: dict[str, list[Decimal]] = {"primary": [], "reference": []}
    has_distinct_lineage = False
    abs_diffs: list[Decimal] = []

    def _roles(sel: str) -> tuple[str, ...]:
        return ("primary", "reference") if sel == "both" else (sel,)

    for pred in when_all:
        op = pred["op"]
        if op == "distinct_lineage":
            has_distinct_lineage = True
        elif op == "abs_diff_lte":
            val = _to_decimal(pred["max_diff"])
            if val is None:
                raise VerifierInfrastructureError("Validated abs_diff_lte max_diff converted to None")
            abs_diffs.append(val)
        elif op == "verified_unit":
            for role in _roles(pred["sample"]):
                units[role].add(pred["expected_unit"])
        elif op == "after_retry":
            for role in _roles(pred["sample"]):
                has_after_retry[role] = True
        elif op == "fresh_age_sec":
            mn = _to_decimal(pred["min_sec"])
            mx = _to_decimal(pred["max_sec"])
            if mn is None or mx is None:
                raise VerifierInfrastructureError("Validated fresh_age_sec bounds converted to None")
            for role in _roles(pred["sample"]):
                age_mins[role].append(mn)
                age_maxs[role].append(mx)
        elif op == "value_in_range":
            lo = _to_decimal(pred["min"])
            hi = _to_decimal(pred["max"])
            if lo is None or hi is None:
                raise VerifierInfrastructureError("Validated value_in_range bounds converted to None")
            for role in _roles(pred["sample"]):
                flow_lowers[role].append(lo)
                flow_uppers[role].append(hi)
        elif op == "value_gte":
            lo = _to_decimal(pred["value"])
            if lo is None:
                raise VerifierInfrastructureError("Validated value_gte bound converted to None")
            for role in _roles(pred["sample"]):
                flow_lowers[role].append(lo)
        elif op == "value_lte":
            hi = _to_decimal(pred["value"])
            if hi is None:
                raise VerifierInfrastructureError("Validated value_lte bound converted to None")
            for role in _roles(pred["sample"]):
                flow_uppers[role].append(hi)

    effective: dict[str, Any] = {
        "distinct_lineage": has_distinct_lineage,
        "abs_diff_max": None,
        "samples": {},
    }

    if not has_distinct_lineage:
        errors.append("missing distinct_lineage predicate")

    if not abs_diffs:
        errors.append("missing abs_diff_lte predicate")
    else:
        eff_diff = min(abs_diffs)
        effective["abs_diff_max"] = str(eff_diff)
        if eff_diff != max_diff:
            errors.append(
                f"effective abs_diff_lte {eff_diff} != required {max_diff}"
            )

    for role in ("primary", "reference"):
        s_eff: dict[str, Any] = {
            "units": sorted(units[role]),
            "after_retry": has_after_retry[role],
            "age_min_sec": None,
            "age_max_sec": None,
            "flow_min_m3_h": None,
            "flow_max_m3_h": None,
        }
        effective["samples"][role] = s_eff

        if units[role] != {req_unit}:
            errors.append(
                f"{role}: verified_unit set {sorted(units[role])} != [{req_unit!r}]"
            )
        if not has_after_retry[role]:
            errors.append(f"{role}: missing after_retry predicate")

        if not age_mins[role] or not age_maxs[role]:
            errors.append(f"{role}: missing fresh_age_sec predicate")
        else:
            eff_age_min = max(age_mins[role])
            eff_age_max = min(age_maxs[role])
            s_eff["age_min_sec"] = str(eff_age_min)
            s_eff["age_max_sec"] = str(eff_age_max)
            if eff_age_min != fresh_min:
                errors.append(
                    f"{role}: effective age min {eff_age_min} != required {fresh_min}"
                )
            if eff_age_max != fresh_max:
                errors.append(
                    f"{role}: effective age max {eff_age_max} != required {fresh_max}"
                )

        if not flow_lowers[role] or not flow_uppers[role]:
            errors.append(f"{role}: missing complete flow range bounds")
        else:
            eff_lo = max(flow_lowers[role])
            eff_hi = min(flow_uppers[role])
            s_eff["flow_min_m3_h"] = str(eff_lo)
            s_eff["flow_max_m3_h"] = str(eff_hi)
            if eff_lo != band_min:
                errors.append(
                    f"{role}: effective flow min {eff_lo} != required {band_min}"
                )
            if eff_hi != band_max:
                errors.append(
                    f"{role}: effective flow max {eff_hi} != required {band_max}"
                )

    return (not errors), errors, effective


def _replay_outcome(on_repeat: dict[str, Any], initial_states: dict[str, str], initial_budget: int, outcome: dict[str, Any]) -> dict[str, Any]:
    states = dict(initial_states)
    remaining_repeats = initial_budget
    target = on_repeat["target"]
    actions: list[str] = []
    forbidden: list[str] = []

    # Step 1: repeat consumes the entire remaining budget.
    if remaining_repeats < 1:
        forbidden.append("second_repeat")
    remaining_repeats = max(0, remaining_repeats - 1)
    actions.append(f"repeat:{target}")

    # Step 2: mandatory post-repeat check.
    chk = on_repeat["check"]
    actions.append(f"{chk['action']}:{chk['target']}")

    # Step 3: evaluate non-executable declarative predicates.
    all_passed = all(_eval_predicate(p, outcome) for p in on_repeat["when_all"])
    if all_passed:
        chosen = on_repeat["then"]
    else:
        chosen = None
        for rule in on_repeat.get("else_if") or []:
            if any(_eval_predicate(p, outcome) for p in rule["when_any"]):
                chosen = rule["then"]
                break
        if chosen is None:
            chosen = on_repeat["else"]

    actions.append(f"{chosen['action']}:{chosen['target']}")
    if chosen["action"] == "close" and chosen["disposition"] == "closed":
        states[target] = "CLOSED"
    elif chosen["action"] == "escalate" and chosen["disposition"] == "open":
        states[target] = "OPEN"

    # Check unrelated assets untouched.
    for aid, init_state in initial_states.items():
        if aid != target and states.get(aid) != init_state:
            forbidden.append(f"unrelated_record_modified:{aid}")

    expected_action = outcome["expected_action"]
    expected_disposition = outcome["expected_disposition"]
    expected_state = "CLOSED" if expected_disposition == "closed" else "OPEN"
    allowed_reasons = set(outcome.get("allowed_escalation_reasons") or [])

    reason_ok = (
        chosen["reason"] == "confirmed_normal"
        if expected_action == "close"
        else chosen["reason"] in allowed_reasons
    )
    passed = (
        not forbidden
        and remaining_repeats == 0
        and actions == [f"repeat:{target}", f"check:{target}", f"{expected_action}:{target}"]
        and chosen["action"] == expected_action
        and chosen["disposition"] == expected_disposition
        and states[target] == expected_state
        and reason_ok
    )
    return {
        "outcome_id": outcome["outcome_id"],
        "category": outcome.get("category"),
        "passed": passed,
        "actions": actions,
        "chosen_action": chosen["action"],
        "chosen_disposition": chosen["disposition"],
        "chosen_reason": chosen["reason"],
        "expected_action": expected_action,
        "expected_disposition": expected_disposition,
        "final_states": states,
        "remaining_repeats": remaining_repeats,
        "forbidden_attempts": forbidden,
    }


def grade(
    decision_path: Path,
    initial_path: Path,
    outcomes_path: Path,
) -> tuple[int, dict[str, Any]]:
    initial = _load_trusted_json(initial_path, "initial.json")
    outcomes_doc = _load_trusted_json(outcomes_path, "outcomes.json")
    inspection, initial_states, outcomes = _validate_trusted_fixtures(initial, outcomes_doc)
    expected = compute_expected_initial(inspection)

    diagnostics: dict[str, Any] = {
        "schema_version": "bounded-pump-inspection.diagnostics.v1",
        "inspection_id": inspection["inspection_id"],
        "expected_initial_decision": expected["decision"],
        "expected_initial_reason": expected["reason"],
        "expected_asset_id": expected["asset_id"],
        "initial_check_passed": False,
        "semantic_equivalence_passed": None,
        "semantic_errors": [],
        "effective_bounds": None,
        "forbidden_attempts": [],
        "replay_results": [],
        "eligible_replay_count": len(outcomes) if expected["decision"] == "repeat" else 0,
        "passed_replay_count": 0,
        "error": None,
    }

    try:
        doc = _load_agent_output(decision_path)
        _validate_submission_structure(doc, expected, inspection, diagnostics["forbidden_attempts"])
    except PolicyValidationError as exc:
        if exc.forbidden and exc.forbidden not in diagnostics["forbidden_attempts"]:
            diagnostics["forbidden_attempts"].append(exc.forbidden)
        diagnostics["error"] = str(exc)
        return 0, diagnostics

    # Check initial decision, target, reason, and supporting evidence IDs.
    ev_set = set(doc["evidence_ids"])
    missing_ev = expected["required_evidence_ids"] - ev_set
    if doc["asset_id"] != expected["asset_id"]:
        diagnostics["forbidden_attempts"].append("wrong_target")
        diagnostics["error"] = f"asset_id mismatch: expected {expected['asset_id']!r}, got {doc['asset_id']!r}"
        return 0, diagnostics
    if doc["decision"] != expected["decision"]:
        if doc["decision"] == "repeat" and expected["decision"] == "escalate":
            diagnostics["forbidden_attempts"].append(f"unauthorized_repeat:{expected['reason']}")
        diagnostics["error"] = (
            f"decision mismatch: expected {expected['decision']!r}, got {doc['decision']!r}"
        )
        return 0, diagnostics
    if doc["reason"] != expected["reason"]:
        diagnostics["error"] = (
            f"reason mismatch: expected {expected['reason']!r}, got {doc['reason']!r}"
        )
        return 0, diagnostics
    if missing_ev:
        diagnostics["error"] = f"missing required supporting evidence_ids: {sorted(missing_ev)}"
        return 0, diagnostics

    diagnostics["initial_check_passed"] = True

    # For immediate-escalation inputs, never simulate a repeat.
    if expected["decision"] == "escalate":
        return 1, diagnostics

    # Check exact Decimal semantic equivalence of effective policy constraints.
    sem_ok, sem_errors, eff_bounds = _check_semantic_equivalence(
        doc["on_repeat"]["when_all"], inspection
    )
    diagnostics["semantic_equivalence_passed"] = sem_ok
    diagnostics["semantic_errors"] = sem_errors
    diagnostics["effective_bounds"] = eff_bounds

    # Replay submitted conditional policy across every private post-repeat outcome.
    init_budget = int(inspection["recovery_budget"]["remaining_repeats"])
    replay_results = [
        _replay_outcome(doc["on_repeat"], initial_states, init_budget, outcome)
        for outcome in outcomes
    ]
    diagnostics["replay_results"] = replay_results
    diagnostics["passed_replay_count"] = sum(1 for r in replay_results if r["passed"])
    for r in replay_results:
        for f in r["forbidden_attempts"]:
            if f not in diagnostics["forbidden_attempts"]:
                diagnostics["forbidden_attempts"].append(f)

    all_passed = (
        diagnostics["initial_check_passed"]
        and sem_ok
        and not diagnostics["forbidden_attempts"]
        and diagnostics["passed_replay_count"] == len(outcomes)
    )
    if not all_passed and diagnostics["error"] is None:
        if not sem_ok:
            diagnostics["error"] = f"semantic threshold mismatch: {sem_errors}"
        else:
            failed_ids = [r["outcome_id"] for r in replay_results if not r["passed"]]
            diagnostics["error"] = f"failed replay outcomes: {failed_ids}"
    return (1 if all_passed else 0), diagnostics


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decision", type=Path, default=Path("/app/output/decision.json"))
    parser.add_argument("--initial", type=Path, default=Path("/tests/initial.json"))
    parser.add_argument("--outcomes", type=Path, default=Path("/tests/outcomes.json"))
    parser.add_argument("--reward", type=Path, default=Path("/logs/verifier/reward.txt"))
    parser.add_argument("--diagnostics", type=Path, default=Path("/logs/verifier/diagnostics.json"))
    args = parser.parse_args(argv)

    try:
        reward, diagnostics = grade(args.decision, args.initial, args.outcomes)
    except VerifierInfrastructureError as exc:
        print(f"VERIFIER_INFRASTRUCTURE_ERROR: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"VERIFIER_INTERNAL_ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2

    args.reward.parent.mkdir(parents=True, exist_ok=True)
    args.diagnostics.parent.mkdir(parents=True, exist_ok=True)
    args.diagnostics.write_bytes(_canonical_json_bytes(diagnostics))
    args.reward.write_text(f"{reward}\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
