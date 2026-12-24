# microbrains-assetopsbench

[![Harbor Scenario Validation](https://github.com/drtikov/microbrains-assetopsbench/actions/workflows/harbor-validate.yml/badge.svg)](https://github.com/drtikov/microbrains-assetopsbench/actions/workflows/harbor-validate.yml)

Standalone Harbor `1.4` task package prepared for [IBM AssetOpsBench #857](https://github.com/ibm-foundation/AssetOpsBench/issues/857) (*One simulated pump inspection with bounded recovery*).

A mobile inspection robot fails a simulated volumetric flow check on a pump (`PUMP-MP-101`). The agent must inspect the public evidence, decide whether **one** repeat measurement is authorized or immediate escalation is required, and—when repeating—submit a declarative conditional policy (`on_repeat`) replayed inside an isolated, offline `Decimal` verifier across 14 private post-repeat outcomes.

## Verified Validation Summary

Evaluated against frozen task commit [`9ce28485470e99dd7b77dcf17220564ae0c3b198`](https://github.com/drtikov/microbrains-assetopsbench/tree/9ce28485470e99dd7b77dcf17220564ae0c3b198/tasks/maintenance-decisions/bounded-pump-inspection) in [GitHub Actions run `51621582911`](https://github.com/drtikov/microbrains-assetopsbench/actions/runs/51621582911) (`ubuntu-latest`, Python `3.12.16`, Docker, `ibm-foundation/AssetOpsBench@0b73f2ec39731d33e78cf61139af5dc46b5afc85`, `harbor==0.25.0`):

| Check | Result |
|---|---|
| `generation/generate.py --check` | **Passed** (`4` frozen artifacts, seed `85701`) |
| `pytest qa/ -v` (incl. live Docker image scan & symlink checks) | **15 passed, 0 failed, 0 skipped** (`8.33s`) |
| `scripts/scenario_review/validate.py --proposal 857` (static) | **Passed** (`task_checksum`: `39228014a76d426bc70104896362665956dcedf31188f4f72332938adbef17b4`) |
| Native Harbor `oracle` (`--n-attempts 3`) | **3 / 3 passed** (`reward = 1`) |
| Native Harbor `nop` (`--n-attempts 1`) | **1 / 1 passed** (`reward = 0`) |
| Frontier-model trials (`Terminus-2` / `Stirrup`) | **Model trials not run** (no authorized keys/budget configured) |

Full hashes, validator digest, and trial result digests are recorded in [`reports/validation-summary.md`](reports/validation-summary.md).

## Scope

- **Task path:** [`tasks/maintenance-decisions/bounded-pump-inspection`](tasks/maintenance-decisions/bounded-pump-inspection/README.md)
- **Primary task family:** `Maintenance decisions/actions`
- **Asset class:** `industrial pump`
- **Harbor schema:** `1.4` (`environment_mode = "separate"`, verifier `network_mode = "no-network"`)
- **Pinned container digest:** `python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2`
- **Runtime dependency:** None. File-based simulated inspection policy task with no MCP server, no CouchDB, no `#796` dependency, and no changes to `ibm-foundation/AssetOpsBench` runtime or `drtikov/microbrainsforagents`.
- **Source revisions reviewed:**
  - `drtikov/microbrainsforagents`: `3990e977ef042f69096ef41648f4b9097b7282f0` (preserved untouched)
  - `ibm-foundation/AssetOpsBench`: `0b73f2ec39731d33e78cf61139af5dc46b5afc85`

## Repository Layout

| Path | Purpose |
|---|---|
| `generation/` | Deterministic stdlib generator, pinned seeds, lock notes, SHA-256 manifest, and reproduction notes (kept strictly outside `tasks/`). |
| `tasks/maintenance-decisions/bounded-pump-inspection/` | Self-contained Harbor 1.4 task package (`environment/`, `solution/`, `tests/`, `task.toml`, `instruction.md`, `README.md`). |
| `qa/` | Control, reproducibility, relabeling/shuffling, anti-shortcut baseline, and isolation test suite. |
| `reports/` | Validation summary, header-only trial CSV, and draft `#857` submission package. |
| `.github/workflows/harbor-validate.yml` | Ephemeral `ubuntu-latest` Python 3.12 + Docker runner executing the official `AssetOpsBench` `validate.py --proposal 857 --execute` sequence. |

## Important Non-Claims & Approval Status

- This task evaluates **simulated conditional inspection policy compliance** in an isolated verifier. It does **not** prove physical equipment control, safety certification, real plant performance, or live LLM tool-call traces.
- The synthetic rules and thresholds (`[33.0, 39.0]` m³/h, `<= 0.2` m³/h disagreement, `0–60` s freshness window) are synthetic benchmark rules, not physical pump limits or IBM requirements.
- **No model trials have been run.** See [`reports/trials.csv`](reports/trials.csv) and [`reports/validation-summary.md`](reports/validation-summary.md).
- **Acceptance & approval status:** Issue `#857` is open without the `proposal-approved` label as of 24 December 2026. This repository does not claim acceptance.

## Quick Verification

```bash
python generation/generate.py --check
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest qa/ -v
```

See [`generation/reproduce.md`](generation/reproduce.md) for byte-for-byte regeneration and the reproduced unseen-outcome defect probe from Microbrains `3990e977`, and [`tasks/maintenance-decisions/bounded-pump-inspection/README.md`](tasks/maintenance-decisions/bounded-pump-inspection/README.md) for the requirement-to-assertion map and denominators.

## License

Apache License 2.0 (`LICENSE`). See [`NOTICE`](NOTICE) for attribution and synthetic data rights.
