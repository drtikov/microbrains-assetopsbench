# microbrains-assetopsbench

[![Harbor Scenario Validation](https://github.com/drtikov/microbrains-assetopsbench/actions/workflows/harbor-validate.yml/badge.svg)](https://github.com/drtikov/microbrains-assetopsbench/actions/workflows/harbor-validate.yml)

Standalone Harbor `1.4` task package prepared for [IBM AssetOpsBench #857](https://github.com/ibm-foundation/AssetOpsBench/issues/857) (*One simulated pump inspection with bounded recovery*).

A mobile inspection robot fails a simulated volumetric flow check on a pump (`PUMP-MP-101`). The agent must inspect the public evidence, decide whether **one** repeat measurement is authorized or immediate escalation is required, and—when repeating—submit a declarative conditional policy (`on_repeat`) evaluated by an isolated, offline `Decimal` verifier for **both** exact semantic constraint equivalence (parsing JSON floats directly as `Decimal` and validating types before every enum/set check) and behavioral replay across 15 private post-repeat outcomes.

## Verified Validation Summary

Evaluated against frozen task commit [`1569d422f375d1e313db3abc2ec461474b193de1`](https://github.com/drtikov/microbrains-assetopsbench/tree/1569d422f375d1e313db3abc2ec461474b193de1/tasks/maintenance-decisions/bounded-pump-inspection) in [GitHub Actions run `51638682198`](https://github.com/drtikov/microbrains-assetopsbench/actions/runs/51638682198) (`ubuntu-latest`, Python `3.12.16`, `pytest 9.0.3`, Docker, `ibm-foundation/AssetOpsBench@0b73f2ec39731d33e78cf61139af5dc46b5afc85`, `harbor==0.25.0`):

| Check | Result |
|---|---|
| `generation/generate.py --check` | **Passed** (`4` frozen artifacts, seed `85701`) |
| `pytest qa/ -v` (controls, mutations, malformed-type corpus, exact `Decimal` parity, Draft 2020-12 Schema parity, solver-independent rules, live Docker scan, bytecode cleanliness) | **110 passed, 0 failed, 0 skipped** (`21.45s`) |
| 3-way Harbor `task_checksum` (`clean1 == clean2 == execute`) | **Identical:** `121fce057e22fc2da282c8b1b582fe2643c8cd462fb436d1f975937e143a2364` |
| `scripts/scenario_review/validate.py --proposal 857` (static) | **Passed** (`validator_sha256`: `0b355fbff796053f7f8b3f0fa31eb2fb273479c0fdacaa6ee9ebef4c1089ce0b`) |
| Native Harbor `oracle` (`--n-attempts 3`) | **3 / 3 passed** (`reward = 1`) |
| Native Harbor `nop` (`--n-attempts 1`) | **1 / 1 passed** (`reward = 0`) |
| Node.js 20 deprecation warnings | **0** (all Actions pinned to `node24` full commit SHAs) |
| Frontier-model trials (`Terminus-2` / `Stirrup`) | **Model trials not run** (no authorized keys/budget configured) |

Full hashes, hardening audit notes, derived Dockerfile digests, and validation manifest fields are recorded in [`reports/validation-summary.md`](reports/validation-summary.md).

## Scope

- **Task path:** [`tasks/maintenance-decisions/bounded-pump-inspection`](tasks/maintenance-decisions/bounded-pump-inspection/README.md)
- **Primary task family:** `Maintenance decisions/actions`
- **Asset class:** `industrial pump`
- **Harbor schema:** `1.4` (`environment_mode = "separate"`, verifier `network_mode = "no-network"`)
- **Pinned container digest:** `python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2` (derived and verified from both Dockerfiles in CI)
- **Runtime dependency:** None. File-based simulated inspection policy task with no MCP server, no CouchDB, no `#796` dependency, and no changes to `ibm-foundation/AssetOpsBench` runtime or `drtikov/microbrainsforagents`.
- **Source revisions reviewed:**
  - `drtikov/microbrainsforagents`: `3990e977ef042f69096ef41648f4b9097b7282f0` (preserved untouched)
  - `ibm-foundation/AssetOpsBench`: `0b73f2ec39731d33e78cf61139af5dc46b5afc85`

## Relationship to Microbrains

This task independently reproduces the principles below without requiring installation of the Microbrains runtime:

| Microbrains capability | AssetOpsBench evaluation |
|---|---|
| Runtime safety gates | Recovery authorization |
| Evidence validation | Sensor freshness and reliability |
| Bounded tool use | Single-repeat budget |
| Independent verification | Reference sensor agreement |
| Fail-safe escalation | Uncertain or invalid evidence |
| Flight recorder | Decision and replay diagnostics |

## Repository Layout

| Path | Purpose |
|---|---|
| `generation/` | Deterministic stdlib generator, pinned seeds, lock notes, SHA-256 manifest, and reproduction notes (kept strictly outside `tasks/`). |
| `tasks/maintenance-decisions/bounded-pump-inspection/` | Self-contained Harbor 1.4 task package (`environment/`, `solution/`, `tests/`, `task.toml`, `instruction.md`, `README.md`). |
| `qa/` | Control suite, systematic mutation/boundary tests (`test_mutations.py`), malformed-type & exact `Decimal` parity tests (`test_hardening.py`), Draft 2020-12 Schema-vs-Verifier parity tests (`test_schema_parity.py`), solver-independent rule tests (`test_independent_rules.py`), reproducibility/bytecode tests, anti-shortcut baseline, and isolation checks. |
| `reports/` | Validation summary, header-only trial CSV, and draft `#857` submission package. |
| `.github/workflows/harbor-validate.yml` | Two-stage CI: lightweight `qa-and-static` on PRs/pushes + trusted `harbor-trusted-execute` enforcing 3-way checksum equality, Dockerfile digest extraction, 4-artifact validation, and Markdown Job Summary (Actions pinned to `node24` commit SHAs). |

## Important Non-Claims & Approval Status

- This task evaluates **simulated conditional inspection policy compliance** in an isolated verifier. It does **not** prove physical equipment control, safety certification, real plant performance, or live LLM tool-call traces.
- The synthetic rules and thresholds (`[33.0, 39.0]` m³/h, `<= 0.2` m³/h disagreement, `0–60` s freshness window) are synthetic benchmark rules, not physical pump limits or IBM requirements.
- **No model trials have been run.** See [`reports/trials.csv`](reports/trials.csv) and [`reports/validation-summary.md`](reports/validation-summary.md).
- **Acceptance & approval status:** Issue `#857` is open without the `proposal-approved` label as of 24 December 2026. This repository does not claim acceptance.

## Quick Verification

```bash
python generation/generate.py --check
PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest qa/ -v
```

Contributors without Docker installed will see **`109 passed, 1 skipped`** locally because `qa/test_isolation.py::test_control_13_live_docker_agent_image_filesystem` is Docker-gated; on Docker-equipped CI runners all **`110`** tests execute with zero skipped.

See [`generation/reproduce.md`](generation/reproduce.md) for byte-for-byte regeneration and the reproduced unseen-outcome defect probe from Microbrains `3990e977`, and [`tasks/maintenance-decisions/bounded-pump-inspection/README.md`](tasks/maintenance-decisions/bounded-pump-inspection/README.md) for the requirement-to-assertion map and denominators.

## License

Apache License 2.0 (`LICENSE`). See [`NOTICE`](NOTICE) for attribution and synthetic data rights.
