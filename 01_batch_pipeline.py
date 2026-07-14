#!/usr/bin/env python3
"""
01_batch_pipeline.py — Standalone batch testing pipeline for CST Auto-Remediator.
Downloads GHA workflows from GitHub, runs remediation, and compiles results.
"""

import sys
import os
import csv
import re
import time
import json
import hashlib
import tempfile
import argparse
import subprocess
import base64
from pathlib import Path
import requests

def get_github_token():
    """Retrieve GitHub token using gh auth token or GITHUB_TOKEN env var."""
    try:
        res = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True)
        token = res.stdout.strip()
        if token:
            return token
    except Exception:
        pass
    
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        return token
    return None


def convert_to_contents_api(url: str) -> str:
    """Translate github.com blob URL to Contents API URL."""
    pattern = r"https?://github\.com/([^/]+/[^/]+)/blob/([^/]+)/(.+)"
    match = re.match(pattern, url)
    if not match:
        raise ValueError(f"Invalid GitHub blob URL format: {url}")
    repo = match.group(1)
    ref = match.group(2)
    path = match.group(3)
    return f"https://api.github.com/repos/{repo}/contents/{path}?ref={ref}"


def fetch_github_file(url: str, token: str | None, sleep_between_calls: float) -> bytes:
    """Fetch file content from GitHub Contents API with rate-limiting and 5xx retries."""
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
        
    api_url = convert_to_contents_api(url)
    
    max_retries = 5
    retry_count = 0
    backoff_factor = 2
    
    while True:
        if sleep_between_calls > 0:
            time.sleep(sleep_between_calls)
            
        try:
            resp = requests.get(api_url, headers=headers, timeout=30)
        except Exception as e:
            raise Exception(f"HTTP request failed: {e}")
            
        if resp.status_code == 200:
            try:
                data = resp.json()
                content_b64 = data.get("content", "")
                content_b64 = content_b64.replace("\n", "").replace("\r", "")
                raw_bytes = base64.b64decode(content_b64)
                if raw_bytes.startswith(b"\xef\xbb\xbf"):
                    raw_bytes = raw_bytes[3:]
                return raw_bytes
            except Exception as e:
                raise Exception(f"Failed to decode base64 content: {e}")
                
        elif resp.status_code in (403, 429) and ("rate limit" in resp.text.lower() or "rate_limit" in resp.text.lower()):
            retry_after_str = resp.headers.get("Retry-After")
            try:
                retry_after = int(retry_after_str)
            except (TypeError, ValueError):
                retry_after = 60
            sleep_time = retry_after + 2
            print(f"Rate limited. Sleeping for {sleep_time}s...", file=sys.stderr)
            time.sleep(sleep_time)
            continue
            
        elif 500 <= resp.status_code < 600:
            retry_count += 1
            if retry_count > max_retries:
                raise Exception(f"HTTP {resp.status_code} after {max_retries} retries")
            sleep_time = (backoff_factor ** retry_count) + 1
            print(f"HTTP {resp.status_code} error. Retrying in {sleep_time}s...", file=sys.stderr)
            time.sleep(sleep_time)
            continue
            
        else:
            raise Exception(f"HTTP {resp.status_code}: {resp.text}")


def get_sanitized_dirname(repo: str, file_path: str) -> str:
    """Sanitize repo + file_path for safe directory naming."""
    combined = f"{repo}_{file_path}"
    sanitized = re.sub(r"[^A-Za-z0-9_\-\.]", "_", combined)
    return sanitized[:80]


def make_csv_row(
    row_number, query_expression, repo, file_path, link,
    sha256="", file_size_bytes=0, triage_class="",
    analysis_report=None, verification_report=None, pipeline_error=""
):
    """Compile the per-file results CSV row data matching the target schema."""
    if triage_class == "CONFIRMED_IN_RUN" and analysis_report and verification_report:
        metrics = analysis_report.get("metrics", {})
        stats = verification_report.get("stats", {})
        
        pipeline_latency = metrics.get("pipeline_latency_ms", 0.0)
        stage8_latency = stats.get("execution_time_ms", 0.0)
        total_latency = pipeline_latency + stage8_latency
        
        headline_passes = verification_report.get("headline_passes", {})
        advisory_passes = verification_report.get("advisory_passes", {})
        
        syntax = headline_passes.get("syntax_pass", {})
        semantic = headline_passes.get("semantic_pass", {})
        security = headline_passes.get("security_pass", {})
        env_binding = headline_passes.get("env_binding_pass", {})
        mutation = headline_passes.get("mutation_boundary_pass", {})
        
        actionlint = advisory_passes.get("actionlint_pass", {})
        
        warning_count = 0
        if verification_report.get("decision") == "PASS_WITH_WARNINGS":
            warning_count = len(env_binding.get("warnings", [])) + len(mutation.get("warnings", []))

        failure_reasons = []
        for p in [syntax, semantic, security, env_binding, mutation]:
            if p.get("failure_reasons"):
                failure_reasons.extend(p["failure_reasons"])
                
        return [
            row_number,
            query_expression,
            repo,
            file_path,
            link,
            sha256,
            file_size_bytes,
            triage_class,
            metrics.get("expression_count", 0),
            metrics.get("trusted_count", 0),
            metrics.get("untrusted_count", 0),
            metrics.get("ambiguous_count", 0),
            metrics.get("patched_count", 0),
            metrics.get("skipped_count", 0),
            metrics.get("bailed_count", 0),
            analysis_report.get("decision", ""),
            metrics.get("bailout_codes", ""),
            metrics.get("has_eval_sink", False),
            metrics.get("has_subshell", False),
            metrics.get("has_heredoc", False),
            metrics.get("has_block_scalar", False),
            metrics.get("has_already_remediated", False),
            metrics.get("steps_affected", 0),
            metrics.get("jobs_affected", 0),
            metrics.get("scalar_types_seen", ""),
            verification_report.get("decision", ""),
            stats.get("passed_invariants", 0),
            stats.get("failed_invariants", 0),
            pipeline_latency,
            stage8_latency,
            total_latency,
            pipeline_error,
            syntax.get("status", "NOT_RUN"),
            semantic.get("status", "NOT_RUN"),
            security.get("status", "NOT_RUN"),
            env_binding.get("status", "NOT_RUN"),
            mutation.get("status", "NOT_RUN"),
            ";".join(mutation.get("failure_reasons", [])),
            actionlint.get("status", "NOT_RUN"),
            actionlint.get("actionlint_exit_code", ""),
            actionlint.get("actionlint_runtime_ms", 0.0)
        ]
    else:
        return [
            row_number,
            query_expression,
            repo,
            file_path,
            link,
            sha256,
            file_size_bytes,
            triage_class,
            "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "",
            pipeline_error,
            "", "", "", "", "", "", "", "", ""
        ]


def log_pipeline_error(errors_log_path, link, error_message):
    """Log fetch or pipeline execution error to errors.log."""
    try:
        with open(errors_log_path, "a", encoding="utf-8") as f:
            f.write(f"{link} : {error_message}\n")
    except Exception as e:
        print(f"Error logging to errors.log: {e}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description="Batch testing pipeline for CST Auto-Remediator")
    parser.add_argument("--confirmed", required=True, help="Path to confirmed_*.csv")
    parser.add_argument("--expression", required=True, help="Target GHA expression")
    parser.add_argument("--cli-path", required=True, help="Absolute path to cli.py")
    parser.add_argument("--out-dir", required=True, help="Directory for all outputs")
    parser.add_argument("--no-verify", action="store_true", help="Skip Stage 8 verification")
    parser.add_argument("--strict-actionlint", action="store_true", help="Make actionlint failure fatal")
    parser.add_argument("--sleep", type=float, default=0.3, help="Sleep between GitHub API calls")
    parser.add_argument("--start", type=int, default=0, help="Resume from this row index (0-based)")
    parser.add_argument("--limit", type=int, default=None, help="Stop processing after that many rows")

    args = parser.parse_args()

    confirmed_csv_path = Path(args.confirmed)
    if not confirmed_csv_path.exists():
        print(f"Error: Confirmed CSV not found: {args.confirmed}", file=sys.stderr)
        sys.exit(2)

    cli_path = Path(args.cli_path)
    if not cli_path.exists():
        print(f"Error: cli.py not found at path: {args.cli_path}", file=sys.stderr)
        sys.exit(2)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    
    run_logs_dir = out_dir / "run_logs"
    run_logs_dir.mkdir(parents=True, exist_ok=True)
    
    errors_log_path = out_dir / "errors.log"
    results_csv_path = out_dir / "per_file_results.csv"

    # Resume support: read existing results link column
    existing_links = set()
    if results_csv_path.exists():
        try:
            with open(results_csv_path, "r", encoding="utf-8", newline="") as f:
                reader = csv.reader(f)
                header = next(reader, None)
                if header:
                    for row in reader:
                        if len(row) > 4:
                            existing_links.add(row[4])
            print(f"Resume support: found {len(existing_links)} already processed links in {results_csv_path.name}.", file=sys.stderr)
        except Exception as e:
            print(f"Warning: Failed to read existing {results_csv_path.name}: {e}. Starting fresh.", file=sys.stderr)

    # Initialize CSV header if needed
    headers = [
        "row_number", "query_expression", "repo", "file_path", "link",
        "sha256", "file_size_bytes", "triage_class", "total_expressions",
        "trusted_count", "untrusted_count", "ambiguous_count", "patched_count",
        "skipped_count", "bailed_count", "overall_decision", "bailout_codes",
        "has_eval_sink", "has_subshell", "has_heredoc", "has_block_scalar",
        "has_already_remediated", "steps_affected", "jobs_affected",
        "scalar_types_seen", "stage8_decision", "stage8_passed", "stage8_failed",
        "pipeline_latency_ms", "stage8_latency_ms", "total_latency_ms", "pipeline_error",
        "verify_syntax_status", "verify_semantic_status", "verify_security_status", "verify_env_binding_status",
        "verify_mutation_boundary_status", "verify_mutation_boundary_failure_reasons",
        "verify_actionlint_status", "verify_actionlint_exit_code", "verify_actionlint_runtime_ms"
    ]
    if not results_csv_path.exists():
        try:
            with open(results_csv_path, "w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
        except Exception as e:
            print(f"Error: Failed to write CSV header: {e}", file=sys.stderr)
            sys.exit(2)

    token = get_github_token()
    if not token:
        print("Warning: No GitHub authentication token found. Running unauthenticated (limit: 60 req/hour).", file=sys.stderr)

    # Read and parse input CSV matching rows (verdict in CONFIRMED_IN_RUN or CONFIRMED_RUN_INJECTION)
    matching_rows = []
    try:
        with open(confirmed_csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                verdict = row.get("verdict", "")
                if verdict in ("CONFIRMED_IN_RUN", "CONFIRMED_RUN_INJECTION"):
                    matching_rows.append(row)
    except Exception as e:
        print(f"Error: Failed to read confirmed CSV {confirmed_csv_path}: {e}", file=sys.stderr)
        sys.exit(2)

    skipped_on_startup = sum(1 for r in matching_rows if r.get("link") in existing_links)
    if skipped_on_startup > 0:
        print(f"Resume support: Skipping {skipped_on_startup} matching links already present in results CSV.", file=sys.stderr)

    total_matching = len(matching_rows)
    processed_count = 0
    
    stats_processed = 0
    stats_patched = 0
    stats_bailed = 0
    stats_errors = 0

    start_idx = args.start
    if start_idx >= total_matching:
        print(f"Start index {start_idx} is beyond total matching rows ({total_matching}). Nothing to do.", file=sys.stderr)

    for idx in range(start_idx, total_matching):
        if args.limit is not None and processed_count >= args.limit:
            break
            
        row = matching_rows[idx]
        link = row.get("link", "")
        repo = row.get("repo", "")
        file_path = row.get("file_path") or row.get("location") or ""
        
        if link in existing_links:
            continue
            
        processed_count += 1
        stats_processed += 1
        
        print(f"[{idx + 1}/{total_matching}] {repo}  {file_path}")
        
        sha256_hex = ""
        file_size_bytes = 0
        triage_class = ""
        pipeline_error = ""
        analysis_report = None
        verification_report = None
        
        # 1. Download file content
        try:
            raw_bytes = fetch_github_file(link, token, args.sleep)
            file_size_bytes = len(raw_bytes)
            sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        except Exception as fetch_err:
            triage_class = "FETCH_ERROR"
            pipeline_error = str(fetch_err)
            stats_errors += 1
            log_pipeline_error(errors_log_path, link, pipeline_error)
            
            row_num = len(existing_links) + stats_processed
            row_data = make_csv_row(
                row_number=row_num,
                query_expression=args.expression,
                repo=repo,
                file_path=file_path,
                link=link,
                sha256="",
                file_size_bytes=0,
                triage_class=triage_class,
                pipeline_error=pipeline_error
            )
            with open(results_csv_path, "a", encoding="utf-8", newline="") as csv_f:
                writer = csv.writer(csv_f)
                writer.writerow(row_data)
                csv_f.flush()
                
            print(f"  FETCH_ERROR | {pipeline_error}")
            continue

        # 2. Setup safe directories
        safe_dirname = get_sanitized_dirname(repo, file_path)
        per_file_out_dir = run_logs_dir / safe_dirname
        per_file_out_dir.mkdir(parents=True, exist_ok=True)
        
        # 3. Invoke cli.py in subprocess
        tmp_fd, tmp_path_str = tempfile.mkstemp(suffix=".yml")
        cli_success = False
        try:
            with os.fdopen(tmp_fd, "wb") as tmp_f:
                tmp_f.write(raw_bytes)
                
            cmd = [
                sys.executable,
                str(cli_path),
                tmp_path_str,
                "--out-dir",
                str(per_file_out_dir),
                "--json-only",
                "--quiet"
            ]
            if args.no_verify:
                cmd.append("--no-verify")
            if args.strict_actionlint:
                cmd.append("--strict-actionlint")
                
            cli_res = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
            
            analysis_json_path = per_file_out_dir / "analysis_report.json"
            verification_json_path = per_file_out_dir / "verification_report.json"
            
            if not analysis_json_path.exists() or not verification_json_path.exists():
                triage_class = "PIPELINE_ERROR"
                pipeline_error = f"CLI failed to produce reports. Exit: {cli_res.returncode}. Stdout: {cli_res.stdout.strip()}. Stderr: {cli_res.stderr.strip()}"
            else:
                try:
                    with open(analysis_json_path, "r", encoding="utf-8") as json_f:
                        analysis_report = json.load(json_f)
                    with open(verification_json_path, "r", encoding="utf-8") as json_f:
                        verification_report = json.load(json_f)
                    triage_class = "CONFIRMED_IN_RUN"
                    cli_success = True
                except Exception as json_err:
                    triage_class = "PIPELINE_ERROR"
                    pipeline_error = f"Failed to parse report JSON: {json_err}"
                    
        except subprocess.TimeoutExpired:
            triage_class = "PIPELINE_ERROR"
            pipeline_error = "timeout after 120s"
        except Exception as cli_err:
            triage_class = "PIPELINE_ERROR"
            pipeline_error = f"CLI execution failed: {cli_err}"
        finally:
            try:
                os.unlink(tmp_path_str)
            except Exception:
                pass

        # 4. Process pipeline outcome and log
        if not cli_success:
            stats_errors += 1
            log_pipeline_error(errors_log_path, link, pipeline_error)
            row_num = len(existing_links) + stats_processed
            row_data = make_csv_row(
                row_number=row_num,
                query_expression=args.expression,
                repo=repo,
                file_path=file_path,
                link=link,
                sha256=sha256_hex,
                file_size_bytes=file_size_bytes,
                triage_class=triage_class,
                pipeline_error=pipeline_error
            )
            print(f"  PIPELINE_ERROR | {pipeline_error}")
        else:
            overall_decision = analysis_report.get("decision", "")
            patched_count = analysis_report.get("metrics", {}).get("patched_count", 0)
            bailed_count = analysis_report.get("metrics", {}).get("bailed_count", 0)
            stage8_decision = verification_report.get("decision", "")
            
            if patched_count > 0:
                stats_patched += 1
            elif bailed_count > 0:
                stats_bailed += 1
                
            metrics = analysis_report.get("metrics", {})
            stats = verification_report.get("stats", {})
            pipeline_latency = metrics.get("pipeline_latency_ms", 0.0)
            stage8_latency = stats.get("execution_time_ms", 0.0)
            total_latency_ms = pipeline_latency + stage8_latency
            
            row_num = len(existing_links) + stats_processed
            row_data = make_csv_row(
                row_number=row_num,
                query_expression=args.expression,
                repo=repo,
                file_path=file_path,
                link=link,
                sha256=sha256_hex,
                file_size_bytes=file_size_bytes,
                triage_class=triage_class,
                analysis_report=analysis_report,
                verification_report=verification_report
            )
            print(f"  {overall_decision} | patched={patched_count} bailed={bailed_count} stage8={stage8_decision}  ({int(total_latency_ms)}ms)")

        # Save to CSV immediately
        try:
            with open(results_csv_path, "a", encoding="utf-8", newline="") as csv_f:
                writer = csv.writer(csv_f)
                writer.writerow(row_data)
                csv_f.flush()
        except Exception as write_err:
            print(f"Error: Failed to append to results CSV: {write_err}", file=sys.stderr)

    print(f"Done. Processed: {stats_processed} | Patched: {stats_patched} | Bailed: {stats_bailed} | Errors: {stats_errors}")
    print(f"Results: {results_csv_path.resolve()}")


if __name__ == "__main__":
    main()
