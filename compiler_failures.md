# Compiler Forensic Investigation Report (Phase 4.9)

This document catalogs and groups the current behavior failures of the CST Auto-Remediator compiler on the synthetic test suite.

---

## Group 1: Environment Scope & Reuse Resolution

### Shadowing Env Reference Failure (`T026_shadowing.yml`)
* **Expected Behavior**: 
  - The step runs with `PR_TITLE` shadowed at the step level as `${{ github.event.pull_request.title }}`.
  - The run command `echo "${{ env.PR_TITLE }}"` references this step-level shadowed variable.
  - Since `PR_TITLE` is already defined in the step's environment scope with the correct value, the compiler should reuse the existing `PR_TITLE` environment variable and rewrite the run command to `echo "$PR_TITLE"`.
* **Actual Behavior**:
  - The compiler generated a redundant step-level environment variable: `PR_TITLE_D710D640: ${{ env.PR_TITLE }}`.
  - It rewrote the run command to `echo "$PR_TITLE_D710D640"`.
* **Subsystem / Stage Responsible**: Stage 4 (Metadata Resolution) / Stage 6 (Mutation Planning).
* **Root Cause Hypothesis**:
  - `env_var_for_expression` only compares the raw expression text (e.g. `env.PR_TITLE`) with the env variable's value (e.g. `${{ github.event.pull_request.title }}`), resulting in a mismatch.
  - Furthermore, environment variable reuse only checks the local step `env:` block, ignoring variables defined at the job or workflow levels that are already in scope.
* **Affected Source Files**:
  - [validate.py](file:///c:/CST/src/cst_auto_remediator/validate.py)

### Workflow and Job Level Env Reuse Failure (`T023_workflow_env.yml`, `T024_job_env.yml`, `T025_step_env.yml`, `T027_case_insensitive.yml`)
* **Expected Behavior**: 
  - Reuses the active environment variables defined at workflow/job/step levels without generating new suffixes.
* **Actual Behavior**:
  - Creates new step-level variables like `PR_TITLE_D710D640` or `MY_VAR_38FCE102`.
* **Subsystem / Stage Responsible**: Stage 4 (Metadata Resolution) / Stage 6 (Mutation Planning).
* **Root Cause Hypothesis**: Same as `T026_shadowing.yml` above.
* **Affected Source Files**:
  - [validate.py](file:///c:/CST/src/cst_auto_remediator/validate.py)

---

## Group 2: Environment Chain Tracking

### Step Scope Environment Variable Chaining (`T028_env_chain.yml`)
* **Expected Behavior**:
  - `VAL1` is defined in step `env` as `${{ github.event.pull_request.title }}` (untrusted).
  - `VAL2` is defined in step `env` as `${{ env.VAL1 }}` (which evaluates to untrusted).
  - The run command references `${{ env.VAL2 }}`.
  - The expression should be classified as `UNTRUSTED` and remediated.
* **Actual Behavior**:
  - Classified as `AMBIGUOUS` / `UNKNOWN` and bailed out with `UNKNOWN_SOURCE`.
* **Subsystem / Stage Responsible**: Stage 5 (Security Analysis / Trust Classification).
* **Root Cause Hypothesis**:
  - In `classify_env_variable()`, nested expression sites are recursively classified using `current_scope.parent_scope`. While correct for strict sequential evaluation inside GHA, it completely prevents tracking references within the same block during static dataflow analysis.
* **Affected Source Files**:
  - [classifier.py](file:///c:/CST/src/cst_auto_remediator/gha_analysis/classifier.py)
