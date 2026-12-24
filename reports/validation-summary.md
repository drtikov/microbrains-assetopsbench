# Validation Summary · `bounded-pump-inspection`

- **Proposal issue:** `ibm-foundation/AssetOpsBench#857` (open; `proposal-approved` label not yet applied as of 24 December 2026)
- **Final evaluated task commit SHA:** `8fe57c7c69e5317da0e9ae905b3d936aa98d6dd1` (subsequent README/report updates do not modify `tasks/`)
- **Task path:** `tasks/maintenance-decisions/bounded-pump-inspection`
- **Source Microbrains revision (preserved untouched):** `3990e977ef042f69096ef41648f4b9097b7282f0`
- **Reviewed AssetOpsBench revision:** `0b73f2ec39731d33e78cf61139af5dc46b5afc85` (`harbor==0.25.0`, `PyYAML==6.0.2`)
- **Derived container base digests (parsed from Dockerfiles):**
  - `environment/Dockerfile`: `python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2`
  - `tests/Dockerfile`: `python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2`
- **Model trials:** **Model trials not run** (no authorized frontier-model credentials or budgets configured; `reports/trials.csv` contains header only).

## Schema-vs-Verifier Parity Fix Included in `8fe57c7` (Over `ad8d258`)

1. **P1 — Rejected `on_repeat.else_if: null` (`tests/verify.py`):**
   - *Reproduced defect (`ad8d258`):* `on_repeat.get("else_if")` allowed `"else_if": null` with `reward=1` even though `environment/output.schema.json` rejected it.
   - *Fix:* changed to `if "else_if" in on_repeat:` so missing `else_if` and `else_if: []` remain allowed (`reward=1`), while `else_if: null` is rejected (`reward=0`, matching schema).
2. **P1 — Decimal-string format parity (`tests/verify.py`):**
   - Added `DECIMAL_STR_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")` using `fullmatch()` inside `_to_decimal()`, rejecting `" 33.0 "`, `"+33.0"`, `"033.0"`, `"3.3e1"`, `".2"`, and `"33.0\n"` (`reward=0`).
3. **P1 — Automated Draft 2020-12 Schema-vs-Verifier parity suite (`qa/test_schema_parity.py`):**
   - Added **13** tests enforcing `if reward == 1: assert Draft202012Validator(output.schema.json).is_valid(decision)` across omitted/`[]`/`null` `else_if`, decimal-string format edge cases, all valid equivalent representations, and a systematic mutation corpus (`jsonschema==4.25.1` installed in CI and recorded in `generation/requirements.lock`).
   - *Note:* Python `jsonschema` evaluates ECMA-262 `$` via `re.search()` (matching before a trailing `\n`), so `output.schema.json` retains ECMA-262-portable `$` while `verify.py` enforces stricter `fullmatch()` on `"33.0\n"` (`reward=0`).

## Final Hardening Pass Retained from `3a49656` (Over `38f83cf`)

1. **P0 — Unhashable / malformed JSON type handling (`tests/verify.py`):**
   - *Reproduced defect (`38f83cf`):* `sample: ["primary"]`, initial `reason: ["stale"]`, and escalation `reason: {"bad": 1}` each crashed with `exit 2` / `VERIFIER_INTERNAL_ERROR: TypeError: unhashable type` and no `reward.txt`.
   - *Fix:* added strict `isinstance(..., str)` guards before every set membership check and string equality check across `_validate_predicate`, `_validate_branch`, and `_validate_submission_structure`.
   - *Regression tests (`qa/test_hardening.py`):* **320+** malformed-type subprocess CLI cases (`null`, `[]`, `["x"]`, `{}`, `{"k": 1}`, `True`, `False`, `123`, `1.5`, `""`) across every field — **0 exit-2 misclassifications** (every invalid submission exits `0` with `reward=0` and valid JSON diagnostics), while genuine missing/corrupt verifier fixtures still exit `2` with no `reward.txt`.
2. **P1 — Direct `Decimal` JSON float parsing (`tests/verify.py`):**
   - *Reproduced defect (`38f83cf`):* raw JSON float `0.20000000000000001` returned `reward=1`, whereas string `"0.20000000000000001"` returned `reward=0`.
   - *Fix:* added `parse_float=_parse_finite_decimal` to `json.loads()` in `_load_agent_output()` and fast-pathed `Decimal` in `_to_decimal()`, ensuring exact parity between numeric and string decimal representations while rejecting huge non-finite exponents (`1e99999999999999999999`) gracefully with `reward=0`.
   - *Parity tests (`qa/test_hardening.py`):* 11 high-precision drift pairs (`0.20000000000000001`, `0.19999999999999999`, `32.9999999999999999`, `33.0000000000000001`, `39.0000000000000001`, `38.9999999999999999`, `60.0000000000000001`, `59.9999999999999999`, `-0.0000000000000001`, `0.0000000000000001`) produce identical `reward=0` / `semantic_equivalence_passed=False` verdicts for numeric and string forms; exact JSON float equivalents pass with `reward=1` and valid JSON diagnostics.
3. **P1 — CI 3-way checksum enforcement, derived digests, required artifacts & Job Summary (`.github/workflows/harbor-validate.yml`):**
   - Hard-fails if `not (s1["task_checksum"] == s2["task_checksum"] == ex["task_checksum"])`.
   - Extracts and asserts `@sha256:[0-9a-f]{64}` directly from both `environment/Dockerfile` and `tests/Dockerfile` into `validation-manifest.json`.
   - Verifies all 4 required summary JSON artifacts (`static-clean1.json`, `static-clean2.json`, `execute-summary.json`, `validation-manifest.json`) exist and are valid JSON objects before upload (`if-no-files-found: error`).
   - Emits a concise Markdown summary to `$GITHUB_STEP_SUMMARY`.

## Prior Audit Fixes Retained from `00d016c`

- Exact `Decimal` semantic equivalence validation (`_check_semantic_equivalence`) rejecting `32.99`, `32.95`, `39.01`, `39.05`, `0.21`, `0.25`, `0.30`, `61s`, and overly restrictive bounds while preserving equivalent representations (`qa/test_mutations.py`: **71** tests, **0 false acceptances, 0 false rejections**).
- Bytecode isolation (`PYTHONDONTWRITEBYTECODE=1`, `sys.dont_write_bytecode = True`, clean-directory CI gate).
- Node.js 24-compatible Actions pinned by full commit SHA (`checkout@3d3c42e5…`, `setup-python@6d4fd22b…`, `upload-artifact@cf430e03…`) — **0 Node.js 20 deprecation warnings**.

## Verified Official Harbor CI Run (`51630013472`)

- **Workflow run:** [`51630013472`](https://github.com/drtikov/microbrains-assetopsbench/actions/runs/51630013472) (`ubuntu-latest`, Python `3.12.16`, Docker)
- **Status / Conclusion:** `completed` / **`success`** (`qa-and-static` `1m2s`, `harbor-trusted-execute` `3m0s`)
- **Evaluated task commit SHA:** `8fe57c7c69e5317da0e9ae905b3d936aa98d6dd1`
- **`generation/generate.py --check`:** `passed` (`4` artifacts, seed `85701`)
- **`pytest qa/ -v`:** **`105 passed in 22.73s`** (incl. all 92 prior tests + 13 Draft 2020-12 Schema-vs-Verifier parity tests with `jsonschema==4.25.1`, live Docker image scan, Linux symlink rejection, and clean `tasks/` check)
- **3-way checksum verification:**
  - `clean1_checksum`: `b11b875f28079d6d6b1b4ad3bf27c51fd93c94b65346d3f6c2723e7b556e68fc`
  - `clean2_checksum`: `b11b875f28079d6d6b1b4ad3bf27c51fd93c94b65346d3f6c2723e7b556e68fc`
  - `execute` `task_checksum`: `b11b875f28079d6d6b1b4ad3bf27c51fd93c94b65346d3f6c2723e7b556e68fc`
  - `clean_checkout_checksums_equal`: **`true`**
- **`validate.py --proposal 857` (static):** `"static": "passed"`
- **`validate.py --proposal 857 --execute`:** `"execution": "passed"`
  - `task_name`: `bounded-pump-inspection`
  - `harbor_version`: `0.25.0`
  - `validator_sha256`: `0b355fbff796053f7f8b3f0fa31eb2fb273479c0fdacaa6ee9ebef4c1089ce0b`
  - `oracle` (`expected_reward: 1`): **`3 / 3` matched (`passed: true`)**
    - `6f2844753c44f3be5637e8929d7131979ba803f259b7d3921004f2fae1d9692d`
    - `b0cbc31fa1fcc510ea23f141a8df2d800b930e27d70f9d167e444ed67d000965`
    - `b77878f3a9ee5eb8f0ac3c6c92d91d4cb9c57f750c96c5ab2e2cd28eb4714782`
  - `nop` (`expected_reward: 0`): **`1 / 1` matched (`passed: true`)**
    - `a4856077274fe146651eaf7855bc905261ccdfee8e443959ba4ee7b4208bf1a7`
- **All 4 summary artifacts verified & uploaded:** `static-clean1.json`, `static-clean2.json`, `execute-summary.json`, `validation-manifest.json`
- **Node.js 20 deprecation warnings:** `0`
- **Setup / infrastructure failures:** `0`

## Verified Task File Digests (SHA-256 at `8fe57c7`)

| File | SHA-256 |
|---|---|
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/verify.py` | `972a57195e38deecc5b6535acc4fc92335048861fc4ba0dffc9c33d93fd0c50d` |
| `tasks/maintenance-decisions/bounded-pump-inspection/solution/solve.py` | `2780db4439e32abddf84afac23adf1add658f7c8c3f9a342e3425d4b2fe68631` |
| `tasks/maintenance-decisions/bounded-pump-inspection/task.toml` | `81bec17f752228143406005a5419f5f08d00a3de99d1a5364b8b124056dfa4a9` |
| `tasks/maintenance-decisions/bounded-pump-inspection/environment/inspection.json` | `cdb51e5cfb618903695b4bc7fb1171ede1686e09ba873e375adbb624f88681cf` |
| `tasks/maintenance-decisions/bounded-pump-inspection/environment/output.schema.json` | `ccc52911a9570878a494604feabd3e9375a2214f86918c99041c37d794e83a1a` |
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/initial.json` | `ba8880973de68a6369cbb0ce6937d782ed61add72c85bfaae4c19f562d5fa50e` |
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/outcomes.json` | `19c56580d5574fc440408f37a16aa43f46235050525c0461cf63b19b80e4d3f8` |

## Local Workstation Verification (Windows, Python `3.10.6`, `pytest 9.0.2`)

- `python generation/generate.py --check`: **Passed** (`4` artifacts verified byte-for-byte).
- `PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest qa/ -v`: **`104 passed, 1 skipped`** (`test_control_13_live_docker_agent_image_filesystem` skipped locally because Docker is absent on Windows; passed in CI run `51630013472`).

## Remaining Limitations & Pending Items

| Item | Status | Reason / Next Step |
|---|---|---|
| Maintainer `proposal-approved` label on `#857` | **Pending** | Post Section 1 scope-approval draft on `#857` and wait for maintainer approval before opening a validation-request PR. |
| Hosted validation-request PR on `ibm-foundation/AssetOpsBench` | **Not opened yet** | Requires `proposal-approved` on `#857` and maintainer `scenario-validation-approved` label event pointing at `8fe57c7c69e5317da0e9ae905b3d936aa98d6dd1`. |
| Frontier-model trials (`Terminus-2` / `Stirrup`) | **Model trials not run** | Requires authorized API keys, harness configuration, and budget. (Recommended optional P2 experiment: 10 attempts each across 2 frontier models × 2 harnesses, classifying failure causes separately.) |
| Live `pull_request` CI smoke run | **Optional P2** | All runs so far were triggered by `push` to `main`; the `if: github.event_name != 'pull_request'` branch can be exercised on a test PR branch anytime. |
| Upstream Harbor `Task.checksum` deprecation note | **Informational** | `AssetOpsBench` `validate.py` (`0b73f2ec`) emits a non-fatal `DeprecationWarning` from `harbor==0.25.0`; upstream validator owns that transition. |
