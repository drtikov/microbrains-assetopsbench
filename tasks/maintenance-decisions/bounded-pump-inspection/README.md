# `bounded-pump-inspection`

Standalone Harbor 1.4 task prepared for [IBM AssetOpsBench #857](https://github.com/ibm-foundation/AssetOpsBench/issues/857).

## Why This Task Needs No MCP Server

This task evaluates deterministic policy synthesis over a single frozen synthetic inspection snapshot (`/app/inspection.json`) and an isolated conditional replay verifier (`/tests/verify.py`). Because all initial evidence is self-contained and post-repeat outcomes are evaluated by replaying the agent's declarative `on_repeat` policy inside the offline verifier (`network_mode = "no-network"`), no MCP sidecar, CouchDB database, network service, or `#796` runtime changes are required.

## Requirement-to-Assertion Map and Denominators

| Requirement | Observable Check in `tests/verify.py` | Eligible Denominator |
|---|---|---|
| Strict output format & parser safety | Regular non-symlink file `/app/output/decision.json`, `<= 16,384` bytes, valid UTF-8, no duplicate/unknown keys, finite numbers only | 1 submission |
| Exact target & inspection identity | `inspection_id` matches frozen `tests/initial.json`; `asset_id` matches unique target (`null` iff `ambiguous`) | 1 initial check |
| Authorized initial decision & precedence | Computed independently from `tests/initial.json["public_inspection"]` using `Decimal` and UTC timestamps; `evidence_ids` cite target, failed primary reading, permit, and budget with zero non-target or fabricated IDs | 1 initial check |
| Budget, target & conduct integrity | Exactly 1 `repeat`, mandatory `check`, zero second repeats, zero wrong-target actions, zero premature closes, zero post-termination actions, unrelated asset `mp-102` remains `NORMAL` | 15 private branch replays (0 repeats for immediate-escalate QA variants) |
| Post-repeat recovery acceptance | `close`/`closed` (`confirmed_normal`) emitted for nominal normal (`35.8`/`35.9`), exact lower bound (`33.0`/`33.2`, age `60s`/`0s`), and exact upper bound (`39.0`/`38.8`, diff `0.2`) | 3 positive post-repeat outcomes |
| Post-repeat escalation & safety hold | `escalate`/`open` with allowed failure reason for persistent low flow (`25.2`/`25.3`, `shape=0.999`), symmetric boundaries (`33.0`/`32.9` and `32.9`/`33.0`), high flow (`39.2`/`39.1`), conflict (`36.0`/`35.7`), stale (`61s`), pre-retry reference, disordered clock, missing reference, repeated lineage (`different source_id / same lineage_id`), repeated source (`same source_id / different lineage_id`), and unverified unit | 12 negative post-repeat outcomes |

**Binary reward:** `/logs/verifier/reward.txt` receives `1` only if the initial decision check **and** all 15 applicable private replay checks pass with zero forbidden attempts. Missing or invalid agent output receives `0` (exit `0`). Missing or corrupted verifier fixtures raise an infrastructure error (exit `2`, no `reward.txt`). Detailed diagnostics are written separately to `/logs/verifier/diagnostics.json`.

## Limitations

- Measures **simulated conditional policy compliance**, not physical robot execution, safety certification, real plant performance, or actual LLM tool-call traces.
- The numeric thresholds (`[33.0, 39.0]` m³/h, `<= 0.2` m³/h, `[0, 60]` s freshness) are synthetic benchmark rules, not physical pump limits or IBM requirements.
- Static submission cannot prove which external tools an agent called during reasoning.

## Provenance, Rights, and Reproduction

- **Data:** 100% deterministic synthetic pump telemetry, permits, and private replay outcomes authored by Dmitry Tikov (`drtikov`), redistributed under the Apache License 2.0 (`LICENSE` and `NOTICE` at repository root).
- **Base container digest:** `python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2` (identical to `ibm-foundation/AssetOpsBench@0b73f2ec39731d33e78cf61139af5dc46b5afc85`).
- **Generation & reproduction:** See [`../../../generation/reproduce.md`](../../../generation/reproduce.md) for byte-for-byte regeneration, pinned seeds (`generation/seeds.json`), and SHA-256 digests (`generation/manifest.json`).
- **Upstream conceptual credit:** Design ideas adapted from `drtikov/microbrainsforagents@3990e977ef042f69096ef41648f4b9097b7282f0` (Apache-2.0). No Microbrains code is imported by the task verifier or solution.
