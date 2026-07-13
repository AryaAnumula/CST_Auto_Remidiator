r"""
04_workflow_scope_classifier.py
===============================
Classifies GitHub Actions workflows as CI_CD or Non_CI_CD based on metadata
and/or local YAML content.

Usage:
    python 04_workflow_scope_classifier.py
    python 04_workflow_scope_classifier.py \
      --unique-csv "D:\Cybersec\internship\batch_results\graphs_10expr\combined_unique_files.csv" \
      --all-csv "D:\Cybersec\internship\batch_results\graphs_10expr\combined_all_rows.csv" \
      --out-dir "D:\Cybersec\internship\batch_results\workflow_scope_10expr" \
      --workflow-root "D:\Cybersec\internship\batch_results" \
      --strict \
      --make-graphs
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import textwrap
import warnings
from collections import Counter
from pathlib import Path

import pandas as pd

# Matplotlib/Seaborn imports will be dynamic in make_optional_graphs

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EXPECTED_EXPRESSIONS: dict[str, str] = {
    "pr_title":            "github.event.pull_request.title",
    "pr_body":             "github.event.pull_request.body",
    "issue_title":         "github.event.issue.title",
    "issue_body":          "github.event.issue.body",
    "head_ref":            "github.head_ref",
    "base_ref":            "github.base_ref",
    "event_inputs":        "github.event.inputs",
    "head_commit_message": "github.event.head_commit.message",
    "pr_head_ref":         "github.event.pull_request.head.ref",
    "review_body":         "github.event.review.body",
}
EXPR_ORDER = list(EXPECTED_EXPRESSIONS.keys())

CI_CD_INDICATORS = [
    # General CI
    "ci", "continuous integration", "build", "test", "tests", "unit test", "integration test", "e2e", "lint", "linting", "coverage", "compile", "check", "validate", "verify", "quality gate",
    # Language/tool CI
    "npm test", "npm run test", "yarn test", "pnpm test", "pytest", "tox", "unittest", "go test", "cargo test", "mvn test", "maven test", "gradle test", "dotnet test", "make test", "make build", "cmake", "msbuild", "xcodebuild", "swift test", "composer test", "phpunit", "rspec", "bundle exec", "jest", "mocha", "vitest", "playwright", "cypress",
    # Build/package
    "docker build", "docker/build-push-action", "buildx", "setup-node", "setup-python", "setup-java", "setup-go", "setup-ruby", "setup-dotnet", "actions/setup-node", "actions/setup-python", "actions/setup-java", "actions/setup-go", "actions/checkout", "actions/cache", "actions/upload-artifact", "actions/download-artifact",
    # CD/deployment/release
    "cd", "continuous deployment", "continuous delivery", "deploy", "deployment", "release", "publish", "package", "artifact", "upload artifact", "download artifact", "docker push", "docker login", "container registry", "ghcr.io", "dockerhub", "helm", "kubectl", "kubernetes", "terraform apply", "terraform plan", "pulumi", "ansible", "serverless", "cloudformation", "aws", "gcloud", "azure", "firebase deploy", "vercel", "netlify", "heroku", "npm publish", "pypi", "twine upload", "maven deploy", "gradle publish", "gh release", "create release", "semantic release",
    # Security/DevSecOps
    "security", "secure", "sast", "dast", "scan", "scanner", "vulnerability", "vulnerabilities", "dependency scan", "dependency review", "dependency-review", "secret scan", "secret scanning", "codeql", "github/codeql-action", "semgrep", "trivy", "aquasecurity/trivy-action", "snyk", "gitleaks", "zricethezav/gitleaks-action", "bandit", "pip-audit", "npm audit", "yarn audit", "cargo audit", "govulncheck", "grype", "anchore", "sonarqube", "sonarcloud", "ossf", "scorecard", "sbom", "cyclonedx", "cosign", "sigstore", "container scan", "image scan", "license scan"
]

NON_CI_CD_INDICATORS = [
    "stale", "actions/stale", "labeler", "actions/labeler", "issue labeler", "pr labeler", "triage", "issue triage", "assign", "auto assign", "welcome", "greeting", "first interaction", "comment", "pr comment", "issue comment", "notify", "notification", "slack notification", "discord notification", "telegram notification", "close inactive", "lock thread", "mark stale", "sync", "mirror", "backport", "cherry-pick", "update readme", "readme update", "docs only", "documentation", "spellcheck docs", "link check docs", "generate changelog only", "changelog updater", "release drafter only", "dependabot auto merge", "auto merge", "merge queue", "branch cleanup", "delete branch", "scheduled cleanup", "cron cleanup", "repository maintenance", "repo maintenance", "wiki", "pages only"
]

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="CST Auto-Remediator - workflow scope classifier",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--unique-csv",
        default=r"D:\Cybersec\internship\batch_results\graphs_10expr\combined_unique_files.csv",
        help="Path to combined_unique_files.csv.",
    )
    parser.add_argument(
        "--all-csv",
        default=r"D:\Cybersec\internship\batch_results\graphs_10expr\combined_all_rows.csv",
        help="Path to combined_all_rows.csv.",
    )
    parser.add_argument(
        "--out-dir",
        default=r"D:\Cybersec\internship\batch_results\workflow_scope_10expr",
        help="Output directory for results.",
    )
    parser.add_argument(
        "--workflow-root",
        default=r"D:\Cybersec\internship\batch_results",
        help="Folder to recursively search for local workflow YAML files.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail if input files are missing.",
    )
    parser.add_argument(
        "--make-graphs",
        action="store_true",
        help="Generate optional graph visualization plots.",
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Loading & Local Files Discovery
# ---------------------------------------------------------------------------

def load_csvs(unique_path: Path, all_path: Path, strict: bool) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load primary and secondary CSV datasets."""
    if not unique_path.exists():
        msg = f"Primary unique CSV missing: {unique_path}"
        if strict:
            print(f"[ERROR] {msg}")
            sys.exit(1)
        else:
            print(f"[WARNING] {msg}")
            
    if not all_path.exists():
        msg = f"Secondary all rows CSV missing: {all_path}"
        if strict:
            print(f"[ERROR] {msg}")
            sys.exit(1)
        else:
            print(f"[WARNING] {msg}")
            
    df_unique = pd.read_csv(unique_path, dtype=str) if unique_path.exists() else pd.DataFrame()
    df_all = pd.read_csv(all_path, dtype=str) if all_path.exists() else pd.DataFrame()
    
    return df_unique, df_all


def discover_local_yaml_files(workflow_root: Path) -> list[Path]:
    """Recursively find all .yml and .yaml files under root."""
    yaml_files: list[Path] = []
    if not workflow_root.exists():
        print(f"  [INFO] Workflow root does not exist: {workflow_root}")
        return yaml_files

    print(f"  Scanning: {workflow_root} for workflow files...")
    for p in workflow_root.rglob("*"):
        try:
            if p.is_file() and p.suffix.lower() in (".yml", ".yaml"):
                yaml_files.append(p)
        except Exception:
            pass
    print(f"  Discovered: {len(yaml_files)} local YAML files.")
    return yaml_files


def build_yaml_index(yaml_files: list[Path]) -> dict:
    """Build fast lookup indices for files."""
    sha256_map = {}
    basename_map = {}
    path_map = {}
    
    print("  Indexing local workflow files...")
    for p in yaml_files:
        try:
            # 1. SHA-256
            content = p.read_bytes()
            h = hashlib.sha256(content).hexdigest().lower()
            sha256_map[h] = p
        except Exception:
            pass
            
        # 2. Basename
        bn = p.name.lower()
        if bn not in basename_map:
            basename_map[bn] = []
        basename_map[bn].append(p)
        
        # 3. Path
        norm = p.as_posix().lower()
        path_map[norm] = p
        
    return {
        "sha256": sha256_map,
        "basename": basename_map,
        "path": path_map
    }


def find_matching_yaml_for_row(row: dict, yaml_index: dict) -> Path | None:
    """Find a matching local workflow file path for a CSV row."""
    # 1. SHA-256 Match
    row_sha = str(row.get("sha256", "")).strip().lower()
    if row_sha and row_sha != "nan" and row_sha in yaml_index["sha256"]:
        return yaml_index["sha256"][row_sha]
        
    # 2. Path/Repo match
    repo = str(row.get("repo", "")).strip().lower()
    file_path = str(row.get("file_path", "")).strip().lower()
    
    if repo and file_path and repo != "nan" and file_path != "nan":
        repo_parts = [p.strip() for p in repo.split("/") if p.strip()]
        filename = Path(file_path).name.lower()
        
        # Check exact repo + path inside local paths
        for norm_path, p in yaml_index["path"].items():
            if all(part in norm_path for part in repo_parts) and filename in norm_path:
                return p
                
    # 3. Basename match if unique
    if file_path and file_path != "nan":
        filename = Path(file_path).name.lower()
        if filename in yaml_index["basename"]:
            matches = yaml_index["basename"][filename]
            if len(matches) == 1:
                return matches[0]
            # If multiple basenames exist, narrow down by repo parts
            if repo and repo != "nan":
                repo_parts = [p.strip() for p in repo.split("/") if p.strip()]
                for m in matches:
                    m_norm = m.as_posix().lower()
                    if all(part in m_norm for part in repo_parts):
                        return m
                        
    return None


# ---------------------------------------------------------------------------
# Text Extraction & Scoring
# ---------------------------------------------------------------------------

def read_yaml_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""


def extract_yaml_components(text: str) -> dict:
    """Extract structural components from YAML text for matching."""
    components = {
        "name": "",
        "jobs": [],
        "steps": [],
        "uses": [],
        "run": []
    }
    
    lines = text.splitlines()
    in_jobs = False
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
            
        # Top-level name
        if stripped.startswith("name:") and not in_jobs:
            components["name"] = stripped.split("name:", 1)[1].strip()
            
        if stripped.startswith("jobs:"):
            in_jobs = True
            continue
            
        # Extract job keys if indented under jobs block
        if in_jobs:
            if (line.startswith("  ") and not line.startswith("    ") 
                    and stripped.endswith(":") and not stripped.startswith("-")):
                components["jobs"].append(stripped[:-1].strip())
                
        # steps names, uses, run
        if stripped.startswith("name:") or stripped.startswith("- name:"):
            val = stripped.split("name:", 1)[1].strip()
            components["steps"].append(val)
            
        if "uses:" in stripped:
            val = stripped.split("uses:", 1)[1].strip()
            components["uses"].append(val)
            
        if "run:" in stripped:
            val = stripped.split("run:", 1)[1].strip()
            components["run"].append(val)
            
    return components


def normalize_text(text: str) -> tuple[str, str]:
    """Normalize text into original lowercase and punctuation-spaced lowercase."""
    if not isinstance(text, str):
        text = ""
    orig_lower = text.lower()
    spaced = orig_lower
    for char in ["-", "_", "/", "."]:
        spaced = spaced.replace(char, " ")
    spaced = " ".join(spaced.split())
    return orig_lower, spaced


def check_indicator(indicator: str, orig_lower: str, spaced_words: list[str], spaced_text: str) -> bool:
    """Check if indicator exists in original string or spaced word list/phrase."""
    if len(indicator) <= 3:
        # Word boundary search in original text to avoid "ci" matching "special"
        pattern = r"\b" + re.escape(indicator) + r"\b"
        if re.search(pattern, orig_lower):
            return True
    else:
        if indicator in orig_lower:
            return True
            
    ind_orig, ind_spaced = normalize_text(indicator)
    if " " in ind_spaced:
        pattern = r"\b" + re.escape(ind_spaced) + r"\b"
        if re.search(pattern, spaced_text):
            return True
    else:
        if ind_spaced in spaced_words:
            return True
            
    return False


def score_workflow_scope(row: dict, yaml_components: dict | None) -> tuple[int, int, list[str]]:
    """Determine CI/CD score, Non-CI/CD score, and evidence list."""
    text_sources = []
    
    # Metadata fields
    for col in ["file_path", "repo", "link", "query_expression", "scalar_types_seen", "bailout_codes", "overall_decision"]:
        val = str(row.get(col, ""))
        if val and val != "nan":
            text_sources.append(val)
            
    # Include basename
    fp = str(row.get("file_path", ""))
    if fp and fp != "nan":
        text_sources.append(Path(fp).name)
        
    # Content components
    if yaml_components:
        if yaml_components["name"]:
            text_sources.append(yaml_components["name"])
        text_sources.extend(yaml_components["jobs"])
        text_sources.extend(yaml_components["steps"])
        text_sources.extend(yaml_components["uses"])
        text_sources.extend(yaml_components["run"])
        
    combined = " ".join(text_sources)
    orig_lower, spaced_text = normalize_text(combined)
    spaced_words = spaced_text.split()
    
    ci_cd_score = 0
    non_ci_cd_score = 0
    evidence = []
    
    for ind in CI_CD_INDICATORS:
        if check_indicator(ind, orig_lower, spaced_words, spaced_text):
            ci_cd_score += 1
            evidence.append(ind)
            
    for ind in NON_CI_CD_INDICATORS:
        if check_indicator(ind, orig_lower, spaced_words, spaced_text):
            non_ci_cd_score += 1
            evidence.append(ind)
            
    return ci_cd_score, non_ci_cd_score, evidence


# ---------------------------------------------------------------------------
# Decision Logic & Classifier Main
# ---------------------------------------------------------------------------

def classify_row(
    row: dict,
    yaml_components: dict | None,
    ci_cd_score: int,
    non_ci_cd_score: int,
    evidence: list[str]
) -> tuple[str, str, str]:
    """Perform decision logic for classification scope and confidence."""
    file_path_str = str(row.get("file_path", "")).lower()
    filename = Path(file_path_str).name.lower()
    
    strong_filename_words = {"ci", "build", "test", "deploy", "release", "publish", "security", "codeql", "trivy", "semgrep"}
    has_strong_filename_evidence = any(w in filename for w in strong_filename_words)
    
    has_strong_workflow_name_evidence = False
    has_strong_content_evidence = False
    
    if yaml_components:
        w_name = yaml_components["name"].lower()
        strong_workflowname_words = {"build", "test", "deploy", "release", "security", "scan"}
        has_strong_workflow_name_evidence = any(w in w_name for w in strong_workflowname_words)
        
        strong_actions_or_cmds = {
            "npm test", "docker build", "codeql-action", "trivy", "semgrep", 
            "kubectl", "terraform", "gh release"
        }
        has_strong_content_evidence = any(
            any(cmd in line.lower() for cmd in strong_actions_or_cmds)
            for line in (yaml_components["uses"] + yaml_components["run"])
        )
        
    has_strong_cicd_evidence = (
        has_strong_filename_evidence or 
        has_strong_workflow_name_evidence or 
        has_strong_content_evidence
    )
    
    evidence_str = ";".join(evidence) if evidence else "no strong CI/CD indicators found"
    
    # 1. CI_CD score >= 2
    if ci_cd_score >= 2 and ci_cd_score >= non_ci_cd_score:
        scope = "CI_CD"
        if yaml_components and (ci_cd_score - non_ci_cd_score >= 2):
            confidence = "high"
        elif has_strong_filename_evidence:
            confidence = "high"
        else:
            confidence = "medium"
            
    # 2. CI_CD score >= 1 + strong evidence
    elif ci_cd_score >= 1 and has_strong_cicd_evidence:
        scope = "CI_CD"
        if has_strong_filename_evidence:
            confidence = "high"
        else:
            confidence = "medium"
            
    # 3. Non_CI_CD score > CI_CD and CI_CD == 0
    elif non_ci_cd_score > ci_cd_score and ci_cd_score == 0:
        scope = "Non_CI_CD"
        confidence = "high" if non_ci_cd_score >= 2 else "medium"
        
    # 4. Both scores are 0
    elif ci_cd_score == 0 and non_ci_cd_score == 0:
        scope = "Non_CI_CD"
        confidence = "low"
        evidence_str = "no strong CI/CD indicators found"
        
    # 5. Fallbacks for close scores
    else:
        cicd_fallback_words = {"security", "secure", "sast", "dast", "scan", "build", "test", "deploy", "release", "publish", "codeql", "trivy", "semgrep"}
        has_fallback = any(w in ev for ev in evidence for w in cicd_fallback_words)
        if has_fallback:
            scope = "CI_CD"
            confidence = "medium"
        else:
            scope = "Non_CI_CD"
            confidence = "medium"
            
    # Boost/override checks
    very_strong_filenames = {"ci.yml", "ci.yaml", "build.yml", "build.yaml", "test.yml", "test.yaml", "deploy.yml", "deploy.yaml", "release.yml", "release.yaml", "codeql.yml", "codeql.yaml", "trivy.yml", "trivy.yaml", "semgrep.yml", "semgrep.yaml"}
    if not yaml_components and filename in very_strong_filenames:
        scope = "CI_CD"
        confidence = "high"
        
    ambiguous_filenames = {"main.yml", "main.yaml", "workflow.yml", "workflow.yaml", "action.yml", "action.yaml"}
    if filename in ambiguous_filenames and ci_cd_score == 0 and non_ci_cd_score == 0:
        scope = "Non_CI_CD"
        confidence = "low"
        
    return scope, confidence, evidence_str


def classify_unique_files(df_unique: pd.DataFrame, yaml_index: dict) -> pd.DataFrame:
    """Run classifier on deduplicated workflow files."""
    if df_unique.empty:
        return df_unique
        
    results = []
    for _, row in df_unique.iterrows():
        row_dict = row.to_dict()
        local_path = find_matching_yaml_for_row(row_dict, yaml_index)
        
        method = "metadata_only"
        yaml_comps = None
        local_path_str = ""
        
        if local_path:
            text = read_yaml_text(local_path)
            if text:
                method = "content_based"
                yaml_comps = extract_yaml_components(text)
                local_path_str = str(local_path.resolve())
                
        ci_cd_score, non_ci_cd_score, evidence = score_workflow_scope(row_dict, yaml_comps)
        scope, confidence, evidence_str = classify_row(
            row_dict, yaml_comps, ci_cd_score, non_ci_cd_score, evidence
        )
        
        row_dict["workflow_scope"] = scope
        row_dict["classification_method"] = method
        row_dict["classification_confidence"] = confidence
        row_dict["ci_cd_score"] = ci_cd_score
        row_dict["non_ci_cd_score"] = non_ci_cd_score
        row_dict["classification_evidence"] = evidence_str
        row_dict["matched_local_yaml_path"] = local_path_str
        
        results.append(row_dict)
        
    return pd.DataFrame(results)


def merge_classification_to_all_rows(
    df_all: pd.DataFrame,
    df_unique_classified: pd.DataFrame
) -> pd.DataFrame:
    """Merge workflow scopes back onto the raw all rows dataset."""
    if df_all.empty:
        return df_all
        
    # We map by sha256 or repo+file_path to ensure deduplicated classifications align perfectly
    # Let's build a map from unique df
    unique_map = {}
    for _, row in df_unique_classified.iterrows():
        sha = str(row.get("sha256", "")).strip().lower()
        repo = str(row.get("repo", "")).strip().lower()
        fp = str(row.get("file_path", "")).strip().lower()
        
        cols = {
            "workflow_scope":          row["workflow_scope"],
            "classification_method":   row["classification_method"],
            "classification_confidence":row["classification_confidence"],
            "ci_cd_score":             row["ci_cd_score"],
            "non_ci_cd_score":          row["non_ci_cd_score"],
            "classification_evidence": row["classification_evidence"],
            "matched_local_yaml_path": row["matched_local_yaml_path"]
        }
        
        if sha and sha != "nan":
            unique_map[sha] = cols
        if repo and fp and repo != "nan" and fp != "nan":
            unique_map[f"{repo}|{fp}"] = cols
            
    all_results = []
    for _, row in df_all.iterrows():
        row_dict = row.to_dict()
        sha = str(row_dict.get("sha256", "")).strip().lower()
        repo = str(row_dict.get("repo", "")).strip().lower()
        fp = str(row_dict.get("file_path", "")).strip().lower()
        
        matched_cols = None
        if sha and sha != "nan" and sha in unique_map:
            matched_cols = unique_map[sha]
        elif f"{repo}|{fp}" in unique_map:
            matched_cols = unique_map[f"{repo}|{fp}"]
            
        if matched_cols:
            row_dict.update(matched_cols)
        else:
            # fallback metadata classification directly if no unique match found
            ci_cd_score, non_ci_cd_score, evidence = score_workflow_scope(row_dict, None)
            scope, confidence, evidence_str = classify_row(
                row_dict, None, ci_cd_score, non_ci_cd_score, evidence
            )
            row_dict["workflow_scope"] = scope
            row_dict["classification_method"] = "metadata_only"
            row_dict["classification_confidence"] = confidence
            row_dict["ci_cd_score"] = ci_cd_score
            row_dict["non_ci_cd_score"] = non_ci_cd_score
            row_dict["classification_evidence"] = evidence_str
            row_dict["matched_local_yaml_path"] = ""
            
        all_results.append(row_dict)
        
    return pd.DataFrame(all_results)


# ---------------------------------------------------------------------------
# Writing Outputs & Reports
# ---------------------------------------------------------------------------

def write_outputs(
    df_unique: pd.DataFrame,
    df_all: pd.DataFrame,
    out_dir: Path
) -> None:
    """Save classified datasets to out_dir."""
    p_unique = out_dir / "combined_unique_files_with_workflow_scope.csv"
    p_all = out_dir / "combined_all_rows_with_workflow_scope.csv"
    
    df_unique.to_csv(p_unique, index=False)
    df_all.to_csv(p_all, index=False)
    
    print(f"  Saved: {p_unique.name}")
    print(f"  Saved: {p_all.name}")


def write_summary_tables(
    df_unique: pd.DataFrame,
    df_all: pd.DataFrame,
    out_dir: Path
) -> None:
    """Generate aggregate stats summary tables."""
    # 1. summary_workflow_scope_counts.csv
    u_counts = df_unique["workflow_scope"].value_counts()
    u_total = len(df_unique)
    a_counts = df_all["workflow_scope"].value_counts()
    a_total = len(df_all)
    
    scope_rows = []
    for scope in ["CI_CD", "Non_CI_CD"]:
        u_cnt = u_counts.get(scope, 0)
        a_cnt = a_counts.get(scope, 0)
        scope_rows.append({
            "workflow_scope":          scope,
            "unique_file_count":       u_cnt,
            "percentage_unique_files": round(100.0 * u_cnt / u_total if u_total else 0.0, 2),
            "all_row_count":           a_cnt,
            "percentage_all_rows":     round(100.0 * a_cnt / a_total if a_total else 0.0, 2)
        })
    pd.DataFrame(scope_rows).to_csv(out_dir / "summary_workflow_scope_counts.csv", index=False)
    print("  Saved: summary_workflow_scope_counts.csv")
    
    # 2. summary_workflow_scope_by_expression.csv
    expr_rows = []
    for key in EXPR_ORDER:
        sub = df_all[df_all["expression_key"] == key]
        n = len(sub)
        if n == 0:
            continue
        ci_cnt = int(sub["workflow_scope"].eq("CI_CD").sum())
        non_cnt = int(sub["workflow_scope"].eq("Non_CI_CD").sum())
        expr_rows.append({
            "expression_key":       key,
            "CI_CD_count":          ci_cnt,
            "Non_CI_CD_count":      non_cnt,
            "CI_CD_percentage":     round(100.0 * ci_cnt / n, 2),
            "Non_CI_CD_percentage": round(100.0 * non_cnt / n, 2),
            "total_rows":           n
        })
    pd.DataFrame(expr_rows).to_csv(out_dir / "summary_workflow_scope_by_expression.csv", index=False)
    print("  Saved: summary_workflow_scope_by_expression.csv")
    
    # 3. summary_remediation_by_workflow_scope.csv
    remed_rows = []
    for scope in ["CI_CD", "Non_CI_CD"]:
        sub = df_all[df_all["workflow_scope"] == scope]
        n = len(sub)
        if n == 0:
            continue
        vc = sub["overall_decision"].fillna("UNKNOWN").value_counts()
        rem = int(vc.get("REMEDIATE", 0))
        bail = int(vc.get("BAIL", 0))
        skip = int(vc.get("SKIP", 0))
        err = int(vc.get("ERROR", 0)) + int(vc.get("UNKNOWN", 0))
        remed_rows.append({
            "workflow_scope":           scope,
            "total_rows":               n,
            "remediated":               rem,
            "bailed":                   bail,
            "skipped":                  skip,
            "error_or_unknown":         err,
            "remediation_rate_percent": round(100.0 * rem / n, 2),
            "bail_rate_percent":        round(100.0 * bail / n, 2)
        })
    pd.DataFrame(remed_rows).to_csv(out_dir / "summary_remediation_by_workflow_scope.csv", index=False)
    print("  Saved: summary_remediation_by_workflow_scope.csv")
    
    # 4. workflow_scope_classifier_audit_sample.csv
    audit_dfs = []
    # CI_CD high
    audit_dfs.append(df_unique[(df_unique["workflow_scope"] == "CI_CD") & (df_unique["classification_confidence"] == "high")].head(50))
    # CI_CD low/medium
    audit_dfs.append(df_unique[(df_unique["workflow_scope"] == "CI_CD") & (df_unique["classification_confidence"].isin(["low", "medium"]))].head(50))
    # Non_CI_CD high
    audit_dfs.append(df_unique[(df_unique["workflow_scope"] == "Non_CI_CD") & (df_unique["classification_confidence"] == "high")].head(50))
    # Non_CI_CD low/medium
    audit_dfs.append(df_unique[(df_unique["workflow_scope"] == "Non_CI_CD") & (df_unique["classification_confidence"].isin(["low", "medium"]))].head(50))
    
    audit_df = pd.concat(audit_dfs, ignore_index=True)
    audit_cols = [
        "workflow_scope", "classification_confidence", "classification_method",
        "ci_cd_score", "non_ci_cd_score", "classification_evidence",
        "repo", "file_path", "link", "expression_key", "overall_decision", "matched_local_yaml_path"
    ]
    # Filter only columns that exist
    audit_cols_existing = [c for c in audit_cols if c in audit_df.columns]
    audit_df[audit_cols_existing].to_csv(out_dir / "workflow_scope_classifier_audit_sample.csv", index=False)
    print("  Saved: workflow_scope_classifier_audit_sample.csv")


def write_findings_summary(
    df_unique: pd.DataFrame,
    df_all: pd.DataFrame,
    out_dir: Path
) -> None:
    """Write findings markdown report."""
    path = out_dir / "workflow_scope_findings_summary.md"
    
    u_total = len(df_unique)
    a_total = len(df_all)
    
    method_counts = df_unique["classification_method"].value_counts()
    cb_count = method_counts.get("content_based", 0)
    mo_count = method_counts.get("metadata_only", 0)
    
    scope_counts = df_unique["workflow_scope"].value_counts()
    u_cicd = scope_counts.get("CI_CD", 0)
    u_non = scope_counts.get("Non_CI_CD", 0)
    u_cicd_pct = 100.0 * u_cicd / u_total if u_total else 0.0
    u_non_pct = 100.0 * u_non / u_total if u_total else 0.0
    
    # Remediation by scope (using all rows for decisions)
    remed_rates = {}
    bail_rates = {}
    for scope in ["CI_CD", "Non_CI_CD"]:
        sub = df_all[df_all["workflow_scope"] == scope]
        n = len(sub)
        if n > 0:
            remed_rates[scope] = 100.0 * sub["overall_decision"].eq("REMEDIATE").sum() / n
            bail_rates[scope] = 100.0 * sub["overall_decision"].eq("BAIL").sum() / n
        else:
            remed_rates[scope] = 0.0
            bail_rates[scope] = 0.0
            
    # Expression distribution by scope
    ci_cd_exprs = {}
    non_ci_cd_exprs = {}
    for key in EXPR_ORDER:
        sub = df_all[df_all["expression_key"] == key]
        n = len(sub)
        if n > 0:
            ci_cd_exprs[key] = sub["workflow_scope"].eq("CI_CD").sum() / n
            non_ci_cd_exprs[key] = sub["workflow_scope"].eq("Non_CI_CD").sum() / n
            
    highest_cicd_share_expr = max(ci_cd_exprs, key=ci_cd_exprs.get) if ci_cd_exprs else "N/A"
    highest_non_share_expr = max(non_ci_cd_exprs, key=non_ci_cd_exprs.get) if non_ci_cd_exprs else "N/A"
    
    # Confidence breakdown
    conf_counts = df_unique["classification_confidence"].value_counts()
    high_c = conf_counts.get("high", 0)
    med_c = conf_counts.get("medium", 0)
    low_c = conf_counts.get("low", 0)
    
    # ---------------------------------------------------------------------------
    # Content writing
    # ---------------------------------------------------------------------------
    lines = []
    
    lines.append("# Workflow Scope Classification Summary\n")
    
    lines.append("## Purpose")
    lines.append(
        "Because GitHub Actions is used for both CI/CD pipelines and general repository automation, "
        "we added a post-hoc workflow-scope classification step. Workflows were classified as CI/CD "
        "if their filename, workflow metadata, actions, or shell commands indicated build, test, "
        "deployment, release, packaging, or security scanning behavior. Workflows without these "
        "indicators were classified as non-CI/CD automation.\n"
    )
    
    lines.append("## Dataset")
    lines.append(f"- **Unique classified files:** {u_total:,}")
    lines.append(f"- **Total rows (with duplicates):** {a_total:,}")
    lines.append(f"- **Content-based classifications:** {cb_count:,}")
    lines.append(f"- **Metadata-only classifications:** {mo_count:,}")
    lines.append("")
    
    lines.append("## Scope Breakdown")
    lines.append(f"- **CI/CD Pipelines / DevSecOps:** {u_cicd:,} unique files ({u_cicd_pct:.2f}%)")
    lines.append(f"- **Non-CI/CD Automation / Utility Workflows:** {u_non:,} unique files ({u_non_pct:.2f}%)")
    lines.append("")
    
    lines.append("## Remediation by Scope")
    lines.append(f"- **CI/CD Workflows:**")
    lines.append(f"  - Remediation Rate: {remed_rates.get('CI_CD', 0.0):.2f}%")
    lines.append(f"  - Bail Rate: {bail_rates.get('CI_CD', 0.0):.2f}%")
    lines.append(f"- **Non-CI/CD Workflows:**")
    lines.append(f"  - Remediation Rate: {remed_rates.get('Non_CI_CD', 0.0):.2f}%")
    lines.append(f"  - Bail Rate: {bail_rates.get('Non_CI_CD', 0.0):.2f}%")
    lines.append("")
    
    lines.append("## Expression Distribution by Scope")
    lines.append(f"- **Expression key with highest CI_CD share:** `{highest_cicd_share_expr}` ({100.0 * ci_cd_exprs.get(highest_cicd_share_expr, 0.0):.2f}%)")
    lines.append(f"- **Expression key with highest Non-CI/CD share:** `{highest_non_share_expr}` ({100.0 * non_ci_cd_exprs.get(highest_non_share_expr, 0.0):.2f}%)")
    lines.append("")
    
    lines.append("## Confidence and Limitations")
    lines.append(f"- **High Confidence:** {high_c:,}")
    lines.append(f"- **Medium Confidence:** {med_c:,}")
    lines.append(f"- **Low Confidence:** {low_c:,}")
    lines.append(
        "- This is a rule-based post-hoc classifier. Classifications rely on keyword scoring of path names, "
        "action names, and command scopes. It should be manually audited (using `workflow_scope_classifier_audit_sample.csv`) "
        "before making strong claims in publications."
    )
    lines.append("")
    
    lines.append("## Suggested Report Wording")
    lines.append(
        '> "Because GitHub Actions is used for both CI/CD pipelines and general repository automation, '
        'we added a post-hoc workflow-scope classification step. Workflows were classified as CI/CD if '
        'their filename, workflow metadata, actions, or shell commands indicated build, test, '
        'deployment, release, packaging, or security scanning behavior. Workflows without these '
        'indicators were classified as non-CI/CD automation."'
    )
    lines.append("")
    
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  Saved: {path.name}")


# ---------------------------------------------------------------------------
# Optional Plots
# ---------------------------------------------------------------------------

def make_optional_graphs(
    df_unique: pd.DataFrame,
    df_all: pd.DataFrame,
    out_dir: Path
) -> None:
    """Generate Optional Visualizations using Matplotlib & Seaborn."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import seaborn as sns
    except ImportError:
        print("  [INFO] Matplotlib/Seaborn not installed. Skipping graphs.")
        return
        
    sns.set_theme(style="whitegrid", palette="muted", font_scale=1.1)
    
    # Graph 11: Workflow Scope Distribution (Unique files)
    print("  Generating: 11_workflow_scope_distribution.png")
    fig, ax = plt.subplots(figsize=(6, 5))
    counts = df_unique["workflow_scope"].value_counts()
    bars = ax.bar(counts.index, counts.values, color=["#3498db", "#95a5a6"], edgecolor="white", width=0.6)
    for bar, val in zip(bars, counts.values):
        pct = 100.0 * val / len(df_unique)
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + (0.01 * len(df_unique)),
                f"{val:,}\n({pct:.1f}%)", ha="center", va="bottom", fontsize=10, fontweight="bold")
    ax.set_ylabel("Unique Workflow Files", fontsize=11)
    ax.set_title("Workflow Scope Distribution\n(Deduplicated Files)", fontsize=13, fontweight="bold")
    ax.set_ylim(0, max(counts.values) * 1.15)
    fig.savefig(out_dir / "11_workflow_scope_distribution.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    
    # Graph 12: Remediation Rate by Workflow Scope
    print("  Generating: 12_remediation_rate_by_workflow_scope.png")
    rates = []
    scopes = ["CI_CD", "Non_CI_CD"]
    for s in scopes:
        sub = df_all[df_all["workflow_scope"] == s]
        n = len(sub)
        rate = 100.0 * sub["overall_decision"].eq("REMEDIATE").sum() / n if n else 0.0
        rates.append(rate)
        
    fig, ax = plt.subplots(figsize=(6, 5))
    bars = ax.bar(scopes, rates, color=["#2ecc71", "#e67e22"], edgecolor="white", width=0.6)
    for bar, r in zip(bars, rates):
        ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 1.0,
                f"{r:.2f}%", ha="center", va="bottom", fontsize=11, fontweight="bold")
    ax.set_ylabel("Remediation Rate %", fontsize=11)
    ax.set_title("Remediation Success Rate by Workflow Scope\n(All Confirmed Rows)", fontsize=13, fontweight="bold")
    ax.set_ylim(0, 110)
    fig.savefig(out_dir / "12_remediation_rate_by_workflow_scope.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    
    # Graph 13: Workflow Scope by Expression
    print("  Generating: 13_workflow_scope_by_expression.png")
    # Horizontal grouped bar or stacked bar percentage per expression
    expr_scope = (
        df_all.groupby(["expression_key", "workflow_scope"])
        .size().unstack(fill_value=0)
    )
    # Reindex
    expr_scope = expr_scope.reindex(EXPR_ORDER).fillna(0)
    expr_pct = expr_scope.div(expr_scope.sum(axis=1), axis=0) * 100.0
    
    fig, ax = plt.subplots(figsize=(10, 6))
    x = range(len(EXPR_ORDER))
    bars1 = ax.bar(x, expr_pct["CI_CD"].values, label="CI_CD", color="#3498db", edgecolor="white", width=0.6)
    bars2 = ax.bar(x, expr_pct["Non_CI_CD"].values, bottom=expr_pct["CI_CD"].values, label="Non_CI_CD", color="#95a5a6", edgecolor="white", width=0.6)
    
    ax.set_xticks(x)
    ax.set_xticklabels(EXPR_ORDER, rotation=30, ha="right", fontsize=9)
    ax.set_ylabel("Percentage %", fontsize=11)
    ax.set_title("Workflow Scope Breakdown per Expression Context", fontsize=13, fontweight="bold")
    ax.legend(title="Workflow Scope", bbox_to_anchor=(1.01, 1), loc="upper left")
    ax.set_ylim(0, 115)
    fig.savefig(out_dir / "13_workflow_scope_by_expression.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    warnings.filterwarnings("ignore", category=FutureWarning)
    
    args = parse_args()
    unique_path = Path(args.unique_csv)
    all_path = Path(args.all_csv)
    out_dir = Path(args.out_dir)
    workflow_root = Path(args.workflow_root)
    
    out_dir.mkdir(parents=True, exist_ok=True)
    
    print("\n" + "=" * 70)
    print("  CST AUTO-REMEDIATOR - WORKFLOW SCOPE CLASSIFIER")
    print("=" * 70)
    print(f"  Unique CSV  : {unique_path}")
    print(f"  All CSV     : {all_path}")
    print(f"  Output dir  : {out_dir}")
    print(f"  Workflows   : {workflow_root}")
    print(f"  Strict      : {args.strict}")
    print(f"  Make graphs : {args.make_graphs}")
    
    df_unique, df_all = load_csvs(unique_path, all_path, args.strict)
    
    # Verification checks
    print("\n" + "=" * 70)
    print("  VERIFYING INPUT DATA")
    print("=" * 70)
    print(f"  Unique rows count : {len(df_unique)}")
    print(f"  All rows count    : {len(df_all)}")
    
    if "expression_key" in df_all.columns:
        keys_found = df_all["expression_key"].dropna().unique().tolist()
        print(f"  Expression keys   : {', '.join(keys_found)}")
        for key in ["pr_body", "review_body"]:
            if key in keys_found:
                print(f"  [OK] '{key}' is present in the dataset.")
            else:
                print(f"  [WARNING] '{key}' is NOT present in the dataset.")
                
    # Discovery of local YAMLs
    yaml_files = discover_local_yaml_files(workflow_root)
    yaml_index = build_yaml_index(yaml_files)
    
    # Classification unique
    print("\n" + "=" * 70)
    print("  CLASSIFYING DEDUPLICATED UNIQUE FILES")
    print("=" * 70)
    df_unique_classified = classify_unique_files(df_unique, yaml_index)
    
    # Classification all rows
    print("\n" + "=" * 70)
    print("  CLASSIFYING ALL ROWS (MERGING CLASSIFICATIONS)")
    print("=" * 70)
    df_all_classified = merge_classification_to_all_rows(df_all, df_unique_classified)
    
    # Report breakdown
    cb_count = int(df_unique_classified["classification_method"].eq("content_based").sum())
    mo_count = int(df_unique_classified["classification_method"].eq("metadata_only").sum())
    
    scope_counts = df_unique_classified["workflow_scope"].value_counts()
    u_cicd = scope_counts.get("CI_CD", 0)
    u_non = scope_counts.get("Non_CI_CD", 0)
    
    conf_counts = df_unique_classified["classification_confidence"].value_counts()
    c_high = conf_counts.get("high", 0)
    c_med = conf_counts.get("medium", 0)
    c_low = conf_counts.get("low", 0)
    
    # Final checks warning
    low_pct = 100.0 * c_low / len(df_unique_classified) if len(df_unique_classified) else 0.0
    
    print("\n" + "=" * 70)
    print("  CLASSIFICATION VERIFICATION SUMMARY")
    print("=" * 70)
    print(f"  Content-based classified : {cb_count}")
    print(f"  Metadata-only classified : {mo_count}")
    print(f"  CI_CD count              : {u_cicd} ({100.0 * u_cicd / len(df_unique_classified):.1f}%)")
    print(f"  Non_CI_CD count          : {u_non} ({100.0 * u_non / len(df_unique_classified):.1f}%)")
    print(f"  Confidence - High        : {c_high}")
    print(f"  Confidence - Medium      : {c_med}")
    print(f"  Confidence - Low         : {c_low} ({low_pct:.1f}%)")
    if low_pct > 30.0:
        print("  [WARNING] High proportion (>30%) of low confidence classifications!")
        
    print("\n" + "=" * 70)
    print("  SAVING AND REPORT GENERATION")
    print("=" * 70)
    write_outputs(df_unique_classified, df_all_classified, out_dir)
    write_summary_tables(df_unique_classified, df_all_classified, out_dir)
    write_findings_summary(df_unique_classified, df_all_classified, out_dir)
    
    if args.make_graphs:
        print("\n" + "=" * 70)
        print("  GENERATING OPTIONAL PLOTS")
        print("=" * 70)
        make_optional_graphs(df_unique_classified, df_all_classified, out_dir)
        
    print("\n" + "=" * 70)
    print("  SUCCESSFULLY FINISHED")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
