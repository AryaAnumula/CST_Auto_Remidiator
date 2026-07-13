# Final Phase Runbook: Proving the CI/CD Workflow Runs Safely After the Fix

## 1. Purpose of this document

This document explains how to demonstrate that a CI/CD workflow still runs correctly after applying a security fix to prevent unsafe use of untrusted GitHub context values inside shell commands.

It is written for someone who has not used CI/CD pipelines before. The goal is to help you show, in your final project phase, that:

1. The vulnerable workflow behavior existed before the fix.
2. The workflow was corrected safely.
3. The corrected workflow still performs the intended job.
4. The corrected workflow does not execute attacker-controlled text as shell code.
5. The pipeline passes successfully after the fix.

---

## 2. What CI/CD means

CI/CD usually means:

- **CI: Continuous Integration**  
  Code is automatically tested or checked whenever someone pushes code or opens a pull request.

- **CD: Continuous Delivery or Deployment**  
  Code is automatically packaged, released, or deployed after it passes checks.

In GitHub, CI/CD is commonly implemented using **GitHub Actions**.

A GitHub Actions workflow is usually a YAML file stored inside:

```text
.github/workflows/
```

Example:

```text
.github/workflows/build.yml
.github/workflows/test.yml
.github/workflows/release.yml
```

A workflow runs when a trigger happens, such as:

```yaml
on:
  push:
  pull_request:
  workflow_dispatch:
```

---

## 3. Why this project focuses on GitHub Actions security

GitHub Actions workflows often use GitHub-provided variables such as:

```yaml
${{ github.event.pull_request.title }}
${{ github.event.pull_request.body }}
${{ github.event.head_commit.message }}
${{ github.event.issue.title }}
```

These values can be dangerous when placed directly inside shell commands because they may contain attacker-controlled text.

For example, this is unsafe:

```yaml
- name: Unsafe example
  run: |
    echo "${{ github.event.pull_request.body }}" | csplit -s - "/##/"
```

The problem is that the pull request body is controlled by the pull request author. If it is inserted directly into a shell script before execution, special characters may affect how the shell interprets the script.

A safer pattern is to pass the untrusted value through an environment variable and quote it properly inside the shell:

```yaml
- name: Safer example
  env:
    PR_BODY: ${{ github.event.pull_request.body }}
  run: |
    printf '%s' "$PR_BODY" | csplit -s - "/##/"
```

This separates GitHub expression interpolation from shell parsing.

---

## 4. What your audit result means

Your high-level audit produced this result:

| Area | Result |
|---|---:|
| Original UNKNOWN_SOURCE rows | 1,204 |
| Refined into specific bailout codes | 1,204 |
| UNKNOWN_SOURCE_REMAINING | 0 |
| CI/CD unique files | 994 |
| Non-CI/CD unique files | 1,383 |
| Content-based classification | 0 rows |
| Metadata-only classification | 2,771 rows |

This is a useful result, but it has an important limitation.

The audit successfully decomposed every old `UNKNOWN_SOURCE` case into more specific reasons. That is good because `UNKNOWN_SOURCE` was too vague. However, the CI/CD versus non-CI/CD classification was based only on metadata because the local YAML files did not match the CSV rows by `sha256` or path.

That means the audit is strong for bailout-reason decomposition, but weaker for final CI/CD classification because it did not inspect actual workflow file contents.

---

## 5. Interpreting the current limitations

### 5.1 Limitation: 0 local YAML files matched CSV rows

The audit found local YAML files, but none matched the CSV records.

The reported reason was:

```text
The sha256 values in the CSV refer to GitHub remote files, not the locally cached YAMLs.
```

This usually means at least one of these is true:

1. The CSV was generated from one dataset.
2. The local YAML cache came from another dataset.
3. File paths changed between collection and audit.
4. SHA256 values were calculated on remote raw file content, while local files were normalized, reformatted, renamed, or saved differently.
5. The CSV stores repository-relative paths, while local files are stored under a different directory structure.

### 5.2 Why this matters

Because no local YAML matched, the script could not inspect actual file content for CI/CD signals such as:

```yaml
on:
  push:
  pull_request:
jobs:
  build:
steps:
  - uses: actions/checkout@v4
```

Instead, it had to classify files using metadata such as:

```text
.github/workflows/
filename.yml
repo name
path hints
```

This is still useful, but it is not as strong as content-based classification.

### 5.3 How to explain this in your project

You can say:

> The high-level audit successfully decomposed all previous `UNKNOWN_SOURCE` cases into specific bailout codes. However, the CI/CD classification was metadata-only because the locally cached YAML files did not match the CSV records by hash or path. This limits confidence in the CI/CD classification step, so the next improvement is to restore content-level matching through a path or hash normalization layer.

---

## 6. What you should do next about the limitations

### Step 1: Preserve the current result

Keep the current audit output. It is still valuable because it proves that the old vague bailout category was eliminated.

Save these files:

```text
batch_results/high_level_audit_10expr/
```

Also keep the console output as evidence.

### Step 2: Add a reconciliation step

Create a small reconciliation script that tries to match CSV rows to local YAML files using multiple strategies instead of only exact SHA256/path matching.

Recommended matching order:

1. Exact SHA256 match.
2. Exact normalized path match.
3. Repository name plus relative path match.
4. Filename plus parent directory match.
5. Fuzzy path suffix match, such as `.github/workflows/build.yml`.

The most useful practical match is usually a path suffix match.

Example idea:

```text
CSV path: repos/example-project/.github/workflows/ci.yml
Local path: D:/cache/example-project/.github/workflows/ci.yml
Common suffix: example-project/.github/workflows/ci.yml
```

### Step 3: Normalize paths before matching

Before comparing paths, normalize them:

```text
Convert backslashes to forward slashes
Lowercase only if your dataset is case-insensitive
Remove duplicate slashes
Remove leading ./
Strip local root prefixes
Strip temporary cache prefixes
```

Example normalization:

```text
D:\Cybersec\cache\repo\.github\workflows\ci.yml
```

becomes:

```text
repo/.github/workflows/ci.yml
```

### Step 4: Add content-based CI/CD detection

Once files can be matched, classify CI/CD using actual content.

Strong CI/CD indicators:

```yaml
on:
jobs:
steps:
uses: actions/checkout
runs-on:
workflow_dispatch:
pull_request:
push:
schedule:
```

Strong GitHub Actions workflow location indicator:

```text
.github/workflows/*.yml
.github/workflows/*.yaml
```

### Step 5: Keep metadata classification as fallback

Do not remove metadata-only classification. Use it only when content is unavailable.

Your final labels can be:

```text
CI_CD_CONTENT_CONFIRMED
CI_CD_METADATA_LIKELY
NON_CI_CD_CONTENT_CONFIRMED
NON_CI_CD_METADATA_LIKELY
UNRESOLVED_NEEDS_MANUAL_REVIEW
```

This is better than pretending all classifications have equal confidence.

---

## 7. How to present the audit result honestly

Use wording like this in your final report:

> The previous `UNKNOWN_SOURCE` bailout bucket was fully decomposed. All 1,204 cases were assigned to more specific bailout reasons, reducing `UNKNOWN_SOURCE_REMAINING` to zero. The largest refined class was `COMPOSITE_OR_MIXED_EXPRESSION`, followed by `UNMODELED_GITHUB_CONTEXT`. This shows that the earlier unknown category was not truly unknown; it mainly represented expressions that were structurally complex or used GitHub contexts not modeled in the earlier classifier.

Then add:

> The CI/CD versus non-CI/CD classification in this run was metadata-only because local YAML files did not match the CSV records by SHA256 or path. Therefore, the classification is useful for triage but should not be treated as final content-verified classification. The next improvement is to add a reconciliation layer that maps CSV records to local files using normalized paths, repository names, suffix matching, and content hashes.

This is honest and professional.

---

## 8. Final demonstration objective

For the final phase, you need to show that the CI/CD workflow runs successfully after the security fix.

Your demo should prove three things:

1. The workflow triggers correctly.
2. The fixed command still performs the intended functionality.
3. Malicious input is treated as plain text and is not executed.

---

## 9. Recommended demo repository structure

Create a small test repository with this structure:

```text
safe-cicd-demo/
├── .github/
│   └── workflows/
│       └── safe-pr-body-demo.yml
├── scripts/
│   └── process_pr_body.sh
├── README.md
└── sample.txt
```

---

## 10. Create the workflow file

Create this file:

```text
.github/workflows/safe-pr-body-demo.yml
```

Use the following workflow:

```yaml
name: Safe PR Body Demo

on:
  pull_request:
    types: [opened, edited, synchronize, reopened]
  workflow_dispatch:
    inputs:
      demo_body:
        description: "Demo body text used for manual workflow testing"
        required: false
        default: "## Summary\nNormal manual test body"

jobs:
  safe-demo:
    name: Demonstrate safe handling of untrusted input
    runs-on: ubuntu-latest

    steps:
      - name: Check out repository
        uses: actions/checkout@v4

      - name: Prepare untrusted input safely
        env:
          PR_BODY: ${{ github.event.pull_request.body }}
          MANUAL_BODY: ${{ github.event.inputs.demo_body }}
          EVENT_NAME: ${{ github.event_name }}
        run: |
          set -euo pipefail

          if [ "$EVENT_NAME" = "workflow_dispatch" ]; then
            BODY="$MANUAL_BODY"
          else
            BODY="$PR_BODY"
          fi

          mkdir -p artifacts
          printf '%s' "$BODY" > artifacts/input_body.txt

          echo "Stored untrusted input as plain text."
          echo "Input byte count:"
          wc -c artifacts/input_body.txt

      - name: Process body safely
        run: |
          set -euo pipefail

          mkdir -p artifacts/sections

          # Safe handling: read untrusted text from a file, not by injecting it into shell syntax.
          csplit -s -f artifacts/sections/section_ artifacts/input_body.txt '/##/' '{*}' || true

          echo "Generated section files:"
          ls -la artifacts/sections

      - name: Prove command injection did not happen
        run: |
          set -euo pipefail

          if [ -f /tmp/pwned_by_pr_body ]; then
            echo "Unsafe: command injection occurred."
            exit 1
          fi

          echo "Safe: no injected command was executed."

      - name: Upload demo artifact
        uses: actions/upload-artifact@v4
        with:
          name: safe-pr-body-demo-output
          path: artifacts/
```

---

## 11. Why this workflow is safe

The workflow does not do this:

```yaml
run: |
  echo "${{ github.event.pull_request.body }}" | csplit -s - "/##/"
```

That pattern is risky because the GitHub expression is substituted into the shell script before the shell runs.

Instead, the workflow does this:

```yaml
env:
  PR_BODY: ${{ github.event.pull_request.body }}
```

Then inside the shell:

```bash
printf '%s' "$BODY" > artifacts/input_body.txt
```

This means the untrusted pull request body is treated as data, not shell code.

---

## 12. Create the repository locally

Open a terminal and run:

```bash
mkdir safe-cicd-demo
cd safe-cicd-demo
mkdir -p .github/workflows
mkdir -p scripts
```

Create a README file:

```bash
cat > README.md <<'EOF_README'
# Safe CI/CD Demo

This repository demonstrates safe handling of untrusted GitHub Actions input.
EOF_README
```

Create a sample file:

```bash
echo "hello" > sample.txt
```

Create the workflow file:

```bash
cat > .github/workflows/safe-pr-body-demo.yml <<'EOF_WORKFLOW'
name: Safe PR Body Demo

on:
  pull_request:
    types: [opened, edited, synchronize, reopened]
  workflow_dispatch:
    inputs:
      demo_body:
        description: "Demo body text used for manual workflow testing"
        required: false
        default: "## Summary\nNormal manual test body"

jobs:
  safe-demo:
    name: Demonstrate safe handling of untrusted input
    runs-on: ubuntu-latest

    steps:
      - name: Check out repository
        uses: actions/checkout@v4

      - name: Prepare untrusted input safely
        env:
          PR_BODY: ${{ github.event.pull_request.body }}
          MANUAL_BODY: ${{ github.event.inputs.demo_body }}
          EVENT_NAME: ${{ github.event_name }}
        run: |
          set -euo pipefail

          if [ "$EVENT_NAME" = "workflow_dispatch" ]; then
            BODY="$MANUAL_BODY"
          else
            BODY="$PR_BODY"
          fi

          mkdir -p artifacts
          printf '%s' "$BODY" > artifacts/input_body.txt

          echo "Stored untrusted input as plain text."
          echo "Input byte count:"
          wc -c artifacts/input_body.txt

      - name: Process body safely
        run: |
          set -euo pipefail

          mkdir -p artifacts/sections
          csplit -s -f artifacts/sections/section_ artifacts/input_body.txt '/##/' '{*}' || true

          echo "Generated section files:"
          ls -la artifacts/sections

      - name: Prove command injection did not happen
        run: |
          set -euo pipefail

          if [ -f /tmp/pwned_by_pr_body ]; then
            echo "Unsafe: command injection occurred."
            exit 1
          fi

          echo "Safe: no injected command was executed."

      - name: Upload demo artifact
        uses: actions/upload-artifact@v4
        with:
          name: safe-pr-body-demo-output
          path: artifacts/
EOF_WORKFLOW
```

---

## 13. Push the repository to GitHub

Initialize Git:

```bash
git init
git add .
git commit -m "Add safe CI/CD demo workflow"
```

Create a new GitHub repository from the GitHub website.

Then connect your local repository:

```bash
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/safe-cicd-demo.git
git push -u origin main
```

Replace `YOUR_USERNAME` with your actual GitHub username.

---

## 14. Run the workflow manually first

Manual testing is easier than pull request testing when you are new to CI/CD.

On GitHub:

1. Open your repository.
2. Click **Actions**.
3. Select **Safe PR Body Demo**.
4. Click **Run workflow**.
5. In the input box, enter this harmless test:

```text
## Summary
This is a normal test.
## Details
The workflow should split this text safely.
```

6. Click **Run workflow**.

Expected result:

```text
Stored untrusted input as plain text.
Generated section files:
Safe: no injected command was executed.
```

The workflow should finish with a green check mark.

---

## 15. Test with malicious-looking input

Run the workflow manually again with this input:

```text
## Summary
Normal text
$(touch /tmp/pwned_by_pr_body)
`touch /tmp/pwned_by_pr_body`
; touch /tmp/pwned_by_pr_body
&& touch /tmp/pwned_by_pr_body
## End
Done
```

Expected result:

```text
Safe: no injected command was executed.
```

The workflow should still pass.

This proves that the suspicious text was treated as plain text and not executed as a shell command.

---

## 16. Pull request test

Now test the real pull request trigger.

Create a new branch:

```bash
git checkout -b test-safe-pr-body
```

Change a file:

```bash
echo "change" >> sample.txt
git add sample.txt
git commit -m "Test safe PR body handling"
git push -u origin test-safe-pr-body
```

Open a pull request on GitHub.

Use this pull request body:

```text
## Summary
Testing safe PR body handling.

$(touch /tmp/pwned_by_pr_body)
`touch /tmp/pwned_by_pr_body`
; touch /tmp/pwned_by_pr_body
&& touch /tmp/pwned_by_pr_body

## Expected
The pipeline should pass and should not create /tmp/pwned_by_pr_body.
```

Expected result:

- The workflow starts automatically.
- The workflow completes successfully.
- The injection check step prints:

```text
Safe: no injected command was executed.
```

---

## 17. What screenshots to collect for your final project

Take screenshots of these pages:

1. The workflow YAML file in the repository.
2. The GitHub Actions workflow run list showing a green check mark.
3. The successful run summary page.
4. The log for the step named `Prepare untrusted input safely`.
5. The log for the step named `Process body safely`.
6. The log for the step named `Prove command injection did not happen`.
7. The pull request body containing malicious-looking text.
8. The uploaded artifact page, if available.

These screenshots will make your final phase much stronger.

---

## 18. What to say during the demo

You can explain the fix like this:

> The vulnerable pattern directly placed an untrusted GitHub context expression inside a shell command. The fixed version moves the untrusted value into an environment variable and then handles it with `printf '%s' "$BODY"`. This prevents the shell from interpreting the pull request body as executable syntax. The pipeline still performs its intended function, which is storing and splitting the text, but malicious-looking input remains plain text.

Then show the successful GitHub Actions run.

---

## 19. Before-and-after comparison

### Unsafe version

```yaml
- name: Unsafe processing
  run: |
    echo "${{ github.event.pull_request.body }}" | csplit -s - "/##/"
```

Problem:

```text
Untrusted pull request body is injected directly into the shell script.
```

### Safe version

```yaml
- name: Safe processing
  env:
    PR_BODY: ${{ github.event.pull_request.body }}
  run: |
    printf '%s' "$PR_BODY" | csplit -s - "/##/"
```

Improvement:

```text
Untrusted pull request body is passed as data through an environment variable and quoted safely.
```

### Even better safe version

```yaml
- name: Safe file-based processing
  env:
    PR_BODY: ${{ github.event.pull_request.body }}
  run: |
    printf '%s' "$PR_BODY" > pr_body.txt
    csplit -s -f section_ pr_body.txt '/##/' '{*}' || true
```

Improvement:

```text
The untrusted text is stored in a file and tools operate on the file. This reduces shell parsing risk even further.
```

---

## 20. Simple checklist before final submission

Use this checklist:

- [ ] The workflow file is inside `.github/workflows/`.
- [ ] The workflow has `on:` triggers.
- [ ] The workflow has at least one `jobs:` block.
- [ ] The job uses `runs-on: ubuntu-latest`.
- [ ] The workflow uses `actions/checkout@v4`.
- [ ] Untrusted GitHub context is not directly inserted into shell commands.
- [ ] Untrusted text is passed through `env:`.
- [ ] Shell variables are quoted.
- [ ] `printf '%s'` is used instead of unsafe `echo` behavior.
- [ ] The workflow passes with normal input.
- [ ] The workflow passes with malicious-looking input.
- [ ] The injection detection step confirms no command was executed.
- [ ] Screenshots were collected.

---

## 21. Troubleshooting

### Problem: The Actions tab does not show the workflow

Check that the file is committed and pushed here:

```text
.github/workflows/safe-pr-body-demo.yml
```

Also check that GitHub Actions is enabled for the repository.

### Problem: YAML syntax error

Common causes:

- Wrong indentation.
- Tabs instead of spaces.
- Missing colon after `name`, `on`, `jobs`, or `steps`.
- Incorrect multiline block under `run: |`.

Use two spaces for indentation.

### Problem: The workflow does not run on pull request

Check this section:

```yaml
on:
  pull_request:
    types: [opened, edited, synchronize, reopened]
```

Also make sure the pull request targets the branch where the workflow exists.

### Problem: `csplit` returns a non-zero exit code

This can happen when no matching section delimiter is found. The workflow uses:

```bash
csplit -s -f artifacts/sections/section_ artifacts/input_body.txt '/##/' '{*}' || true
```

The `|| true` prevents the workflow from failing only because no split marker was found.

### Problem: Artifact upload fails

Check that this action exists in the workflow:

```yaml
- name: Upload demo artifact
  uses: actions/upload-artifact@v4
  with:
    name: safe-pr-body-demo-output
    path: artifacts/
```

Also check that the `artifacts/` folder is created before upload.

---

## 22. Suggested final project wording

You can include this in your final report:

> In the final phase, I validated that the CI/CD workflow still runs correctly after the remediation. The vulnerable pattern involved placing untrusted GitHub context values directly into shell commands. The fixed workflow passes the untrusted value through an environment variable, writes it using `printf '%s'`, and processes it as file content. I tested the workflow with both normal input and malicious-looking pull request text containing command-substitution and command-chaining syntax. The workflow completed successfully, and the verification step confirmed that no injected command was executed.

---

## 23. Final expected result

At the end of the demo, you should be able to show:

```text
GitHub Actions run: Passed
Normal input: Processed successfully
Malicious-looking input: Treated as text
Injection marker file: Not created
Conclusion: CI/CD workflow remains functional after the security fix
```
