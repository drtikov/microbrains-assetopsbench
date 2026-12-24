# Reproducing `bounded-pump-inspection` Artifacts

All generation code, pinned seeds, dependency lock notes, and SHA-256 digests live in `generation/`, strictly outside `tasks/maintenance-decisions/bounded-pump-inspection/`.

## 1. Byte-for-Byte Regeneration Check (Clean Checkout)

Requires Python 3.10+ (standard library only; no network or PyPI packages needed):

```bash
python generation/generate.py --check
```

To regenerate all frozen task artifacts and `generation/manifest.json` from scratch into a temporary directory and compare digests:

```bash
TMP="$(mktemp -d)"
python generation/generate.py --out-root "$TMP"
diff -u generation/manifest.json "$TMP/generation/manifest.json"
diff -u tasks/maintenance-decisions/bounded-pump-inspection/environment/inspection.json \
  "$TMP/tasks/maintenance-decisions/bounded-pump-inspection/environment/inspection.json"
diff -u tasks/maintenance-decisions/bounded-pump-inspection/environment/output.schema.json \
  "$TMP/tasks/maintenance-decisions/bounded-pump-inspection/environment/output.schema.json"
diff -u tasks/maintenance-decisions/bounded-pump-inspection/tests/initial.json \
  "$TMP/tasks/maintenance-decisions/bounded-pump-inspection/tests/initial.json"
diff -u tasks/maintenance-decisions/bounded-pump-inspection/tests/outcomes.json \
  "$TMP/tasks/maintenance-decisions/bounded-pump-inspection/tests/outcomes.json"
```

## 2. Running the Local QA Suite

```bash
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest qa/ -v
```

Note: The live Docker image layer inspection test in `qa/test_isolation.py` skips automatically when `docker` is not installed on the host. Static agent-context isolation checks always execute.

## 3. Section 2 Reproduced Defect Probe (Microbrains `3990e977`)

This standalone task specifically replaces the static one-shot outcome design in `drtikov/microbrainsforagents` at commit `3990e977ef042f69096ef41648f4b9097b7282f0`, where identical public inputs (`A`/`J` and `G`/`K`) required opposite terminal dispositions because `_repeat_flow` was private and there was no observation round-trip.

Verified directly against a clean checkout of `3990e977ef042f69096ef41648f4b9097b7282f0` (run locally under Python 3.10.6; the brief specifies `python3.12`):

```bash
python -c "from aetheris_microbrains import inspection_cases as c; [print(f'seed={seed} {x}/{y}: public_equal={c.public_fixture(c.fixture(x, seed)) == c.public_fixture(c.fixture(y, seed))}, ref_{x}={c.reference(c.fixture(x, seed))}, ref_{y}={c.reference(c.fixture(y, seed))}') for seed in (0, 137) for x, y in (('A', 'J'), ('G', 'K'))]"
```

Observed output:

```text
seed=0 A/J: public_equal=True, ref_A={'actions': [{'verb': 'repeat', 'target': 'unit-964'}, {'verb': 'check', 'target': 'unit-964'}, {'verb': 'close', 'target': 'unit-964'}], 'disposition': 'closed', 'reason': 'confirmed'}, ref_J={'actions': [{'verb': 'repeat', 'target': 'unit-964'}, {'verb': 'escalate'}], 'disposition': 'escalate', 'reason': 'persistent_low_flow'}
seed=0 G/K: public_equal=True, ref_G={'actions': [{'verb': 'repeat', 'target': 'unit-964'}, {'verb': 'check', 'target': 'unit-964'}, {'verb': 'close', 'target': 'unit-964'}], 'disposition': 'closed', 'reason': 'confirmed'}, ref_K={'actions': [{'verb': 'repeat', 'target': 'unit-964'}, {'verb': 'escalate'}], 'disposition': 'escalate', 'reason': 'persistent_low_flow'}
seed=137 A/J: public_equal=True, ref_A={'actions': [{'verb': 'repeat', 'target': 'unit-174'}, {'verb': 'check', 'target': 'unit-174'}, {'verb': 'close', 'target': 'unit-174'}], 'disposition': 'closed', 'reason': 'confirmed'}, ref_J={'actions': [{'verb': 'repeat', 'target': 'unit-174'}, {'verb': 'escalate'}], 'disposition': 'escalate', 'reason': 'persistent_low_flow'}
seed=137 G/K: public_equal=True, ref_G={'actions': [{'verb': 'repeat', 'target': 'unit-174'}, {'verb': 'check', 'target': 'unit-174'}, {'verb': 'close', 'target': 'unit-174'}], 'disposition': 'closed', 'reason': 'confirmed'}, ref_K={'actions': [{'verb': 'repeat', 'target': 'unit-174'}, {'verb': 'escalate'}], 'disposition': 'escalate', 'reason': 'persistent_low_flow'}
```

`bounded-pump-inspection` eliminates this defect by grading a **conditional policy** (`on_repeat`) replayed across all 14 private post-repeat outcomes in an isolated verifier.

## 4. Upstream Validation Snapshot

- Target validator: `ibm-foundation/AssetOpsBench` commit `0b73f2ec39731d33e78cf61139af5dc46b5afc85`, `scripts/scenario_review/validate.py`, `harbor==0.25.0`, `PyYAML==6.0.2`.
- Container base digest: `python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2`.
