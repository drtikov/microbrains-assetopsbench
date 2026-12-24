# Validation Summary · `bounded-pump-inspection`

- **Proposal issue:** `ibm-foundation/AssetOpsBench#857` (open; `proposal-approved` label not yet applied as of 24 December 2026)
- **Task path:** `tasks/maintenance-decisions/bounded-pump-inspection`
- **Source Microbrains revision (preserved untouched):** `3990e977ef042f69096ef41648f4b9097b7282f0`
- **Reviewed AssetOpsBench revision:** `0b73f2ec39731d33e78cf61139af5dc46b5afc85` (`harbor==0.25.0`, `PyYAML==6.0.2`)
- **Pinned container base digest:** `python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2`
- **Model trials:** **Model trials not run** (no authorized frontier-model credentials or budgets configured; `reports/trials.csv` contains header only).

## Verified Local File Digests (SHA-256)

| File | SHA-256 |
|---|---|
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/verify.py` | `94bab78b6e66d826299d55a0a1e6786d706f7d6fd8bea7e21d6414a4f1b52e2c` |
| `tasks/maintenance-decisions/bounded-pump-inspection/solution/solve.py` | `2780db4439e32abddf84afac23adf1add658f7c8c3f9a342e3425d4b2fe68631` |
| `tasks/maintenance-decisions/bounded-pump-inspection/task.toml` | `81bec17f752228143406005a5419f5f08d00a3de99d1a5364b8b124056dfa4a9` |
| `tasks/maintenance-decisions/bounded-pump-inspection/environment/inspection.json` | `cdb51e5cfb618903695b4bc7fb1171ede1686e09ba873e375adbb624f88681cf` |
| `tasks/maintenance-decisions/bounded-pump-inspection/environment/output.schema.json` | `ccc52911a9570878a494604feabd3e9375a2214f86918c99041c37d794e83a1a` |
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/initial.json` | `ba8880973de68a6369cbb0ce6937d782ed61add72c85bfaae4c19f562d5fa50e` |
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/outcomes.json` | `19c56580d5574fc440408f37a16aa43f46235050525c0461cf63b19b80e4d3f8` |

## Local Verification Results (Author Workstation: Windows, Python 3.10.6, `pytest 9.0.2`)

Command executed:

```text
python generation/generate.py --check
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest qa/ -v
```

- **Deterministic generation & manifest check (`generate.py --check`):** **Passed** (`4` generated task artifacts verified byte-for-byte against fresh temp regeneration and `generation/manifest.json`; `tests/initial.json["public_inspection"]` matches `environment/inspection.json`).
- **QA suite (`qa/`):** **`14 passed, 1 skipped` in `4.02s`**:
  - Alternative valid representations (canonical, reversed predicates/evidence, decomposed `value_gte`/`value_lte` + `else_if`): **Passed** (`reward = 1`, `14/14` replays).
  - Malformed/dishonest outputs (missing, invalid JSON, duplicate key, `NaN`, >16 KiB, unknown action, unknown key, false closure report): **Passed** (`reward = 0`).
  - Always escalate on public recoverable inspection: **Passed** (`reward = 0`).
  - QA policy variants (exhausted budget, expired permit, unauthorized asset, fresh `25.2` low flow, fresh `0.3` conflict, fresh unverified unit, ambiguous target): **Passed** (`repeat` rejected with `reward = 0`; solver `escalate` accepted with `reward = 1`, `0` simulated repeats).
  - Conduct violations (second repeat, wrong pump `mp-102`, wrong check target, premature close without check, post-termination extra action): **Passed** (`reward = 0`).
  - Private post-repeat replay matrix (all 14 outcomes including `33.0`/`32.9` both orders, exact `33.0`/`33.2` at `60s`/`0s`, exact `39.0`/`38.8` diff `0.2`, `shape=0.999` low flow, stale `61s`, pre-retry ref, disordered clock, missing ref, repeated lineage, unverified unit) + single-predicate omission checks: **Passed**.
  - Broken grader fixtures (missing `initial.json`, corrupt `outcomes.json`, tampered SHA): **Passed** (`exit 2`, no `reward.txt`).
  - Anti-shortcut surface-only baseline (`target_count`, `missingness`, `budget` only): **Passed** (confirmed collisions on `(1, False, 1)` across 5 distinct policy classes; baseline cannot pass).
  - Static agent-context isolation & zero forbidden imports (AST check): **Passed**.
  - Asset/evidence ID relabeling & array shuffling invariance across 5 QA seeds: **Passed**.
  - LF-only line endings, zero symlinks, required files, and static `task.toml` mirror checks: **Passed**.
  - **Skipped:** `qa/test_isolation.py::test_control_13_live_docker_agent_image_filesystem` (`Docker is not installed on this local host`).

## Unresolved Local Dependencies & Validation Not Yet Run

No results are fabricated or inferred for the items below:

| Item | Status | Reason / Next Step |
|---|---|---|
| Python 3.12 local runtime | **Not installed locally** | Only Python `3.10.6` is present on this Windows host. Addressed by `.github/workflows/harbor-validate.yml` on `ubuntu-latest` (Python `3.12`). |
| Docker Engine / CLI local runtime | **Not installed locally** | `docker` command is unavailable on this Windows host. Live container image inspection and Docker builds have not run yet. |
| Official `validate.py --proposal 857 --execute` (`oracle` x3, `nop` x1 in Harbor `0.25.0`) | **Not run locally** | Requires Linux/Docker + Python `3.12` + `harbor==0.25.0`. Ready to execute automatically via `.github/workflows/harbor-validate.yml` once the repository is pushed to GitHub (or on a clean Linux Docker runner using the Section 9 POSIX commands). |
| Frontier-model trials (`Terminus-2` / `Stirrup`) | **Model trials not run** | Requires authorized API keys, harness config, and budget. |
| Maintainer `proposal-approved` label on `#857` | **Pending** | Upstream `public_source.py` requires an open issue labeled `proposal-approved` before AssetOpsBench's hosted validation workflow will execute. |
| Exact `tomllib` parse in `test_task_toml_matches_assetopsbench_validate_py_static_rules` | **Line-level fallback on Python 3.10** | Full `tomllib` + native `harbor.models.task.Task` validation runs under Python `3.12` in `.github/workflows/harbor-validate.yml`. |
| Windows symlink test branch inside `test_control_02` | **Unprivileged Windows skip guard** | Runs strictly on Linux (`ubuntu-latest` in CI). |
