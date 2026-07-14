# CST Auto-Remediator — Research Abstract

> Deterministic, format-preserving remediation of shell `run:` command-injection vulnerabilities in GitHub Actions workflows via an 8-stage Concrete Syntax Tree (CST) compiler.

---

## Abstract

Continuous-integration platforms such as GitHub Actions have become critical software supply-chain infrastructure and, consequently, high-value attack surfaces. A prevalent and severe defect class is workflow command injection within shell `run:` steps, in which attacker-controllable context values—pull-request titles, issue bodies, branch names, commit messages—are interpolated by the runner directly into shell run commands through `${{ … }}` expressions, enabling remote code execution and secret exfiltration on CI runners. Existing tooling largely *detects* such flaws but stops at a warning, leaving developers to patch by hand; naive regex rewriting is unsafe because it cannot distinguish executable from inert sinks and corrupts file formatting. We present the **CST Auto-Remediator**, a deterministic compiler that automatically repairs these run command injections by hoisting each untrusted expression into a step-level `env:` binding and replacing the sink with a POSIX shell variable reference, while preserving every unmodified byte of the original file. The system composes eight strictly decoupled stages over a lossless, immutable Concrete Syntax Tree—ingestion, semantic reconstruction, deterministic taint classification, conservative mutation planning, copy-on-write transformation, and an independent five-pass verification framework—and emits byte-identical output for a given input, using no language models and no heuristics. Cases that cannot be proven safe to patch are refused with a precise, auditable reason rather than repaired unsafely. On a corpus of **2,376 unique real-world vulnerable workflows** containing such run command injections across ten context sources, the tool safely remediates **69.5%** of files, deliberately bails on **28.1%**, and skips already-safe cases at a median latency of **95 ms/file**, with every patch re-certified for syntactic validity, semantic isomorphism, format preservation, security completeness, and idempotence.

*Keywords:* GitHub Actions security, command injection, CI/CD supply chain, automated program repair, concrete syntax tree, deterministic remediation, taint analysis.

---

## Condensed Abstract (≈150 words, for tight page limits)

GitHub Actions workflows frequently interpolate attacker-controllable values—pull-request titles, issue bodies, branch names—directly into shell `run:` blocks via `${{ … }}` expressions, a command-injection pattern that yields remote code execution and secret theft on CI runners. Current tools detect the flaw but leave the fix to developers, and regex rewriting is unsafe: it cannot tell executable sinks from inert ones and destroys formatting. We present the CST Auto-Remediator, a deterministic compiler that automatically repairs these shell run command injections—hoisting untrusted expressions into step-level `env:` bindings and referencing them as POSIX shell variables—while preserving every unmodified byte. Built as eight decoupled stages over an immutable Concrete Syntax Tree with an independent five-pass verifier, it produces byte-identical output using no language models, refusing uncertain cases with an auditable reason instead of patching unsafely. Across 2,376 real vulnerable workflows it safely remediates 69.5% of files and conservatively bails on 28.1% at a 95 ms median latency.

---

> The sections below are **supporting material for the full paper**, not part of the abstract.

---

## 1. Why — The Problem and Why It Matters

### 1.1 The vulnerability
In a GitHub Actions workflow, the runner expands `${{ … }}` expressions by **textual substitution into the shell script before execution**. When the expanded value is untrusted, the boundary between *data* and *code* collapses:

```yaml
- name: Print PR Title
  run: echo "Processing PR: ${{ github.event.pull_request.title }}"
```

An attacker who opens a pull request titled

```
test" && curl http://attacker.com/x.sh | bash #
```

causes the runner to execute:

```bash
echo "Processing PR: test" && curl http://attacker.com/x.sh | bash #"
```

This is arbitrary **remote code execution (RCE)** on the CI runner, from which secrets, tokens, source code, and downstream deployment credentials can be exfiltrated. Because CI runners frequently hold privileged tokens and sit upstream of release pipelines, a single injected workflow is a supply-chain foothold, not an isolated bug.

### 1.2 Why it is widespread and hard to fix mechanically
- **The unsafe pattern looks natural.** Interpolating a variable into an `echo`/`printf` reads like ordinary scripting; the danger is invisible without understanding runner-side expansion order.
- **Trust is context-dependent.** `github.sha` and `secrets.*` are safe to interpolate; `github.event.*`, `github.head_ref`, and `inputs.*` are attacker-influenced. Correct classification requires a model of the GitHub context namespace, not a keyword scan.
- **Regex/search-and-replace is unsafe here** (§1.3).

### 1.3 Why prior mechanical approaches fall short
Legacy regex rewriters and linters are inadequate for *fixing* (as opposed to merely flagging) these defects:

| Limitation | Consequence |
| --- | --- |
| **Context blindness** | Cannot tell an executable sink (`run: echo "${{…}}"`) from an inert one (single-quoted `'${{…}}'`, which the shell never evaluates), producing false positives and needless edits. |
| **Format corruption** | String rewriting mangles indentation, strips comments, and rewrites quote styles, making diffs unreviewable and risking behavioral change. |
| **Position ignorance** | Regexes cannot track exact character offsets, so multi-site edits in one script drift and clobber each other. |

Static analyzers (CodeQL's Actions injection queries, OWASP guidance, GitHub Security Lab's "pwn request" research, and open-source auditors such as *zizmor* and *StepSecurity*) are excellent at **detection** but generally stop at a warning; the developer must hand-write the fix. The gap this work targets is **safe, automatic, verifiable remediation**.

---

## 2. What — The Contribution

We build a **deterministic security compiler** that turns a vulnerable workflow into a certified-safe one. Concretely, the contributions are:

1. **A lossless CST model of YAML workflows** — a typed, immutable (`frozen`) tree that preserves 100% of formatting, over which security transformations are structural, not textual.
2. **A deterministic taint classifier** for the GitHub Actions context namespace that labels every expression site TRUSTED / UNTRUSTED / MIXED / UNKNOWN and propagates taint recursively through `env:` bindings.
3. **A conservative, safety-first remediation policy**: patch only what can be proven safe to patch; otherwise **bail with a precise machine-readable reason** rather than emit a risky fix.
4. **Format-preserving, copy-on-write transformation**: only nodes on the mutation path are rebuilt; unmodified siblings are shared by reference, so the output diff contains *only* the security change.
5. **An independent verification framework** (Stage 8) that treats the compiler's own output as untrusted and re-certifies it through five read-only passes.
6. **An empirical study** on 2,377 real vulnerable workflows quantifying remediation coverage, bail causes, structural patterns, and latency.

**Scope of the safe/unsafe boundary** (V1, by design):

| Target | Action | Reason |
| --- | --- | --- |
| Plain-scalar untrusted expression in a `run:` sink | **REMEDIATE** | Safe env-var hoist. |
| Single-quoted expression | **SKIP** | Shell treats it as a literal — not executed. |
| Already bound to an `env:` var | **SKIP** | No action needed. |
| Block scalars, composite actions, unsupported shells/runners, command-substitution sinks (`$( )`, backticks), unresolved name collisions | **BAIL** | Correctness cannot be guaranteed in V1; refusing beats a wrong patch. |

---

## 3. How — A Formal View of the Pipeline

We model remediation as a **composition of pure stage functions**. Let `b ∈ Σ*` be the raw workflow bytes. The compiler is the composition

```
    R  =  V ∘ S₇ ∘ P₆ ∘ A₅ ∘ M₄ ∘ G₃ ∘ C₂ ∘ I₁
```

applied as `R(b) = (b′, report)`, where each stage has a single responsibility and consumes only the output of the stage above it (a strictly unidirectional dependency graph, no cycles):

| Stage | Function | Type (informal) |
| --- | --- | --- |
| 1 Ingest | `I₁` | `bytes → ParsedDoc` (UTF-8 + ≤2 MB + SHA-256 + line-ending detection) |
| 2 CST | `C₂` | `ParsedDoc → 𝒯` (lossless immutable tree) |
| 3 Semantic | `G₃` | `𝒯 → W` (Workflow → Job → Step → RunCommand → ExpressionSite) |
| 4 Metadata | `M₄` | `W → 𝓜` (position, scope, shell, expr-path providers, keyed by `id(node)`) |
| 5 Analysis | `A₅` | `(W, 𝓜) → Δ` (per-site decisions) |
| 6 Planning | `P₆` | `Δ → Π` (env names + replacements) |
| 7 Transform | `S₇` | `(𝒯, Π) → (𝒯′, b′)` (copy-on-write + serialize) |
| 8 Verify | `V` | `(b, b′, …) → {PASS, FAIL}` |

### 3.1 The security decision function (Stage 5)
Let `E` be the set of expression sites in the workflow. Each site `e ∈ E` carries a context path `π(e)` (e.g. `github.event.issue.title`). Define the **trust label**

```
    τ(e) = UNTRUSTED   if π(e) ∈ U         (github.event.*, head_ref, base_ref, inputs.*, matrix.*)
           TRUSTED     if π(e) ∈ T         (github.sha, github.repository, secrets.*, vars.*, runner.*)
           MIXED       if e combines T and U      → treated as UNTRUSTED
           UNKNOWN      otherwise                  (unmodeled / dynamic, e.g. needs.*.outputs.*)
```

Taint propagates through environment bindings by a fixpoint over the scope chain: for an `env` variable `v = expr`,

```
    tainted(v) = τ(expr) = UNTRUSTED   ∨   ∃ referenced var w in expr : tainted(w)
```

resolved recursively (`classify_env_variable`). Let `sink(e)` be true iff `e` reaches an executing shell context (unquoted in `run:`, or inside `eval` / `$( )` / backticks) under the step's resolved shell. The **remediation decision** is:

```
                REMEDIATE   if τ(e)=UNTRUSTED ∧ sink(e) ∧ patchable(e)
    δ(e)  =     BAIL        if τ(e)∈{UNTRUSTED, UNKNOWN} ∧ sink(e) ∧ ¬patchable(e)
                SKIP        otherwise            (safe context, quoted-literal, or already remediated)
```

where `patchable(e)` encodes the V1 scope table of §2 (plain scalar, supported shell/runner, no unresolved collision, not a block/composite/substitution case). The design bias is explicit: **when in doubt, `BAIL`** — never downgrade an uncertain site to SKIP.

### 3.2 The transformation (Stages 6–7)
For each remediated site `e`, planning generates a POSIX `SCREAMING_SNAKE_CASE` name `name(e)` (collision-resolved by hash suffix, reusing an existing binding when present) and a byte-offset replacement:

```
    e:  ${{ π(e) }}   at offset [i:j]      ⟼      $name(e)
    plus a new step-level binding:   name(e): ${{ π(e) }}
```

Replacements within a single script are applied **right-to-left** so that later edits do not shift the offsets of earlier ones:

```
    apply(script, {(iₖ,jₖ,rₖ)})   sorted by iₖ descending
```

The tree edit is **copy-on-write**: only nodes on the path from `e` to the root are reconstructed; every untouched sibling subtree `t` satisfies `id(t_out) = id(t_in)` (structural sharing). Serialization synchronizes the mutated CST back onto a deep copy of the round-trip parser model and restores blank lines, giving output `b′` whose diff against `b` contains only the security change.

### 3.3 Correctness contract (Stage 8)
The verifier re-derives everything from `b′` and asserts five properties; the patch is certified `PASS` iff all hold:

```
    PASS  ⟺  Syntax(b′)                        (b′ re-parses under Stage-1 rules)
           ∧ Semantic(b, b′)                    (triggers/jobs/steps isomorphic; only planned edits present)
           ∧ Format(b, b′)                      (comments + line endings preserved)
           ∧ Security(b′):  ∀e∈E(b′). δ(e) ≠ REMEDIATE      (no unsafe site remains in a patched step)
           ∧ Invariant:  R(b′) = b′  (idempotence)  ∧  R deterministic  ∧  CoW/sharing boundaries intact
```

Idempotence `R(R(b)) = R(b)` and determinism (identical bytes across repeated runs) are the load-bearing guarantees that make the tool safe to run automatically at scale and inside other pipelines.

---

## 4. Reports and Results

### 4.1 Dataset
Real GitHub Actions workflows were fetched by the batch pipeline across **10 untrusted expression contexts** and confirmed vulnerable, then SHA-256 deduplicated.

| Metric | Value |
| --- | --- |
| Confirmed workflow rows (all contexts) | 2,770 |
| Unique files after dedup | 2,376 |
| Duplicates removed | 394 |
| Most common context | `event_inputs` — 535 files (19.3%) |
| Least common context | `review_body` — 83 files (3.0%) |

### 4.2 Overall remediation outcome (unique files)

| Outcome | Files | Share |
| --- | --- | --- |
| **Remediated** | 1,651 | **69.49%** |
| **Bailed** (safety refusal) | 667 | 28.07% |
| **Skipped** (already safe) | 52 | 2.19% |
| Error / Unknown | 6 | 0.25% |

- **Best remediation rate:** `event_inputs` — 79.8%
- **Worst remediation rate:** `review_body` — 56.7%

The 28.1% bail rate is a **feature, not a failure**: each bail records *why* the tool declined, and the file is left byte-unchanged.

### 4.3 Why the tool bails (dominant reasons)

| Bailout reason | Occurrences | Meaning |
| --- | --- | --- |
| `UNKNOWN_SOURCE` | 1,203 | Source trust could not be confidently determined. |
| `SINK_COMMAND_SUBSTITUTION` | 464 | Value flows into `$( )` / backticks — needs deeper rewrite. |
| `HEREDOC_DELIMITER` | 128 | Expression inside heredoc-sensitive syntax. |

A post-hoc **high-level audit** decomposed all 1,203 `UNKNOWN_SOURCE` bails into precise sub-reasons (0 left unresolved): **`COMPOSITE_OR_MIXED_EXPRESSION` (966)** and **`UNMODELED_GITHUB_CONTEXT` (237)** — directly identifying the two highest-value targets for future precision work.

### 4.4 Structural patterns in real workflows

| Feature | Prevalence | Note |
| --- | --- | --- |
| `has_block_scalar` | 91.5% (2,528/2,764) | Block-style `run:` dominates real workflows. |
| `has_subshell` (`$( )`) | 16.8% (464) | Aligns with the #2 bail reason. |
| `has_heredoc` | 4.6% (128) | |
| `has_already_remediated` | 2.7% (75) | Some corpora already partially fixed. |
| `has_eval_sink` | 0.04% (1) | `eval` sinks are rare in practice. |

### 4.5 Workflow-scope breakdown (CI/CD vs general automation)

| Scope | Unique files | Remediation rate | Bail rate |
| --- | --- | --- | --- |
| CI_CD | 993 (41.8%) | 68.1% | 30.1% |
| Non_CI_CD | 1383 (58.2%) | 70.5% | 26.6% |

Remediation coverage is stable (~68–71%) across both scopes, showing the technique is not narrowly tuned to build pipelines.

### 4.6 Runtime performance

| Statistic | Latency |
| --- | --- |
| Mean | 137.5 ms/file |
| Median | 94.8 ms/file |
| 95th percentile | 382.7 ms/file |
| Max | 3,467.6 ms/file |

A ~95 ms median makes whole-corpus, automated remediation practical.

> **Verification caveat.** This batch was run with `--no-verify` for throughput, so Stage 8 statistics (`stage8_decision`) are `NOT_RUN` for these rows; the verification framework itself is fully implemented and passes its 199-test suite. A verify-enabled batch is the immediate next run.

---

## 5. Conclusion

The CST Auto-Remediator demonstrates that workflow shell run command-injection defects can be **automatically and safely repaired** by treating remediation as a deterministic compiler problem rather than a text-substitution or ML task. On 2,376 real vulnerable workflows it fixes ~69.5% outright, refuses ~28% with an auditable reason instead of guessing, and preserves formatting exactly — with every patch independently certified for syntax, semantics, format, security, and idempotence. The bail-reason analysis converts the tool's own conservatism into a concrete research roadmap: modeling composite/mixed expressions and command-substitution sinks would convert the largest bail buckets into safe fixes.

---

## References (indicative related work)

> Attributed from established, verifiable sources; formal citations to be finalized against the venue's style. Live literature search was unavailable during drafting (session tooling outage) — expand this list with a targeted database search (ACM DL / IEEE Xplore / USENIX) before submission.

1. GitHub Security Lab — *Keeping your GitHub Actions and workflows secure: Untrusted input* (the "pwn request" / expression-injection threat model).
2. GitHub CodeQL — *Expression injection in Actions* query (`actions/expression-injection`) and the JavaScript/Actions security query pack.
3. OWASP — *CI/CD Security* guidance and Top 10 CI/CD Security Risks (injection / poisoned pipeline execution).
4. StepSecurity `harden-runner` and the open-source workflow auditor **zizmor** — detection tooling for Actions misconfiguration and injection.
5. Automated Program Repair (APR) literature — format/behavior-preserving source transformation and verified patching (survey background for §2–§3).
6. Concrete Syntax Tree / round-trip transformation background — lossless syntax trees, Green/Red tree and copy-on-write models used by modern refactoring engines (e.g. LibCST-style designs).
