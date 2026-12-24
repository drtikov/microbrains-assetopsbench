# IBM AssetOpsBench #857 Submission Package (DRAFT — NOT POSTED)

Per instructions, **nothing in this document has been posted to GitHub**. Review before sending.

## 1. Draft Scope-Approval Comment for `#857` (Send First)

> Thanks, Dhaval. I propose one Harbor task under maintenance decisions/actions. A simulated robot fails a pump flow check. The agent must determine whether one repeat measurement is authorized or escalation is required. I propose a file-based conditional plan replayed by an isolated verifier, so the agent can specify what to do if the repeat succeeds or fails without guessing an unseen measurement. The verifier will check the target, attempt budget, action history, independent confirmation and final disposition. The task will use synthetic data with documented provenance and licensing, with the generator and reproduction material outside the task. It will run without #796 or runtime changes. I’ll share the public repository, full commit SHA, task path and validation results here. Does this plan-based scope work for #857, and can you mark the scope approved if so?

## 2. Draft Post-Validation Handoff Comment for `#857` (Ready After Scope Approval)

> Hi Dhaval, the standalone simulated pump inspection task is ready for review. Repository: https://github.com/drtikov/microbrains-assetopsbench. Full commit (final evaluated task SHA): `00d016ccbf0bc9f473e9ac49add43536a682d106`. Task path: `tasks/maintenance-decisions/bounded-pump-inspection`. The agent submits a conditional inspection plan. An isolated verifier checks both exact `Decimal` semantic equivalence of the policy thresholds and behavioral replay across 14 private post-repeat outcomes. Runtime changes: none. Harbor and validator revision: `harbor==0.25.0`, `ibm-foundation/AssetOpsBench@0b73f2ec39731d33e78cf61139af5dc46b5afc85` (`validator_sha256`: `0b355fbff796053f7f8b3f0fa31eb2fb273479c0fdacaa6ee9ebef4c1089ce0b`). Deterministic dual clean-checkout `task_checksum`: `83a7a80f070be2cee6d32807d2130c294edd43f2e6d56917ec2e66e37fc461d3` (`clean1 == clean2`). CI run: https://github.com/drtikov/microbrains-assetopsbench/actions/runs/51623995653. Oracle: 3/3 passed (`reward = 1`). No-op: 1/1 passed (`reward = 0`). Alternative valid controls and mutation QA: `87/87` pytest checks passed on `ubuntu-latest` Python `3.12.16` (including live Docker image filesystem scan, Linux symlink rejection, bytecode cleanliness, and systematic boundary/threshold mutation tests with 0 false acceptances and 0 false rejections). Model trials: Model trials not run. Setup failures: 0. Reproduction and limitations: https://github.com/drtikov/microbrains-assetopsbench/blob/00d016ccbf0bc9f473e9ac49add43536a682d106/generation/reproduce.md. I welcome feedback on the scope and difficulty.

## 3. Validation Request Manifest Template (`.github/scenario-validation-request.toml`)

Do **not** open this PR against `ibm-foundation/AssetOpsBench` until `#857` carries `proposal-approved`:

```toml
repository = "drtikov/microbrains-assetopsbench"
sha = "00d016ccbf0bc9f473e9ac49add43536a682d106"
task_path = "tasks/maintenance-decisions/bounded-pump-inspection"
proposal = 857
```
