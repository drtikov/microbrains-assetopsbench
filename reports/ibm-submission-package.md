# IBM AssetOpsBench #857 Submission Package (DRAFT — NOT POSTED)

Per instructions, **nothing in this document has been posted to GitHub**. Review before sending.

## 1. Draft Scope-Approval Comment for `#857` (Send First)

> Thanks, Dhaval. I propose one Harbor task under maintenance decisions/actions. A simulated robot fails a pump flow check. The agent must determine whether one repeat measurement is authorized or escalation is required. I propose a file-based conditional plan replayed by an isolated verifier, so the agent can specify what to do if the repeat succeeds or fails without guessing an unseen measurement. The verifier will check the target, attempt budget, action history, independent confirmation and final disposition. The task will use synthetic data with documented provenance and licensing, with the generator and reproduction material outside the task. It will run without #796 or runtime changes. I’ll share the public repository, full commit SHA, task path and validation results here. Does this plan-based scope work for #857, and can you mark the scope approved if so?

## 2. Draft Post-Validation Handoff Comment for `#857` (Use Only After Real Harbor CI Pass)

Replace bracketed fields with actual verified output from `.github/workflows/harbor-validate.yml` or a clean Linux Docker runner:

> Hi Dhaval, the standalone simulated pump inspection task is ready for review. Repository: https://github.com/drtikov/microbrains-assetopsbench. Task PR: [URL]. Full commit: [40-char SHA]. Task path: `tasks/maintenance-decisions/bounded-pump-inspection`. The agent submits a conditional inspection plan. An isolated verifier replays the permitted actions and checks recovery, escalation and the final state. Runtime changes: none. Harbor and validator revision: `harbor==0.25.0`, `ibm-foundation/AssetOpsBench@0b73f2ec39731d33e78cf61139af5dc46b5afc85`. Oracle: [passes/3]. No-op: [0/1]. Alternative valid controls: [actual]. Invalid controls: [actual]. Model trials: Model trials not run. Setup failures: [count and explanation]. Reproduction and limitations: https://github.com/drtikov/microbrains-assetopsbench/blob/[SHA]/generation/reproduce.md. I welcome feedback on the scope and difficulty.

## 3. Validation Request Manifest Template (`.github/scenario-validation-request.toml`)

Do **not** open this PR against `ibm-foundation/AssetOpsBench` until `#857` carries `proposal-approved` and the task repository is public and frozen at a validated 40-character SHA:

```toml
repository = "drtikov/microbrains-assetopsbench"
sha = "<40-char-lowercase-commit-sha>"
task_path = "tasks/maintenance-decisions/bounded-pump-inspection"
proposal = 857
```
