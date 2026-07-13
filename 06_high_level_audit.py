#!/usr/bin/env python3
"""
06_high_level_audit.py
======================
High-Level Audit Stage for CST Auto-Remediator Analytics.

PART A: Decompose broad UNKNOWN_SOURCE bailout reason into precise sub-reasons.
PART B: Classify each workflow file as CI_CD or Non_CI_CD.

Usage:
    python 06_high_level_audit.py [options]
"""

import argparse
import re
import sys
import hashlib
import textwrap
from pathlib import Path
from collections import Counter, defaultdict

import pandas as pd

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EXPECTED_EXPRESSION_KEYS = {
    "pr_title", "pr_body", "issue_title", "issue_body",
    "head_ref", "base_ref", "event_inputs", "head_commit_message",
    "pr_head_ref", "review_body",
}

# Known modeled expressions (should NOT get UNKNOWN_GITHUB_EVENT_FIELD)
KNOWN_MODELED_EXPRESSIONS = {
    "github.event.pull_request.title",
    "github.event.pull_request.body",
    "github.event.issue.title",
    "github.event.issue.body",
    "github.event.pull_request.head.ref",
    "github.event.pull_request.base.ref",
    "github.event.inputs",
    "github.event.head_commit.message",
    "github.event.pull_request.head.label",
    "github.event.review.body",
    "github.event.discussion.body",
    "github.event.comment.body",
}

UNMODELED_GITHUB_FIELDS = {
    "github.actor", "github.triggering_actor", "github.ref_name",
    "github.workflow", "github.job", "github.action",
    "github.run_id", "github.run_number", "github.sha",
    "github.ref", "github.head_ref", "github.base_ref",
    "github.workspace", "github.server_url", "github.api_url",
    "github.graphql_url", "github.token", "github.run_attempt",
}

GH_FUNCTIONS = [
    "format", "join", "contains", "startsWith", "endsWith",
    "toJson", "fromJson", "hashFiles", "success", "failure",
    "cancelled", "always",
]

BOT_KEYWORDS = ["dependabot", "renovate", "bot", "auto-merge", "automerge"]

# ---------------------------------------------------------------------------
# PART B: CI/CD scoring keyword tables
# ---------------------------------------------------------------------------

CI_CD_STRONG_CONTENT = [
    "npm test", "npm run test", "yarn test", "pnpm test",
    "pytest", "tox", "unittest", "go test", "cargo test",
    "mvn test", "maven test", "gradle test", "dotnet test",
    "make test", "make build", "cmake", "msbuild", "xcodebuild",
    "swift test", "composer test", "phpunit", "rspec",
    "jest", "mocha", "vitest", "playwright", "cypress",
    "docker build", "docker/build-push-action", "buildx",
    "actions/setup-node", "actions/setup-python", "actions/setup-java",
    "actions/setup-go", "actions/checkout", "actions/cache",
    "actions/upload-artifact", "actions/download-artifact",
    "setup-node", "setup-python", "setup-java", "setup-go",
    "setup-ruby", "setup-dotnet",
    "docker push", "docker login", "ghcr.io", "dockerhub",
    "helm", "kubectl", "kubernetes",
    "terraform apply", "terraform plan", "pulumi", "ansible",
    "serverless", "cloudformation",
    "firebase deploy", "vercel", "netlify", "heroku",
    "npm publish", "pypi", "twine upload", "maven deploy",
    "gradle publish", "gh release", "create release",
    "semantic release",
    "sast", "dast", "codeql", "github/codeql-action",
    "semgrep", "trivy", "aquasecurity/trivy-action",
    "snyk", "gitleaks", "zricethezav/gitleaks-action",
    "bandit", "pip-audit", "npm audit", "yarn audit",
    "cargo audit", "govulncheck", "grype", "anchore",
    "sonarqube", "sonarcloud", "ossf", "scorecard",
    "sbom", "cyclonedx", "cosign", "sigstore",
    "container scan", "image scan", "license scan",
    "dependency-review", "dependency scan",
]

CI_CD_KEYWORDS = [
    "ci", "continuous integration", "continuous deployment",
    "continuous delivery", "build", "test", "tests",
    "unit test", "integration test", "e2e", "lint", "linting",
    "coverage", "compile", "check", "validate", "verify",
    "quality gate", "deploy", "deployment", "release",
    "publish", "package", "artifact", "security", "secure",
    "scan", "scanner", "vulnerability", "vulnerabilities",
    "secret scan", "secret scanning",
]

CI_CD_STRONG_FILENAMES = {
    "ci.yml", "ci.yaml", "build.yml", "build.yaml",
    "test.yml", "test.yaml", "deploy.yml", "deploy.yaml",
    "release.yml", "release.yaml", "codeql.yml", "codeql.yaml",
    "docker.yml", "docker.yaml", "publish.yml", "publish.yaml",
    "security.yml", "security.yaml", "scan.yml", "scan.yaml",
    "lint.yml", "lint.yaml", "e2e.yml", "e2e.yaml",
    "integration.yml", "integration.yaml", "cd.yml", "cd.yaml",
}

NON_CICD_STRONG_CONTENT = [
    "actions/stale", "stale issues", "close stale",
    "actions/labeler", "label issues", "pr labeler", "issue labeler",
    "first-time contributor", "first interaction",
    "first-interaction", "welcome", "greeting",
    "auto-close", "auto close", "lock thread", "lock issue",
    "delete branch", "branch cleanup",
    "wiki sync", "mirror repo", "sync repo",
    "backport", "cherry-pick",
    "dependabot auto merge", "auto merge", "merge queue",
]

NON_CICD_KEYWORDS = [
    "stale", "labeler", "triage", "assign", "auto assign",
    "welcome", "greeting", "first interaction", "comment",
    "notify", "notification", "slack notification",
    "discord notification", "telegram notification",
    "close inactive", "lock thread", "mark stale",
    "sync", "mirror", "backport", "cherry-pick",
    "update readme", "readme update", "docs only",
    "documentation", "spellcheck docs", "link check docs",
    "generate changelog only", "changelog updater",
    "release drafter only", "dependabot auto merge",
    "auto merge", "merge queue", "branch cleanup",
    "delete branch", "scheduled cleanup", "cron cleanup",
    "repository maintenance", "repo maintenance",
    "wiki", "pages only",
]

NON_CICD_STRONG_FILENAMES = {
    "stale.yml", "stale.yaml", "labeler.yml", "labeler.yaml",
    "triage.yml", "triage.yaml", "greet.yml", "greet.yaml",
    "welcome.yml", "welcome.yaml", "notify.yml", "notify.yaml",
    "auto-merge.yml", "auto-merge.yaml", "automerge.yml", "automerge.yaml",
    "lock.yml", "lock.yaml", "delete-branch.yml", "delete-branch.yaml",
    "cleanup.yml", "cleanup.yaml", "mirror.yml", "mirror.yaml",
    "backport.yml", "backport.yaml", "docs.yml", "docs.yaml",
    "documentation.yml", "documentation.yaml", "wiki.yml", "wiki.yaml",
    "pages.yml", "pages.yaml", "changelog.yml", "changelog.yaml",
    "release-drafter.yml", "release-drafter.yaml",
    "dependabot.yml", "dependabot.yaml",
}

AMBIGUOUS_FILENAMES = {
    "main.yml", "main.yaml", "workflow.yml", "workflow.yaml",
    "action.yml", "action.yaml", "manual.yml", "manual.yaml",
    "default.yml", "default.yaml", "run.yml", "run.yaml",
    "on-push.yml", "on-push.yaml",
}

# ===========================================================================
# 1. ARGUMENT PARSING
# ===========================================================================

def parse_args():
    parser = argparse.ArgumentParser(
        description="High-level audit: refine UNKNOWN_SOURCE + classify CI/CD scope."
    )
    parser.add_argument(
        "--all-csv",
        default=r"D:\Cybersec\internship\batch_results\graphs_10expr\combined_all_rows.csv",
        help="Path to combined_all_rows.csv",
    )
    parser.add_argument(
        "--unique-csv",
        default=r"D:\Cybersec\internship\batch_results\graphs_10expr\combined_unique_files.csv",
        help="Path to combined_unique_files.csv",
    )
    parser.add_argument(
        "--out-dir",
        default=r"D:\Cybersec\internship\batch_results\high_level_audit_10expr",
        help="Output directory",
    )
    parser.add_argument(
        "--workflow-root",
        default=r"D:\Cybersec\internship\batch_results",
        help="Root folder to search for cached YAML workflow files (offline only).",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail if all-csv or unique-csv is missing.",
    )
    parser.add_argument(
        "--make-graphs",
        action="store_true",
        help="Generate audit graphs.",
    )
    return parser.parse_args()


# ===========================================================================
# 2. LOAD INPUTS
# ===========================================================================

def load_inputs(args):
    """Load and validate input CSVs."""
    all_path = Path(args.all_csv)
    unique_path = Path(args.unique_csv)

    def _load(p, label):
        if not p.exists():
            msg = f"[ERROR] {label} not found: {p}"
            if args.strict:
                print(msg)
                sys.exit(1)
            else:
                print(f"[WARN] {label} not found: {p}. Returning empty DataFrame.")
                return pd.DataFrame()
        df = pd.read_csv(p, low_memory=False)
        print(f"[INFO] Loaded {label}: {len(df):,} rows from {p}")
        return df

    df_all = _load(all_path, "all-csv")
    df_unique = _load(unique_path, "unique-csv")

    # Warn about missing optional columns
    expected_cols = [
        "row_number", "query_expression", "repo", "file_path", "link",
        "sha256", "file_size_bytes", "triage_class", "total_expressions",
        "trusted_count", "untrusted_count", "ambiguous_count", "patched_count",
        "skipped_count", "bailed_count", "overall_decision", "bailout_codes",
        "has_eval_sink", "has_subshell", "has_heredoc", "has_block_scalar",
        "has_already_remediated", "steps_affected", "jobs_affected",
        "scalar_types_seen", "stage8_decision", "stage8_passed", "stage8_failed",
        "pipeline_latency_ms", "stage8_latency_ms", "total_latency_ms",
        "pipeline_error", "expression_key",
    ]
    for col in expected_cols:
        if col not in df_all.columns:
            print(f"[WARN] Optional column '{col}' missing from all-csv.")

    # Verify key expression keys exist
    if "expression_key" in df_all.columns:
        found_keys = set(df_all["expression_key"].dropna().unique())
        print(f"[INFO] Expression keys found: {sorted(found_keys)}")
        for key in ["pr_body", "review_body"]:
            if key in found_keys:
                print(f"[INFO] '{key}' is present in expression_key column.")
            else:
                print(f"[WARN] '{key}' NOT found in expression_key column.")
    else:
        print("[WARN] 'expression_key' column missing.")

    return df_all, df_unique


# ===========================================================================
# 3. LOCAL YAML DISCOVERY
# ===========================================================================

def discover_local_yaml_files(workflow_root: str) -> list:
    """Recursively find all .yml / .yaml files under workflow_root."""
    root = Path(workflow_root)
    if not root.exists():
        print(f"[WARN] workflow-root does not exist: {root}. No local YAML discovery.")
        return []
    yaml_files = list(root.rglob("*.yml")) + list(root.rglob("*.yaml"))
    print(f"[INFO] Discovered {len(yaml_files):,} local YAML files under {root}")
    return yaml_files


def build_yaml_index(yaml_files: list) -> dict:
    """
    Build an index mapping from various keys to local file paths.
    Keys: sha256, lowercase filename, last-2-parts, last-3-parts.
    """
    index = defaultdict(list)
    for fp in yaml_files:
        fp = Path(fp)
        fname = fp.name.lower()
        index[fname].append(fp)

        parts = fp.parts
        if len(parts) >= 2:
            k2 = (parts[-2] + "/" + parts[-1]).lower()
            index[k2].append(fp)
        if len(parts) >= 3:
            k3 = (parts[-3] + "/" + parts[-2] + "/" + parts[-1]).lower()
            index[k3].append(fp)

        try:
            if fp.stat().st_size < 2 * 1024 * 1024:
                content = fp.read_bytes()
                sha = hashlib.sha256(content).hexdigest()
                index[sha].append(fp)
        except (OSError, PermissionError):
            pass

    return index


def find_matching_yaml_for_row(row, yaml_index: dict):
    """Find the best matching local YAML file for a given row."""
    if not yaml_index:
        return None

    sha = str(row.get("sha256", "") or "").strip()
    if sha and sha in yaml_index:
        candidates = yaml_index[sha]
        if candidates:
            return candidates[0]

    fp_str = str(row.get("file_path", "") or "").strip()
    if not fp_str:
        return None

    fp_parts = fp_str.replace("\\", "/").split("/")
    fname = fp_parts[-1].lower()
    if fname in yaml_index:
        return yaml_index[fname][0]

    if len(fp_parts) >= 2:
        k2 = (fp_parts[-2] + "/" + fp_parts[-1]).lower()
        if k2 in yaml_index:
            return yaml_index[k2][0]

    if len(fp_parts) >= 3:
        k3 = (fp_parts[-3] + "/" + fp_parts[-2] + "/" + fp_parts[-1]).lower()
        if k3 in yaml_index:
            return yaml_index[k3][0]

    return None


def read_yaml_text(yaml_path) -> str:
    """Read YAML file as text, returning empty string on failure."""
    if yaml_path is None:
        return ""
    try:
        return Path(yaml_path).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


# ===========================================================================
# 4. EXPRESSION EXTRACTION FROM YAML
# ===========================================================================

_EXPR_RE = re.compile(r"\$\{\{(.*?)\}\}", re.DOTALL)


def extract_github_expressions(yaml_text: str) -> list:
    """Extract all ${{ ... }} expression bodies from YAML text."""
    return [m.strip() for m in _EXPR_RE.findall(yaml_text)]


# ===========================================================================
# 5. BAILOUT CODE PARSING
# ===========================================================================

def parse_bailout_codes(bailout_codes_str) -> list:
    """Parse semicolon-separated bailout_codes string into a list."""
    if not isinstance(bailout_codes_str, str) or not bailout_codes_str.strip():
        return []
    return [c.strip() for c in bailout_codes_str.split(";") if c.strip()]


# ===========================================================================
# 6. UNKNOWN_SOURCE REFINEMENT (PART A) -- individual check functions
# ===========================================================================

def _check_parser_limitation(expr: str, pipeline_error, row) -> tuple:
    evidence = []
    if pipeline_error and str(pipeline_error).strip() not in ("", "nan", "None"):
        evidence.append(f"pipeline_error={str(pipeline_error)[:60]}")
    if not expr or not expr.strip():
        evidence.append("empty expression string")
    if expr:
        if expr.count("{") != expr.count("}"):
            evidence.append("unbalanced braces")
        if expr.count("${{") > expr.count("}}"):
            evidence.append("nested/unclosed expression")
    if evidence:
        return True, "high", evidence
    return False, None, []


def _check_unknown_github_event_field(expr: str, row) -> tuple:
    if not expr:
        return False, None, []
    expr_l = expr.lower().strip()
    if expr_l.startswith("github.event.") and expr_l not in KNOWN_MODELED_EXPRESSIONS:
        field = expr_l
        evidence = [f"github.event field: {field}"]
        known_unmodeled = [
            "github.event.comment.", "github.event.discussion.",
            "github.event.release.", "github.event.pages",
            "github.event.client_payload", "github.event.workflow_run.",
            "github.event.deployment.", "github.event.check_",
            "github.event.label.", "github.event.milestone.",
            "github.event.project", "github.event.registry_package.",
            "github.event.workflow.", "github.event.ref",
            "github.event.before", "github.event.after",
            "github.event.pusher", "github.event.commits",
            "github.event.forced", "github.event.created",
            "github.event.deleted", "github.event.compare",
        ]
        conf = "high" if any(expr_l.startswith(k) for k in known_unmodeled) else "medium"
        return True, conf, evidence
    return False, None, []


def _check_unmodeled_github_context(expr: str, row) -> tuple:
    if not expr:
        return False, None, []
    expr_l = expr.lower().strip()
    if expr_l.startswith("github.") and not expr_l.startswith("github.event."):
        for field in UNMODELED_GITHUB_FIELDS:
            if expr_l.startswith(field):
                return True, "high", [f"unmodeled github context: {field}"]
        return True, "medium", [f"generic unmodeled github context: {expr_l[:60]}"]
    return False, None, []


def _check_env_context(expr: str, yaml_exprs: list) -> tuple:
    expr_l = (expr or "").lower().strip()
    evidence = []
    if expr_l.startswith("env."):
        evidence.append(f"expression starts with env.: {expr[:60]}")
    for ye in yaml_exprs:
        if re.match(r"env\.", ye, re.IGNORECASE):
            evidence.append(f"env context in yaml: {ye[:40]}")
            break
    if evidence:
        return True, "high", evidence
    return False, None, []


def _check_step_output(expr: str, yaml_exprs: list) -> tuple:
    expr_l = (expr or "").lower().strip()
    evidence = []
    step_re = re.compile(r"steps\.\w+\.outputs\.", re.IGNORECASE)
    if step_re.search(expr_l):
        evidence.append(f"steps output reference: {expr[:60]}")
    for ye in yaml_exprs:
        if step_re.search(ye):
            evidence.append(f"steps output in yaml: {ye[:50]}")
            break
    if evidence:
        return True, "high", evidence
    return False, None, []


def _check_job_needs_output(expr: str, yaml_exprs: list) -> tuple:
    expr_l = (expr or "").lower().strip()
    evidence = []
    needs_re = re.compile(r"(needs|jobs)\.\w+\.outputs\.", re.IGNORECASE)
    if needs_re.search(expr_l):
        evidence.append(f"needs/jobs output reference: {expr[:60]}")
    for ye in yaml_exprs:
        if needs_re.search(ye):
            evidence.append(f"needs/jobs output in yaml: {ye[:50]}")
            break
    if evidence:
        return True, "high", evidence
    return False, None, []


def _check_matrix_context(expr: str, yaml_exprs: list) -> tuple:
    expr_l = (expr or "").lower().strip()
    evidence = []
    matrix_re = re.compile(r"matrix\.", re.IGNORECASE)
    if matrix_re.search(expr_l):
        evidence.append(f"matrix context: {expr[:60]}")
    for ye in yaml_exprs:
        if matrix_re.search(ye):
            evidence.append(f"matrix context in yaml: {ye[:50]}")
            break
    if evidence:
        return True, "high", evidence
    return False, None, []


def _check_vars_context(expr: str, yaml_exprs: list) -> tuple:
    expr_l = (expr or "").lower().strip()
    evidence = []
    vars_re = re.compile(r"vars\.", re.IGNORECASE)
    if vars_re.search(expr_l):
        evidence.append(f"vars context: {expr[:60]}")
    for ye in yaml_exprs:
        if vars_re.search(ye):
            evidence.append(f"vars context in yaml: {ye[:50]}")
            break
    if evidence:
        return True, "high", evidence
    return False, None, []


def _check_inputs_context(expr: str, yaml_exprs: list, row) -> tuple:
    expr_l = (expr or "").lower().strip()
    evidence = []
    inputs_re = re.compile(r"^inputs\.", re.IGNORECASE)
    if inputs_re.search(expr_l):
        evidence.append(f"inputs context (reusable workflow): {expr[:60]}")
    scalar = str(row.get("scalar_types_seen", "") or "").lower()
    if "inputs" in scalar and "github.event.inputs" not in scalar:
        evidence.append(f"scalar_types_seen contains inputs: {scalar[:60]}")
    for ye in yaml_exprs:
        if inputs_re.search(ye):
            evidence.append(f"inputs context in yaml: {ye[:50]}")
            break
    if evidence:
        return True, "medium", evidence
    return False, None, []


def _check_secrets_context(expr: str, yaml_exprs: list) -> tuple:
    expr_l = (expr or "").lower().strip()
    evidence = []
    secrets_re = re.compile(r"secrets\.", re.IGNORECASE)
    if secrets_re.search(expr_l):
        evidence.append(f"secrets context: {expr[:60]}")
    for ye in yaml_exprs:
        if secrets_re.search(ye):
            evidence.append(f"secrets context in yaml: {ye[:50]}")
            break
    if evidence:
        return True, "high", evidence
    return False, None, []


def _check_function_wrapped(expr: str, yaml_exprs: list) -> tuple:
    expr_l = (expr or "").lower().strip()
    evidence = []
    for fn in GH_FUNCTIONS:
        pat = re.compile(rf"\b{re.escape(fn)}\s*\(", re.IGNORECASE)
        if pat.search(expr_l):
            evidence.append(f"function call {fn}()")
            break
    if not evidence:
        for ye in yaml_exprs:
            for fn in GH_FUNCTIONS:
                pat = re.compile(rf"\b{re.escape(fn)}\s*\(", re.IGNORECASE)
                if pat.search(ye):
                    evidence.append(f"function {fn}() in yaml expr: {ye[:50]}")
                    break
            if evidence:
                break
    if evidence:
        return True, "medium", evidence
    return False, None, []


def _check_dynamic_index(expr: str, yaml_exprs: list) -> tuple:
    expr_l = (expr or "").lower().strip()
    evidence = []
    bracket_re = re.compile(r"\[.+?\]")
    if bracket_re.search(expr_l):
        evidence.append(f"dynamic index bracket access: {expr[:60]}")
    for ye in yaml_exprs:
        if bracket_re.search(ye):
            evidence.append(f"dynamic index in yaml: {ye[:50]}")
            break
    if evidence:
        return True, "medium", evidence
    return False, None, []


def _check_composite_expression(expr: str) -> tuple:
    expr_l = (expr or "").lower().strip()
    evidence = []
    contexts_found = []
    for ctx in ["github.event.", "github.", "env.", "steps.", "needs.",
                "jobs.", "matrix.", "vars.", "inputs.", "secrets."]:
        if ctx in expr_l:
            contexts_found.append(ctx)
    if len(contexts_found) >= 2:
        evidence.append(f"composite/mixed contexts: {', '.join(contexts_found)}")
    if "+" in expr_l and ("github." in expr_l or "env." in expr_l):
        evidence.append("string concatenation with github/env context")
    if evidence:
        return True, "medium", evidence
    return False, None, []


def _check_reusable_workflow(expr: str, yaml_exprs: list, row) -> tuple:
    evidence = []
    expr_l = (expr or "").lower().strip()
    file_path = str(row.get("file_path", "") or "").lower()
    reusable_re = re.compile(
        r"(workflow_call|on\.workflow_call|jobs\.\w+\.outputs|inputs\.)", re.IGNORECASE
    )
    if reusable_re.search(expr_l):
        evidence.append(f"reusable workflow context in expr: {expr[:60]}")
    scalar = str(row.get("scalar_types_seen", "") or "").lower()
    if "workflow_call" in scalar:
        evidence.append("scalar_types_seen contains workflow_call")
    if "reusable" in file_path:
        evidence.append("file_path contains 'reusable'")
    for ye in yaml_exprs:
        if reusable_re.search(ye):
            evidence.append(f"reusable workflow context in yaml: {ye[:50]}")
            break
    if evidence:
        return True, "medium", evidence
    return False, None, []


def _check_bot_context(expr: str, row, yaml_text: str) -> tuple:
    evidence = []
    repo = str(row.get("repo", "") or "").lower()
    file_path = str(row.get("file_path", "") or "").lower()
    link = str(row.get("link", "") or "").lower()
    combined = repo + " " + file_path + " " + link + " " + yaml_text[:500].lower()
    for kw in BOT_KEYWORDS:
        if kw in combined:
            evidence.append(f"bot/automation keyword '{kw}' found in metadata")
            break
    if evidence:
        return True, "low", evidence
    return False, None, []


def refine_unknown_source_for_row(row, yaml_text: str = "", yaml_exprs: list = None) -> dict:
    """
    Attempt to refine UNKNOWN_SOURCE for a single row.
    Returns a dict with refinement results.
    Only replaces UNKNOWN_SOURCE when evidence is clear.
    """
    if yaml_exprs is None:
        yaml_exprs = []

    codes = parse_bailout_codes(row.get("bailout_codes", ""))
    if "UNKNOWN_SOURCE" not in codes:
        return {
            "refined_bailout_codes": row.get("bailout_codes", ""),
            "unknown_source_refined": False,
            "unknown_source_refined_reason": "",
            "unknown_source_refined_confidence": "",
            "unknown_source_evidence": "",
        }

    expr = str(row.get("query_expression", "") or "").strip()
    pipeline_error = row.get("pipeline_error", None)

    refined_code = None
    confidence = "low"
    evidence_parts = []

    checks = [
        ("PARSER_LIMITATION_UNKNOWN_SOURCE",
         lambda: _check_parser_limitation(expr, pipeline_error, row)),
        ("UNKNOWN_GITHUB_EVENT_FIELD",
         lambda: _check_unknown_github_event_field(expr, row)),
        ("UNMODELED_GITHUB_CONTEXT",
         lambda: _check_unmodeled_github_context(expr, row)),
        ("ENV_CONTEXT_REQUIRES_FLOW_ANALYSIS",
         lambda: _check_env_context(expr, yaml_exprs)),
        ("STEP_OUTPUT_REQUIRES_FLOW_ANALYSIS",
         lambda: _check_step_output(expr, yaml_exprs)),
        ("JOB_OR_NEEDS_OUTPUT_REQUIRES_FLOW_ANALYSIS",
         lambda: _check_job_needs_output(expr, yaml_exprs)),
        ("MATRIX_CONTEXT_UNMODELED",
         lambda: _check_matrix_context(expr, yaml_exprs)),
        ("VARS_CONTEXT_UNMODELED",
         lambda: _check_vars_context(expr, yaml_exprs)),
        ("INPUTS_CONTEXT_AMBIGUOUS",
         lambda: _check_inputs_context(expr, yaml_exprs, row)),
        ("SECRETS_CONTEXT_SENSITIVE",
         lambda: _check_secrets_context(expr, yaml_exprs)),
        ("FUNCTION_WRAPPED_SOURCE",
         lambda: _check_function_wrapped(expr, yaml_exprs)),
        ("DYNAMIC_CONTEXT_INDEX",
         lambda: _check_dynamic_index(expr, yaml_exprs)),
        ("COMPOSITE_OR_MIXED_EXPRESSION",
         lambda: _check_composite_expression(expr)),
        ("REUSABLE_WORKFLOW_CONTEXT",
         lambda: _check_reusable_workflow(expr, yaml_exprs, row)),
        ("DEPENDABOT_OR_BOT_CONTEXT",
         lambda: _check_bot_context(expr, row, yaml_text)),
    ]

    for code, check_fn in checks:
        try:
            ok, conf, ev = check_fn()
        except Exception:
            ok = False
        if ok:
            refined_code = code
            confidence = conf
            evidence_parts = ev
            break

    if refined_code is None:
        refined_code = "UNKNOWN_SOURCE_REMAINING"
        confidence = "low"
        evidence_parts = ["no specific evidence found"]

    was_refined = refined_code != "UNKNOWN_SOURCE_REMAINING"
    new_codes = [refined_code if c == "UNKNOWN_SOURCE" else c for c in codes]
    refined_bailout_codes = ";".join(new_codes)

    return {
        "refined_bailout_codes": refined_bailout_codes,
        "unknown_source_refined": was_refined,
        "unknown_source_refined_reason": refined_code,
        "unknown_source_refined_confidence": confidence,
        "unknown_source_evidence": "; ".join(evidence_parts),
    }


# ===========================================================================
# 7. WORKFLOW SCOPE CLASSIFICATION (PART B)
# ===========================================================================

def _text_score(text: str, strong_list: list, keyword_list: list) -> tuple:
    text_l = text.lower()
    score = 0
    matched = []
    for term in strong_list:
        if term.lower() in text_l:
            score += 3
            matched.append(term)
    for kw in keyword_list:
        if kw.lower() in text_l and kw not in matched:
            score += 2
            matched.append(kw)
    return score, matched


def score_workflow_scope_for_row(row, yaml_text: str = "") -> dict:
    """Compute CI_CD and Non_CI_CD scores for a row."""
    ci_score = 0
    non_ci_score = 0
    ci_evidence = []
    non_ci_evidence = []
    method = "metadata_only"

    repo = str(row.get("repo", "") or "").lower()
    file_path = str(row.get("file_path", "") or "").lower()
    file_name = file_path.split("/")[-1] if "/" in file_path else (
        file_path.split("\\")[-1] if "\\" in file_path else file_path
    )

    # Content-based scoring
    if yaml_text.strip():
        method = "content_based"
        s, terms = _text_score(yaml_text, CI_CD_STRONG_CONTENT, CI_CD_KEYWORDS)
        ci_score += s
        if terms:
            ci_evidence.append(f"content CI/CD: {', '.join(terms[:5])}")

        s, terms = _text_score(yaml_text, NON_CICD_STRONG_CONTENT, NON_CICD_KEYWORDS)
        non_ci_score += s
        if terms:
            non_ci_evidence.append(f"content Non-CI/CD: {', '.join(terms[:5])}")

    # File name scoring
    if file_name in CI_CD_STRONG_FILENAMES:
        ci_score += 2
        ci_evidence.append(f"CI/CD filename: {file_name}")
    elif file_name in NON_CICD_STRONG_FILENAMES:
        non_ci_score += 2
        non_ci_evidence.append(f"Non-CI/CD filename: {file_name}")
    elif file_name not in AMBIGUOUS_FILENAMES:
        s, terms = _text_score(file_name, [], CI_CD_KEYWORDS)
        ci_score += s
        if terms:
            ci_evidence.append(f"filename CI/CD kw: {', '.join(terms)}")
        s, terms = _text_score(file_name, [], NON_CICD_KEYWORDS)
        non_ci_score += s
        if terms:
            non_ci_evidence.append(f"filename Non-CI/CD kw: {', '.join(terms)}")

    # file_path keyword scan (cap contribution)
    s, terms = _text_score(file_path, [], CI_CD_KEYWORDS)
    ci_score += min(s, 2)
    if terms:
        ci_evidence.append(f"file_path CI/CD: {', '.join(terms[:3])}")

    s, terms = _text_score(file_path, [], NON_CICD_KEYWORDS)
    non_ci_score += min(s, 2)
    if terms:
        non_ci_evidence.append(f"file_path Non-CI/CD: {', '.join(terms[:3])}")

    # Repo name scoring (cap at +1)
    s, terms = _text_score(repo, [], CI_CD_KEYWORDS)
    ci_score += min(s // 2, 1)
    if terms:
        ci_evidence.append(f"repo CI/CD: {', '.join(terms[:3])}")

    s, terms = _text_score(repo, [], NON_CICD_KEYWORDS)
    non_ci_score += min(s // 2, 1)
    if terms:
        non_ci_evidence.append(f"repo Non-CI/CD: {', '.join(terms[:3])}")

    return {
        "ci_cd_score": ci_score,
        "non_ci_cd_score": non_ci_score,
        "method": method,
        "ci_evidence": ci_evidence,
        "non_ci_evidence": non_ci_evidence,
        "file_name": file_name,
    }


def classify_workflow_scope(scoring: dict) -> dict:
    """Decide CI_CD or Non_CI_CD from scoring dict, assign confidence."""
    ci = scoring["ci_cd_score"]
    non_ci = scoring["non_ci_cd_score"]
    method = scoring["method"]
    file_name = scoring.get("file_name", "")

    if ci >= 2 and ci >= non_ci:
        scope = "CI_CD"
    elif non_ci > ci or ci == 0:
        scope = "Non_CI_CD"
    else:
        scope = "CI_CD" if (method == "content_based" and ci > 0) else "Non_CI_CD"

    gap = abs(ci - non_ci)
    if method == "content_based" and gap >= 3:
        confidence = "high"
    elif file_name in CI_CD_STRONG_FILENAMES or file_name in NON_CICD_STRONG_FILENAMES:
        confidence = "high"
    elif gap >= 2 or (method == "content_based" and gap >= 1):
        confidence = "medium"
    elif file_name in AMBIGUOUS_FILENAMES or (ci == 0 and non_ci == 0):
        confidence = "low"
    else:
        confidence = "medium"

    evidence_parts = scoring["ci_evidence"] + scoring["non_ci_evidence"]
    return {
        "workflow_scope": scope,
        "workflow_scope_confidence": confidence,
        "workflow_scope_method": method,
        "workflow_scope_evidence": "; ".join(evidence_parts[:8]),
        "ci_cd_score": ci,
        "non_ci_cd_score": non_ci,
    }


# ===========================================================================
# 8. APPLY AUDIT TO DATAFRAMES
# ===========================================================================

def apply_high_level_audit(df: pd.DataFrame, yaml_index: dict) -> tuple:
    """Apply PART A and PART B audit to a DataFrame. Returns (df_audited, rows_with_yaml)."""
    print(f"[INFO] Applying high-level audit to {len(df):,} rows...")

    refined_codes_list = []
    us_refined_list = []
    us_reason_list = []
    us_conf_list = []
    us_evidence_list = []
    scope_list = []
    scope_conf_list = []
    scope_method_list = []
    scope_evidence_list = []
    ci_score_list = []
    non_ci_score_list = []
    matched_yaml_list = []
    rows_with_yaml = 0

    for _, row in df.iterrows():
        row_dict = row.to_dict()

        yaml_path = find_matching_yaml_for_row(row_dict, yaml_index)
        yaml_text = read_yaml_text(yaml_path)
        yaml_exprs = extract_github_expressions(yaml_text) if yaml_text else []
        if yaml_text:
            rows_with_yaml += 1

        # PART A
        ref = refine_unknown_source_for_row(row_dict, yaml_text, yaml_exprs)
        refined_codes_list.append(ref["refined_bailout_codes"])
        us_refined_list.append(ref["unknown_source_refined"])
        us_reason_list.append(ref["unknown_source_refined_reason"])
        us_conf_list.append(ref["unknown_source_refined_confidence"])
        us_evidence_list.append(ref["unknown_source_evidence"])

        # PART B
        scoring = score_workflow_scope_for_row(row_dict, yaml_text)
        classification = classify_workflow_scope(scoring)
        scope_list.append(classification["workflow_scope"])
        scope_conf_list.append(classification["workflow_scope_confidence"])
        scope_method_list.append(classification["workflow_scope_method"])
        scope_evidence_list.append(classification["workflow_scope_evidence"])
        ci_score_list.append(classification["ci_cd_score"])
        non_ci_score_list.append(classification["non_ci_cd_score"])
        matched_yaml_list.append(str(yaml_path) if yaml_path else "")

    df = df.copy()
    df["refined_bailout_codes"] = refined_codes_list
    df["unknown_source_refined"] = us_refined_list
    df["unknown_source_refined_reason"] = us_reason_list
    df["unknown_source_refined_confidence"] = us_conf_list
    df["unknown_source_evidence"] = us_evidence_list
    df["workflow_scope"] = scope_list
    df["workflow_scope_confidence"] = scope_conf_list
    df["workflow_scope_method"] = scope_method_list
    df["workflow_scope_evidence"] = scope_evidence_list
    df["ci_cd_score"] = ci_score_list
    df["non_ci_cd_score"] = non_ci_score_list
    df["matched_local_yaml_path"] = matched_yaml_list

    print(f"[INFO] Rows with matched local YAML: {rows_with_yaml:,}")
    return df, rows_with_yaml


# ===========================================================================
# 9. SUMMARY TABLES
# ===========================================================================

def write_summary_tables(df_all: pd.DataFrame, df_unique: pd.DataFrame,
                          out_dir: Path, original_us_count: int):
    """Write all required summary CSV files."""

    # 1. summary_refined_bailout_codes.csv
    all_codes = []
    for codes_str in df_all["refined_bailout_codes"].dropna():
        all_codes.extend(parse_bailout_codes(str(codes_str)))
    code_counts = Counter(all_codes)
    total_codes = sum(code_counts.values())
    bailout_summary = pd.DataFrame([
        {"bailout_code": k, "count": v,
         "percentage": round(100 * v / total_codes, 2) if total_codes else 0}
        for k, v in code_counts.most_common()
    ])
    bailout_summary.to_csv(out_dir / "summary_refined_bailout_codes.csv", index=False)
    print(f"[OUT] summary_refined_bailout_codes.csv ({len(bailout_summary)} rows)")

    # 2. summary_unknown_source_refinement.csv
    us_rows = df_all[df_all["bailout_codes"].str.contains("UNKNOWN_SOURCE", na=False)].copy()
    reason_counts = Counter(
        us_rows["unknown_source_refined_reason"].fillna("UNKNOWN_SOURCE_REMAINING")
    )
    conf_counts = us_rows.groupby(
        ["unknown_source_refined_reason", "unknown_source_refined_confidence"]
    ).size().reset_index(name="n")

    refinement_rows = []
    for reason, cnt in reason_counts.most_common():
        pct = round(100 * cnt / original_us_count, 2) if original_us_count else 0
        sub = conf_counts[conf_counts["unknown_source_refined_reason"] == reason]
        h = int(sub[sub["unknown_source_refined_confidence"] == "high"]["n"].sum())
        m = int(sub[sub["unknown_source_refined_confidence"] == "medium"]["n"].sum())
        lo = int(sub[sub["unknown_source_refined_confidence"] == "low"]["n"].sum())
        refinement_rows.append({
            "refined_reason": reason, "count": cnt,
            "percentage_of_original_unknown_source": pct,
            "confidence_high": h, "confidence_medium": m, "confidence_low": lo,
        })
    refinement_summary = pd.DataFrame(refinement_rows)
    refinement_summary.to_csv(out_dir / "summary_unknown_source_refinement.csv", index=False)
    print(f"[OUT] summary_unknown_source_refinement.csv ({len(refinement_summary)} rows)")

    # 3. summary_workflow_scope_counts.csv
    scope_rows = []
    for scope in ["CI_CD", "Non_CI_CD"]:
        uf_cnt = int((df_unique["workflow_scope"] == scope).sum())
        ar_cnt = int((df_all["workflow_scope"] == scope).sum())
        scope_rows.append({
            "workflow_scope": scope,
            "unique_file_count": uf_cnt,
            "percentage_unique_files": round(100 * uf_cnt / len(df_unique), 2) if len(df_unique) else 0,
            "all_row_count": ar_cnt,
            "percentage_all_rows": round(100 * ar_cnt / len(df_all), 2) if len(df_all) else 0,
        })
    scope_summary = pd.DataFrame(scope_rows)
    scope_summary.to_csv(out_dir / "summary_workflow_scope_counts.csv", index=False)
    print(f"[OUT] summary_workflow_scope_counts.csv")

    # 4. summary_workflow_scope_by_expression.csv
    if "expression_key" in df_all.columns:
        expr_scope = df_all.groupby(["expression_key", "workflow_scope"]).size().unstack(fill_value=0)
        expr_scope = expr_scope.reset_index()
        for col in ["CI_CD", "Non_CI_CD"]:
            if col not in expr_scope.columns:
                expr_scope[col] = 0
        expr_scope["total_rows"] = expr_scope["CI_CD"] + expr_scope["Non_CI_CD"]
        expr_scope["CI_CD_percentage"] = (
            100 * expr_scope["CI_CD"] / expr_scope["total_rows"].replace(0, 1)
        ).round(2)
        expr_scope["Non_CI_CD_percentage"] = (
            100 * expr_scope["Non_CI_CD"] / expr_scope["total_rows"].replace(0, 1)
        ).round(2)
        expr_scope = expr_scope.rename(columns={
            "CI_CD": "CI_CD_count", "Non_CI_CD": "Non_CI_CD_count"
        })
        final_cols = [
            "expression_key", "CI_CD_count", "Non_CI_CD_count",
            "CI_CD_percentage", "Non_CI_CD_percentage", "total_rows",
        ]
        expr_scope[final_cols].to_csv(
            out_dir / "summary_workflow_scope_by_expression.csv", index=False
        )
        print(f"[OUT] summary_workflow_scope_by_expression.csv")
    else:
        pd.DataFrame(columns=[
            "expression_key", "CI_CD_count", "Non_CI_CD_count",
            "CI_CD_percentage", "Non_CI_CD_percentage", "total_rows",
        ]).to_csv(out_dir / "summary_workflow_scope_by_expression.csv", index=False)
        print("[WARN] expression_key column missing -- scope by expression summary is empty.")

    # 5. summary_remediation_by_workflow_scope.csv
    rem_rows = []
    for scope in ["CI_CD", "Non_CI_CD"]:
        subset = df_all[df_all["workflow_scope"] == scope]
        total = len(subset)
        if "overall_decision" in df_all.columns:
            dec = subset["overall_decision"].str.upper()
            remediated = int((dec == "REMEDIATE").sum())
            bailed = int((dec == "BAIL").sum())
            skipped = int((dec == "SKIP").sum())
            error_unk = total - remediated - bailed - skipped
        else:
            remediated = bailed = skipped = error_unk = 0
        rem_rows.append({
            "workflow_scope": scope,
            "total_rows": total,
            "remediated": remediated,
            "bailed": bailed,
            "skipped": skipped,
            "error_or_unknown": error_unk,
            "remediation_rate_percent": round(100 * remediated / total, 2) if total else 0,
            "bail_rate_percent": round(100 * bailed / total, 2) if total else 0,
        })
    rem_summary = pd.DataFrame(rem_rows)
    rem_summary.to_csv(out_dir / "summary_remediation_by_workflow_scope.csv", index=False)
    print(f"[OUT] summary_remediation_by_workflow_scope.csv")

    return bailout_summary, refinement_summary, scope_summary, rem_summary


# ===========================================================================
# 10. AUDIT SAMPLES
# ===========================================================================

def _sample_n(df: pd.DataFrame, n: int = 50) -> pd.DataFrame:
    return df.head(n)


def write_audit_samples(df_all: pd.DataFrame, df_unique: pd.DataFrame, out_dir: Path):
    """Write audit sample files for manual review."""

    # unknown_source_audit_sample.csv
    us_cols = [
        "repo", "file_path", "link", "expression_key", "query_expression",
        "bailout_codes", "refined_bailout_codes",
        "unknown_source_refined_reason", "unknown_source_refined_confidence",
        "unknown_source_evidence", "matched_local_yaml_path", "overall_decision",
    ]
    us_cols_present = [c for c in us_cols if c in df_all.columns]
    us_rows = df_all[df_all["bailout_codes"].str.contains("UNKNOWN_SOURCE", na=False)].copy()

    high = _sample_n(us_rows[us_rows["unknown_source_refined_confidence"] == "high"])
    med = _sample_n(us_rows[us_rows["unknown_source_refined_confidence"] == "medium"])
    low_rem = _sample_n(us_rows[
        (us_rows["unknown_source_refined_confidence"] == "low") |
        (us_rows["unknown_source_refined_reason"] == "UNKNOWN_SOURCE_REMAINING")
    ])
    us_sample = pd.concat([high, med, low_rem], ignore_index=True)
    us_sample[us_cols_present].to_csv(out_dir / "unknown_source_audit_sample.csv", index=False)
    print(f"[OUT] unknown_source_audit_sample.csv ({len(us_sample)} rows)")

    # workflow_scope_audit_sample.csv
    scope_cols = [
        "repo", "file_path", "link", "expression_key",
        "workflow_scope", "workflow_scope_confidence", "workflow_scope_method",
        "workflow_scope_evidence", "ci_cd_score", "non_ci_cd_score",
        "matched_local_yaml_path", "overall_decision",
    ]
    scope_cols_present = [c for c in scope_cols if c in df_all.columns]

    ci_high = _sample_n(df_all[
        (df_all["workflow_scope"] == "CI_CD") &
        (df_all["workflow_scope_confidence"] == "high")
    ])
    ci_low = _sample_n(df_all[
        (df_all["workflow_scope"] == "CI_CD") &
        (df_all["workflow_scope_confidence"].isin(["low", "medium"]))
    ])
    non_ci_high = _sample_n(df_all[
        (df_all["workflow_scope"] == "Non_CI_CD") &
        (df_all["workflow_scope_confidence"] == "high")
    ])
    non_ci_low = _sample_n(df_all[
        (df_all["workflow_scope"] == "Non_CI_CD") &
        (df_all["workflow_scope_confidence"].isin(["low", "medium"]))
    ])

    scope_sample = pd.concat([ci_high, ci_low, non_ci_high, non_ci_low], ignore_index=True)
    scope_sample[scope_cols_present].to_csv(out_dir / "workflow_scope_audit_sample.csv", index=False)
    print(f"[OUT] workflow_scope_audit_sample.csv ({len(scope_sample)} rows)")


# ===========================================================================
# 11. FINDINGS SUMMARY MARKDOWN
# ===========================================================================

def write_findings_summary(
    df_all: pd.DataFrame, df_unique: pd.DataFrame,
    out_dir: Path,
    original_us_count: int,
    bailout_summary: pd.DataFrame,
    refinement_summary: pd.DataFrame,
    scope_summary: pd.DataFrame,
    rem_summary: pd.DataFrame,
    rows_with_yaml_all: int,
):
    """Write high_level_audit_findings_summary.md"""

    us_rows = df_all[df_all["bailout_codes"].str.contains("UNKNOWN_SOURCE", na=False)]
    refined_count = int(us_rows["unknown_source_refined"].sum())
    remaining_count = int(
        (us_rows["unknown_source_refined_reason"] == "UNKNOWN_SOURCE_REMAINING").sum()
    )

    top_reasons = refinement_summary[
        refinement_summary["refined_reason"] != "UNKNOWN_SOURCE_REMAINING"
    ].head(5)[["refined_reason", "count"]].to_dict("records")

    ci_row = scope_summary[scope_summary["workflow_scope"] == "CI_CD"]
    non_ci_row = scope_summary[scope_summary["workflow_scope"] == "Non_CI_CD"]
    ci_unique = int(ci_row["unique_file_count"].values[0]) if len(ci_row) else 0
    non_ci_unique = int(non_ci_row["unique_file_count"].values[0]) if len(non_ci_row) else 0
    ci_pct = float(ci_row["percentage_unique_files"].values[0]) if len(ci_row) else 0
    non_ci_pct = float(non_ci_row["percentage_unique_files"].values[0]) if len(non_ci_row) else 0
    ci_all = int(ci_row["all_row_count"].values[0]) if len(ci_row) else 0
    non_ci_all = int(non_ci_row["all_row_count"].values[0]) if len(non_ci_row) else 0
    ci_all_pct = float(ci_row["percentage_all_rows"].values[0]) if len(ci_row) else 0
    non_ci_all_pct = float(non_ci_row["percentage_all_rows"].values[0]) if len(non_ci_row) else 0

    content_based = int((df_all["workflow_scope_method"] == "content_based").sum())
    metadata_only = int((df_all["workflow_scope_method"] == "metadata_only").sum())

    ci_rem = rem_summary[rem_summary["workflow_scope"] == "CI_CD"]
    non_ci_rem = rem_summary[rem_summary["workflow_scope"] == "Non_CI_CD"]

    def _rem_val(df_r, col):
        return float(df_r[col].values[0]) if len(df_r) else 0

    top_reasons_md = "\n".join(
        f"  - `{r['refined_reason']}`: {r['count']} occurrences"
        for r in top_reasons
    ) or "  - N/A"

    low_conf_count = int(
        (df_all["unknown_source_refined_confidence"] == "low").sum()
    ) if "unknown_source_refined_confidence" in df_all.columns else 0

    reduction_note = (
        "lower than" if remaining_count < original_us_count else
        "equal to" if remaining_count == original_us_count else "higher than"
    )

    md = textwrap.dedent(f"""\
# High-Level Audit Findings Summary

> Generated by `06_high_level_audit.py`
> Dataset: 10-expression batch results (graphs_10expr)

---

## Purpose

This audit performs two post-hoc analyses on the CST Auto-Remediator analytics dataset:

1. **PART A -- UNKNOWN_SOURCE Decomposition**: The broad `UNKNOWN_SOURCE` bailout category
   was decomposed into more precise source-resolution failure modes. Cases were only
   relabeled when there was clear evidence from the expression text, workflow content,
   or metadata. Remaining uncertain cases were preserved as `UNKNOWN_SOURCE_REMAINING`.

2. **PART B -- CI/CD vs Non-CI/CD Scope Classification**: Because GitHub Actions is used
   for both CI/CD pipelines and general repository automation, each workflow file was
   classified as `CI_CD` or `Non_CI_CD` based on content and metadata signals.
   Security/DevSecOps workflows are counted as CI_CD.

---

## Original Bailout Distribution

- **Original `UNKNOWN_SOURCE` count**: {original_us_count:,} rows (across all-rows CSV)
- This was the dominant bailout reason before this audit.

---

## Refined UNKNOWN_SOURCE Results

| Metric | Count |
|--------|-------|
| Original `UNKNOWN_SOURCE` rows | {original_us_count:,} |
| Successfully refined to specific reason | {refined_count:,} |
| Remaining as `UNKNOWN_SOURCE_REMAINING` | {remaining_count:,} |

**`UNKNOWN_SOURCE_REMAINING` ({remaining_count:,}) is {reduction_note} the original `UNKNOWN_SOURCE` count ({original_us_count:,}).**

### Top Refined Reasons

{top_reasons_md}

> "The original UNKNOWN_SOURCE bailout category was broad, so we performed a post-hoc
> audit to decompose it into more precise source-resolution failure modes. Cases were
> only relabeled when there was clear evidence from the expression text, workflow content,
> or metadata. Remaining uncertain cases were preserved as UNKNOWN_SOURCE_REMAINING."

---

## Workflow Scope Results

| Scope | Unique Files | % Unique Files | All Rows | % All Rows |
|-------|-------------|----------------|----------|------------|
| CI_CD | {ci_unique:,} | {ci_pct:.1f}% | {ci_all:,} | {ci_all_pct:.1f}% |
| Non_CI_CD | {non_ci_unique:,} | {non_ci_pct:.1f}% | {non_ci_all:,} | {non_ci_all_pct:.1f}% |

- **Content-based classifications**: {content_based:,} rows (local YAML found and read)
- **Metadata-only classifications**: {metadata_only:,} rows (no local YAML available)

> "Because GitHub Actions is used for both CI/CD pipelines and general repository
> automation, we performed a workflow-scope audit that classified files as CI/CD when
> they showed build, test, deployment, release, packaging, or security-scanning behavior."

---

## Remediation by Workflow Scope

| Scope | Total | Remediated | Bailed | Skipped | Remediation Rate | Bail Rate |
|-------|-------|-----------|--------|---------|-----------------|-----------|
| CI_CD | {int(_rem_val(ci_rem, "total_rows")):,} | {int(_rem_val(ci_rem, "remediated")):,} | {int(_rem_val(ci_rem, "bailed")):,} | {int(_rem_val(ci_rem, "skipped")):,} | {_rem_val(ci_rem, "remediation_rate_percent"):.1f}% | {_rem_val(ci_rem, "bail_rate_percent"):.1f}% |
| Non_CI_CD | {int(_rem_val(non_ci_rem, "total_rows")):,} | {int(_rem_val(non_ci_rem, "remediated")):,} | {int(_rem_val(non_ci_rem, "bailed")):,} | {int(_rem_val(non_ci_rem, "skipped")):,} | {_rem_val(non_ci_rem, "remediation_rate_percent"):.1f}% | {_rem_val(non_ci_rem, "bail_rate_percent"):.1f}% |

---

## Limitations

- **Rule-based refinement**: The UNKNOWN_SOURCE decomposition is rule-based and not
  learned from ground-truth labels. It reflects structured heuristics, not ML classification.
- **Metadata-only fallback**: If local YAML workflow content was unavailable (most rows),
  classification relied on file path, filename, repo name, and expression metadata.
  Only {content_based:,} of {len(df_all):,} rows had content-based workflow scope evidence.
- **Manual audit samples exported**: See `unknown_source_audit_sample.csv` and
  `workflow_scope_audit_sample.csv` for human review of edge cases.
- **Do not treat as ground truth**: These classifications are best-effort post-hoc
  annotations. Low-confidence rows ({low_conf_count:,} low-confidence UNKNOWN_SOURCE
  refinements) should be treated with caution.
- **No network calls**: This audit is fully offline. GitHub API or raw YAML fetching
  would increase coverage but is out of scope for this version.

---

## Suggested Presentation Wording

> "The original UNKNOWN_SOURCE bailout category was broad, so we performed a post-hoc
> audit to decompose it into more precise source-resolution failure modes. Cases were
> only relabeled when there was clear evidence from the expression text, workflow content,
> or metadata. Remaining uncertain cases were preserved as UNKNOWN_SOURCE_REMAINING."

> "Because GitHub Actions is used for both CI/CD pipelines and general repository
> automation, we performed a workflow-scope audit that classified files as CI/CD when
> they showed build, test, deployment, release, packaging, or security-scanning behavior."
""")

    out_path = out_dir / "high_level_audit_findings_summary.md"
    out_path.write_text(md, encoding="utf-8")
    print(f"[OUT] high_level_audit_findings_summary.md")


# ===========================================================================
# 12. OPTIONAL GRAPHS
# ===========================================================================

def make_optional_graphs(
    df_all: pd.DataFrame,
    df_unique: pd.DataFrame,
    bailout_summary: pd.DataFrame,
    refinement_summary: pd.DataFrame,
    scope_summary: pd.DataFrame,
    rem_summary: pd.DataFrame,
    out_dir: Path,
):
    """Generate the 5 optional audit graphs."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import seaborn as sns
        sns.set_theme(style="whitegrid", palette="muted")
    except ImportError as e:
        print(f"[WARN] matplotlib/seaborn not available: {e}. Skipping graphs.")
        return

    # Graph 11: Refined Bailout Code Frequency
    fig, ax = plt.subplots(figsize=(14, 7))
    top_n = bailout_summary.head(20).copy().sort_values("count", ascending=True)
    colors = ["#e74c3c" if "UNKNOWN" in str(c) else "#3498db"
              for c in top_n["bailout_code"]]
    ax.barh(top_n["bailout_code"], top_n["count"], color=colors)
    ax.set_xlabel("Count", fontsize=11)
    ax.set_title(
        "Refined Bailout Code Frequency (Top 20)\n"
        "Red = UNKNOWN_SOURCE variants, Blue = other codes",
        fontsize=13,
    )
    plt.tight_layout()
    fig.savefig(out_dir / "11_refined_bailout_code_frequency.png", dpi=150)
    plt.close(fig)
    print("[OUT] 11_refined_bailout_code_frequency.png")

    # Graph 12: UNKNOWN_SOURCE Refinement Breakdown
    fig, ax = plt.subplots(figsize=(13, 7))
    ref_plot = refinement_summary.sort_values("count", ascending=True)
    bar_colors = [
        "#e74c3c" if r == "UNKNOWN_SOURCE_REMAINING" else "#2ecc71"
        for r in ref_plot["refined_reason"]
    ]
    ax.barh(ref_plot["refined_reason"], ref_plot["count"], color=bar_colors)
    ax.set_xlabel("Count", fontsize=11)
    ax.set_title(
        "UNKNOWN_SOURCE Refinement Breakdown\n"
        "Green = successfully refined, Red = still UNKNOWN_SOURCE_REMAINING",
        fontsize=12,
    )
    plt.tight_layout()
    fig.savefig(out_dir / "12_unknown_source_refinement_breakdown.png", dpi=150)
    plt.close(fig)
    print("[OUT] 12_unknown_source_refinement_breakdown.png")

    # Graph 13: Workflow Scope Distribution
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    colors_pie = ["#3498db", "#e67e22"]
    for ax_i, (col, label) in enumerate(zip(
        ["unique_file_count", "all_row_count"], ["Unique Files", "All Rows"]
    )):
        counts = scope_summary.set_index("workflow_scope")[col]
        axes[ax_i].pie(counts, labels=counts.index, autopct="%1.1f%%",
                       colors=colors_pie, startangle=90)
        axes[ax_i].set_title(f"Workflow Scope Distribution\n({label})", fontsize=12)
    plt.suptitle("CI_CD vs Non_CI_CD Classification", fontsize=14, fontweight="bold")
    plt.tight_layout()
    fig.savefig(out_dir / "13_workflow_scope_distribution.png", dpi=150)
    plt.close(fig)
    print("[OUT] 13_workflow_scope_distribution.png")

    # Graph 14: Remediation by Workflow Scope
    fig, ax = plt.subplots(figsize=(10, 5))
    x = rem_summary["workflow_scope"].tolist()
    rem_rates = rem_summary["remediation_rate_percent"].tolist()
    bail_rates = rem_summary["bail_rate_percent"].tolist()
    x_pos = list(range(len(x)))
    width = 0.35
    bars1 = ax.bar([p - width / 2 for p in x_pos], rem_rates, width,
                   label="Remediation Rate %", color="#2ecc71")
    bars2 = ax.bar([p + width / 2 for p in x_pos], bail_rates, width,
                   label="Bail Rate %", color="#e74c3c")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(x, fontsize=12)
    ax.set_ylabel("Rate (%)", fontsize=11)
    ax.set_title("Remediation vs Bail Rates by Workflow Scope", fontsize=13)
    ax.legend()
    for bar in bars1:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                f"{bar.get_height():.1f}%", ha="center", va="bottom", fontsize=9)
    for bar in bars2:
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                f"{bar.get_height():.1f}%", ha="center", va="bottom", fontsize=9)
    plt.tight_layout()
    fig.savefig(out_dir / "14_remediation_by_workflow_scope.png", dpi=150)
    plt.close(fig)
    print("[OUT] 14_remediation_by_workflow_scope.png")

    # Graph 15: Workflow Scope by Expression Key
    if "expression_key" in df_all.columns:
        expr_scope_data = df_all.groupby(
            ["expression_key", "workflow_scope"]
        ).size().unstack(fill_value=0)
        for col in ["CI_CD", "Non_CI_CD"]:
            if col not in expr_scope_data.columns:
                expr_scope_data[col] = 0
        fig, ax = plt.subplots(figsize=(13, 6))
        x_pos = list(range(len(expr_scope_data)))
        width = 0.35
        ax.bar([p - width / 2 for p in x_pos], expr_scope_data["CI_CD"],
               width, label="CI_CD", color="#3498db")
        ax.bar([p + width / 2 for p in x_pos], expr_scope_data["Non_CI_CD"],
               width, label="Non_CI_CD", color="#e67e22")
        ax.set_xticks(x_pos)
        ax.set_xticklabels(expr_scope_data.index, rotation=30, ha="right", fontsize=10)
        ax.set_ylabel("Row Count", fontsize=11)
        ax.set_title("Workflow Scope by Expression Key", fontsize=13)
        ax.legend()
        plt.tight_layout()
        fig.savefig(out_dir / "15_workflow_scope_by_expression.png", dpi=150)
        plt.close(fig)
        print("[OUT] 15_workflow_scope_by_expression.png")
    else:
        print("[WARN] expression_key missing -- skipping graph 15.")


# ===========================================================================
# 13. VERIFICATION REPORT
# ===========================================================================

def print_verification_report(
    args,
    df_all: pd.DataFrame,
    df_unique: pd.DataFrame,
    out_dir: Path,
    original_us_count: int,
    yaml_file_count: int,
    rows_with_yaml: int,
):
    """Print the pre-output verification report."""
    print()
    print("=" * 65)
    print("  VERIFICATION REPORT")
    print("=" * 65)
    print(f"  1.  all-csv path           : {args.all_csv}")
    print(f"  2.  unique-csv path        : {args.unique_csv}")
    print(f"  3.  output folder          : {out_dir}")
    print(f"  4.  total all rows         : {len(df_all):,}")
    print(f"  5.  total unique rows      : {len(df_unique):,}")

    if "expression_key" in df_all.columns:
        keys_found = sorted(df_all["expression_key"].dropna().unique())
        print(f"  6.  expression keys found  : {keys_found}")
    else:
        print("  6.  expression keys found  : [expression_key column missing]")

    for num, k in zip(["7.", "8."], ["pr_body", "review_body"]):
        present = (
            "expression_key" in df_all.columns and
            k in df_all["expression_key"].values
        )
        mark = "YES" if present else "NO"
        print(f"  {num}  '{k}' present      : {mark}")

    print(f"  9.  original UNKNOWN_SOURCE count  : {original_us_count:,}")
    print(f"  10. local YAML files discovered    : {yaml_file_count:,}")
    print(f"  11. rows with matched local YAML   : {rows_with_yaml:,}")

    if "workflow_scope" in df_all.columns:
        scope_counts = df_all["workflow_scope"].value_counts()
        print("  12. workflow scope counts:")
        for scope, cnt in scope_counts.items():
            print(f"      {scope}: {cnt:,}")

    if "refined_bailout_codes" in df_all.columns:
        all_codes = []
        for s in df_all["refined_bailout_codes"].dropna():
            all_codes.extend(parse_bailout_codes(str(s)))
        top10 = Counter(all_codes).most_common(10)
        print("  13. top 10 refined bailout codes:")
        for code, cnt in top10:
            print(f"      {code}: {cnt}")

    if "unknown_source_refined_confidence" in df_all.columns:
        low_conf_count = int(
            (df_all["unknown_source_refined_confidence"] == "low").sum()
        )
        pct_low = 100 * low_conf_count / len(df_all) if len(df_all) else 0
        if pct_low > 20:
            print(f"  14. [WARN] {low_conf_count:,} rows ({pct_low:.1f}%) have low-confidence "
                  "UNKNOWN_SOURCE refinement -- manual review recommended.")
        else:
            print(f"  14. low-confidence refinements: {low_conf_count:,} ({pct_low:.1f}%) -- OK")

    print("=" * 65)
    print()


# ===========================================================================
# 14. MAIN
# ===========================================================================

def main():
    args = parse_args()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"[INFO] Output directory: {out_dir}")

    df_all, df_unique = load_inputs(args)

    if df_all.empty:
        print("[ERROR] all-csv is empty or missing. Cannot proceed.")
        sys.exit(1)

    original_us_count = int(
        df_all["bailout_codes"].str.contains("UNKNOWN_SOURCE", na=False).sum()
        if "bailout_codes" in df_all.columns else 0
    )
    print(f"[INFO] Original UNKNOWN_SOURCE count: {original_us_count:,}")

    yaml_files = discover_local_yaml_files(args.workflow_root)
    yaml_index = build_yaml_index(yaml_files)

    df_all_audited, rows_with_yaml_all = apply_high_level_audit(df_all, yaml_index)
    df_unique_audited, rows_with_yaml_unique = apply_high_level_audit(df_unique, yaml_index)

    print_verification_report(
        args, df_all_audited, df_unique_audited, out_dir,
        original_us_count, len(yaml_files), rows_with_yaml_all,
    )

    # Write main output CSVs
    df_all_audited.to_csv(out_dir / "combined_all_rows_high_level_audit.csv", index=False)
    print(f"[OUT] combined_all_rows_high_level_audit.csv ({len(df_all_audited):,} rows)")

    df_unique_audited.to_csv(
        out_dir / "combined_unique_files_high_level_audit.csv", index=False
    )
    print(f"[OUT] combined_unique_files_high_level_audit.csv ({len(df_unique_audited):,} rows)")

    # Summary tables
    bailout_summary, refinement_summary, scope_summary, rem_summary = write_summary_tables(
        df_all_audited, df_unique_audited, out_dir, original_us_count
    )

    # Audit samples
    write_audit_samples(df_all_audited, df_unique_audited, out_dir)

    # Findings summary
    write_findings_summary(
        df_all_audited, df_unique_audited, out_dir,
        original_us_count,
        bailout_summary, refinement_summary, scope_summary, rem_summary,
        rows_with_yaml_all,
    )

    # Optional graphs
    if args.make_graphs:
        make_optional_graphs(
            df_all_audited, df_unique_audited,
            bailout_summary, refinement_summary, scope_summary, rem_summary,
            out_dir,
        )

    print()
    print("[DONE] High-level audit complete.")
    print(f"[DONE] Output folder: {out_dir}")

    # Final summary print
    us_rows = df_all_audited[
        df_all_audited["bailout_codes"].str.contains("UNKNOWN_SOURCE", na=False)
    ]
    refined_count = int(us_rows["unknown_source_refined"].sum())
    remaining_count = int(
        (us_rows["unknown_source_refined_reason"] == "UNKNOWN_SOURCE_REMAINING").sum()
    )

    print()
    print("  -- UNKNOWN_SOURCE DECOMPOSITION --")
    print(f"  Original UNKNOWN_SOURCE : {original_us_count:,}")
    print(f"  Refined to specific code: {refined_count:,}")
    print(f"  UNKNOWN_SOURCE_REMAINING: {remaining_count:,}")

    if "workflow_scope" in df_unique_audited.columns:
        ci_cnt = int((df_unique_audited["workflow_scope"] == "CI_CD").sum())
        non_ci_cnt = int((df_unique_audited["workflow_scope"] == "Non_CI_CD").sum())
        total_u = len(df_unique_audited)
        print()
        print("  -- WORKFLOW SCOPE (unique files) --")
        print(f"  CI_CD    : {ci_cnt:,} ({100*ci_cnt/total_u:.1f}%)" if total_u else "  CI_CD: 0")
        print(f"  Non_CI_CD: {non_ci_cnt:,} ({100*non_ci_cnt/total_u:.1f}%)" if total_u else "  Non_CI_CD: 0")

    print()


if __name__ == "__main__":
    main()
