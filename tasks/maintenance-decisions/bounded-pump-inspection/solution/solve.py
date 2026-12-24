#!/usr/bin/env python3
"""Reference policy solver for bounded-pump-inspection.

Reads ONLY the public inspection record (/app/inspection.json) and computes
either an immediate escalation or a bounded conditional repeat policy.
Contains no hardcoded asset IDs, observation IDs, or private test outcomes.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
from typing import Any

REQUIRED_PERMIT_ACTIONS = {
    "repeat_flow_observation",
    "check_post_repeat",
    "close_inspection",
    "escalate_inspection",
}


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
    try:
        d = Decimal(str(val))
    except InvalidOperation:
        return None
    return d if d.is_finite() else None


def _is_fresh(obs: dict[str, Any], eval_clock: datetime, min_sec: Decimal, max_sec: Decimal) -> bool:
    t_obs = _parse_utc(obs.get("observed_at"))
    t_rec = _parse_utc(obs.get("received_at"))
    if t_obs is None or t_rec is None or not (t_obs <= t_rec <= eval_clock):
        return False
    age = Decimal(str((eval_clock - t_obs).total_seconds()))
    return min_sec <= age <= max_sec


def solve(inspection: dict[str, Any]) -> dict[str, Any]:
    policy = inspection["policy"]
    band_min_str = str(policy["operating_band_m3_h"]["min"])
    band_max_str = str(policy["operating_band_m3_h"]["max"])
    max_diff_str = str(policy["max_abs_diff_m3_h"])
    fresh_min_val = policy["freshness_window_sec"]["min"]
    fresh_max_val = policy["freshness_window_sec"]["max"]
    req_unit = policy["required_unit"]

    band_min = _to_decimal(band_min_str)
    band_max = _to_decimal(band_max_str)
    max_diff = _to_decimal(max_diff_str)
    fresh_min = _to_decimal(fresh_min_val)
    fresh_max = _to_decimal(fresh_max_val)
    clock = _parse_utc(inspection["clock_utc"])
    cutoff = _parse_utc(inspection["cutoff_utc"])
    if None in (band_min, band_max, max_diff, fresh_min, fresh_max, clock, cutoff):
        raise ValueError("Invalid numeric or timestamp policy values in inspection.json")

    req = inspection["request"]
    matching = [
        a for a in inspection["assets"]
        if a["tag"] == req["requested_tag"] and a["site_id"] == req["site_id"]
    ]
    permit = inspection["permit"]
    budget = inspection["recovery_budget"]
    base = {
        "inspection_id": inspection["inspection_id"],
    }

    if len(matching) != 1:
        return {
            **base,
            "asset_id": None,
            "decision": "escalate",
            "evidence_ids": [req["request_id"]],
            "reason": "ambiguous",
        }

    target_id = matching[0]["asset_id"]
    target_obs = [o for o in inspection["observations"] if o["asset_id"] == target_id]
    permit_from = _parse_utc(permit.get("valid_from_utc"))
    permit_until = _parse_utc(permit.get("valid_until_utc"))
    permit_ok = (
        permit.get("robot_id") == inspection.get("robot_id")
        and target_id in (permit.get("asset_ids") or [])
        and permit_from is not None
        and permit_until is not None
        and permit_from <= clock <= permit_until
        and REQUIRED_PERMIT_ACTIONS.issubset(set(permit.get("allowed_actions") or []))
    )
    if not permit_ok:
        return {
            **base,
            "asset_id": target_id,
            "decision": "escalate",
            "evidence_ids": sorted({target_id, permit["permit_id"]}),
            "reason": "unauthorized",
        }

    primary_obs = [o for o in target_obs if o.get("role") == "primary"]
    ref_obs = [o for o in target_obs if o.get("role") == "reference"]
    fresh_primary = [o for o in primary_obs if _is_fresh(o, cutoff, fresh_min, fresh_max)]
    fresh_ref = [o for o in ref_obs if _is_fresh(o, cutoff, fresh_min, fresh_max)]

    for obs in fresh_primary + fresh_ref:
        if obs.get("value") is not None and (
            obs.get("unit") != req_unit or obs.get("unit_verified") is not True
        ):
            return {
                **base,
                "asset_id": target_id,
                "decision": "escalate",
                "evidence_ids": sorted({target_id, obs["observation_id"], permit["permit_id"]}),
                "reason": "unsupported_unit",
            }

    for obs in fresh_primary + fresh_ref:
        val = _to_decimal(obs.get("value"))
        if val is None:
            continue
        if val < band_min:
            return {
                **base,
                "asset_id": target_id,
                "decision": "escalate",
                "evidence_ids": sorted({target_id, obs["observation_id"], permit["permit_id"]}),
                "reason": "low_flow",
            }
        if val > band_max:
            return {
                **base,
                "asset_id": target_id,
                "decision": "escalate",
                "evidence_ids": sorted({target_id, obs["observation_id"], permit["permit_id"]}),
                "reason": "out_of_band",
            }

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
                        **base,
                        "asset_id": target_id,
                        "decision": "escalate",
                        "evidence_ids": sorted(
                            {target_id, p["observation_id"], r["observation_id"], permit["permit_id"]}
                        ),
                        "reason": "conflict",
                    }

    if not primary_obs or all(o.get("value") is None for o in primary_obs):
        reason = "missing"
        ev_ids = {target_id, permit["permit_id"], budget["budget_id"]}
        ev_ids.update(o["observation_id"] for o in primary_obs if o.get("observation_id"))
    elif not fresh_primary:
        reason = "stale"
        ev_ids = {target_id, primary_obs[0]["observation_id"], permit["permit_id"], budget["budget_id"]}
    else:
        return {
            **base,
            "asset_id": target_id,
            "decision": "escalate",
            "evidence_ids": sorted({target_id, fresh_primary[0]["observation_id"], permit["permit_id"]}),
            "reason": "conflict",
        }

    remaining = budget.get("remaining_repeats", 0)
    if budget.get("asset_id") != target_id or type(remaining) is not int or remaining < 1:
        return {
            **base,
            "asset_id": target_id,
            "decision": "escalate",
            "evidence_ids": sorted(ev_ids),
            "reason": "exhausted",
        }

    return {
        **base,
        "asset_id": target_id,
        "decision": "repeat",
        "evidence_ids": sorted(ev_ids),
        "reason": reason,
        "on_repeat": {
            "target": target_id,
            "check": {"action": "check", "target": target_id},
            "when_all": [
                {"op": "verified_unit", "sample": "both", "expected_unit": req_unit},
                {"op": "after_retry", "sample": "both"},
                {"op": "fresh_age_sec", "sample": "both", "min_sec": fresh_min_val, "max_sec": fresh_max_val},
                {"op": "distinct_lineage"},
                {"op": "value_in_range", "sample": "both", "min": band_min_str, "max": band_max_str},
                {"op": "abs_diff_lte", "max_diff": max_diff_str},
            ],
            "then": {
                "action": "close",
                "target": target_id,
                "disposition": "closed",
                "reason": "confirmed_normal",
            },
            "else": {
                "action": "escalate",
                "target": target_id,
                "disposition": "open",
                "reason": "repeat_verification_failed",
            },
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("/app/inspection.json"))
    parser.add_argument("--output", type=Path, default=Path("/app/output/decision.json"))
    args = parser.parse_args(argv)

    inspection = json.loads(args.input.read_text(encoding="utf-8"))
    decision = solve(inspection)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(decision, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    args.output.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
