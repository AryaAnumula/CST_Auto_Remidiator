import sys
import time
import os
from pathlib import Path

# Add src to sys.path
workspace_src = Path(__file__).resolve().parents[1] / "src"
if str(workspace_src) not in sys.path:
    sys.path.insert(0, str(workspace_src))

from cst_auto_remediator import remediate_file, verify_output
from cst_auto_remediator.ingest import ingest
from cst_auto_remediator.models import IngestFailure

workflow_paths = [
    # Inputs
    ("benchmark.yml", "testing/inputs/benchmark.yml"),
    ("testing2.yml", "testing/inputs/testing2.yml"),
    ("multi_step_mixed.yml", "testing/inputs/multi_step_mixed.yml"),
    ("partial_env_run_only.yml", "testing/inputs/partial_env_run_only.yml"),
    
    # YAML boundaries
    ("anchors_aliases.yml", "edge_cases/yaml_boundaries/anchors_aliases.yml"),
    ("block_scalars.yml", "edge_cases/yaml_boundaries/block_scalars.yml"),
    ("comments.yml", "edge_cases/yaml_boundaries/comments.yml"),
    ("empty.yml", "edge_cases/yaml_boundaries/empty.yml"),
    ("line_endings.yml", "edge_cases/yaml_boundaries/line_endings.yml"),
    ("unicode_emojis.yml", "edge_cases/yaml_boundaries/unicode_emojis.yml"),
    
    # Security
    ("already_remediated.yml", "edge_cases/security/already_remediated.yml"),
    ("command_injection.yml", "edge_cases/security/command_injection.yml"),
    ("gobang.yml", "edge_cases/security/gobang.yml"),
    ("unsupported_shells.yml", "edge_cases/security/unsupported_shells.yml"),
    
    # Expressions
    ("escaped_malformed.yml", "edge_cases/expressions/escaped_malformed.yml"),
    ("nested_adjacent.yml", "edge_cases/expressions/nested_adjacent.yml"),
    ("quoted_block.yml", "edge_cases/expressions/quoted_block.yml"),
    
    # GHA features
    ("env_scopes.yml", "edge_cases/gha_features/env_scopes.yml"),
    ("matrix_defaults.yml", "edge_cases/gha_features/matrix_defaults.yml"),
    ("multi_job_steps.yml", "edge_cases/gha_features/multi_job_steps.yml"),
    ("reusable_composite.yml", "edge_cases/gha_features/reusable_composite.yml"),
]

print("# Regression & Performance Audit Execution Results")
print("| Workflow File | Size (Bytes) | Ingest | Remediate Time | Verify Time | Decision | Invariants | Status |")
print("|---|---|---|---|---|---|---|---|")

for name, rel_path in workflow_paths:
    full_path = Path(__file__).resolve().parents[1] / rel_path
    if not full_path.exists():
        print(f"| {name} | N/A | Missing file | - | - | - | - | FAIL |")
        continue
        
    size_bytes = full_path.stat().st_size
    
    # Check Ingest
    ingest_res = ingest(full_path)
    if isinstance(ingest_res, IngestFailure):
        print(f"| {name} | {size_bytes} | FAILED | - | - | BAILOUT | - | PASS (EXPECTED) |")
        continue
        
    # Remediate
    t0 = time.perf_counter()
    try:
        remediated_yaml, report, context = remediate_file(full_path, return_context=True)
        t1 = time.perf_counter()
        rem_time_ms = (t1 - t0) * 1000.0
    except Exception as exc:
        print(f"| {name} | {size_bytes} | OK | CRASH: {str(exc)} | - | - | - | FAIL |")
        continue
        
    # Verify
    t_v0 = time.perf_counter()
    try:
        verify_res = verify_output(context)
        t_v1 = time.perf_counter()
        verify_time_ms = (t_v1 - t_v0) * 1000.0
        decision = verify_res.decision.value
        total_inv = len(verify_res.invariant_results)
        passed_inv = sum(1 for r in verify_res.invariant_results if r.decision.value == "PASS")
        inv_str = f"{passed_inv}/{total_inv}"
        status = "PASS" if verify_res.decision.value in ("PASS", "WARNING", "SKIP") else "FAIL"
    except Exception as exc:
        print(f"| {name} | {size_bytes} | OK | {rem_time_ms:.2f}ms | CRASH: {str(exc)} | - | - | FAIL |")
        continue
        
    print(f"| {name} | {size_bytes} | OK | {rem_time_ms:.2f}ms | {verify_time_ms:.2f}ms | {decision} | {inv_str} | {status} |")
