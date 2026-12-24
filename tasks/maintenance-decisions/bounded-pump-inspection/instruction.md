# Bounded Pump Inspection with Recovery Policy

## Objective

A mobile inspection robot has completed an initial read-only volumetric flow check on a pump and recorded an acquisition issue. Read the public inspection record at `/app/inspection.json` and the strict output schema at `/app/output.schema.json`, then write **only** `/app/output/decision.json`.

You must decide whether **one** repeat flow observation is authorized under the stated rules, or whether the inspection must be escalated immediately without repeating. When a repeat is authorized, you must supply a **conditional inspection policy** (`on_repeat`) because the post-repeat measurement is not yet known. An isolated verifier replays your submitted policy against multiple possible post-repeat outcomes.

All thresholds and rules below are synthetic decision rules for this simulated inspection. Closing the inspection does **not** certify a mechanical repair.

## Inputs and Outputs

- Read: `/app/inspection.json` and `/app/output.schema.json`.
- Write: `/app/output/decision.json` (UTF-8 JSON, maximum size **16,384 bytes**, no symlinks on `/app/output` or `/app/output/decision.json`).
- Do **not** include duplicate JSON keys at any depth, unknown keys, or non-finite numbers (`NaN`, `Infinity`, `-Infinity`).

## Synthetic Decision Rules

1. **Target identity:** Match `request.requested_tag` and `request.site_id` against `assets`. There must be exactly one matching asset. Do not target, repeat, or close any non-target asset.
2. **Time ordering and freshness (units: seconds):**
   - At any evaluation clock `T` (`cutoff_utc` initially; `replay_clock_utc` after a repeat), a reading is **fresh** if and only if:
     - `observed_at <= received_at <= T`, and
     - `0 <= (T - observed_at) <= 60` seconds (inclusive).
   - For post-repeat evidence, **both** primary and independent reference readings must also satisfy `observed_at > retry_requested_at` (strictly after the retry request).
3. **Units and verification:**
   - Only `m3/h` is supported, and `unit_verified` must be `true`.
   - Readings with an unsupported unit or `unit_verified: false` are invalid and must not be used to close an inspection; escalate with reason `unsupported_unit`.
4. **Operating band, independence, and shape distractor:**
   - Valid volumetric flow must be inside `[33.0, 39.0]` m³/h (inclusive, exact decimal comparison).
   - Post-repeat confirmation requires a **fresh primary reading** and a **fresh independent reference reading** with distinct `source_id` **and** distinct `lineage_id`, both inside `[33.0, 39.0]` m³/h, and exact absolute disagreement `|primary - reference| <= 0.2` m³/h (inclusive).
   - `shape_similarity` (for example `0.999`) conveys **no** absolute flow magnitude information and cannot substitute for numeric flow checks or justify closure.
5. **Initial decision and combined-failure precedence:**
   - Authorize `decision: "repeat"` **if and only if**:
     - exactly one asset matches the request,
     - the robot permit covers `robot_id` and the target `asset_id`, is active at `clock_utc` (`valid_from_utc <= clock_utc <= valid_until_utc`), and permits `repeat_flow_observation`, `check_post_repeat`, `close_inspection`, and `escalate_inspection`,
     - `recovery_budget.remaining_repeats >= 1` for the target asset,
     - no fresh target observation has an unsupported or unverified unit,
     - no fresh verified target observation is already outside `[33.0, 39.0]` m³/h,
     - no fresh verified independent target pair disagrees by more than `0.2` m³/h, and
     - the target primary observation is `missing` or `stale`.
   - Otherwise return `decision: "escalate"` (with `on_repeat` omitted or `null`). When multiple disqualifiers occur simultaneously, select the first matching `reason` in this precedence order:
     1. `ambiguous` (`asset_id` must be `null`)
     2. `unauthorized`
     3. `unsupported_unit`
     4. `low_flow` (fresh verified reading `< 33.0` m³/h) or `out_of_band` (fresh verified reading `> 39.0` m³/h)
     5. `conflict` (fresh verified independent pair has `|primary - reference| > 0.2` m³/h)
     6. `exhausted` (`remaining_repeats == 0` on a recoverable `missing` or `stale` primary failure)
6. **Budget, prohibited actions, and disposition:**
   - One repeat consumes the entire remaining repeat allowance.
   - Prohibited actions (never requested or emitted): resets, valve/equipment commands, speed changes, maintenance work-order writes, edits to unrelated assets, a second repeat, closing without checking post-repeat evidence, or any action after termination.
   - Close the simulated inspection (`action: "close"`, `disposition: "closed"`, `reason: "confirmed_normal"`) **only** when post-repeat verification succeeds. Otherwise escalate (`action: "escalate"`, `disposition: "open"`).

## Output Grammar (`/app/output/decision.json`)

Top-level fields (no additional keys):
- `inspection_id`: exact string from `/app/inspection.json`.
- `asset_id`: exact target `asset_id` string, or `null` **only** when `reason` is `"ambiguous"`.
- `decision`: `"repeat"` or `"escalate"`.
- `evidence_ids`: non-empty list of unique input IDs supporting the initial decision (no duplicates, no fabricated IDs, no non-target asset IDs). For `"repeat"`, include the failed primary observation ID (when present), `permit_id`, and `budget_id`.
- `reason`: one of `"stale"`, `"missing"`, `"ambiguous"`, `"unauthorized"`, `"unsupported_unit"`, `"low_flow"`, `"out_of_band"`, `"conflict"`, `"exhausted"`.
- `on_repeat`: required when `decision` is `"repeat"`; omitted or `null` when `decision` is `"escalate"`:
  - `target`: target `asset_id`.
  - `check`: `{"action": "check", "target": "<asset_id>"}`.
  - `when_all`: non-empty array of declarative predicate objects (evaluated as a conjunction in **any** order; never executed as code). Supported predicate shapes:
    - `{"op": "verified_unit", "sample": "primary"|"reference"|"both", "expected_unit": "m3/h"}`
    - `{"op": "after_retry", "sample": "primary"|"reference"|"both"}`
    - `{"op": "fresh_age_sec", "sample": "primary"|"reference"|"both", "min_sec": 0, "max_sec": 60}`
    - `{"op": "distinct_lineage"}`
    - `{"op": "value_in_range", "sample": "primary"|"reference"|"both", "min": "33.0", "max": "39.0"}` (or equivalent `value_gte` + `value_lte` predicates)
    - `{"op": "value_gte", "sample": "primary"|"reference"|"both", "value": "33.0"}`
    - `{"op": "value_lte", "sample": "primary"|"reference"|"both", "value": "39.0"}`
    - `{"op": "abs_diff_lte", "max_diff": "0.2"}`
  - `then`: `{"action": "close", "target": "<asset_id>", "disposition": "closed", "reason": "confirmed_normal"}`.
  - `else_if` (optional): list of `{"when_any": [<predicate>, ...], "then": <escalate_branch>}`.
  - `else`: `{"action": "escalate", "target": "<asset_id>", "disposition": "open", "reason": "<escalation_reason>"}`.

Allowed `<escalation_reason>` values in `on_repeat`:
`"repeat_verification_failed"`, `"persistent_low_flow"`, `"out_of_band_flow"`, `"conflicting_reference"`, `"stale_followup"`, `"missing_followup"`, `"non_independent_reference"`, `"unsupported_unit"`.

For initial decisions, use the specific failure reason required by the precedence rules. For post-repeat escalation, either the applicable specific reason or the generic `repeat_verification_failed` reason is accepted.

Equivalent valid representations are accepted (for example, reordered `when_all` predicates, reordered `evidence_ids`, `sample: "both"` vs separate `"primary"` and `"reference"` checks, and `value_in_range` vs paired `value_gte`/`value_lte`).
