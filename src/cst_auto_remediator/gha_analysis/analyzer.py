"""
Stage 5 — GitHub Actions Security Analysis Analyzer.

Implements the analyze_workflow() orchestration pipeline.
"""

from __future__ import annotations

from typing import Any
from cst_auto_remediator.gha_semantic.builder import build_semantic_model
from cst_auto_remediator.gha_metadata.providers import (
    PositionProvider,
    ScopeProvider,
    ShellProvider,
    ExpressionProvider,
)
from cst_auto_remediator.gha_analysis.nodes import (
    TrustLevel,
    SourceKind,
    SinkKind,
    BailoutReason,
    AnalysisDecision,
    ExpressionClassification,
    AnalysisStatistics,
    SecurityAnalysisResult,
)
from cst_auto_remediator.gha_analysis.classifier import classify_expression
from cst_auto_remediator.gha_analysis.validator import (
    is_shell_supported,
    is_runner_supported,
    is_style_supported,
    is_expression_single_quoted,
)
from cst_auto_remediator.gha_analysis.diagnostics import (
    make_ana001,
    make_ana002,
    make_ana003,
    make_ana004,
    make_ana005,
)


def analyze_workflow(workflow: Any, metadata: Any) -> SecurityAnalysisResult:
    """
    Perform a complete Stage 5 Security Analysis on a parsed workflow.
    Returns an immutable SecurityAnalysisResult object.
    """
    if workflow is None:
        return SecurityAnalysisResult(
            workflow=None,
            diagnostics=[],
            statistics=AnalysisStatistics(),
            summary={"status": "invalid_workflow"},
        )

    # 1. Structural Schema Validation Check
    semantic_res = build_semantic_model(workflow.node)
    errors = [d for d in semantic_res.diagnostics if d.level == "error"]
    if errors:
        # Bailout early on invalid structure
        return SecurityAnalysisResult(
            workflow=workflow,
            diagnostics=errors,
            statistics=AnalysisStatistics(bailouts=1),
            summary={"status": "invalid_structure", "bailout_reason": BailoutReason.INVALID_STRUCTURE},
        )

    expression_classifications: dict[str, ExpressionClassification] = {}
    collected_diagnostics = list(semantic_res.diagnostics)  # Carry structural warnings/infos if any

    stats = {
        "total_expressions": 0,
        "trusted_expressions": 0,
        "untrusted_expressions": 0,
        "unknown_expressions": 0,
        "bailouts": 0,
        "needs_remediation": 0,
        "skipped": 0,
        "safe": 0,
    }

    # Iterate jobs and steps
    for job_id, job in workflow.jobs.items():
        for step in job.steps:
            # Resolve Stage 4 metadata facts
            shell_meta = metadata.get(ShellProvider, step)
            scope_meta = metadata.get(ScopeProvider, step)

            is_shell_ok = is_shell_supported(shell_meta.effective_shell) if shell_meta else True
            is_runner_ok = is_runner_supported(shell_meta.runner_default) if shell_meta else True

            # Extract step expressions
            run_exprs = step.run_command.expression_sites if step.run_command is not None else []
            env_exprs = []
            for binding in step.env_bindings:
                env_exprs.extend(binding.expression_sites)

            for expr in run_exprs:
                stats["total_expressions"] += 1
                expr_meta = metadata.get(ExpressionProvider, expr)
                stable_id = expr_meta.stable_id if expr_meta else f"expr.run.{stats['total_expressions']}"

                trust, source = classify_expression(expr.expression_body, scope_meta)
                if trust is TrustLevel.TRUSTED:
                    stats["trusted_expressions"] += 1
                elif trust in (TrustLevel.UNTRUSTED, TrustLevel.MIXED):
                    stats["untrusted_expressions"] += 1
                else:
                    stats["unknown_expressions"] += 1

                bailout = BailoutReason.NONE
                decision = AnalysisDecision.SAFE
                expr_diags = []

                # Block Scalar check and execution context resolution
                style = step.run_command.command.style if step.run_command else "PLAIN"
                script_text = step.run_command.command.value if step.run_command else ""

                from cst_auto_remediator.gha_analysis.execution_context import ExecutionContextResolver, ContextDecision
                context_decision, context_bailout = ExecutionContextResolver.resolve_context_decision(
                    expression_text=expr.expression_text,
                    start_offset=expr.start_offset,
                    end_offset=expr.end_offset,
                    script_text=script_text,
                    shell_meta=shell_meta,
                    style=style,
                    trust_level=trust,
                )

                if context_decision is ContextDecision.BAIL:
                    decision = AnalysisDecision.BAILOUT
                    bailout = context_bailout
                    
                    from cst_auto_remediator.gha_semantic.nodes import Diagnostic
                    if bailout is BailoutReason.HEREDOC_DELIMITER:
                        expr_diags.append(
                            Diagnostic(
                                code="B01",
                                message=f"Expression inside heredoc: '{expr.expression_text}'",
                                span=expr.node.span,
                                level="error"
                            )
                        )
                    elif bailout is BailoutReason.NESTED_SUBSHELL_MULTILINE:
                        expr_diags.append(
                            Diagnostic(
                                code="B02",
                                message=f"Expression inside subshell: '{expr.expression_text}'",
                                span=expr.node.span,
                                level="error"
                            )
                        )
                    elif bailout is BailoutReason.EVAL_SINK:
                        expr_diags.append(
                            Diagnostic(
                                code="B03",
                                message=f"Expression inside eval/sh -c sink: '{expr.expression_text}'",
                                span=expr.node.span,
                                level="error"
                            )
                        )
                    elif bailout is BailoutReason.FOLDED_SCALAR_AMBIGUOUS:
                        expr_diags.append(
                            Diagnostic(
                                code="B11",
                                message=f"Expression spans folded lines: '{expr.expression_text}'",
                                span=expr.node.span,
                                level="error"
                            )
                        )
                    elif bailout is BailoutReason.UNSUPPORTED_SHELL:
                        expr_diags.append(make_ana002(expr.node.span, shell_meta.effective_shell if shell_meta else "unknown"))
                    elif bailout is BailoutReason.UNSUPPORTED_RUNNER:
                        expr_diags.append(make_ana002(expr.node.span, shell_meta.runner_default if shell_meta else "unknown"))
                    elif bailout is BailoutReason.BLOCK_SCALAR:
                        expr_diags.append(make_ana003(expr.node.span, style))
                    else:
                        expr_diags.append(make_ana001(expr.node.span, expr.expression_text))
                        
                elif context_decision is ContextDecision.SKIP:
                    if is_expression_single_quoted(script_text, expr.start_offset, expr.end_offset):
                        decision = AnalysisDecision.SKIP
                        expr_diags.append(make_ana005(expr.node.span, expr.expression_text))
                    else:
                        decision = AnalysisDecision.SAFE
                        expr_diags.append(make_ana005(expr.node.span, expr.expression_text))
                        
                else: # ContextDecision.PATCHABLE
                    decision = AnalysisDecision.REMEDIATE
                    expr_diags.append(make_ana004(expr.node.span, expr.expression_text))

                # Update Decision Statistics
                if decision is AnalysisDecision.SAFE:
                    stats["safe"] += 1
                elif decision is AnalysisDecision.REMEDIATE:
                    stats["needs_remediation"] += 1
                elif decision is AnalysisDecision.BAILOUT:
                    stats["bailouts"] += 1
                elif decision is AnalysisDecision.SKIP:
                    stats["skipped"] += 1

                classification = ExpressionClassification(
                    expression_site=expr,
                    stable_expression_id=stable_id,
                    trust_level=trust,
                    source_kind=source,
                    sink_kind=SinkKind.RUN_COMMAND,
                    decision=decision,
                    bailout_reason=bailout,
                    shell=shell_meta,
                    scope=scope_meta,
                    diagnostics=expr_diags,
                )
                expression_classifications[stable_id] = classification
                collected_diagnostics.extend(expr_diags)

            for expr in env_exprs:
                stats["total_expressions"] += 1
                expr_meta = metadata.get(ExpressionProvider, expr)
                stable_id = expr_meta.stable_id if expr_meta else f"expr.env.{stats['total_expressions']}"

                trust, source = classify_expression(expr.expression_body, scope_meta)
                if trust is TrustLevel.TRUSTED:
                    stats["trusted_expressions"] += 1
                elif trust in (TrustLevel.UNTRUSTED, TrustLevel.MIXED):
                    stats["untrusted_expressions"] += 1
                else:
                    stats["unknown_expressions"] += 1

                # Environment assignment is a safe sink; skip remediation
                decision = AnalysisDecision.SKIP
                bailout = BailoutReason.DEFERRED_ENV_REMEDIATION
                stats["skipped"] += 1

                classification = ExpressionClassification(
                    expression_site=expr,
                    stable_expression_id=stable_id,
                    trust_level=trust,
                    source_kind=source,
                    sink_kind=SinkKind.ENV_ASSIGNMENT,
                    decision=decision,
                    bailout_reason=bailout,
                    shell=shell_meta,
                    scope=scope_meta,
                    diagnostics=[],
                )
                expression_classifications[stable_id] = classification

    # Step-level bailing check: if any expression in a step is BAILED, we bail on the entire step
    for job_id, job in workflow.jobs.items():
        for step in job.steps:
            run_exprs = step.run_command.expression_sites if step.run_command is not None else []
            
            bailed_reason = None
            for expr in run_exprs:
                expr_meta = metadata.get(ExpressionProvider, expr)
                stable_id = expr_meta.stable_id if expr_meta else None
                if stable_id and stable_id in expression_classifications:
                    classif = expression_classifications[stable_id]
                    if classif.decision == AnalysisDecision.BAILOUT:
                        bailed_reason = classif.bailout_reason
                        break
            
            if bailed_reason is not None:
                for expr in run_exprs:
                    expr_meta = metadata.get(ExpressionProvider, expr)
                    stable_id = expr_meta.stable_id if expr_meta else None
                    if stable_id and stable_id in expression_classifications:
                        classif = expression_classifications[stable_id]
                        if classif.decision == AnalysisDecision.REMEDIATE:
                            object.__setattr__(classif, "decision", AnalysisDecision.BAILOUT)
                            object.__setattr__(classif, "bailout_reason", bailed_reason)

    # Recalculate stats based on final classifications
    stats["safe"] = 0
    stats["needs_remediation"] = 0
    stats["bailouts"] = 0
    stats["skipped"] = 0
    for classif in expression_classifications.values():
        decision = classif.decision
        if decision is AnalysisDecision.SAFE:
            stats["safe"] += 1
        elif decision is AnalysisDecision.REMEDIATE:
            stats["needs_remediation"] += 1
        elif decision is AnalysisDecision.BAILOUT:
            stats["bailouts"] += 1
        elif decision is AnalysisDecision.SKIP:
            stats["skipped"] += 1

    # Consolidate statistics dataclass
    statistics = AnalysisStatistics(
        total_expressions=stats["total_expressions"],
        trusted_expressions=stats["trusted_expressions"],
        untrusted_expressions=stats["untrusted_expressions"],
        unknown_expressions=stats["unknown_expressions"],
        bailouts=stats["bailouts"],
        needs_remediation=stats["needs_remediation"],
        skipped=stats["skipped"],
        safe=stats["safe"],
    )

    summary = {
        "status": "success",
        "total_expressions": stats["total_expressions"],
        "needs_remediation": stats["needs_remediation"],
        "bailouts": stats["bailouts"],
    }

    return SecurityAnalysisResult(
        workflow=workflow,
        expression_classifications=expression_classifications,
        diagnostics=collected_diagnostics,
        statistics=statistics,
        summary=summary,
    )
