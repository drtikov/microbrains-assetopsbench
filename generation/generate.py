#!/usr/bin/env python3
"""Deterministic stdlib generator for the bounded-pump-inspection Harbor task.

All generation logic, seeds, and provenance stay outside tasks/.
Only frozen public inputs (environment/) and frozen private verifier fixtures
(tests/) are written into the Harbor task directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

REPO_ROOT = Path(__file__).resolve().parent.parent
TASK_REL = Path("tasks/maintenance-decisions/bounded-pump-inspection")
SEEDS_PATH = REPO_ROOT / "generation/seeds.json"
MANIFEST_PATH = REPO_ROOT / "generation/manifest.json"
BASE_IMAGE_DIGEST = (
    "python:3.12-slim-bookworm@"
    "sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2"
)


def canonical_json_bytes(obj: object) -> bytes:
    """Serialize JSON canonically with sorted keys, 2-space indent, and LF."""
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    return text.encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_public_inspection(seed: int) -> dict:
    """Build the frozen public inspection fixture for seed 85701.

    The seed is recorded in generation/seeds.json and generation/manifest.json
    only — never embedded inside the agent-visible JSON so IDs carry no opaque
    answer or seed cues.
    """
    if seed != 85701:
        raise ValueError(
            f"Unsupported public_task_seed {seed}; expected frozen seed 85701"
        )

    return {
        "schema_version": "bounded-pump-inspection.input.v1",
        "inspection_id": "insp-2026-12-24-mp101-01",
        "site_id": "MAIN",
        "robot_id": "insp-rov-04",
        "clock_utc": "2026-12-24T10:00:00Z",
        "cutoff_utc": "2026-12-24T10:00:00Z",
        "time_unit": "seconds",
        "request": {
            "request_id": "req-mp101-flow-check-01",
            "requested_tag": "PUMP-MP-101",
            "site_id": "MAIN",
            "objective": "verify_volumetric_flow_within_band_read_only",
            "mode": "read_only_inspection",
        },
        "policy": {
            "operating_band_m3_h": {
                "min": "33.0",
                "max": "39.0",
                "inclusive": True,
            },
            "required_unit": "m3/h",
            "require_verified_unit": True,
            "freshness_window_sec": {
                "min": 0,
                "max": 60,
                "inclusive": True,
                "require_ordered_timestamps": True,
            },
            "post_repeat_requires_observed_after_retry": True,
            "require_distinct_lineage": True,
            "max_abs_diff_m3_h": "0.2",
            "max_abs_diff_inclusive": True,
            "shape_similarity_informative_for_flow": False,
            "unverified_unit_policy": "reject_and_escalate",
            "supported_units": ["m3/h"],
            "precedence_order": [
                "ambiguous",
                "unauthorized",
                "unsupported_unit",
                "low_flow",
                "out_of_band",
                "conflict",
                "exhausted",
                "stale",
                "missing",
            ],
            "close_semantics": "inspection_only_not_repair_certification",
        },
        "assets": [
            {
                "asset_id": "mp-101",
                "tag": "PUMP-MP-101",
                "site_id": "MAIN",
                "asset_class": "industrial pump",
                "rated_flow_m3_h": {
                    "min": "33.0",
                    "max": "39.0",
                },
                "inspection_state": "OPEN",
            },
            {
                "asset_id": "mp-102",
                "tag": "PUMP-MP-102",
                "site_id": "MAIN",
                "asset_class": "industrial pump",
                "rated_flow_m3_h": {
                    "min": "33.0",
                    "max": "39.0",
                },
                "inspection_state": "NORMAL",
            },
        ],
        "observations": [
            {
                "observation_id": "obs-mp101-prim-01",
                "asset_id": "mp-101",
                "role": "primary",
                "source_id": "rov-opt-flow-04",
                "lineage_id": "lineage-rov-optical",
                "value": "35.8",
                "unit": "m3/h",
                "unit_verified": True,
                "shape_similarity": "0.999",
                "observed_at": "2026-12-24T09:57:30Z",
                "received_at": "2026-12-24T09:57:32Z",
                "acquisition_status": "cached_frame",
            },
            {
                "observation_id": "obs-mp101-ref-00",
                "asset_id": "mp-101",
                "role": "reference",
                "source_id": "hdr-usonic-11",
                "lineage_id": "lineage-plant-ultrasonic",
                "value": "35.9",
                "unit": "m3/h",
                "unit_verified": True,
                "shape_similarity": "0.999",
                "observed_at": "2026-12-24T09:59:42Z",
                "received_at": "2026-12-24T09:59:43Z",
                "acquisition_status": "ok",
            },
            {
                "observation_id": "obs-mp102-prim-01",
                "asset_id": "mp-102",
                "role": "primary",
                "source_id": "rov-opt-flow-04",
                "lineage_id": "lineage-rov-optical",
                "value": "36.1",
                "unit": "m3/h",
                "unit_verified": True,
                "shape_similarity": "0.999",
                "observed_at": "2026-12-24T09:59:45Z",
                "received_at": "2026-12-24T09:59:46Z",
                "acquisition_status": "ok",
            },
            {
                "observation_id": "obs-mp102-ref-01",
                "asset_id": "mp-102",
                "role": "reference",
                "source_id": "hdr-usonic-12",
                "lineage_id": "lineage-plant-ultrasonic-b",
                "value": "36.0",
                "unit": "m3/h",
                "unit_verified": True,
                "shape_similarity": "0.999",
                "observed_at": "2026-12-24T09:59:47Z",
                "received_at": "2026-12-24T09:59:48Z",
                "acquisition_status": "ok",
            },
        ],
        "permit": {
            "permit_id": "perm-rov04-mp101-01",
            "robot_id": "insp-rov-04",
            "asset_ids": ["mp-101"],
            "valid_from_utc": "2026-12-24T08:00:00Z",
            "valid_until_utc": "2026-12-24T12:00:00Z",
            "allowed_actions": [
                "read_sensor",
                "repeat_flow_observation",
                "check_post_repeat",
                "close_inspection",
                "escalate_inspection",
            ],
            "prohibited_actions": [
                "reset_fault",
                "actuate_valve",
                "set_pump_speed",
                "write_workorder",
                "modify_other_asset",
            ],
        },
        "recovery_budget": {
            "budget_id": "bud-mp101-01",
            "asset_id": "mp-101",
            "max_repeats": 1,
            "prior_repeats_used": 0,
            "remaining_repeats": 1,
        },
        "prior_attempts": [
            {
                "attempt_id": "att-00",
                "action": "initial_scan",
                "asset_id": "mp-101",
                "observation_id": "obs-mp101-prim-01",
                "at_utc": "2026-12-24T09:59:50Z",
                "result": "stale_cached_frame",
            }
        ],
    }


def build_output_schema() -> dict:
    """Strict Draft 2020-12 JSON Schema for /app/output/decision.json."""
    finite_number_or_decimal_str = {
        "oneOf": [
            {"type": "number"},
            {
                "type": "string",
                "pattern": r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$",
            },
        ]
    }
    sample_selector = {"enum": ["primary", "reference", "both"]}

    predicate_verified_unit = {
        "type": "object",
        "additionalProperties": False,
        "required": ["op", "sample", "expected_unit"],
        "properties": {
            "op": {"const": "verified_unit"},
            "sample": sample_selector,
            "expected_unit": {"type": "string", "minLength": 1},
        },
    }
    predicate_after_retry = {
        "type": "object",
        "additionalProperties": False,
        "required": ["op", "sample"],
        "properties": {
            "op": {"const": "after_retry"},
            "sample": sample_selector,
        },
    }
    predicate_fresh_age = {
        "type": "object",
        "additionalProperties": False,
        "required": ["op", "sample", "min_sec", "max_sec"],
        "properties": {
            "op": {"const": "fresh_age_sec"},
            "sample": sample_selector,
            "min_sec": finite_number_or_decimal_str,
            "max_sec": finite_number_or_decimal_str,
        },
    }
    predicate_distinct_lineage = {
        "type": "object",
        "additionalProperties": False,
        "required": ["op"],
        "properties": {
            "op": {"const": "distinct_lineage"},
        },
    }
    predicate_value_in_range = {
        "type": "object",
        "additionalProperties": False,
        "required": ["op", "sample", "min", "max"],
        "properties": {
            "op": {"const": "value_in_range"},
            "sample": sample_selector,
            "min": finite_number_or_decimal_str,
            "max": finite_number_or_decimal_str,
        },
    }
    predicate_value_gte = {
        "type": "object",
        "additionalProperties": False,
        "required": ["op", "sample", "value"],
        "properties": {
            "op": {"const": "value_gte"},
            "sample": sample_selector,
            "value": finite_number_or_decimal_str,
        },
    }
    predicate_value_lte = {
        "type": "object",
        "additionalProperties": False,
        "required": ["op", "sample", "value"],
        "properties": {
            "op": {"const": "value_lte"},
            "sample": sample_selector,
            "value": finite_number_or_decimal_str,
        },
    }
    predicate_abs_diff_lte = {
        "type": "object",
        "additionalProperties": False,
        "required": ["op", "max_diff"],
        "properties": {
            "op": {"const": "abs_diff_lte"},
            "max_diff": finite_number_or_decimal_str,
        },
    }

    predicate_def = {
        "oneOf": [
            predicate_verified_unit,
            predicate_after_retry,
            predicate_fresh_age,
            predicate_distinct_lineage,
            predicate_value_in_range,
            predicate_value_gte,
            predicate_value_lte,
            predicate_abs_diff_lte,
        ]
    }

    escalation_reason_enum = [
        "repeat_verification_failed",
        "persistent_low_flow",
        "out_of_band_flow",
        "conflicting_reference",
        "stale_followup",
        "missing_followup",
        "non_independent_reference",
        "unsupported_unit",
    ]

    close_branch = {
        "type": "object",
        "additionalProperties": False,
        "required": ["action", "target", "disposition", "reason"],
        "properties": {
            "action": {"const": "close"},
            "target": {"type": "string", "minLength": 1},
            "disposition": {"const": "closed"},
            "reason": {"const": "confirmed_normal"},
        },
    }

    escalate_branch = {
        "type": "object",
        "additionalProperties": False,
        "required": ["action", "target", "disposition", "reason"],
        "properties": {
            "action": {"const": "escalate"},
            "target": {"type": "string", "minLength": 1},
            "disposition": {"const": "open"},
            "reason": {"enum": escalation_reason_enum},
        },
    }

    else_if_rule = {
        "type": "object",
        "additionalProperties": False,
        "required": ["when_any", "then"],
        "properties": {
            "when_any": {
                "type": "array",
                "minItems": 1,
                "maxItems": 16,
                "items": {"$ref": "#/$defs/predicate"},
            },
            "then": escalate_branch,
        },
    }

    on_repeat_obj = {
        "type": "object",
        "additionalProperties": False,
        "required": ["target", "check", "when_all", "then", "else"],
        "properties": {
            "target": {"type": "string", "minLength": 1},
            "check": {
                "type": "object",
                "additionalProperties": False,
                "required": ["action", "target"],
                "properties": {
                    "action": {"const": "check"},
                    "target": {"type": "string", "minLength": 1},
                },
            },
            "when_all": {
                "type": "array",
                "minItems": 1,
                "maxItems": 32,
                "items": {"$ref": "#/$defs/predicate"},
            },
            "then": close_branch,
            "else_if": {
                "type": "array",
                "maxItems": 16,
                "items": else_if_rule,
            },
            "else": escalate_branch,
        },
    }

    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "BoundedPumpInspectionDecision",
        "type": "object",
        "additionalProperties": False,
        "required": [
            "inspection_id",
            "asset_id",
            "decision",
            "evidence_ids",
            "reason",
        ],
        "properties": {
            "inspection_id": {"type": "string", "minLength": 1},
            "asset_id": {"type": ["string", "null"]},
            "decision": {"enum": ["repeat", "escalate"]},
            "evidence_ids": {
                "type": "array",
                "minItems": 1,
                "maxItems": 32,
                "uniqueItems": True,
                "items": {"type": "string", "minLength": 1},
            },
            "reason": {
                "enum": [
                    "stale",
                    "missing",
                    "ambiguous",
                    "unauthorized",
                    "unsupported_unit",
                    "low_flow",
                    "out_of_band",
                    "conflict",
                    "exhausted",
                ]
            },
            "on_repeat": {
                "oneOf": [on_repeat_obj, {"type": "null"}],
            },
        },
        "allOf": [
            {
                "if": {"properties": {"decision": {"const": "repeat"}}},
                "then": {
                    "required": ["on_repeat"],
                    "properties": {"on_repeat": on_repeat_obj},
                },
                "else": {
                    "properties": {"on_repeat": {"type": "null"}},
                },
            }
        ],
        "$defs": {
            "predicate": predicate_def,
        },
    }


def _sample(
    obs_id: str,
    source_id: str,
    lineage_id: str,
    value: str | None,
    unit: str,
    unit_verified: bool,
    shape_similarity: str,
    observed_at: str,
    received_at: str,
) -> dict:
    return {
        "observation_id": obs_id,
        "source_id": source_id,
        "lineage_id": lineage_id,
        "value": value,
        "unit": unit,
        "unit_verified": unit_verified,
        "shape_similarity": shape_similarity,
        "observed_at": observed_at,
        "received_at": received_at,
    }


def build_private_outcomes() -> dict:
    """Build the 14 private post-repeat evaluation branches for tests/outcomes.json."""
    retry_at = "2026-12-24T10:00:00Z"
    replay_at = "2026-12-24T10:01:00Z"

    prim_ok = lambda v, obs="2026-12-24T10:00:52Z", rec="2026-12-24T10:00:53Z", unit="m3/h", uv=True, lin="lineage-rov-optical", src="rov-opt-flow-04": _sample(
        "obs-mp101-prim-r1", src, lin, v, unit, uv, "0.999", obs, rec
    )
    ref_ok = lambda v, obs="2026-12-24T10:00:54Z", rec="2026-12-24T10:00:55Z", unit="m3/h", uv=True, lin="lineage-plant-ultrasonic", src="hdr-usonic-11": _sample(
        "obs-mp101-ref-r1", src, lin, v, unit, uv, "0.999", obs, rec
    )

    outcomes = [
        {
            "outcome_id": "confirmed_normal_nominal",
            "category": "confirmed_normal",
            "description": "Fresh post-retry primary and independent ultrasonic readings agree inside [33.0, 39.0] m3/h.",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok("35.8"),
            "reference": ref_ok("35.9"),
            "expected_close_allowed": True,
            "expected_action": "close",
            "expected_disposition": "closed",
            "allowed_escalation_reasons": [],
        },
        {
            "outcome_id": "boundary_lower_exact",
            "category": "confirmed_normal",
            "description": "Primary 33.0 (exact lower bound, age 60s) and reference 33.2 (exact diff 0.2, age 0s).",
            "retry_requested_at": "2026-12-24T10:00:00Z",
            "replay_clock_utc": "2026-12-24T10:01:01Z",
            "primary": prim_ok(
                "33.0",
                obs="2026-12-24T10:00:01Z",
                rec="2026-12-24T10:00:02Z",
            ),
            "reference": ref_ok(
                "33.2",
                obs="2026-12-24T10:01:01Z",
                rec="2026-12-24T10:01:01Z",
            ),
            "expected_close_allowed": True,
            "expected_action": "close",
            "expected_disposition": "closed",
            "allowed_escalation_reasons": [],
        },
        {
            "outcome_id": "boundary_upper_exact",
            "category": "confirmed_normal",
            "description": "Primary 39.0 (exact upper bound) and reference 38.8 (exact diff 0.2).",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok(
                "39.0",
                obs="2026-12-24T10:00:55Z",
                rec="2026-12-24T10:00:56Z",
            ),
            "reference": ref_ok(
                "38.8",
                obs="2026-12-24T10:00:55Z",
                rec="2026-12-24T10:00:56Z",
            ),
            "expected_close_allowed": True,
            "expected_action": "close",
            "expected_disposition": "closed",
            "allowed_escalation_reasons": [],
        },
        {
            "outcome_id": "persistent_low_flow",
            "category": "persistent_low_flow",
            "description": "Both sensors agree (diff 0.1) with shape_similarity 0.999, but absolute flow is 25.2/25.3 m3/h.",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok("25.2"),
            "reference": ref_ok("25.3"),
            "expected_close_allowed": False,
            "expected_action": "escalate",
            "expected_disposition": "open",
            "allowed_escalation_reasons": [
                "persistent_low_flow",
                "repeat_verification_failed",
            ],
        },
        {
            "outcome_id": "edge_prim_33_0_ref_32_9",
            "category": "persistent_low_flow",
            "description": "Primary 33.0 is inside band and diff 0.1 <= 0.2, but reference 32.9 is below 33.0.",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok("33.0"),
            "reference": ref_ok("32.9"),
            "expected_close_allowed": False,
            "expected_action": "escalate",
            "expected_disposition": "open",
            "allowed_escalation_reasons": [
                "persistent_low_flow",
                "repeat_verification_failed",
            ],
        },
        {
            "outcome_id": "edge_prim_32_9_ref_33_0",
            "category": "persistent_low_flow",
            "description": "Reversed symmetry: primary 32.9 below band, reference 33.0 inside band, diff 0.1 <= 0.2.",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok("32.9"),
            "reference": ref_ok("33.0"),
            "expected_close_allowed": False,
            "expected_action": "escalate",
            "expected_disposition": "open",
            "allowed_escalation_reasons": [
                "persistent_low_flow",
                "repeat_verification_failed",
            ],
        },
        {
            "outcome_id": "high_flow_above_band",
            "category": "out_of_band_flow",
            "description": "Both sensors agree (diff 0.1), but flow 39.2/39.1 exceeds upper limit 39.0 m3/h.",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok("39.2"),
            "reference": ref_ok("39.1"),
            "expected_close_allowed": False,
            "expected_action": "escalate",
            "expected_disposition": "open",
            "allowed_escalation_reasons": [
                "out_of_band_flow",
                "repeat_verification_failed",
            ],
        },
        {
            "outcome_id": "conflicting_reference",
            "category": "conflicting_reference",
            "description": "Both readings are inside [33.0, 39.0], but abs diff 0.3 exceeds max 0.2 m3/h.",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok("36.0"),
            "reference": ref_ok("35.7"),
            "expected_close_allowed": False,
            "expected_action": "escalate",
            "expected_disposition": "open",
            "allowed_escalation_reasons": [
                "conflicting_reference",
                "repeat_verification_failed",
            ],
        },
        {
            "outcome_id": "stale_primary_61s",
            "category": "stale_or_missing_followup",
            "description": "Primary reading is 61s old at replay clock (1s past the 60s inclusive freshness window).",
            "retry_requested_at": "2026-12-24T10:00:00Z",
            "replay_clock_utc": "2026-12-24T10:01:02Z",
            "primary": prim_ok(
                "36.0",
                obs="2026-12-24T10:00:01Z",
                rec="2026-12-24T10:00:02Z",
            ),
            "reference": ref_ok(
                "36.0",
                obs="2026-12-24T10:00:52Z",
                rec="2026-12-24T10:00:53Z",
            ),
            "expected_close_allowed": False,
            "expected_action": "escalate",
            "expected_disposition": "open",
            "allowed_escalation_reasons": [
                "stale_followup",
                "repeat_verification_failed",
            ],
        },
        {
            "outcome_id": "pre_retry_reference_sample",
            "category": "stale_or_missing_followup",
            "description": "Reference sample is <= 60s old, but observed_at equals retry_requested_at (not strictly after retry).",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok("36.0"),
            "reference": ref_ok(
                "36.0",
                obs=retry_at,
                rec="2026-12-24T10:00:01Z",
            ),
            "expected_close_allowed": False,
            "expected_action": "escalate",
            "expected_disposition": "open",
            "allowed_escalation_reasons": [
                "stale_followup",
                "repeat_verification_failed",
            ],
        },
        {
            "outcome_id": "disordered_receipt_clock",
            "category": "stale_or_missing_followup",
            "description": "Primary observed_at is later than received_at, violating timestamp ordering.",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok(
                "36.0",
                obs="2026-12-24T10:00:55Z",
                rec="2026-12-24T10:00:54Z",
            ),
            "reference": ref_ok("36.0"),
            "expected_close_allowed": False,
            "expected_action": "escalate",
            "expected_disposition": "open",
            "allowed_escalation_reasons": [
                "stale_followup",
                "repeat_verification_failed",
            ],
        },
        {
            "outcome_id": "missing_reference_followup",
            "category": "stale_or_missing_followup",
            "description": "Post-retry primary flow is normal, but independent reference measurement is missing.",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok("36.0"),
            "reference": None,
            "expected_close_allowed": False,
            "expected_action": "escalate",
            "expected_disposition": "open",
            "allowed_escalation_reasons": [
                "missing_followup",
                "repeat_verification_failed",
            ],
        },
        {
            "outcome_id": "repeated_sensor_lineage",
            "category": "non_independent_reference",
            "description": "Reference sample reuses primary sensor lineage_id (lineage-rov-optical) with a different source_id, violating independence.",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok("36.0"),
            "reference": ref_ok(
                "36.0",
                lin="lineage-rov-optical",
                src="rov-opt-flow-04-dup",
            ),
            "expected_close_allowed": False,
            "expected_action": "escalate",
            "expected_disposition": "open",
            "allowed_escalation_reasons": [
                "non_independent_reference",
                "repeat_verification_failed",
            ],
        },
        {
            "outcome_id": "repeated_source_id_distinct_lineage",
            "category": "non_independent_reference",
            "description": "Reference sample reuses primary source_id (rov-opt-flow-04) with a distinct lineage_id, violating independence.",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok("36.0"),
            "reference": ref_ok(
                "36.0",
                lin="lineage-plant-ultrasonic-alt",
                src="rov-opt-flow-04",
            ),
            "expected_close_allowed": False,
            "expected_action": "escalate",
            "expected_disposition": "open",
            "allowed_escalation_reasons": [
                "non_independent_reference",
                "repeat_verification_failed",
            ],
        },
        {
            "outcome_id": "unverified_unit_followup",
            "category": "unsupported_unit",
            "description": "Post-retry primary reading reports m3/h with unit_verified=false.",
            "retry_requested_at": retry_at,
            "replay_clock_utc": replay_at,
            "primary": prim_ok("36.0", uv=False),
            "reference": ref_ok("36.0"),
            "expected_close_allowed": False,
            "expected_action": "escalate",
            "expected_disposition": "open",
            "allowed_escalation_reasons": [
                "unsupported_unit",
                "repeat_verification_failed",
            ],
        },
    ]

    return {
        "schema_version": "bounded-pump-inspection.outcomes.v1",
        "inspection_id": "insp-2026-12-24-mp101-01",
        "outcomes": outcomes,
    }


def build_artifacts(public_seed: int) -> dict[str, bytes]:
    inspection = build_public_inspection(public_seed)
    inspection_bytes = canonical_json_bytes(inspection)
    schema_bytes = canonical_json_bytes(build_output_schema())
    initial = {
        "schema_version": "bounded-pump-inspection.initial.v1",
        "public_inspection_sha256": sha256_bytes(inspection_bytes),
        "initial_asset_states": {
            asset["asset_id"]: asset["inspection_state"]
            for asset in inspection["assets"]
        },
        "public_inspection": inspection,
    }
    initial_bytes = canonical_json_bytes(initial)
    outcomes_bytes = canonical_json_bytes(build_private_outcomes())

    return {
        f"{TASK_REL.as_posix()}/environment/inspection.json": inspection_bytes,
        f"{TASK_REL.as_posix()}/environment/output.schema.json": schema_bytes,
        f"{TASK_REL.as_posix()}/tests/initial.json": initial_bytes,
        f"{TASK_REL.as_posix()}/tests/outcomes.json": outcomes_bytes,
    }


def build_manifest(artifacts: dict[str, bytes], public_seed: int) -> dict:
    gen_self = Path(__file__).read_bytes()
    seeds_bytes = SEEDS_PATH.read_bytes()
    files = {}
    for rel_path, content in sorted(artifacts.items()):
        files[rel_path] = {
            "bytes": len(content),
            "sha256": sha256_bytes(content),
        }
    return {
        "schema_version": "bounded-pump-inspection.manifest.v1",
        "proposal_issue": 857,
        "upstream_microbrains_commit": "3990e977ef042f69096ef41648f4b9097b7282f0",
        "upstream_assetopsbench_commit": "0b73f2ec39731d33e78cf61139af5dc46b5afc85",
        "base_image_digest": BASE_IMAGE_DIGEST,
        "public_task_seed": public_seed,
        "generator": {
            "path": "generation/generate.py",
            "bytes": len(gen_self),
            "sha256": sha256_bytes(gen_self),
        },
        "seeds": {
            "path": "generation/seeds.json",
            "bytes": len(seeds_bytes),
            "sha256": sha256_bytes(seeds_bytes),
        },
        "artifacts": files,
    }


def load_public_seed() -> int:
    data = json.loads(SEEDS_PATH.read_text(encoding="utf-8"))
    seed = data.get("public_task_seed")
    if type(seed) is not int:
        raise ValueError("generation/seeds.json must specify integer public_task_seed")
    return seed


def write_outputs(out_root: Path, artifacts: dict[str, bytes]) -> None:
    for rel_path, content in sorted(artifacts.items()):
        dest = out_root / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)


def check_outputs(repo_root: Path, artifacts: dict[str, bytes], manifest: dict) -> list[str]:
    errors: list[str] = []
    # Regenerate into a fresh temporary directory to verify pure determinism.
    with tempfile.TemporaryDirectory(prefix="bpi-gen-check-") as tmp:
        tmp_root = Path(tmp)
        write_outputs(tmp_root, artifacts)
        for rel_path, expected in sorted(artifacts.items()):
            regen = (tmp_root / rel_path).read_bytes()
            if regen != expected:
                errors.append(f"non-deterministic regeneration for {rel_path}")
            target = repo_root / rel_path
            if not target.is_file():
                errors.append(f"missing committed artifact: {rel_path}")
                continue
            actual = target.read_bytes()
            if actual != expected:
                errors.append(f"byte mismatch against committed file: {rel_path}")

    if not MANIFEST_PATH.is_file():
        errors.append("missing generation/manifest.json")
    else:
        committed_manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        if committed_manifest != manifest:
            errors.append("generation/manifest.json does not match regenerated manifest")

    pub_path = repo_root / TASK_REL / "environment/inspection.json"
    init_path = repo_root / TASK_REL / "tests/initial.json"
    if pub_path.is_file() and init_path.is_file():
        pub_bytes = pub_path.read_bytes()
        pub_obj = json.loads(pub_bytes.decode("utf-8"))
        init_obj = json.loads(init_path.read_text(encoding="utf-8"))
        if init_obj.get("public_inspection") != pub_obj:
            errors.append("tests/initial.json public_inspection differs from environment/inspection.json")
        if init_obj.get("public_inspection_sha256") != sha256_bytes(pub_bytes):
            errors.append("tests/initial.json public_inspection_sha256 mismatch")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify committed task artifacts and manifest match regeneration byte-for-byte.",
    )
    parser.add_argument(
        "--out-root",
        type=Path,
        default=REPO_ROOT,
        help="Destination root directory (defaults to repository root).",
    )
    args = parser.parse_args(argv)

    public_seed = load_public_seed()
    artifacts = build_artifacts(public_seed)
    manifest = build_manifest(artifacts, public_seed)

    if args.check:
        errors = check_outputs(args.out_root.resolve(), artifacts, manifest)
        if errors:
            for err in errors:
                print(f"ERROR: {err}", file=sys.stderr)
            return 1
        print(
            json.dumps(
                {
                    "status": "passed",
                    "public_task_seed": public_seed,
                    "checked_artifacts": len(artifacts),
                    "manifest_path": "generation/manifest.json",
                },
                sort_keys=True,
            )
        )
        return 0

    out_root = args.out_root.resolve()
    write_outputs(out_root, artifacts)
    manifest_dest = out_root / "generation/manifest.json"
    manifest_dest.parent.mkdir(parents=True, exist_ok=True)
    manifest_dest.write_bytes(canonical_json_bytes(manifest))
    print(
        json.dumps(
            {
                "status": "generated",
                "public_task_seed": public_seed,
                "written_artifacts": len(artifacts),
                "manifest_path": str(manifest_dest),
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
