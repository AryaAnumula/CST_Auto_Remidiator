"""
MutationBoundaryPass validates that a remediation patch only modified the intended target structures.
"""
from typing import List, Any, Set, Tuple
import time

from cst_auto_remediator.gha_verify.report import VerificationContext, VerificationFinding, VerificationDecision
from cst_auto_remediator.gha_verify.passes.invariant_pass import InvariantResult


def get_all_paths(d: Any, path: str = "") -> List[str]:
    paths = []
    if isinstance(d, dict):
        for k, v in d.items():
            new_path = f"{path}.{k}" if path else str(k)
            paths.append(new_path)
            paths.extend(get_all_paths(v, new_path))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            new_path = f"{path}[{i}]"
            paths.append(new_path)
            paths.extend(get_all_paths(v, new_path))
    return paths

def get_differences(d1: Any, d2: Any, path: str = "") -> List[str]:
    """
    Recursively compares two parsed YAML structures and returns a list of semantic paths that differ.
    For simplicity, ignores whitespace differences unless they manifest as structural changes.
    """
    diffs = []
    
    if isinstance(d1, dict) and isinstance(d2, dict):
        all_keys = set(d1.keys()) | set(d2.keys())
        for k in all_keys:
            new_path = f"{path}.{k}" if path else str(k)
            if k not in d1:
                diffs.append(new_path)
                diffs.extend(get_all_paths(d2[k], new_path))
            elif k not in d2:
                diffs.append(new_path)
                diffs.extend(get_all_paths(d1[k], new_path))
            else:
                diffs.extend(get_differences(d1[k], d2[k], new_path))
    elif isinstance(d1, list) and isinstance(d2, list):
        if len(d1) != len(d2):
            diffs.append(path)
        else:
            for i, (v1, v2) in enumerate(zip(d1, d2)):
                new_path = f"{path}[{i}]"
                diffs.extend(get_differences(v1, v2, new_path))
    else:
        # Normalize simple string representations to avoid failing on scalar type wrappers
        if str(d1) != str(d2):
            diffs.append(path)
            
    return diffs


class MutationBoundaryPass:
    def __init__(self):
        self.pass_metrics = {
            "status": "NOT_RUN",
            "failure_reasons": [],
            "warnings": [],
            "latency_ms": 0.0,
            "changed_paths_checked": 0,
            "allowed_paths": [],
            "unexpected_paths": [],
            "mutation_count_expected": 0,
            "mutation_count_observed": 0,
        }

    def run(self, context: VerificationContext, findings: List[VerificationFinding], invariant_results: List[InvariantResult]) -> None:
        start_time = time.perf_counter()
        
        manifest = context.remediation_manifest
        
        # If the texts are exactly the same, no remediation occurred.
        if context.original_yaml == context.remediated_yaml:
            self.pass_metrics["status"] = "SKIPPED"
            self.pass_metrics["failure_reasons"].append("NO_APPLIED_REMEDIATION")
            self.pass_metrics["latency_ms"] = (time.perf_counter() - start_time) * 1000
            return
            
        if manifest is None:
            self.pass_metrics["status"] = "FAIL"
            self.pass_metrics["failure_reasons"].append("MUTATION_MANIFEST_MISSING")
            findings.append(VerificationFinding(
                code="VER200",
                severity=VerificationDecision.FAIL,
                message="Mutation boundary pass failed: no remediation manifest found for applied mutations"
            ))
            self.pass_metrics["latency_ms"] = (time.perf_counter() - start_time) * 1000
            return

        # Build allowed paths from manifest
        allowed_paths: Set[str] = set()
        for m in manifest:
            job_id = m.get("job_id", "")
            step_idx = m.get("step_index", 0)
            env_var = m.get("env_var_name", "")
            
            base_path = f"jobs.{job_id}.steps[{step_idx}]"
            allowed_paths.add(f"{base_path}.run")
            if env_var:
                allowed_paths.add(f"{base_path}.env.{env_var}")
                
        self.pass_metrics["allowed_paths"] = list(allowed_paths)
        self.pass_metrics["mutation_count_expected"] = len(manifest)
        
        # Calculate actual differences
        orig_doc = context.original_ruamel
        rem_doc = context.remediated_ruamel
        
        diffs = get_differences(orig_doc, rem_doc)
        self.pass_metrics["changed_paths_checked"] = len(diffs)
        self.pass_metrics["mutation_count_observed"] = len(diffs)
        
        unexpected_paths = []
        for diff_path in diffs:
            # Check if diff_path is exactly an allowed path or a subpath of an allowed path
            # (e.g., jobs.build.steps[0].run is allowed, jobs.build.steps[0].env is allowed)
            is_allowed = False
            for allowed in allowed_paths:
                if diff_path == allowed:
                    is_allowed = True
                    break
                # diff_path is an ancestor of allowed (e.g. diff_path is 'env', allowed is 'env.BODY')
                if allowed.startswith(diff_path + ".") or allowed.startswith(diff_path + "["):
                    is_allowed = True
                    break
                # diff_path is a descendant of allowed (e.g. diff_path is 'run.something')
                if diff_path.startswith(allowed + ".") or diff_path.startswith(allowed + "["):
                    is_allowed = True
                    break
            
            if not is_allowed:
                unexpected_paths.append(diff_path)
                
        self.pass_metrics["unexpected_paths"] = unexpected_paths
        
        if unexpected_paths:
            self.pass_metrics["status"] = "FAIL"
            self.pass_metrics["failure_reasons"].append("NON_TARGET_STRUCTURE_CHANGED")
            findings.append(VerificationFinding(
                code="VER201",
                severity=VerificationDecision.FAIL,
                message=f"Mutation boundary check failed: Unexpected modifications found at paths: {unexpected_paths}"
            ))
        else:
            self.pass_metrics["status"] = "PASS"
            
        self.pass_metrics["latency_ms"] = (time.perf_counter() - start_time) * 1000
