from typing import List, Dict, Any, Tuple
from app.schemas.analyze import DiagnosticEntry, AnalyzeMetrics
from app.schemas.verify import VerifyResponse, VerificationFinding, InvariantResult, VerifyStats

def calculate_line_col(text: str, offset: int) -> Tuple[int, int]:
    """Calculates 1-indexed line and column numbers for a character offset in text."""
    if not text:
        return 1, 1
    line = 1
    line_start_offset = 0
    i = 0
    n = len(text)
    while i < offset and i < n:
        if text[i] == '\r':
            if i + 1 < n and text[i+1] == '\n':
                i += 1
            line += 1
            line_start_offset = i + 1
        elif text[i] == '\n':
            line += 1
            line_start_offset = i + 1
        i += 1
    col = (offset - line_start_offset) + 1
    return line, col

def map_report_entries_to_diagnostics(
    report_entries: List[Dict[str, Any]], original_text: str
) -> List[DiagnosticEntry]:
    """Decodes report entries list into frontend-compatible DiagnosticEntry schemas."""
    diagnostics = []
    for entry in report_entries:
        abs_start = entry.get("startOffset")
        abs_end = entry.get("endOffset")
        if abs_start is not None and abs_end is not None:
            start_off = abs_start
            end_off = abs_end
            lf_text = original_text.replace("\r\n", "\n")
            line, column = calculate_line_col(lf_text, start_off)
        else:
            start_off = entry.get("start_offset") or 0
            end_off = entry.get("end_offset") or 0
            line, column = calculate_line_col(original_text, start_off)
            
        expr_len = end_off - start_off
        
        job_id = entry.get("job_id") or "default"
        step = entry.get("step") or 0
        
        diag = DiagnosticEntry(
            file=entry.get("file") or "workflow.yml",
            job_id=job_id,
            step=step,
            step_id=entry.get("step_id"),
            action=entry.get("action") or "NONE",
            reason=entry.get("reason"),
            env_var_added=entry.get("env_var_added"),
            expression_text=entry.get("expression_text") or "",
            classification=entry.get("classification") or "UNKNOWN",
            scalar_type=entry.get("scalar_type") or "plain",
            start_offset=start_off,
            end_offset=end_off,
            # camelCase coordinates
            startOffset=start_off,
            endOffset=end_off,
            line=line,
            column=column,
            expressionLength=expr_len,
            stepIndex=step,
            jobId=job_id
        )
        diagnostics.append(diag)
    return diagnostics

def calculate_analyze_metrics(diagnostics: List[DiagnosticEntry]) -> AnalyzeMetrics:
    """Derives compiler analysis counts from diagnostics."""
    trusted = 0
    untrusted = 0
    bailout = 0
    for d in diagnostics:
        if d.classification == "TRUSTED":
            trusted += 1
        elif d.classification == "UNTRUSTED":
            untrusted += 1
        
        # Bailed / Bailed actions
        if d.action in ("BAILED", "SKIPPED") and d.reason in (
            "BLOCK_SCALAR_OUT_OF_SCOPE", "ENV_NAME_COLLISION", "GENERATED_NAME_COLLISION"
        ):
            bailout += 1

    total = len(diagnostics)
    return AnalyzeMetrics(
        expression_count=total,
        trusted_count=trusted,
        untrusted_count=untrusted,
        bailout_count=bailout,
        expressionCount=total,
        trustedCount=trusted,
        untrustedCount=untrusted,
        bailoutCount=bailout
    )

def map_verification_to_api(report: Any) -> VerifyResponse:
    """Transforms a compiler VerificationReport dataclass to VerifyResponse schema."""
    findings = []
    for f in report.findings:
        findings.append(
            VerificationFinding(
                code=f.code,
                severity=f.severity.value if hasattr(f.severity, "value") else str(f.severity),
                message=f.message,
                path=f.path
            )
        )
        
    invariant_results = []
    for r in report.invariant_results:
        invariant_results.append(
            InvariantResult(
                code=r.code.value if hasattr(r.code, "value") else str(r.code),
                name=r.name,
                decision=r.decision.value if hasattr(r.decision, "value") else str(r.decision),
                details=r.details
            )
        )
        
    stats = VerifyStats(
        total_invariants_checked=report.stats.total_invariants_checked,
        passed_invariants=report.stats.passed_invariants,
        failed_invariants=report.stats.failed_invariants,
        execution_time_ms=report.stats.execution_time_ms,
        # camelCase versions
        totalInvariantsChecked=report.stats.total_invariants_checked,
        passedInvariants=report.stats.passed_invariants,
        failedInvariants=report.stats.failed_invariants,
        executionTimeMs=report.stats.execution_time_ms
    )
    
    return VerifyResponse(
        decision=report.decision.value if hasattr(report.decision, "value") else str(report.decision),
        findings=findings,
        invariantResults=invariant_results,
        stats=stats,
        summary=report.summary,
        compilerVersion=report.compiler_version,
        verifierVersion=report.verifier_version
    )
