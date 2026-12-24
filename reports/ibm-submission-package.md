# IBM AssetOpsBench #857 Submission Package (DRAFT — NOT POSTED)

Per instructions, **nothing in this document has been posted to GitHub**. Review before sending.

## 1. Draft Scope-Approval Comment for `#857` (Send First)

> Thanks, Dhaval. I propose one Harbor task under maintenance decisions/actions. A simulated robot fails a pump flow check. The agent must determine whether one repeat measurement is authorized or escalation is required. I propose a file-based conditional plan replayed by an isolated verifier, so the agent can specify what to do if the repeat succeeds or fails without guessing an unseen measurement. The verifier will check the target, attempt budget, action history, independent confirmation and final disposition. The task will use synthetic data with documented provenance and licensing, with the generator and reproduction material outside the task. It will run without #796 or runtime changes. I’ll share the public repository, full commit SHA, task path and validation results here. Does this plan-based scope work for #857, and can you mark the scope approved if so?

## 2. Draft Post-Validation Handoff Comment for `#857` (Ready After Scope Approval)

> Hi Dhaval, the standalone simulated pump inspection task is ready for review. Repository: https://github.com/drtikov/microbrains-assetopsbench. Full commit (final evaluated task SHA): `8fe57c7c69e5317da0e9ae905b3d936aa98d6dd1`. Task path: `tasks/maintenance-decisions/bounded-pump-inspection`. The agent submits a conditional inspection plan. An isolated verifier parses JSON floats directly as `Decimal`, validates field types before all enum/set checks (so malformed outputs return `reward=0` rather than internal errors), enforces strict Draft 2020-12 JSON Schema parity (including rejecting `else_if: null`), checks exact semantic equivalence of policy thresholds, and replays 14 private post-repeat outcomes. Runtime changes: none. Harbor and validator revision: `harbor==0.25.0`, `ibm-foundation/AssetOpsBench@0b73f2ec39731d33e78cf61139af5dc46b5afc85` (`validator_sha256`: `0b355fbff796053f7f8b3f0fa31eb2fb273479c0fdacaa6ee9ebef4c1089ce0b`). Deterministic 3-way `task_checksum`: `b11b875f28079d6d6b1b4ad3bf27c51fd93c94b65346d3f6c2723e7b556e68fc` (`clean1 == clean2 == execute`). CI run: https://github.com/drtikov/microbrains-assetopsbench/actions/runs/51630013472. Oracle: 3/3 passed (`reward = 1`). No-op: 1/1 passed (`reward = 0`). Controls, mutation corpus, malformed-type corpus, exact `Decimal` parity, and automated Draft 2020-12 Schema-vs-Verifier parity: `105/105` pytest checks passed on `ubuntu-latest` Python `3.12.16` (including live Docker image filesystem scan, Linux symlink rejection, and clean `tasks/` verification). Model trials: Model trials not run. Setup failures: 0. Reproduction and limitations: https://github.com/drtikov/microbrains-assetopsbench/blob/8fe57c7c69e5317da0e9ae905b3d936aa98d6dd1/generation/reproduce.md. I welcome feedback on the scope and difficulty.

## 3. Validation Request Manifest Template (`.github/scenario-validation-request.toml`)

Do **not** open this PR against `ibm-foundation/AssetOpsBench` until `#857` carries `proposal-approved`:

```toml
repository = "drtikov/microbrains-assetopsbench"
sha = "8fe57c7c69e5317da0e9ae905b3d936aa98d6dd1"
task_path = "tasks/maintenance-decisions/bounded-pump-inspection"
proposal = 857
```
