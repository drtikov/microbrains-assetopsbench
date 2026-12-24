# Validation Summary · `bounded-pump-inspection`

- **Proposal issue:** `ibm-foundation/AssetOpsBench#857` (open; `proposal-approved` label not yet applied as of 24 December 2026)
- **Final evaluated task commit SHA:** `00d016ccbf0bc9f473e9ac49add43536a682d106` (subsequent README/report updates do not modify `tasks/`)
- **Task path:** `tasks/maintenance-decisions/bounded-pump-inspection`
- **Source Microbrains revision (preserved untouched):** `3990e977ef042f69096ef41648f4b9097b7282f0`
- **Reviewed AssetOpsBench revision:** `0b73f2ec39731d33e78cf61139af5dc46b5afc85` (`harbor==0.25.0`, `PyYAML==6.0.2`)
- **Pinned container base digest:** `python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2`
- **Model trials:** **Model trials not run** (no authorized frontier-model credentials or budgets configured; `reports/trials.csv` contains header only).

## Pre-Submission Audit Fixes Included in `00d016c`

1. **P0 — Verifier semantic equivalence (`tests/verify.py`):**
   - *Reproduced defect (prior commit `fabfac6`):* policies with `min=32.99`, `min=32.95`, `max=39.01`, `max=39.05`, `max_diff=0.21`, and `max_diff=0.25` all passed with `reward=1` because finite replay samples fell outside those narrow gaps.
   - *Fix:* added `_check_semantic_equivalence()` using exact `decimal.Decimal` arithmetic over effective conjunction bounds (`max(lowers) == 33.0`, `min(uppers) == 39.0`, `min(abs_diff) == 0.2`, `max(age_min) == 0`, `min(age_max) == 60`, `units == {"m3/h"}`, `after_retry`, `distinct_lineage` for both `primary` and `reference`). Preserves order independence, decomposed `value_gte`/`value_lte`, numeric vs decimal-string equivalence, and redundant looser guards.
   - *Post-fix probe:* all 6 previously accepted mutants now return `reward=0` (`semantic_equivalence_passed=False`), plus `diff=0.30` and `age=61` remain `reward=0`, while valid canonical and equivalent representations return `reward=1`.
   - *Systematic mutation corpus (`qa/test_mutations.py`):* **71** parametrized mutation/equivalence tests covering weakened and overly restrictive bounds on `primary`, `reference`, and `both`, conflicting units, and every single-predicate omission — **0 false acceptances, 0 false rejections**.
2. **P0 — Deterministic Harbor task checksums:**
   - *Root cause:* prior runs (`51621582911` checksum `39228014…` vs `51622161846` checksum `b8c2e11d…`) ran `pytest qa/` before `validate.py` without `PYTHONDONTWRITEBYTECODE=1`, allowing `__pycache__/*.pyc` files inside `tasks/` to pollute Harbor's directory hash.
   - *Fix:* set `PYTHONDONTWRITEBYTECODE=1` and `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` at workflow level, added `sys.dont_write_bytecode = True` in `qa/` modules before dynamic imports, added `test_task_directory_has_no_bytecode_or_cache_artifacts`, added a clean-directory CI gate, and validated **two independent pristine checkouts** (`clean1`, `clean2`) with an explicit checksum-equality assertion.
3. **P1 — CI modernization & manifest:**
   - Pinned `actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1` (`v7.0.1`), `actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` (`v7.1.0`), and `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9` (`v7.0.2`) — **all `using: node24`; 0 Node.js 20 deprecation warnings**.
   - Added `pull_request` trigger with minimal `contents: read` permissions and separated `qa-and-static` (runs on PRs and pushes) from `harbor-trusted-execute` (runs on non-PR events only).
   - Emits machine-readable `validation-manifest.json` in `harbor-validation-summaries`.

## Verified Official Harbor CI Run (`51623995653`)

- **Workflow run:** [`51623995653`](https://github.com/drtikov/microbrains-assetopsbench/actions/runs/51623995653) (`ubuntu-latest`, Python `3.12.16`, Docker)
- **Status / Conclusion:** `completed` / **`success`** (`qa-and-static` `49s`, `harbor-trusted-execute` `2m48s`)
- **Evaluated task commit SHA:** `00d016ccbf0bc9f473e9ac49add43536a682d106`
- **`generation/generate.py --check`:** `passed` (`4` artifacts, seed `85701`)
- **`pytest qa/ -v`:** **`87 passed in 8.44s`** (incl. `test_mutations.py`, `test_control_13_live_docker_agent_image_filesystem`, Linux symlink rejection, bytecode cleanliness, and Python `3.12` `tomllib` validation)
- **Clean-checkout checksum verification:**
  - `clean1_checksum`: `83a7a80f070be2cee6d32807d2130c294edd43f2e6d56917ec2e66e37fc461d3`
  - `clean2_checksum`: `83a7a80f070be2cee6d32807d2130c294edd43f2e6d56917ec2e66e37fc461d3`
  - `clean_checkout_checksums_equal`: **`true`**
- **`validate.py --proposal 857` (static):** `"static": "passed"`
- **`validate.py --proposal 857 --execute`:** `"execution": "passed"`
  - `task_name`: `bounded-pump-inspection`
  - `harbor_version`: `0.25.0`
  - `task_checksum`: `83a7a80f070be2cee6d32807d2130c294edd43f2e6d56917ec2e66e37fc461d3`
  - `validator_sha256`: `0b355fbff796053f7f8b3f0fa31eb2fb273479c0fdacaa6ee9ebef4c1089ce0b`
  - `oracle` (`expected_reward: 1`): **`3 / 3` matched (`passed: true`)**
    - `2163d3e481efdd719743ecd993b46876f862fc6260776059753a6dfafb96b76b`
    - `37f11d5751b42f055338f36733bf9e2a507b26cd92fc8809fcad2882fa9669c3`
    - `ec9de8b9951fd6945437a6937b40d40347aecc98c234df288f620294242e24de`
  - `nop` (`expected_reward: 0`): **`1 / 1` matched (`passed: true`)**
    - `bcd7c38ca6157f8d914a88e4c20379b33e7d27b646d40a968a6f73a04c7e7f78`
- **Node.js 20 deprecation warnings:** `0`
- **Setup / infrastructure failures:** `0`

## Verified Task File Digests (SHA-256 at `00d016c`)

| File | SHA-256 |
|---|---|
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/verify.py` | `3f54d05f22dd34cef379e57ae3222e7022630855e3576594fb77b289c72246d5` |
| `tasks/maintenance-decisions/bounded-pump-inspection/solution/solve.py` | `2780db4439e32abddf84afac23adf1add658f7c8c3f9a342e3425d4b2fe68631` |
| `tasks/maintenance-decisions/bounded-pump-inspection/task.toml` | `81bec17f752228143406005a5419f5f08d00a3de99d1a5364b8b124056dfa4a9` |
| `tasks/maintenance-decisions/bounded-pump-inspection/environment/inspection.json` | `cdb51e5cfb618903695b4bc7fb1171ede1686e09ba873e375adbb624f88681cf` |
| `tasks/maintenance-decisions/bounded-pump-inspection/environment/output.schema.json` | `ccc52911a9570878a494604feabd3e9375a2214f86918c99041c37d794e83a1a` |
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/initial.json` | `ba8880973de68a6369cbb0ce6937d782ed61add72c85bfaae4c19f562d5fa50e` |
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/outcomes.json` | `19c56580d5574fc440408f37a16aa43f46235050525c0461cf63b19b80e4d3f8` |

## Local Workstation Verification (Windows, Python `3.10.6`, `pytest 9.0.2`)

- `python generation/generate.py --check`: **Passed** (`4` generated artifacts verified byte-for-byte).
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest qa/ -v`: **`86 passed, 1 skipped` in `4.41s`** (`test_control_13_live_docker_agent_image_filesystem` skipped locally because Docker is absent on Windows; passed in CI run `51623995653`).

## Remaining Limitations & Pending Items

| Item | Status | Reason / Next Step |
|---|---|---|
| Maintainer `proposal-approved` label on `#857` | **Pending** | Post Section 1 scope-approval draft on `#857` and wait for maintainer approval before opening a validation-request PR. |
| Hosted validation-request PR on `ibm-foundation/AssetOpsBench` | **Not opened yet** | Requires `proposal-approved` on `#857` and maintainer `scenario-validation-approved` label event pointing at `00d016ccbf0bc9f473e9ac49add43536a682d106`. |
| Frontier-model trials (`Terminus-2` / `Stirrup`) | **Model trials not run** | Requires authorized API keys, harness configuration, and budget. |
| Upstream Harbor `Task.checksum` deprecation note | **Informational** | `AssetOpsBench` `validate.py` (`0b73f2ec`) emits a non-fatal `DeprecationWarning` from `harbor==0.25.0`; upstream validator owns that transition. |
