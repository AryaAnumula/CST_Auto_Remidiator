#!/usr/bin/env python3
"""
CLI entry point for CST Auto-Remediator.
Wraps the 8-stage compiler pipeline to detect and repair GitHub Actions command injection.
"""

import sys
import time
import json
import traceback
import argparse
from pathlib import Path

# Add src to sys.path to allow imports without pip install
sys.path.insert(0, str(Path(__file__).parent / "src"))

# 1. Early check for --quiet flag to suppress all output, including import errors
is_quiet = "--quiet" in sys.argv

def log(*args, **kwargs):
    if not is_quiet:
        print(*args, **kwargs)

def log_error(*args, **kwargs):
    if not is_quiet:
        print(*args, file=sys.stderr, **kwargs)

# 2. Try importing the compiler package
try:
    from cst_auto_remediator import remediate_file, verify_output, VerificationContext
except ImportError as e:
    log_error("Error: Failed to import cst_auto_remediator.")
    log_error("Please make sure the package is installed in your python environment.")
    log_error("Run: pip install -e .")
    sys.exit(2)


class QuietArgumentParser(argparse.ArgumentParser):
    """Custom ArgumentParser to respect the quiet flag on argument parsing errors."""
    def error(self, message):
        if not is_quiet:
            sys.stderr.write(f"error: {message}\n")
            self.print_help(sys.stderr)
        sys.exit(2)


def serialize_verification_report(report):
    """Serializes the VerificationReport object to a JSON-compatible dictionary."""
    findings = []
    if hasattr(report, "findings") and report.findings:
        for f in report.findings:
            severity_val = ""
            if hasattr(f, "severity"):
                severity_val = f.severity.value if hasattr(f.severity, "value") else str(f.severity)
            findings.append({
                "code": getattr(f, "code", ""),
                "severity": severity_val,
                "message": getattr(f, "message", ""),
                "path": getattr(f, "path", None),
            })

    invariant_results = []
    raw_invariants = getattr(report, "invariant_results", [])
    if raw_invariants:
        for r in raw_invariants:
            code_val = ""
            if hasattr(r, "code"):
                code_val = r.code.value if hasattr(r.code, "value") else str(r.code)
            decision_val = ""
            if hasattr(r, "decision"):
                decision_val = r.decision.value if hasattr(r.decision, "value") else str(r.decision)
            invariant_results.append({
                "code": code_val,
                "name": getattr(r, "name", ""),
                "decision": decision_val,
                "details": getattr(r, "details", None),
            })

    stats = {
        "total_invariants_checked": 0,
        "passed_invariants": 0,
        "failed_invariants": 0,
        "execution_time_ms": 0.0
    }
    if hasattr(report, "stats") and report.stats:
        s = report.stats
        stats["total_invariants_checked"] = getattr(s, "total_invariants_checked", 0)
        stats["passed_invariants"] = getattr(s, "passed_invariants", 0)
        stats["failed_invariants"] = getattr(s, "failed_invariants", 0)
        stats["execution_time_ms"] = getattr(s, "execution_time_ms", 0.0)
        
        if hasattr(s, "findings_by_severity") and s.findings_by_severity:
            findings_by_severity = {}
            for k, v in s.findings_by_severity.items():
                k_str = k.value if hasattr(k, "value") else str(k)
                findings_by_severity[k_str] = v
            stats["findings_by_severity"] = findings_by_severity

    decision_val = ""
    if hasattr(report, "decision"):
        decision_val = report.decision.value if hasattr(report.decision, "value") else str(report.decision)

    out = {
        "decision": decision_val,
        "findings": findings,
        "invariantResults": invariant_results,
        "stats": stats,
    }
    
    for attr in ("summary", "compiler_version", "verifier_version", "timestamp", "block_scalar_metrics", "headline_passes", "advisory_passes"):
        if hasattr(report, attr):
            out[attr] = getattr(report, attr)
            
    return out


def main():
    parser = QuietArgumentParser(description="CST Auto-Remediator CLI")
    parser.add_argument("input", help="Path to the .yml or .yaml workflow file")
    parser.add_argument("--out-dir", help="Directory to write outputs (default: same dir as input)")
    parser.add_argument("--no-verify", action="store_true", help="Skip Stage 8 verification")
    parser.add_argument("--json-only", action="store_true", help="Do not write the patched YAML file")
    parser.add_argument("--quiet", action="store_true", help="Suppress all terminal output")
    parser.add_argument("--strict-actionlint", action="store_true", help="Make actionlint failure fatal")

    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists() or not input_path.is_file():
        log_error(f"Error: Input file does not exist: {args.input}")
        sys.exit(2)

    # Determine output directory
    if args.out_dir:
        out_dir = Path(args.out_dir)
    else:
        out_dir = input_path.parent

    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        log_error(f"Error: Failed to create output directory {out_dir}: {e}")
        sys.exit(2)

    absolute_input_path = str(input_path.resolve())

    latency_start = time.perf_counter()
    pipeline_failed = False
    pipeline_error_msg = ""
    yaml_out = None
    report = []
    context = None

    # Call the remediate_file pipeline
    try:
        if args.no_verify:
            yaml_out, report = remediate_file(input_path, return_context=False)
        else:
            yaml_out, report, context = remediate_file(input_path, return_context=True)
        pipeline_latency_ms = (time.perf_counter() - latency_start) * 1000.0
    except Exception as e:
        pipeline_latency_ms = (time.perf_counter() - latency_start) * 1000.0
        pipeline_failed = True
        tb_str = traceback.format_exc()
        pipeline_error_msg = f"{str(e)}\n{tb_str}"

    if pipeline_failed:
        # Write analysis report JSON representing unexpected failure
        analysis_report = {
            "file": absolute_input_path,
            "decision": "ERROR",
            "error": pipeline_error_msg,
            "diagnostics": [],
            "metrics": {
                "expression_count": 0,
                "trusted_count": 0,
                "untrusted_count": 0,
                "ambiguous_count": 0,
                "patched_count": 0,
                "skipped_count": 0,
                "bailed_count": 0,
                "bailout_codes": "",
                "has_eval_sink": False,
                "has_subshell": False,
                "has_heredoc": False,
                "has_block_scalar": False,
                "has_already_remediated": False,
                "steps_affected": 0,
                "jobs_affected": 0,
                "scalar_types_seen": "",
                "pipeline_latency_ms": pipeline_latency_ms
            }
        }
        try:
            with open(out_dir / "analysis_report.json", "w", encoding="utf-8") as f:
                json.dump(analysis_report, f, indent=2)
        except Exception as write_err:
            log_error(f"Error: Failed to write analysis_report.json: {write_err}")

        # Write stub for verification report
        verification_report = {
            "decision": "NOT_RUN",
            "findings": [],
            "invariantResults": [],
            "stats": {
                "total_invariants_checked": 0,
                "passed_invariants": 0,
                "failed_invariants": 0,
                "execution_time_ms": 0
            }
        }
        try:
            with open(out_dir / "verification_report.json", "w", encoding="utf-8") as f:
                json.dump(verification_report, f, indent=2)
        except Exception as write_err:
            log_error(f"Error: Failed to write verification_report.json: {write_err}")

        sys.exit(2)

    diagnostics = report if report is not None else []

    # Compute metrics from scratch based on diagnostics returned by pipeline
    expression_count = sum(1 for d in diagnostics if d.get("expression_text") is not None)
    trusted_count = sum(1 for d in diagnostics if d.get("classification") == "TRUSTED")
    untrusted_count = sum(1 for d in diagnostics if d.get("classification") == "UNTRUSTED")
    ambiguous_count = sum(1 for d in diagnostics if d.get("classification") == "AMBIGUOUS")
    patched_count = sum(1 for d in diagnostics if d.get("action") == "PATCHED")
    skipped_count = sum(1 for d in diagnostics if d.get("action") == "SKIPPED")
    bailed_count = sum(1 for d in diagnostics if d.get("action") == "BAILED")

    # Deduplicated semicolon-joined list of reason codes for bailed sites
    bailout_codes_list = []
    for d in diagnostics:
        if d.get("action") == "BAILED" and d.get("reason"):
            r = str(d.get("reason"))
            if r not in bailout_codes_list:
                bailout_codes_list.append(r)
    bailout_codes = ";".join(bailout_codes_list)

    has_eval_sink = any(d.get("reason") in ("SINK_EVAL", "EVAL_SINK", "B03") for d in diagnostics)
    has_subshell = any(d.get("reason") in ("SINK_COMMAND_SUBSTITUTION", "NESTED_SUBSHELL_MULTILINE", "B02") for d in diagnostics)
    has_heredoc = any(d.get("reason") in ("HEREDOC_DELIMITER", "B01") for d in diagnostics)
    has_block_scalar = any(d.get("scalar_type") == "block" for d in diagnostics)
    has_already_remediated = any(d.get("action") == "SKIPPED" and d.get("reason") == "ALREADY_REMEDIATED" for d in diagnostics)

    # count of distinct steps affected: (job_id, step) where action is PATCHED
    steps_affected_set = set()
    for d in diagnostics:
        if d.get("action") == "PATCHED":
            job_id = d.get("job_id")
            step_idx = d.get("step")
            if job_id is not None and step_idx is not None:
                steps_affected_set.add((job_id, step_idx))
    steps_affected = len(steps_affected_set)

    # count of distinct jobs affected: job_id where action is PATCHED
    jobs_affected_set = set()
    for d in diagnostics:
        if d.get("action") == "PATCHED":
            job_id = d.get("job_id")
            if job_id is not None:
                jobs_affected_set.add(job_id)
    jobs_affected = len(jobs_affected_set)

    # semicolon-joined list of distinct scalar types seen
    scalar_types_list = []
    for d in diagnostics:
        st = d.get("scalar_type")
        if st and st not in scalar_types_list:
            scalar_types_list.append(st)
    scalar_types_seen = ";".join(sorted(scalar_types_list))

    # Decision logic
    if patched_count > 0:
        decision = "REMEDIATE"
    elif bailed_count > 0:
        decision = "BAIL"
    else:
        decision = "SKIP"

    # Assemble analysis_report dict
    # NOTE on bailout_count bug: In backend/app/compiler/mapper.py, the existing 
    # calculate_analyze_metrics function computes 'bailout_count' by including 
    # expressions with d.reason == "BLOCK_SCALAR_OUT_OF_SCOPE" even though they 
    # are mapped to action == "SKIPPED" in pipeline.py. Thus, the raw bailout_count 
    # overcounts expression-level bailouts. To fix this, we strictly recompute 
    # bailed_count here by counting only diagnostics where action == "BAILED".
    analysis_report = {
        "file": absolute_input_path,
        "decision": decision,
        "diagnostics": diagnostics,
        "metrics": {
            "expression_count": expression_count,
            "trusted_count": trusted_count,
            "untrusted_count": untrusted_count,
            "ambiguous_count": ambiguous_count,
            "patched_count": patched_count,
            "skipped_count": skipped_count,
            "bailed_count": bailed_count,
            "bailout_codes": bailout_codes,
            "has_eval_sink": has_eval_sink,
            "has_subshell": has_subshell,
            "has_heredoc": has_heredoc,
            "has_block_scalar": has_block_scalar,
            "has_already_remediated": has_already_remediated,
            "steps_affected": steps_affected,
            "jobs_affected": jobs_affected,
            "scalar_types_seen": scalar_types_seen,
            "pipeline_latency_ms": pipeline_latency_ms
        }
    }

    # Execute Stage 8 verifier or output stub
    verification_report_data = None
    if args.no_verify or yaml_out is None:
        verification_report_data = {
            "decision": "NOT_RUN",
            "findings": [],
            "invariantResults": [],
            "stats": {
                "total_invariants_checked": 0,
                "passed_invariants": 0,
                "failed_invariants": 0,
                "execution_time_ms": 0
            }
        }
    else:
        try:
            report_obj = verify_output(context, strict_actionlint=args.strict_actionlint)
            verification_report_data = serialize_verification_report(report_obj)
        except Exception as e:
            tb_str = traceback.format_exc()
            verification_report_data = {
                "decision": "ERROR",
                "error": f"{str(e)}\n{tb_str}",
                "findings": [],
                "invariantResults": [],
                "stats": {
                    "total_invariants_checked": 0,
                    "passed_invariants": 0,
                    "failed_invariants": 0,
                    "execution_time_ms": 0
                }
            }

    # Write output files to out_dir
    try:
        with open(out_dir / "analysis_report.json", "w", encoding="utf-8") as f:
            json.dump(analysis_report, f, indent=2)
    except Exception as e:
        log_error(f"Error: Failed to write analysis_report.json: {e}")
        sys.exit(2)

    try:
        with open(out_dir / "verification_report.json", "w", encoding="utf-8") as f:
            json.dump(verification_report_data, f, indent=2)
    except Exception as e:
        log_error(f"Error: Failed to write verification_report.json: {e}")
        sys.exit(2)

    if patched_count > 0 and not args.json_only:
        try:
            with open(out_dir / "remediated.yml", "w", encoding="utf-8") as f:
                f.write(yaml_out)
        except Exception as e:
            log_error(f"Error: Failed to write remediated.yml: {e}")
            sys.exit(2)

    # Exit codes: 
    # 1 = file-level bail (yaml_out is None)
    # 0 = success
    if yaml_out is None:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
