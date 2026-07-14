"""
Pipeline orchestration for Stages 1–3.

Entry point: remediate_file(path) -> (yaml_string | None, report[]).

MAINTAINER NOTE: When you change this file, update explanation.md at the project root.
"""

from __future__ import annotations

from pathlib import Path

from ruamel.yaml.comments import CommentedMap

from cst_auto_remediator.ingest import ingest
from cst_auto_remediator.models import (
    Action,
    IngestFailure,
    ReasonCode,
    ReportEntry,
)
from cst_auto_remediator.traverse import traverse_env_bindings
from cst_auto_remediator.validate import is_step_already_remediated


def semantic_verify(patched_yaml: str, patched_steps: set[tuple[str, int]]) -> bool:
    """
    Stage 5 Semantic Verification.
    Parses the patched YAML, extracts and classifies all ${{ }} expressions
    in the run blocks of patched steps, and ensures no UNTRUSTED expressions remain.
    """
    from cst_auto_remediator.yaml_cst.parser import parse_yaml, ParsingError
    from cst_auto_remediator.yaml_cst.builder import build_cst
    from cst_auto_remediator.gha_semantic.builder import build_semantic_model
    from cst_auto_remediator.gha_metadata.engine import MetadataWrapper
    from cst_auto_remediator.gha_analysis.analyzer import analyze_workflow
    from cst_auto_remediator.gha_analysis.nodes import AnalysisDecision
    from cst_auto_remediator.gha_metadata.providers import PositionProvider

    try:
        doc, meta = parse_yaml(patched_yaml.encode("utf-8"))
        cst = build_cst(doc, meta, patched_yaml)
        semantic = build_semantic_model(cst)
        if semantic.workflow is None:
            return False

        wrapper = MetadataWrapper(semantic.workflow)
        analysis = analyze_workflow(semantic.workflow, wrapper)

        for classif in analysis.expression_classifications.values():
            expr = classif.expression_site
            pos = wrapper.get(PositionProvider, expr)
            if pos is not None and pos.job_id is not None:
                step_key = (pos.job_id, pos.step_index)
                if step_key in patched_steps:
                    if classif.decision == AnalysisDecision.REMEDIATE:
                        return False
        return True
    except ParsingError:
        return False
    except Exception:
        return False


def _to_absolute_offsets(
    original_text: str,
    span: Any,
    relative_start: int,
    relative_end: int,
    style_obj: Any = None,
) -> tuple[int, int]:
    if span is None:
        return relative_start, relative_end
        
    # Normalize original_text to LF newlines to match index offsets cleanly
    lf_text = original_text.replace("\r\n", "\n")
    lines = lf_text.splitlines(keepends=True)
    
    if span.line >= len(lines):
        return relative_start, relative_end
        
    # Determine the style of the scalar
    style = ""
    if hasattr(style_obj, "style"):
        style = style_obj.style
    elif isinstance(style_obj, str):
        style = style_obj
        
    is_block = style in ("LITERAL", "FOLDED", "block")
    
    if not is_block:
        # Non-block (plain or quoted) scalar mapping
        offset = 0
        for i in range(span.line):
            offset += len(lines[i])
            
        start_token_offset = offset + span.column
        
        from ruamel.yaml.scalarstring import SingleQuotedScalarString, DoubleQuotedScalarString
        is_quoted = isinstance(style_obj, (SingleQuotedScalarString, DoubleQuotedScalarString))
        if not is_quoted and hasattr(style_obj, "style"):
            is_quoted = style_obj.style in ("SINGLE_QUOTED", "DOUBLE_QUOTED")
            
        if is_quoted:
            abs_start = start_token_offset + 1 + relative_start
        else:
            abs_start = start_token_offset + relative_start
        abs_end = abs_start + (relative_end - relative_start)
        return abs_start, abs_end
        
    # Block scalar mapping
    # Locate block indentation level by scanning subsequent non-empty lines
    start_line_idx = span.line
    indent = None
    for i in range(start_line_idx + 1, len(lines)):
        line_text = lines[i]
        stripped = line_text.lstrip()
        if stripped and not stripped.startswith('#'):
            indent = len(line_text) - len(stripped)
            break
            
    if indent is None:
        indent = span.column + 2
        
    # Compute character start offsets for each line in lf_text
    line_starts = []
    curr = 0
    for l in lines:
        line_starts.append(curr)
        curr += len(l)
        
    # Trace the characters in parsed scalar to map relative indices to absolute offsets
    parsed_idx = 0
    mapped_abs_start = None
    mapped_abs_end = None
    
    orig_line_idx = start_line_idx + 1
    
    while orig_line_idx < len(lines):
        orig_line_text = lines[orig_line_idx]
        stripped = orig_line_text.strip()
        
        if not stripped:
            # Empty or whitespace-only line maps to a single '\n' in parsed text
            if parsed_idx == relative_start:
                mapped_abs_start = line_starts[orig_line_idx]
            parsed_idx += 1
            if parsed_idx == relative_end:
                mapped_abs_end = line_starts[orig_line_idx] + len(orig_line_text)
                break
            orig_line_idx += 1
            continue
            
        # Normal line: indentation spaces are stripped, content length is mapped
        content_len = len(orig_line_text) - indent
        
        if mapped_abs_start is None and parsed_idx <= relative_start < parsed_idx + content_len:
            offset_in_content = relative_start - parsed_idx
            mapped_abs_start = line_starts[orig_line_idx] + indent + offset_in_content
            
        if mapped_abs_end is None and parsed_idx <= relative_end <= parsed_idx + content_len:
            offset_in_content = relative_end - parsed_idx
            mapped_abs_end = line_starts[orig_line_idx] + indent + offset_in_content
            break
            
        parsed_idx += content_len
        orig_line_idx += 1
        
    if mapped_abs_start is None:
        mapped_abs_start = relative_start
    if mapped_abs_end is None:
        mapped_abs_end = relative_end
        
    return mapped_abs_start, mapped_abs_end


def remediate_file(
    path: str | Path,
    *,
    write_back: bool = False,
    return_context: bool = False,
) -> Any:
    """
    Run Stages 1–7 on a workflow file.

    Returns ``(yaml_output, report)`` or ``(yaml_output, report, context)`` based on return_context.
    """
    file_path = Path(path)
    ingest_result = ingest(file_path)

    if isinstance(ingest_result, IngestFailure):
        report = [
            ReportEntry(
                file=_report_file_path(file_path),
                action=Action.BAILED,
                reason=ingest_result.reason,
            ).to_dict()
        ]
        if return_context:
            return None, report, None
        return None, report

    document = ingest_result.document
    metadata = ingest_result.metadata
    original_text = ingest_result.source_text

    # Run Stages 2-5
    from cst_auto_remediator.yaml_cst.builder import build_cst
    from cst_auto_remediator.gha_semantic.builder import build_semantic_model
    from cst_auto_remediator.gha_metadata.engine import MetadataWrapper
    from cst_auto_remediator.gha_analysis.analyzer import analyze_workflow
    from cst_auto_remediator.gha_analysis.nodes import AnalysisDecision
    from cst_auto_remediator.gha_metadata.providers import PositionProvider, ExpressionProvider, ScopeProvider
    from cst_auto_remediator.validate import env_var_for_expression, is_step_already_remediated, _existing_env_keys

    cst = build_cst(document, metadata, original_text)
    semantic = build_semantic_model(cst)
    if semantic.workflow is None:
        return original_text, []

    wrapper = MetadataWrapper(semantic.workflow)
    analysis = analyze_workflow(semantic.workflow, wrapper)

    # Replicate legacy overrides for backward compatibility in the public API
    pending_env_names: dict[tuple[str, int], dict[str, str]] = {}
    jobs = document.get("jobs", {})

    for job_id, job_node in semantic.workflow.jobs.items():
        job_map = jobs.get(job_id) if isinstance(jobs, CommentedMap) else None
        job_steps = list(job_map.get("steps")) if isinstance(job_map, CommentedMap) and isinstance(job_map.get("steps"), list) else None

        for step in job_node.steps:
            step_key = (job_id, step.step_index)
            step_map = job_steps[step.step_index] if job_steps and step.step_index < len(job_steps) else None

            existing_env = set()
            if job_steps is not None:
                for s in job_steps:
                    if isinstance(s, CommentedMap):
                        env = s.get("env")
                        if isinstance(env, CommentedMap):
                            for key in env.keys():
                                existing_env.add(str(key).upper())
            elif step_map is not None:
                existing_env = _existing_env_keys(step_map)

            run_exprs = step.run_command.expression_sites if step.run_command is not None else []
            for expr in run_exprs:
                expr_meta = wrapper.get(ExpressionProvider, expr)
                stable_id = expr_meta.stable_id if expr_meta else None
                if not stable_id or stable_id not in analysis.expression_classifications:
                    continue

                classif = analysis.expression_classifications[stable_id]
                if classif.decision == AnalysisDecision.REMEDIATE:
                    # If the expression is already bound in the step env, reuse it and skip name collision check
                    scope_meta = wrapper.get(ScopeProvider, step) if wrapper is not None else None
                    existing_binding = env_var_for_expression(scope_meta, expr.expression_text)
                    if existing_binding is not None:
                        continue

                    # 2. Env Name Collision detection
                    from cst_auto_remediator.validate import generate_env_var_name
                    env_name = generate_env_var_name(expr.expression_body)
                    if env_name.upper() in existing_env:
                        object.__setattr__(classif, "decision", AnalysisDecision.BAILOUT)
                        object.__setattr__(classif, "bailout_reason", ReasonCode.ENV_NAME_COLLISION)
                        continue

                    # 3. Generated Name Collision detection
                    used = pending_env_names.setdefault(step_key, {})
                    if env_name.upper() in used:
                        if used[env_name.upper()] != expr.expression_text:
                            object.__setattr__(classif, "decision", AnalysisDecision.BAILOUT)
                            object.__setattr__(classif, "bailout_reason", ReasonCode.GENERATED_NAME_COLLISION)
                            continue
                    else:
                        used[env_name.upper()] = expr.expression_text


    # Run Stage 6 Planner and Transformer
    from cst_auto_remediator.gha_transform.planner import MutationPlanner
    from cst_auto_remediator.gha_transform.transformer import CSTTransformer
    
    plan = MutationPlanner(wrapper).build_plan(analysis)
    transform_res = CSTTransformer().transform(plan)

    # Run Stage 7 Serializer if mutated
    if transform_res.applied_step_mutations:
        from cst_auto_remediator.gha_transform.serializer import serialize_document
        output_bytes = serialize_document(transform_res.cst, document, cst, original_text)
        output_text = output_bytes.decode("utf-8")
    else:
        output_text = original_text

    # Perform Stage 5 Semantic Verification on memory string first
    patched_steps = {(m.job_id, m.step_index) for m in transform_res.applied_step_mutations}
    verification_failed = False
    if patched_steps:
        if not semantic_verify(output_text, patched_steps):
            verification_failed = True
            output_text = original_text

    # Perform Stage 5 Atomic Write back if requested
    if write_back and not verification_failed:
        import tempfile
        import os

        # Write to temporary file first
        temp_fd, temp_path = tempfile.mkstemp(
            dir=file_path.parent,
            prefix=file_path.name + ".tmp",
        )
        try:
            with os.fdopen(temp_fd, "w", encoding="utf-8", newline="") as f:
                f.write(output_text)
                f.flush()
                os.fsync(f.fileno())

            # Verify temp file contents semantics
            with open(temp_path, "r", encoding="utf-8", newline="") as f:
                temp_content = f.read()
            if not semantic_verify(temp_content, patched_steps):
                raise AssertionError("Semantic verification failed for temp file content")

            # Rename/Replace atomically
            os.replace(temp_path, file_path)
        except Exception as e:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except Exception:
                    pass
            raise e

    # Build report entries
    report_entries: list[dict] = []
    
    # 1. Add already-remediated env sites to the report
    env_sites = traverse_env_bindings(document)
    for env_site in env_sites:
        step_map = _get_step(document, env_site)
        if step_map is None:
            continue
        if is_step_already_remediated(step_map, env_site):
            entry_dict = {
                "file": _report_file_path(file_path),
                "job_id": env_site.job_id,
                "step": env_site.step_index,
                "step_id": env_site.step_id,
                "action": "SKIPPED",
                "reason": "ALREADY_REMEDIATED",
                "env_var_added": None,
                "expression_text": env_site.expression_text,
                "classification": "UNTRUSTED",
                "scalar_type": env_site.scalar_type.value,
                "start_offset": env_site.start_offset,
                "end_offset": env_site.end_offset,
            }
            if return_context:
                abs_start, abs_end = _to_absolute_offsets(original_text, env_site.span, env_site.start_offset, env_site.end_offset, env_site.run_value)
                entry_dict["startOffset"] = abs_start
                entry_dict["endOffset"] = abs_end
            report_entries.append(entry_dict)

    # 2. Add run expressions to the report
    remediated_names = {}
    for mutation in transform_res.applied_step_mutations:
        for replacement in mutation.replacements:
            remediated_names[replacement.expression_id] = replacement.env_var_name

    for job_id, job_node in semantic.workflow.jobs.items():
        job_map = jobs.get(job_id) if isinstance(jobs, CommentedMap) else None
        job_steps = list(job_map.get("steps")) if isinstance(job_map, CommentedMap) and isinstance(job_map.get("steps"), list) else None

        for step in job_node.steps:
            run_exprs = step.run_command.expression_sites if step.run_command is not None else []
            for expr in run_exprs:
                expr_meta = wrapper.get(ExpressionProvider, expr)
                stable_id = expr_meta.stable_id if expr_meta else None
                if not stable_id or stable_id not in analysis.expression_classifications:
                    continue

                classif = analysis.expression_classifications[stable_id]
                
                if classif.decision == AnalysisDecision.REMEDIATE:
                    if verification_failed and (job_id, step.step_index) in patched_steps:
                        action = "BAILED"
                        reason = "PARITY_FAIL"
                        env_var_added = None
                    else:
                        action = "PATCHED"
                        reason = None
                        env_var_added = remediated_names.get(stable_id)
                elif classif.decision == AnalysisDecision.BAILOUT:
                    action = "BAILED"
                    reason = classif.bailout_reason.value if hasattr(classif.bailout_reason, "value") else str(classif.bailout_reason)
                    if reason == "BLOCK_SCALAR":
                        action = "SKIPPED"
                        reason = "BLOCK_SCALAR_OUT_OF_SCOPE"
                    elif reason == "EVAL_SINK":
                        reason = "SINK_EVAL"
                    elif reason == "NESTED_SUBSHELL_MULTILINE":
                        reason = "SINK_COMMAND_SUBSTITUTION"
                    env_var_added = None
                elif classif.decision == AnalysisDecision.SKIP:
                    action = "SKIPPED"
                    reason = classif.bailout_reason.value if hasattr(classif.bailout_reason, "value") else str(classif.bailout_reason)
                    if reason == "NONE" or not reason:
                        reason = "SINGLE_QUOTED_EXPRESSION"
                    env_var_added = None
                else: # SAFE
                    action = "SKIPPED"
                    reason = "TRUSTED" if classif.trust_level.value == "TRUSTED" else "AMBIGUOUS_EXPRESSION"
                    env_var_added = None

                if classif.trust_level.value == "TRUSTED":
                    class_label = "TRUSTED"
                elif classif.trust_level.value in ("UNTRUSTED", "MIXED"):
                    class_label = "UNTRUSTED"
                else:
                    class_label = "AMBIGUOUS"

                style = step.run_command.command.style if step.run_command else "PLAIN"
                scalar_type = "block" if style in ("LITERAL", "FOLDED") else "plain"

                entry_dict = {
                    "file": _report_file_path(file_path),
                    "job_id": job_id,
                    "step": step.step_index,
                    "step_id": step.step_id,
                    "action": action,
                    "reason": reason,
                    "env_var_added": env_var_added,
                    "expression_text": expr.expression_text,
                    "classification": class_label,
                    "scalar_type": scalar_type,
                    "start_offset": expr.start_offset,
                    "end_offset": expr.end_offset,
                }
                if return_context:
                    abs_start, abs_end = _to_absolute_offsets(original_text, expr.node.span, expr.start_offset, expr.end_offset, step.run_command.command if step.run_command else None)
                    entry_dict["startOffset"] = abs_start
                    entry_dict["endOffset"] = abs_end
                report_entries.append(entry_dict)

    if return_context:
        try:
            from cst_auto_remediator.yaml_cst.parser import parse_yaml
            rem_doc, rem_meta = parse_yaml(output_text.encode("utf-8"))
            rem_cst = build_cst(rem_doc, rem_meta, output_text)
            rem_semantic = build_semantic_model(rem_cst)
        except Exception:
            rem_doc = document
            rem_semantic = None

        remediation_manifest = []
        if rem_semantic is not None and rem_semantic.workflow is not None:
            for mutation in transform_res.applied_step_mutations:
                job_id = mutation.job_id
                step_idx = mutation.step_index
                orig_run = ""
                if semantic.workflow and job_id in semantic.workflow.jobs:
                    s = semantic.workflow.jobs[job_id].steps
                    if step_idx < len(s) and s[step_idx].run_command:
                        orig_run = s[step_idx].run_command.command.value if hasattr(s[step_idx].run_command.command, 'value') else str(s[step_idx].run_command.command)
                
                patched_run = ""
                if job_id in rem_semantic.workflow.jobs:
                    s = rem_semantic.workflow.jobs[job_id].steps
                    if step_idx < len(s) and s[step_idx].run_command:
                        patched_run = s[step_idx].run_command.command.value if hasattr(s[step_idx].run_command.command, 'value') else str(s[step_idx].run_command.command)

                for replacement in mutation.replacements:
                    remediation_manifest.append({
                        "job_id": job_id,
                        "step_index": step_idx,
                        "expression_text": replacement.original_text,
                        "env_var_name": replacement.env_var_name,
                        "original_run": orig_run,
                        "patched_run": patched_run,
                        "env_scope": "step"
                    })

        from cst_auto_remediator.gha_verify.report import VerificationContext
        context = VerificationContext(
            original_yaml=original_text,
            remediated_yaml=output_text,
            original_cst=cst,
            remediated_cst=transform_res.cst,
            original_ruamel=document,
            remediated_ruamel=rem_doc,
            original_semantic=semantic,
            remediated_semantic=rem_semantic,
            original_metadata=metadata,
            remediation_manifest=remediation_manifest,
        )
        return output_text, report_entries, context

    return output_text, report_entries


def _report_file_path(file_path: Path) -> str:
    try:
        return file_path.relative_to(Path.cwd()).as_posix()
    except ValueError:
        return file_path.as_posix()


def _get_step(document: CommentedMap, site: ExpressionSite) -> CommentedMap | None:
    jobs = document.get("jobs")
    if not isinstance(jobs, CommentedMap):
        return None
    job = jobs.get(site.job_id)
    if not isinstance(job, CommentedMap):
        return None
    steps = job.get("steps")
    if not isinstance(steps, list):
        return None
    if site.step_index >= len(steps):
        return None
    step = steps[site.step_index]
    if not isinstance(step, CommentedMap):
        return None
    return step


def _report_entry(
    file_path: Path,
    site: ExpressionSite,
    result: ValidationResult,
) -> ReportEntry:
    return ReportEntry(
        file=_report_file_path(file_path),
        job_id=site.job_id,
        step=site.step_index,
        step_id=site.step_id,
        action=result.action,
        reason=result.reason,
        env_var_added=result.env_var_name if result.action is Action.PATCHED else None,
        expression_text=site.expression_text,
        classification=site.classification,
        scalar_type=site.scalar_type,
        start_offset=site.start_offset,
        end_offset=site.end_offset,
    )
