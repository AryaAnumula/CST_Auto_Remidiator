import argparse
import csv
import sys
from collections import Counter
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Summarize Stage 8 Verification Results")
    parser.add_argument("--batch-dir", required=True, help="Path to batch output directory containing per_file_results.csv")
    args = parser.parse_args()

    batch_dir = Path(args.batch_dir)
    results_csv = batch_dir / "per_file_results.csv"

    if not results_csv.exists():
        print(f"Error: {results_csv} not found.", file=sys.stderr)
        sys.exit(1)

    total_rows = 0
    triage_counts = Counter()
    stage8_decision_counts = Counter()
    
    headline_status = {
        "SyntaxPass": Counter(),
        "SemanticPass": Counter(),
        "SecurityPass": Counter(),
        "EnvBindingPass": Counter(),
        "MutationBoundaryPass": Counter(),
    }
    
    env_binding_failures = Counter()
    mutation_failures = Counter()
    
    actionlint_status = Counter()

    remediated_with_stage8_pass = 0
    remediated_total = 0

    with open(results_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total_rows += 1
            triage = row.get("triage_class", "UNKNOWN")
            triage_counts[triage] += 1
            
            if triage == "CONFIRMED_IN_RUN":
                remediated_total += 1
                decision = row.get("stage8_decision", "NOT_RUN")
                stage8_decision_counts[decision] += 1
                
                if decision in ("PASS", "PASS_WITH_WARNINGS"):
                    remediated_with_stage8_pass += 1

                headline_status["SyntaxPass"][row.get("verify_syntax_status", "NOT_RUN")] += 1
                headline_status["SemanticPass"][row.get("verify_semantic_status", "NOT_RUN")] += 1
                headline_status["SecurityPass"][row.get("verify_security_status", "NOT_RUN")] += 1
                headline_status["EnvBindingPass"][row.get("verify_env_binding_status", "NOT_RUN")] += 1
                headline_status["MutationBoundaryPass"][row.get("verify_mutation_boundary_status", "NOT_RUN")] += 1
                
                if row.get("verify_env_binding_status") == "FAIL":
                    # the CSV doesn't have a dedicated verify_env_binding_failure_reasons column,
                    # but if it fails, it's typically recorded in overall failure reasons. We will skip deep tracking here.
                    env_binding_failures["FAILED"] += 1
                    
                if row.get("verify_mutation_boundary_status") == "FAIL":
                    reasons = row.get("verify_mutation_boundary_failure_reasons", "")
                    for reason in reasons.split(";"):
                        if reason:
                            mutation_failures[reason] += 1
                            
                actionlint_status[row.get("verify_actionlint_status", "NOT_RUN")] += 1

    print(f"==================================================")
    print(f"5-STAGE VERIFICATION SUMMARY")
    print(f"==================================================")
    print(f"Total Rows Checked : {total_rows}")
    print(f"REMEDIATE Rows     : {remediated_total}")
    print(f"BAIL Rows          : {triage_counts.get('BAIL_COMPLEX_EXPRESSION', 0) + triage_counts.get('BAIL_NO_APPLICABLE_STEP', 0)}")
    print(f"SKIP Rows          : {triage_counts.get('SKIPPED_ALREADY_SAFE', 0) + triage_counts.get('SKIPPED_EVAL_SINK', 0)}")
    print(f"")
    print(f"--- Stage 8 Decisions (REMEDIATE rows) ---")
    print(f"PASS               : {stage8_decision_counts.get('PASS', 0)}")
    print(f"PASS_WITH_WARNINGS : {stage8_decision_counts.get('PASS_WITH_WARNINGS', 0)}")
    print(f"FAIL               : {stage8_decision_counts.get('FAIL', 0)}")
    print(f"ERROR/NOT_RUN      : {stage8_decision_counts.get('NOT_RUN', 0) + stage8_decision_counts.get('', 0)}")
    print(f"")
    if remediated_total > 0:
        pass_rate = (remediated_with_stage8_pass / remediated_total) * 100
        print(f"Remediated-Row Verification Pass Rate: {pass_rate:.1f}%")
    
    print(f"")
    print(f"--- Headline Verification Stages ---")
    for stage, counts in headline_status.items():
        print(f"{stage:22} | PASS: {counts.get('PASS', 0):>4} | FAIL: {counts.get('FAIL', 0):>4} | SKIPPED: {counts.get('SKIPPED', 0):>4}")

    print(f"")
    print(f"--- Advisory Stages ---")
    print(f"ActionlintPass         | PASS: {actionlint_status.get('PASS', 0):>4} | FAIL: {actionlint_status.get('FAIL', 0):>4} | SKIPPED: {actionlint_status.get('SKIPPED', 0):>4}")

    if mutation_failures:
        print(f"")
        print(f"--- Mutation Boundary Failures ---")
        for reason, count in mutation_failures.most_common():
            print(f"  {reason}: {count}")

    print(f"==================================================")


if __name__ == "__main__":
    main()
