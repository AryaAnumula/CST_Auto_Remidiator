"""
Pass 8.4: EnvBindingPass.
"""

from __future__ import annotations
import re

from cst_auto_remediator.gha_verify.report import (
    VerificationContext,
    VerificationFinding,
    InvariantResult,
    VerificationDecision,
    InvariantCode,
)


class EnvBindingPass:
    def __init__(self):
        self.pass_metrics = {
            "status": "PASS",
            "check_count": 0,
            "failure_count": 0,
            "warnings": [],
            "failure_reasons": [],
            "latency_ms": 0.0,
            "bindings_checked": 0,
            "direct_interpolations_removed": 0,
            "shell_references_found": 0,
        }

    def run(
        self,
        context: VerificationContext,
        findings: list[VerificationFinding],
        invariant_results: list[InvariantResult],
    ) -> None:
        import time
        start_time = time.perf_counter()

        manifest = context.remediation_manifest or []
        
        failure_reasons = set()
        warnings = set()
        check_count = len(manifest)
        failure_count = 0
        
        bindings_checked = 0
        direct_rem = 0
        shell_refs = 0
        
        for item in manifest:
            bindings_checked += 1
            job_id = item.get("job_id")
            step_idx = item.get("step_index")
            expr = item.get("expression_text")
            env_var = item.get("env_var_name")
            orig_run = item.get("original_run", "")
            patched_run = item.get("patched_run", "")
            env_scope = item.get("env_scope")
            
            item_failed = False

            # 1. Direct interpolation removed
            if expr in patched_run:
                failure_reasons.add("DIRECT_INTERPOLATION_REMAINS")
                item_failed = True
            else:
                direct_rem += 1

            # 2. Env binding exists
            env_val = None
            env_found = False
            scope_found = None
            if context.remediated_ruamel:
                jobs = context.remediated_ruamel.get("jobs", {})
                if job_id in jobs:
                    job = jobs[job_id]
                    if "steps" in job and isinstance(job["steps"], list) and step_idx < len(job["steps"]):
                        step = job["steps"][step_idx]
                        if "env" in step and isinstance(step["env"], dict) and env_var in step["env"]:
                            env_val = step["env"][env_var]
                            env_found = True
                            scope_found = "step"
                    
                    if not env_found and "env" in job and isinstance(job["env"], dict) and env_var in job["env"]:
                        env_val = job["env"][env_var]
                        env_found = True
                        scope_found = "job"
                        
            if not env_found:
                failure_reasons.add("ENV_BINDING_MISSING")
                item_failed = True
            else:
                if str(env_val).strip() != str(expr).strip():
                    failure_reasons.add("ENV_BINDING_VALUE_MISMATCH")
                    item_failed = True

            # 3. Shell variable reference exists
            ref_patterns = [
                f"${env_var}",
                f"${{{env_var}}}",
                f"$env:{env_var}",
                f"%{env_var}%"
            ]
            ref_found = any(p in patched_run for p in ref_patterns)
            if ref_found:
                shell_refs += 1
            else:
                failure_reasons.add("SHELL_VARIABLE_REFERENCE_MISSING")
                item_failed = True

            # 4. Env collision check
            orig_env_val = None
            orig_env_found = False
            if context.original_ruamel:
                jobs = context.original_ruamel.get("jobs", {})
                if job_id in jobs:
                    job = jobs[job_id]
                    if "steps" in job and isinstance(job["steps"], list) and step_idx < len(job["steps"]):
                        step = job["steps"][step_idx]
                        if "env" in step and isinstance(step["env"], dict) and env_var in step["env"]:
                            orig_env_val = step["env"][env_var]
                            orig_env_found = True
                    if not orig_env_found and "env" in job and isinstance(job["env"], dict) and env_var in job["env"]:
                        orig_env_val = job["env"][env_var]
                        orig_env_found = True
            
            if orig_env_found and str(orig_env_val).strip() != str(expr).strip():
                failure_reasons.add("ENV_COLLISION_DETECTED")
                item_failed = True

            # 5. Scope correctness
            if scope_found == "job":
                warnings.add("ENV_SCOPE_UNEXPECTED")

            # 6. Count consistency
            orig_count = orig_run.count(expr)
            patched_ref_count = sum(patched_run.count(p) for p in ref_patterns)
            if orig_count > 0 and patched_ref_count == 0:
                failure_reasons.add("ENV_BINDING_COUNT_MISMATCH")
                item_failed = True
            elif orig_count > 1:
                warnings.add("MULTIPLE_IDENTICAL_EXPRESSIONS")

            if item_failed:
                failure_count += 1
                
        if failure_count > 0:
            status = "FAIL"
        else:
            status = "PASS"
            
        self.pass_metrics["status"] = status
        self.pass_metrics["check_count"] = check_count
        self.pass_metrics["failure_count"] = failure_count
        self.pass_metrics["warnings"] = list(warnings)
        self.pass_metrics["failure_reasons"] = list(failure_reasons)
        self.pass_metrics["bindings_checked"] = bindings_checked
        self.pass_metrics["direct_interpolations_removed"] = direct_rem
        self.pass_metrics["shell_references_found"] = shell_refs
        self.pass_metrics["latency_ms"] = (time.perf_counter() - start_time) * 1000.0

        if failure_count > 0:
            findings.append(
                VerificationFinding(
                    code="VER020",
                    severity=VerificationDecision.FAIL,
                    message=f"EnvBindingPass failed: {', '.join(failure_reasons)}",
                )
            )
            invariant_results.append(
                InvariantResult(
                    code=InvariantCode.INV_SEME,
                    name="EnvBinding Invariants",
                    decision=VerificationDecision.FAIL,
                    details=f"Failed {failure_count} bindings",
                )
            )
        else:
            invariant_results.append(
                InvariantResult(
                    code=InvariantCode.INV_SEME,
                    name="EnvBinding Invariants",
                    decision=VerificationDecision.PASS,
                    details=f"Passed {bindings_checked} bindings",
                )
            )
