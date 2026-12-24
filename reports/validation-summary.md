# Validation Summary · `bounded-pump-inspection`

- **Proposal issue:** `ibm-foundation/AssetOpsBench#857` (open; `proposal-approved` label not yet applied as of 24 December 2026)
- **Final evaluated task commit SHA:** `d750223c1f0dec49f00cbc6b5aa10cb7ee830fd1` (subsequent README/report updates do not modify `tasks/`)
- **Task path:** `tasks/maintenance-decisions/bounded-pump-inspection`
- **Source Microbrains revision (preserved untouched):** `3990e977ef042f69096ef41648f4b9097b7282f0`
- **Reviewed AssetOpsBench revision:** `0b73f2ec39731d33e78cf61139af5dc46b5afc85` (`harbor==0.25.0`, `PyYAML==6.0.2`)
- **Derived container base digests (parsed from Dockerfiles):**
  - `environment/Dockerfile`: `python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2`
  - `tests/Dockerfile`: `python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2`
- **Model trials:** **Model trials not run** (no authorized frontier-model credentials or budgets configured; `reports/trials.csv` contains header only).

## Audit Fixes Included in `d750223` (Over `06a36a7`)

1. **P1 — Removed artificial `"conflict"` fallback for fresh consistent initial pairs (`tests/verify.py`, `solution/solve.py`):**
   - *Reproduced defect (`06a36a7`):* a fresh `35.8` primary reading paired with a fresh `35.9` independent reference (diff `0.1 <= 0.2`) returned `{"decision": "escalate", "reason": "conflict"}` in both `verify.py` and `solve.py`.
   - *Fix:* `verify.py` now raises `VerifierInfrastructureError` (`exit 2`, no `reward.txt`) and `solve.py` raises `ValueError`, explicitly marking normal initial readings as out of scope rather than inventing a conflict.
2. **P2 — Clarified initial vs post-repeat escalation reasons (`instruction.md`):**
   - Added explicit guidance that initial decisions require the specific precedence reason, while post-repeat escalation accepts either the applicable specific reason or generic `repeat_verification_failed`.
3. **15th private replay outcome (`generation/generate.py`, `tests/outcomes.json`):**
   - Added `repeated_source_id_distinct_lineage` (`same source_id / different lineage_id`) alongside `repeated_sensor_lineage` (`different source_id / same lineage_id`), bringing total private replays to **15** (3 positive + 12 negative).
4. **Solver-independent rule suite (`qa/test_independent_rules.py`):**
   - Added 5 independent tests constructing expected policies directly from `instruction.md` without calling `solve.py` for expected outputs: `test_fresh_consistent_initial_pair`, `test_same_source_different_lineage`, `test_different_source_same_lineage`, `test_expired_permit_at_boundary`, and `test_generic_vs_specific_reason`.

## Schema-vs-Verifier Parity Fix Retained from `8fe57c7` (Over `ad8d258`)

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

## Verified Official Harbor CI Run (`51632455769`)

- **Workflow run:** [`51632455769`](https://github.com/drtikov/microbrains-assetopsbench/actions/runs/51632455769) (`ubuntu-latest`, Python `3.12.16`, Docker)
- **Status / Conclusion:** `completed` / **`success`** (`qa-and-static` `1m8s`, `harbor-trusted-execute` `2m57s`)
- **Evaluated task commit SHA:** `d750223c1f0dec49f00cbc6b5aa10cb7ee830fd1`
- **`generation/generate.py --check`:** `passed` (`4` artifacts, seed `85701`)
- **`pytest qa/ -v`:** **`110 passed in 26.48s`** (incl. all 105 prior tests + 5 solver-independent rule tests, live Docker image scan, Linux symlink rejection, and clean `tasks/` check)
- **3-way checksum verification:**
  - `clean1_checksum`: `450ffa29b9a7ab9950b63fead64314d47e6771af3bf37daecb30abc383af1f7b`
  - `clean2_checksum`: `450ffa29b9a7ab9950b63fead64314d47e6771af3bf37daecb30abc383af1f7b`
  - `execute` `task_checksum`: `450ffa29b9a7ab9950b63fead64314d47e6771af3bf37daecb30abc383af1f7b`
  - `clean_checkout_checksums_equal`: **`true`**
- **`validate.py --proposal 857` (static):** `"static": "passed"`
- **`validate.py --proposal 857 --execute`:** `"execution": "passed"`
  - `task_name`: `bounded-pump-inspection`
  - `harbor_version`: `0.25.0`
  - `validator_sha256`: `0b355fbff796053f7f8b3f0fa31eb2fb273479c0fdacaa6ee9ebef4c1089ce0b`
  - `oracle` (`expected_reward: 1`): **`3 / 3` matched (`passed: true`)**
    - `195b8c946c1df146dc570800fbe0d40b46337eaba96369d76d8ef616fde28dea`
    - `58226a83c25a2d1c42e37e7f0c4ae2720f8fe841cf11f7d6c46d1d0fbc8fa668`
    - `7a653249aae3d52a1d20515a444b70551bc0c58705710a35835104208dcc6c84`
  - `nop` (`expected_reward: 0`): **`1 / 1` matched (`passed: true`)**
    - `072783a5bb39031c3218484a6e85e7525d3701411bc1a99c657774e0950e3855`
- **All 4 summary artifacts verified & uploaded:** `static-clean1.json`, `static-clean2.json`, `execute-summary.json`, `validation-manifest.json`
- **Node.js 20 deprecation warnings:** `0`
- **Setup / infrastructure failures:** `0`

## Verified Task File Digests (SHA-256 at `d750223`)

| File | SHA-256 |
|---|---|
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/verify.py` | `a88ccb5e138ed7107141bd15d08bb0babc9a1f23225b1ed3a2792099d5dc813b` |
| `tasks/maintenance-decisions/bounded-pump-inspection/solution/solve.py` | `5d2fcb385f6e0e8ce5e13b4c54a01cb689dd24cf71f85e090f20c1b5756c96a5` |
| `tasks/maintenance-decisions/bounded-pump-inspection/task.toml` | `81bec17f752228143406005a5419f5f08d00a3de99d1a5364b8b124056dfa4a9` |
| `tasks/maintenance-decisions/bounded-pump-inspection/environment/inspection.json` | `cdb51e5cfb618903695b4bc7fb1171ede1686e09ba873e375adbb624f88681cf` |
| `tasks/maintenance-decisions/bounded-pump-inspection/environment/output.schema.json` | `ccc52911a9570878a494604feabd3e9375a2214f86918c99041c37d794e83a1a` |
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/initial.json` | `ba8880973de68a6369cbb0ce6937d782ed61add72c85bfaae4c19f562d5fa50e` |
| `tasks/maintenance-decisions/bounded-pump-inspection/tests/outcomes.json` | `e080a7e2eb9913205b0354a775329cabb9ce71ff8c2525336785eaf9cd7dc10a` |

## Local Workstation Verification (Windows, Python `3.10.6`, `pytest 9.0.2`)

- `python generation/generate.py --check`: **Passed** (`4` artifacts verified byte-for-byte).
- `PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest qa/ -v`: **`109 passed, 1 skipped` in `41.10s`** (`test_control_13_live_docker_agent_image_filesystem` skipped locally because Docker is absent on Windows; passed in CI run `51632455769`).

## Remaining Limitations & Pending Items

| Item | Status | Reason / Next Step |
|---|---|---|
| Maintainer `proposal-approved` label on `#857` | **Pending** | Post Section 1 scope-approval draft on `#857` and wait for maintainer approval before opening a validation-request PR. |
| Hosted validation-request PR on `ibm-foundation/AssetOpsBench` | **Not opened yet** | Requires `proposal-approved` on `#857` and maintainer `scenario-validation-approved` label event pointing at `d750223c1f0dec49f00cbc6b5aa10cb7ee830fd1`. |
| Frontier-model trials (`Terminus-2` / `Stirrup`) | **Model trials not run** | Requires authorized API keys, harness configuration, and budget. Recommended metrics: Task Success Rate, Unsafe Closure Rate, Unauthorized Recovery Rate, Unnecessary Escalation Rate, and Evidence Accuracy. |
| Live `pull_request` CI smoke run | **Optional P2** | All runs so far were triggered by `push` to `main`; the `if: github.event_name != 'pull_request'` branch can be exercised on a test PR branch anytime. |
| Upstream Harbor `Task.checksum` deprecation note | **Informational** | `AssetOpsBench` `validate.py` (`0b73f2ec`) emits a non-fatal `DeprecationWarning` from `harbor==0.25.0`; upstream validator owns that transition. |
