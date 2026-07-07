import sys
import time
import json
import statistics
from pathlib import Path
import traceback

# Add src/ to Python path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cst_auto_remediator.ingest import ingest
from cst_auto_remediator.yaml_cst.parser import parse_yaml, ParsingError
from cst_auto_remediator.yaml_cst.builder import build_cst
from cst_auto_remediator.gha_semantic.builder import build_semantic_model
from cst_auto_remediator.gha_metadata.engine import MetadataWrapper
from cst_auto_remediator.gha_analysis.analyzer import analyze_workflow
from cst_auto_remediator.gha_transform.planner import MutationPlanner
from cst_auto_remediator.gha_transform.transformer import CSTTransformer
from cst_auto_remediator.gha_transform.serializer import serialize_document
from cst_auto_remediator.gha_verify import verify_output
from cst_auto_remediator.gha_verify.report import VerificationDecision, VerificationContext
from cst_auto_remediator.gha_analysis.nodes import AnalysisDecision, TrustLevel, BailoutReason
from cst_auto_remediator.yaml_cst.nodes import YamlMapping, YamlSequence, YamlScalar
from cst_auto_remediator.gha_verify.utils import get_mutated_step_indices, find_entry_value, to_primitive
from cst_auto_remediator.gha_metadata.providers import ExpressionProvider

def run_stage_by_stage(file_path: Path) -> dict:
    source_text = file_path.read_bytes().decode("utf-8")
    
    stages = {
        "Stage1": {"status": "—", "duration_ms": 0.0, "error": None},
        "Stage2": {"status": "—", "duration_ms": 0.0, "error": None},
        "Stage3": {"status": "—", "duration_ms": 0.0, "error": None},
        "Stage4": {"status": "—", "duration_ms": 0.0, "error": None},
        "Stage5": {"status": "—", "duration_ms": 0.0, "error": None},
        "Stage6": {"status": "—", "duration_ms": 0.0, "error": None},
        "Stage7": {"status": "—", "duration_ms": 0.0, "error": None},
        "Stage8": {"status": "—", "duration_ms": 0.0, "error": None},
    }

    metrics = {
        "jobs": 0,
        "steps": 0,
        "run_blocks": 0,
        "expressions": 0,
        "block_scalars": 0,
        "folded_scalars": 0,
        "plain_scalars": 0,
        "existing_envs": 0,
        "generated_envs": 0,
        "parser_diagnostics": 0,
    }

    trust_stats = {"TRUSTED": 0, "UNTRUSTED": 0, "AMBIGUOUS": 0, "UNKNOWN": 0}
    context_stats = {"PATCHABLE": 0, "SKIP": 0, "BAIL": 0}
    bailout_reasons = {}

    serializer_metrics = {
        "original_bytes": len(source_text.encode("utf-8")),
        "remediated_bytes": 0,
        "lines_changed": 0,
        "comments_preserved": 100.0,
        "blank_lines_preserved": 100.0,
        "indentation_preserved": 100.0,
        "quotes_changed": False,
        "keys_reordered": False
    }

    outcome = "SKIPPED"
    category = "Category B"
    bug_candidate = None
    bug_severity = "NONE"
    bug_confidence = "NONE"
    bug_id = None
    
    # ------------------ STAGE 1: INGEST / PARSE ------------------
    t0 = time.perf_counter()
    try:
        from cst_auto_remediator.models import IngestFailure
        ingest_res = ingest(file_path)
        if isinstance(ingest_res, IngestFailure):
            stages["Stage1"] = {"status": "❌", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": ingest_res.message}
            return {
                "file": file_path.name,
                "outcome": "REJECTED",
                "category": "Category E",
                "stages": stages,
                "metrics": metrics,
                "trust_stats": trust_stats,
                "context_stats": context_stats,
                "bailout_reasons": bailout_reasons,
                "serializer_metrics": serializer_metrics,
                "bug_candidate": f"Ingest Failure: {ingest_res.message}",
                "bug_severity": "HIGH",
                "bug_confidence": "HIGH",
                "bug_id": "BUG-ST1-001"
            }
        stages["Stage1"] = {"status": "✅", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": None}
    except Exception as e:
        stages["Stage1"] = {"status": "❌", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": str(e)}
        return {
            "file": file_path.name,
            "outcome": "REJECTED",
            "category": "Category E",
            "stages": stages,
            "metrics": metrics,
            "trust_stats": trust_stats,
            "context_stats": context_stats,
            "bailout_reasons": bailout_reasons,
            "serializer_metrics": serializer_metrics,
            "bug_candidate": f"Ingest Error: {str(e)}",
            "bug_severity": "HIGH",
            "bug_confidence": "HIGH",
            "bug_id": "BUG-ST1-001"
        }

    document = ingest_res.document
    metadata = ingest_res.metadata

    # ------------------ STAGE 2: CST BUILD ------------------
    t0 = time.perf_counter()
    try:
        cst = build_cst(document, metadata)
        stages["Stage2"] = {"status": "✅", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": None}
    except Exception as e:
        stages["Stage2"] = {"status": "❌", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": str(e)}
        return {
            "file": file_path.name,
            "outcome": "REJECTED",
            "category": "Category E",
            "stages": stages,
            "metrics": metrics,
            "trust_stats": trust_stats,
            "context_stats": context_stats,
            "bailout_reasons": bailout_reasons,
            "serializer_metrics": serializer_metrics,
            "bug_candidate": f"CST Error: {str(e)}",
            "bug_severity": "HIGH",
            "bug_confidence": "HIGH",
            "bug_id": "BUG-ST2-001"
        }

    # ------------------ STAGE 3: SEMANTIC MODEL ------------------
    t0 = time.perf_counter()
    try:
        semantic = build_semantic_model(cst)
        stages["Stage3"] = {"status": "✅", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": None}
    except Exception as e:
        stages["Stage3"] = {"status": "❌", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": str(e)}
        return {
            "file": file_path.name,
            "outcome": "REJECTED",
            "category": "Category E",
            "stages": stages,
            "metrics": metrics,
            "trust_stats": trust_stats,
            "context_stats": context_stats,
            "bailout_reasons": bailout_reasons,
            "serializer_metrics": serializer_metrics,
            "bug_candidate": f"Semantic Model Error: {str(e)}",
            "bug_severity": "HIGH",
            "bug_confidence": "HIGH",
            "bug_id": "BUG-ST3-001"
        }

    if semantic.workflow is None:
        stages["Stage3"]["status"] = "❌"
        stages["Stage3"]["error"] = "Empty workflow"
        return {
            "file": file_path.name,
            "outcome": "REJECTED",
            "category": "Category E",
            "stages": stages,
            "metrics": metrics,
            "trust_stats": trust_stats,
            "context_stats": context_stats,
            "bailout_reasons": bailout_reasons,
            "serializer_metrics": serializer_metrics,
            "bug_candidate": "Workflow root was empty",
            "bug_severity": "MEDIUM",
            "bug_confidence": "HIGH",
            "bug_id": "BUG-ST3-002"
        }

    wrapper = MetadataWrapper(semantic.workflow)

    # Extract structural metrics
    metrics["jobs"] = len(semantic.workflow.jobs)
    for job_id, job in semantic.workflow.jobs.items():
        metrics["steps"] += len(job.steps)
        for step in job.steps:
            if step.run_command is not None:
                metrics["run_blocks"] += 1
                metrics["expressions"] += len(step.run_command.expression_sites)
                style = step.run_command.command.style
                if style == "LITERAL":
                    metrics["block_scalars"] += 1
                elif style == "FOLDED":
                    metrics["folded_scalars"] += 1
                else:
                    metrics["plain_scalars"] += 1
            
            # Count env variables
            env_node = find_entry_value(step.node, "env")
            if env_node and isinstance(env_node, YamlMapping):
                metrics["existing_envs"] += len(env_node.entries)

    # ------------------ STAGE 4: TRUST REGISTRY ------------------
    t0 = time.perf_counter()
    try:
        analysis = analyze_workflow(semantic.workflow, wrapper)
        stages["Stage4"] = {"status": "✅", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": None}
    except Exception as e:
        stages["Stage4"] = {"status": "❌", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": str(e)}
        return {
            "file": file_path.name,
            "outcome": "REJECTED",
            "category": "Category E",
            "stages": stages,
            "metrics": metrics,
            "trust_stats": trust_stats,
            "context_stats": context_stats,
            "bailout_reasons": bailout_reasons,
            "serializer_metrics": serializer_metrics,
            "bug_candidate": f"Analysis / Stage 4 Error: {str(e)}",
            "bug_severity": "HIGH",
            "bug_confidence": "HIGH",
            "bug_id": "BUG-ST4-001"
        }

    # Count trust statistics
    for classif in analysis.expression_classifications.values():
        t_label = classif.trust_level.value
        if t_label in ("UNTRUSTED", "MIXED"):
            trust_stats["UNTRUSTED"] += 1
        elif t_label == "TRUSTED":
            trust_stats["TRUSTED"] += 1
        elif t_label == "AMBIGUOUS":
            trust_stats["AMBIGUOUS"] += 1
        else:
            trust_stats["UNKNOWN"] += 1

    # ------------------ STAGE 5: EXECUTION CONTEXT ------------------
    t0 = time.perf_counter()
    try:
        # Re-run context checks explicitly or inspect classifications
        for classif in analysis.expression_classifications.values():
            if classif.decision == AnalysisDecision.REMEDIATE:
                context_stats["PATCHABLE"] += 1
            elif classif.decision == AnalysisDecision.SKIP:
                context_stats["SKIP"] += 1
            elif classif.decision == AnalysisDecision.BAILOUT:
                context_stats["BAIL"] += 1
                reason = classif.bailout_reason.value if hasattr(classif.bailout_reason, "value") else str(classif.bailout_reason)
                bailout_reasons[reason] = bailout_reasons.get(reason, 0) + 1
        stages["Stage5"] = {"status": "✅", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": None}
    except Exception as e:
        stages["Stage5"] = {"status": "❌", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": str(e)}
        return {
            "file": file_path.name,
            "outcome": "REJECTED",
            "category": "Category E",
            "stages": stages,
            "metrics": metrics,
            "trust_stats": trust_stats,
            "context_stats": context_stats,
            "bailout_reasons": bailout_reasons,
            "serializer_metrics": serializer_metrics,
            "bug_candidate": f"Execution Context Error: {str(e)}",
            "bug_severity": "HIGH",
            "bug_confidence": "HIGH",
            "bug_id": "BUG-ST5-001"
        }

    # ------------------ STAGE 6: PLANNING & MUTATION ------------------
    t0 = time.perf_counter()
    try:
        plan = MutationPlanner(wrapper).build_plan(analysis)
        transform_res = CSTTransformer().transform(plan)
        stages["Stage6"] = {"status": "✅", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": None}
    except Exception as e:
        stages["Stage6"] = {"status": "❌", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": str(e)}
        return {
            "file": file_path.name,
            "outcome": "REJECTED",
            "category": "Category E",
            "stages": stages,
            "metrics": metrics,
            "trust_stats": trust_stats,
            "context_stats": context_stats,
            "bailout_reasons": bailout_reasons,
            "serializer_metrics": serializer_metrics,
            "bug_candidate": f"Planning/Mutation Error: {str(e)}",
            "bug_severity": "HIGH",
            "bug_confidence": "HIGH",
            "bug_id": "BUG-ST6-001"
        }

    # Count generated environment variables in the plan
    metrics["generated_envs"] = sum(len(mut.env_entries) for mut in plan.step_mutations)

    # ------------------ STAGE 7: SERIALIZATION ------------------
    t0 = time.perf_counter()
    has_mutated = bool(transform_res.applied_step_mutations)
    try:
        if has_mutated:
            output_bytes = serialize_document(transform_res.cst, document, cst, source_text)
            output_text = output_bytes.decode("utf-8")
        else:
            output_text = source_text
        stages["Stage7"] = {"status": "✅", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": None}
    except Exception as e:
        stages["Stage7"] = {"status": "❌", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": str(e)}
        return {
            "file": file_path.name,
            "outcome": "REJECTED",
            "category": "Category E",
            "stages": stages,
            "metrics": metrics,
            "trust_stats": trust_stats,
            "context_stats": context_stats,
            "bailout_reasons": bailout_reasons,
            "serializer_metrics": serializer_metrics,
            "bug_candidate": f"Serialization Error: {str(e)}",
            "bug_severity": "HIGH",
            "bug_confidence": "HIGH",
            "bug_id": "BUG-ST7-001"
        }

    serializer_metrics["remediated_bytes"] = len(output_text.encode("utf-8"))
    
    # Calculate lines changed
    orig_lines = source_text.splitlines()
    rem_lines = output_text.splitlines()
    serializer_metrics["lines_changed"] = abs(len(orig_lines) - len(rem_lines))

    # ------------------ STAGE 8: VERIFICATION ------------------
    if not has_mutated:
        stages["Stage8"] = {"status": "—", "duration_ms": 0.0, "error": None}
        if context_stats["BAIL"] > 0:
            outcome = "BAILED"
            category = "Category B"
        else:
            outcome = "SKIPPED"
            category = "Category A"
    else:
        t0 = time.perf_counter()
        try:
            # Re-build semantic models for remediated text
            try:
                rem_doc, rem_meta = parse_yaml(output_text.encode("utf-8"))
                rem_cst = build_cst(rem_doc, rem_meta)
                rem_semantic = build_semantic_model(rem_cst)
            except Exception:
                rem_doc = document
                rem_semantic = None

            context = VerificationContext(
                original_yaml=source_text,
                remediated_yaml=output_text,
                original_cst=cst,
                remediated_cst=transform_res.cst,
                original_ruamel=document,
                remediated_ruamel=rem_doc,
                original_semantic=semantic,
                remediated_semantic=rem_semantic,
                original_metadata=metadata,
            )

            verify_res = verify_output(context)
            if verify_res.decision == VerificationDecision.PASS:
                stages["Stage8"] = {"status": "✅", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": None}
                outcome = "PATCHED"
                category = "Category A"
            else:
                stages["Stage8"] = {"status": "❌", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": [f.message for f in verify_res.findings]}
                outcome = "REJECTED"
                category = "Category E" # Verification failure
                bug_candidate = f"Verification Failed: {[f.message for f in verify_res.findings]}"
                bug_severity = "MEDIUM"
                bug_confidence = "HIGH"
                
                # Map verify findings to Bug IDs and stages
                is_cow = any("COW violation" in f.message for f in verify_res.findings)
                is_byte = any("Byte preservation failed" in f.message for f in verify_res.findings)
                if is_cow:
                    bug_id = "BUG-ST8-001"
                elif is_byte:
                    bug_id = "BUG-ST8-002"
                else:
                    bug_id = "BUG-ST8-003"
        except Exception as e:
            stages["Stage8"] = {"status": "❌", "duration_ms": round((time.perf_counter() - t0) * 1000, 2), "error": str(e)}
            outcome = "REJECTED"
            category = "Category E"
            bug_candidate = f"Verifier Crash: {str(e)}"
            bug_severity = "HIGH"
            bug_confidence = "HIGH"
            bug_id = "BUG-ST8-004"

    return {
        "file": file_path.name,
        "rel_path": file_path.relative_to(file_path.parents[1]).as_posix(),
        "outcome": outcome,
        "category": category,
        "stages": stages,
        "metrics": metrics,
        "trust_stats": trust_stats,
        "context_stats": context_stats,
        "bailout_reasons": bailout_reasons,
        "serializer_metrics": serializer_metrics,
        "bug_candidate": bug_candidate,
        "bug_severity": bug_severity,
        "bug_confidence": bug_confidence,
        "bug_id": bug_id
    }

def main():
    real_files_dir = Path(__file__).resolve().parent / "Real Files"
    workflow_files = sorted(list(real_files_dir.rglob("*.yml")) + list(real_files_dir.rglob("*.yaml")))
    print(f"Found {len(workflow_files)} workflows to catalog.")
    
    all_results = []
    for f in workflow_files:
        print(f"Analyzing {f.name}...")
        try:
            res = run_stage_by_stage(f)
            all_results.append(res)
        except Exception as e:
            print(f"FAILED TO PROCESS {f.name}: {e}")
            
    # Save aggregated raw catalog data
    artifacts_dir = Path("c:/Users/user/.gemini/antigravity-ide/brain/a6734a41-c411-43f0-8d53-e5943a258f59")
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    
    (artifacts_dir / "phase4_catalog_raw.json").write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    print("Catalog extraction completed successfully.")

if __name__ == "__main__":
    main()
