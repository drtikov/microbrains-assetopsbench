# IBM AssetOpsBench #857 Submission Package (DRAFT — NOT POSTED)

Per instructions, **nothing in this document has been posted to GitHub**. Review before sending.

## 1. Draft Scope-Approval Comment for `#857` (Send First)

> Thanks, Dhaval. I propose one Harbor task under maintenance decisions/actions. A simulated robot fails a pump flow check. The agent must determine whether one repeat measurement is authorized or escalation is required. I propose a file-based conditional plan replayed by an isolated verifier, so the agent can specify what to do if the repeat succeeds or fails without guessing an unseen measurement. The verifier will check the target, attempt budget, action history, independent confirmation and final disposition. The task will use synthetic data with documented provenance and licensing, with the generator and reproduction material outside the task. It will run without #796 or runtime changes. I’ll share the public repository, full commit SHA, task path and validation results here. Does this plan-based scope work for #857, and can you mark the scope approved if so?

## 2. Draft Post-Validation Handoff Comment for `#857` (Ready After Scope Approval)

> Hi Dhaval, the standalone simulated pump inspection task is ready for review. Repository: https://github.com/drtikov/microbrains-assetopsbench. Full commit (final evaluated task SHA): `1569d422f375d1e313db3abc2ec461474b193de1`. Task path: `tasks/maintenance-decisions/bounded-pump-inspection`. The agent submits a conditional inspection plan. An isolated verifier parses JSON floats directly as `Decimal`, reads output through a single `O_NOFOLLOW` descriptor, validates field types before all enum/set checks (so malformed outputs return `reward=0` rather than internal errors), enforces strict Draft 2020-12 JSON Schema parity (including rejecting `else_if: null`), checks exact semantic equivalence of policy thresholds, enforces invariants without `assert` (safe under `python -O`), rejects out-of-scope normal initial fixtures explicitly instead of emitting artificial conflicts, and replays 15 private post-repeat outcomes (covering both `different source_id / same lineage_id` and `same source_id / different lineage_id`). Runtime changes: none. Harbor and validator revision: `harbor==0.25.0`, `ibm-foundation/AssetOpsBench@0b73f2ec39731d33e78cf61139af5dc46b5afc85` (`validator_sha256`: `0b355fbff796053f7f8b3f0fa31eb2fb273479c0fdacaa6ee9ebef4c1089ce0b`). Deterministic 3-way `task_checksum`: `121fce057e22fc2da282c8b1b582fe2643c8cd462fb436d1f975937e143a2364` (`clean1 == clean2 == execute`). CI run: https://github.com/drtikov/microbrains-assetopsbench/actions/runs/51638682198. Oracle: 3/3 passed (`reward = 1`). No-op: 1/1 passed (`reward = 0`). Controls, mutation corpus, malformed-type corpus, exact `Decimal` parity, Draft 2020-12 Schema-vs-Verifier parity, and solver-independent rule tests: `110/110` pytest checks passed on `ubuntu-latest` Python `3.12.16` / `pytest 9.0.3` (including live Docker image filesystem scan, Linux symlink rejection, and clean `tasks/` verification). Model trials: Model trials not run. Setup failures: 0. Reproduction and limitations: https://github.com/drtikov/microbrains-assetopsbench/blob/1569d422f375d1e313db3abc2ec461474b193de1/generation/reproduce.md. I welcome feedback on the scope and difficulty.

## 3. Validation Request Manifest Template (`.github/scenario-validation-request.toml`)

Do **not** open this PR against `ibm-foundation/AssetOpsBench` until `#857` carries `proposal-approved`:

```toml
repository = "drtikov/microbrains-assetopsbench"
sha = "1569d422f375d1e313db3abc2ec461474b193de1"
task_path = "tasks/maintenance-decisions/bounded-pump-inspection"
proposal = 857
```
