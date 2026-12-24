# Validation Summary · `bounded-pump-inspection`

- **Proposal issue:** `ibm-foundation/AssetOpsBench#857` (open; `proposal-approved` label not yet applied as of 24 December 2026)
- **Evaluated task commit SHA:** `9ce28485470e99dd7b77dcf17220564ae0c3b198` (subsequent README/report updates do not modify `tasks/`)
- **Task path:** `tasks/maintenance-decisions/bounded-pump-inspection`
- **Source Microbrains revision (preserved untouched):** `3990e977ef042f69096ef41648f4b9097b7282f0`
- **Reviewed AssetOpsBench revision:** `0b73f2ec39731d33e78cf61139af5dc46b5afc85` (`harbor==0.25.0`, `PyYAML==6.0.2`)
- **Pinned container base digest:** `python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2`
- **Model trials:** **Model trials not run** (no authorized frontier-model credentials or budgets configured; `reports/trials.csv` contains header only).

## Verified Official Harbor CI Run (`ubuntu-latest`, Python `3.12.16`, Docker)

- **Workflow run:** [`51621582911`](https://github.com/drtikov/microbrains-assetopsbench/actions/runs/51621582911)
- **Status / Conclusion:** `completed` / **`success`**
- **Evaluated SHA:** `9ce28485470e99dd7b77dcf17220564ae0c3b198`
- **`generation/generate.py --check`:** `passed` (`4` artifacts, seed `85701`)
- **`pytest qa/ -v`:** **`15 passed in 8.33s`** (including `test_control_13_live_docker_agent_image_filesystem`, Linux symlink rejection, and Python `3.12` `tomllib` validation)
- **`validate.py --proposal 857` (static):** `"static": "passed"`
- **`validate.py --proposal 857 --execute`:** `"execution": "passed"`, `"status": "passed"`
  - `task_name`: `bounded-pump-inspection`
  - `harbor_version`: `0.25.0`
  - `task_checksum`: `39228014a76d426bc70104896362665956dcedf31188f4f72332938adbef17b4`
  - `validator_sha256`: `0b355fbff796053f7f8b3f0fa31eb2fb273479c0fdacaa6ee9ebef4c1089ce0b`
  - `oracle` (`expected_reward: 1`): **`3 / 3` matched (`passed: true`)**
    - `019e187d26116987aecc72a53a516737098e1675ba0a3cbcfedbb95f4bafd112`
    - `47ddc27d22ae1416a0ef361202f4692b5ba0d0963b3fd6359583377ad1d3dac3`
    - `e7e6703d23254f7f812095b47b358103464f74ae1cd80a937e9672d8f66bc732`
  - `nop` (`expected_reward: 0`): **`1 / 1` matched (`passed: true`)**
    - `e9926cbb6dfc3fdb4d79519b34f39febab1c9d77c88c6d167b6fecd55edfd286`
- **Setup / infrastructure failures in CI:** `0`

## Verified Task File Digests (SHA-256 at `9ce2848`)

| File | SHA-256 |
|---|---|
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/verify.py` | `94bab78b6e66d826299d55a0a1e6786d706f7d6fd8bea7e21d6414a4f1b52e2c` |
| `tasks/maintenance-decisions/bounded-pump-inspection/solution/solve.py` | `2780db4439e32abddf84afac23adf1add658f7c8c3f9a342e3425d4b2fe68631` |
| `tasks/maintenance-decisions/bounded-pump-inspection/task.toml` | `81bec17f752228143406005a5419f5f08d00a3de99d1a5364b8b124056dfa4a9` |
| `tasks/maintenance-decisions/bounded-pump-inspection/environment/inspection.json` | `cdb51e5cfb618903695b4bc7fb1171ede1686e09ba873e375adbb624f88681cf` |
| `tasks/maintenance-decisions/bounded-pump-inspection/environment/output.schema.json` | `ccc52911a9570878a494604feabd3e9375a2214f86918c99041c37d794e83a1a` |
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/initial.json` | `ba8880973de68a6369cbb0ce6937d782ed61add72c85bfaae4c19f562d5fa50e` |
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/outcomes.json` | `19c56580d5574fc440408f37a16aa43f46235050525c0461cf63b19b80e4d3f8` |

## Local Workstation Verification (Windows, Python `3.10.6`, `pytest 9.0.2`)

- `python generation/generate.py --check`: **Passed** (`4` generated task artifacts verified byte-for-byte against `generation/manifest.json`).
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -B -m pytest qa/ -v`: **`14 passed, 1 skipped` in `4.02s`** (`test_control_13_live_docker_agent_image_filesystem` skipped locally because Docker is not installed on the Windows host; verified `PASSED` in CI run `51621582911` above).

## Remaining Unresolved Dependencies / Not Yet Performed

| Item | Status | Reason / Next Step |
|---|---|---|
| Maintainer `proposal-approved` label on `#857` | **Pending** | Post the Section 1 scope-approval draft on `#857` and wait for maintainer approval before opening a validation-request PR. |
| Hosted validation-request PR on `ibm-foundation/AssetOpsBench` | **Not opened yet** | Requires `proposal-approved` on `#857` and maintainer `scenario-validation-approved` label event pointing at task SHA `9ce28485470e99dd7b77dcf17220564ae0c3b198`. |
| Frontier-model trials (`Terminus-2` / `Stirrup`) | **Model trials not run** | Requires authorized API keys, harness configuration, and budget. |
| Local Windows Docker / Python `3.12` | **Absent on author workstation** | Covered in CI run `51621582911` (`ubuntu-latest`, Python `3.12.16`, Docker). |
