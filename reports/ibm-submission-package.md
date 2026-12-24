# IBM AssetOpsBench #857 Submission Package (DRAFT — NOT POSTED)

Per instructions, **nothing in this document has been posted to GitHub**. Review before sending.

## 1. Draft Scope-Approval Comment for `#857` (Send First)

> Thanks, Dhaval. I propose one Harbor task under maintenance decisions/actions. A simulated robot fails a pump flow check. The agent must determine whether one repeat measurement is authorized or escalation is required. I propose a file-based conditional plan replayed by an isolated verifier, so the agent can specify what to do if the repeat succeeds or fails without guessing an unseen measurement. The verifier will check the target, attempt budget, action history, independent confirmation and final disposition. The task will use synthetic data with documented provenance and licensing, with the generator and reproduction material outside the task. It will run without #796 or runtime changes. I’ll share the public repository, full commit SHA, task path and validation results here. Does this plan-based scope work for #857, and can you mark the scope approved if so?

## 2. Draft Post-Validation Handoff Comment for `#857` (Ready After Scope Approval)

> Hi Dhaval, the standalone simulated pump inspection task is ready for review. Repository: https://github.com/drtikov/microbrains-assetopsbench. Full commit (evaluated task SHA): `9ce28485470e99dd7b77dcf17220564ae0c3b198`. Task path: `tasks/maintenance-decisions/bounded-pump-inspection`. The agent submits a conditional inspection plan. An isolated verifier replays the permitted actions and checks recovery, escalation and the final state. Runtime changes: none. Harbor and validator revision: `harbor==0.25.0`, `ibm-foundation/AssetOpsBench@0b73f2ec39731d33e78cf61139af5dc46b5afc85` (`validator_sha256`: `0b355fbff796053f7f8b3f0fa31eb2fb273479c0fdacaa6ee9ebef4c1089ce0b`, `task_checksum`: `39228014a76d426bc70104896362665956dcedf31188f4f72332938adbef17b4`). CI run: https://github.com/drtikov/microbrains-assetopsbench/actions/runs/51621582911. Oracle: 3/3 passed (`reward = 1`). No-op: 1/1 passed (`reward = 0`). Alternative valid controls: canonical, reversed predicates/evidence, and decomposed `value_gte`/`value_lte` + `else_if` accepted (`15/15` pytest QA suite passed on `ubuntu-latest` Python `3.12.16`, including live Docker image filesystem scan). Invalid controls: missing/malformed/duplicate-key/`NaN`/oversize/symlink/unknown-action/false-closure/always-escalate/wrong-target/premature-close/depleted-budget/expired-permit/real-fault-repeat rejected (`reward = 0`); broken grader fixtures exit `2` without `reward.txt`. Model trials: Model trials not run. Setup failures: 0. Reproduction and limitations: https://github.com/drtikov/microbrains-assetopsbench/blob/9ce28485470e99dd7b77dcf17220564ae0c3b198/generation/reproduce.md. I welcome feedback on the scope and difficulty.

## 3. Validation Request Manifest Template (`.github/scenario-validation-request.toml`)

Do **not** open this PR against `ibm-foundation/AssetOpsBench` until `#857` carries `proposal-approved`:

```toml
repository = "drtikov/microbrains-assetopsbench"
sha = "9ce28485470e99dd7b77dcf17220564ae0c3b198"
task_path = "tasks/maintenance-decisions/bounded-pump-inspection"
proposal = 857
```
