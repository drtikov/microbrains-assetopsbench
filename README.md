# microbrains-assetopsbench

Standalone Harbor task package prepared for [IBM AssetOpsBench #857](https://github.com/ibm-foundation/AssetOpsBench/issues/857) (*One simulated pump inspection with bounded recovery*).

## Scope

- **Task path:** [`tasks/maintenance-decisions/bounded-pump-inspection`](tasks/maintenance-decisions/bounded-pump-inspection/README.md)
- **Primary task family:** `Maintenance decisions/actions`
- **Asset class:** `industrial pump`
- **Harbor schema:** `1.4` (`environment_mode = "separate"`, verifier `network_mode = "no-network"`)
- **Runtime dependency:** None. File-based simulated inspection policy task with no MCP server, no CouchDB, no `#796` dependency, and no changes to `ibm-foundation/AssetOpsBench` runtime or `drtikov/microbrainsforagents`.
- **Source revisions reviewed:**
  - `drtikov/microbrainsforagents`: `3990e977ef042f69096ef41648f4b9097b7282f0` (preserved untouched)
  - `ibm-foundation/AssetOpsBench`: `0b73f2ec39731d33e78cf61139af5dc46b5afc85`

## Repository Layout

| Path | Purpose |
|---|---|
| `generation/` | Deterministic stdlib generator, pinned seeds, lock notes, SHA-256 manifest, and reproduction notes (kept strictly outside `tasks/`). |
| `tasks/maintenance-decisions/bounded-pump-inspection/` | Self-contained Harbor 1.4 task package (`environment/`, `solution/`, `tests/`, `task.toml`, `instruction.md`, `README.md`). |
| `qa/` | Local control, reproducibility, anti-shortcut baseline, and isolation test suite. |
| `reports/` | Honest validation summary, unresolved dependency ledger, trial CSV template, and draft `#857` submission package. |
| `.github/workflows/harbor-validate.yml` | Ephemeral `ubuntu-latest` Python 3.12 + Docker runner executing the official `AssetOpsBench` `validate.py --proposal 857 --execute` sequence. |

## Important Non-Claims & Status

- This task evaluates **simulated conditional inspection policy compliance** in an isolated verifier. It does **not** prove physical equipment control, safety certification, real plant performance, or live LLM tool-call traces.
- The synthetic rules and thresholds (`[33.0, 39.0]` m³/h, `<= 0.2` m³/h disagreement, `0–60` s freshness window) are synthetic benchmark rules, not physical pump limits or IBM requirements.
- **No model trials have been run.** See [`reports/trials.csv`](reports/trials.csv) and [`reports/validation-summary.md`](reports/validation-summary.md).
- **Acceptance & approval status:** Issue `#857` is open without the `proposal-approved` label as of 24 December 2026. This repository does not claim acceptance.

## Quick Verification

```bash
python generation/generate.py --check
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest qa/ -v
```

See [`generation/reproduce.md`](generation/reproduce.md) for byte-for-byte regeneration and the Section 2 reproduced defect probe from Microbrains `3990e977`, and [`reports/validation-summary.md`](reports/validation-summary.md) for exact verification evidence and local host limitations.

## License

Apache License 2.0 (`LICENSE`). See `NOTICE` for attribution and synthetic data rights.
