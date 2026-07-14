"""
Stage 8 orchestrator for verification and certification.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from cst_auto_remediator.gha_verify.report import (
    VerificationContext,
    VerificationReport,
    VerificationDecision,
    VerificationStatistics,
)
from cst_auto_remediator.gha_verify.passes.syntax_pass import SyntaxPass
from cst_auto_remediator.gha_verify.passes.semantic_pass import SemanticPass
from cst_auto_remediator.gha_verify.passes.format_pass import FormatPass
from cst_auto_remediator.gha_verify.passes.security_pass import SecurityPass
from cst_auto_remediator.gha_verify.passes.invariant_pass import InvariantPass
from cst_auto_remediator.gha_verify.passes.env_binding_pass import EnvBindingPass
from cst_auto_remediator.gha_verify.passes.mutation_boundary_pass import MutationBoundaryPass
from cst_auto_remediator.gha_verify.passes.actionlint_pass import ActionlintPass


def verify_output(context: VerificationContext, strict_actionlint: bool = False) -> VerificationReport:
    """
    Execute 5-stage post-remediation checks and produce a Certification Report.
    """
    start_time = time.perf_counter()

    findings = []
    invariant_results = []

    # Instantiate headline passes
    syntax = SyntaxPass()
    semantic = SemanticPass()
    security = SecurityPass()
    env_binding = EnvBindingPass()
    mutation = MutationBoundaryPass()

    # Instantiate internal/invariant passes
    format_pass = FormatPass()
    invariant = InvariantPass()
    
    # Instantiate advisory passes
    actionlint = ActionlintPass(strict=strict_actionlint)

    all_passes = [
        syntax,
        semantic,
        format_pass,
        security,
        invariant,
        env_binding,
        mutation,
        actionlint
    ]

    for p in all_passes:
        try:
            p.run(context, findings, invariant_results)
        except Exception as e:
            # Trap any internal verifier exceptions
            from cst_auto_remediator.gha_verify.report import VerificationFinding
            findings.append(
                VerificationFinding(
                    code="VER012",
                    severity=VerificationDecision.FAIL,
                    message=f"Internal verifier error in pass {p.__class__.__name__}: {str(e)}",
                )
            )

    headline_passes = {
        "syntax_pass": getattr(syntax, "pass_metrics", {"status": "NOT_RUN"}),
        "semantic_pass": getattr(semantic, "pass_metrics", {"status": "NOT_RUN"}),
        "security_pass": getattr(security, "pass_metrics", {"status": "NOT_RUN"}),
        "env_binding_pass": getattr(env_binding, "pass_metrics", {"status": "NOT_RUN"}),
        "mutation_boundary_pass": getattr(mutation, "pass_metrics", {"status": "NOT_RUN"}),
    }
    
    advisory_passes = {
        "actionlint_pass": getattr(actionlint, "pass_metrics", {"status": "NOT_RUN"})
    }

    # Determine overall decision
    req_passes = ["syntax_pass", "semantic_pass", "security_pass", "env_binding_pass", "mutation_boundary_pass"]
    has_fail = any(f.severity == VerificationDecision.FAIL for f in findings)
    
    for r in req_passes:
        if headline_passes.get(r, {}).get("status") == "FAIL":
            has_fail = True
            break
            
    if strict_actionlint and advisory_passes["actionlint_pass"].get("status") == "FAIL":
        has_fail = True

    has_warn = any(f.severity == VerificationDecision.WARNING for f in findings)
    for r in req_passes:
        if headline_passes.get(r, {}).get("status") == "PASS_WITH_WARNINGS":
            has_warn = True
            break
            
    # Also check if any headline passes had warnings listed
    for r in req_passes:
        if len(headline_passes.get(r, {}).get("warnings", [])) > 0:
            has_warn = True

    if has_fail:
        decision = VerificationDecision.FAIL
    elif has_warn:
        decision = VerificationDecision.PASS_WITH_WARNINGS
    else:
        decision = VerificationDecision.PASS

    # Statistics assembly
    total_invariants = len(invariant_results)
    passed_invariants = sum(1 for r in invariant_results if r.decision == VerificationDecision.PASS)
    failed_invariants = total_invariants - passed_invariants

    findings_by_severity = {
        VerificationDecision.FAIL: sum(1 for f in findings if f.severity == VerificationDecision.FAIL),
        VerificationDecision.WARNING: sum(1 for f in findings if f.severity == VerificationDecision.WARNING),
        VerificationDecision.SKIP: sum(1 for f in findings if f.severity == VerificationDecision.SKIP),
        VerificationDecision.PASS: sum(1 for f in findings if f.severity == VerificationDecision.PASS),
    }

    execution_time_ms = (time.perf_counter() - start_time) * 1000.0

    stats = VerificationStatistics(
        total_invariants_checked=total_invariants,
        passed_invariants=passed_invariants,
        failed_invariants=failed_invariants,
        findings_by_severity=findings_by_severity,
        execution_time_ms=execution_time_ms,
    )

    summary = (
        f"Verification completed with decision {decision.value}. "
        f"Checked {total_invariants} invariants. "
        f"Passed: {passed_invariants}, Failed: {failed_invariants}. "
        f"Total findings: {len(findings)}."
    )

    block_scalar_metrics = getattr(format_pass, "block_scalar_metrics", {})

    return VerificationReport(
        decision=decision,
        findings=findings,
        invariant_results=invariant_results,
        stats=stats,
        summary=summary,
        compiler_version="1.0.0",
        verifier_version="1.0.0",
        timestamp=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        block_scalar_metrics=block_scalar_metrics,
        headline_passes=headline_passes,
        advisory_passes=advisory_passes,
    )
