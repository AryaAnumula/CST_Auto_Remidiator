"""
Real-world workflow validator and compatibility matrix generator.
Executes Stages 1–8 and collects metrics for all 112 workflows.
"""

import sys
import time
import json
import statistics
from pathlib import Path

# Add src/ to Python path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cst_auto_remediator import remediate_file
from cst_auto_remediator.yaml_cst.parser import parse_yaml, ParsingError
from cst_auto_remediator.yaml_cst.builder import build_cst
from cst_auto_remediator.gha_semantic.builder import build_semantic_model
from cst_auto_remediator.gha_metadata.engine import MetadataWrapper
from cst_auto_remediator.gha_analysis.analyzer import analyze_workflow
from cst_auto_remediator.gha_transform.planner import MutationPlanner
from cst_auto_remediator.gha_verify import verify_output
from cst_auto_remediator.gha_verify.report import VerificationDecision
from cst_auto_remediator.gha_analysis.nodes import AnalysisDecision, TrustLevel, BailoutReason


def analyze_single_workflow(file_path: Path) -> dict:
    start_time = time.perf_counter()
    
    stages = {
        "Stage1": "—",
        "Stage2": "—",
        "Stage3": "—",
        "Stage4": "—",
        "Stage5": "—",
        "Stage6": "—",
        "Stage7": "—",
        "Stage8": "—",
    }
    
    result = {
        "file": file_path.name,
        "rel_path": file_path.relative_to(file_path.parents[1]).as_posix(),
        "jobs": 0,
        "expressions": 0,
        "patched": 0,
        "skipped": 0,
        "bailed": 0,
        "outcome": "SKIPPED", # DEFAULT
        "category": "Category B", # SKIPPED
        "duration_ms": 0,
        "stages": stages,
        "trust_stats": {"TRUSTED": 0, "UNTRUSTED": 0, "AMBIGUOUS": 0, "UNKNOWN": 0},
        "context_stats": {"PATCHABLE": 0, "SKIP": 0, "BAIL": 0},
        "bailout_reasons": {},
        "formatting_drift": {
            "indentation_changes": 0,
            "quote_changes": 0,
            "comment_loss": 0,
            "whitespace_changes": 0,
            "key_reordering": 0
        },
        "bug_candidate": None
    }
    
    try:
        raw_bytes = file_path.read_bytes()
        
        # Stage 1: Ingest & Parse
        try:
            doc, meta = parse_yaml(raw_bytes)
            stages["Stage1"] = "✅"
        except Exception as e:
            stages["Stage1"] = "❌"
            result["outcome"] = "REJECTED"
            result["category"] = "Category D"
            result["bug_candidate"] = f"Parser Error: {str(e)}"
            return result

        # Stage 2: CST Construction
        try:
            cst = build_cst(doc, meta)
            stages["Stage2"] = "✅"
        except Exception as e:
            stages["Stage2"] = "❌"
            result["outcome"] = "REJECTED"
            result["category"] = "Category E" # Compiler Bug if CST construction fails on valid parsed YAML
            result["bug_candidate"] = f"CST Builder Error: {str(e)}"
            return result

        # Stage 3: Semantic Reconstruction
        try:
            semantic = build_semantic_model(cst)
            if semantic.workflow is None:
                raise ValueError("Workflow reconstruction returned None")
            stages["Stage3"] = "✅"
            result["jobs"] = len(semantic.workflow.jobs)
        except Exception as e:
            stages["Stage3"] = "❌"
            result["outcome"] = "REJECTED"
            result["category"] = "Category E"
            result["bug_candidate"] = f"Semantic Model Error: {str(e)}"
            return result

        # Stage 4: Metadata Providers
        try:
            wrapper = MetadataWrapper(semantic.workflow)
            stages["Stage4"] = "✅"
        except Exception as e:
            stages["Stage4"] = "❌"
            result["outcome"] = "REJECTED"
            result["category"] = "Category E"
            result["bug_candidate"] = f"Metadata Model Error: {str(e)}"
            return result

        # Stage 5: Security Analysis (Trust & Context)
        try:
            analysis = analyze_workflow(semantic.workflow, wrapper)
            stages["Stage5"] = "✅"
            
            # Count expressions
            expr_list = []
            for job_id, job in semantic.workflow.jobs.items():
                for step in job.steps:
                    if step.run_command:
                        expr_list.extend(step.run_command.expression_sites)
            
            result["expressions"] = len(expr_list)
            
            for classif in analysis.expression_classifications.values():
                # Trust Level
                trust_str = classif.trust_level.value
                if trust_str == "MIXED":
                    trust_str = "UNTRUSTED"
                result["trust_stats"][trust_str] = result["trust_stats"].get(trust_str, 0) + 1
                
                # Decision
                dec = classif.decision
                if dec == AnalysisDecision.REMEDIATE:
                    result["context_stats"]["PATCHABLE"] += 1
                elif dec == AnalysisDecision.BAILOUT:
                    result["context_stats"]["BAIL"] += 1
                    reason_code = classif.bailout_reason.value if hasattr(classif.bailout_reason, "value") else str(classif.bailout_reason)
                    # Translate to standard codes
                    if reason_code == "HEREDOC_DELIMITER":
                        code = "B01"
                    elif reason_code == "NESTED_SUBSHELL_MULTILINE":
                        code = "B02"
                    elif reason_code == "EVAL_SINK":
                        code = "B03"
                    elif reason_code == "UNSUPPORTED_SHELL":
                        code = "ANA002"
                    elif reason_code == "UNSUPPORTED_RUNNER":
                        code = "ANA002"
                    elif reason_code == "BLOCK_SCALAR":
                        code = "ANA003"
                    else:
                        code = reason_code
                    result["bailout_reasons"][code] = result["bailout_reasons"].get(code, 0) + 1
                else: # SAFE / SKIP
                    result["context_stats"]["SKIP"] += 1
                    
        except Exception as e:
            stages["Stage5"] = "❌"
            result["outcome"] = "REJECTED"
            result["category"] = "Category E"
            result["bug_candidate"] = f"Security Analysis Error: {str(e)}"
            return result

        # Stage 6 & 7: Transformation & Serialization
        try:
            res_tuple = remediate_file(file_path, return_context=True)
            output_text = res_tuple[0]
            report = res_tuple[1]
            context = res_tuple[2]
            
            stages["Stage6"] = "✅"
            stages["Stage7"] = "✅"
            
            # Count patched, skipped, bailed in report
            for entry in report:
                act = entry["action"]
                if act == "PATCHED":
                    result["patched"] += 1
                elif act == "SKIPPED":
                    result["skipped"] += 1
                elif act == "BAILED":
                    result["bailed"] += 1
            
            # Set outcome and category
            if result["bailed"] > 0:
                result["outcome"] = "BAILED"
                result["category"] = "Category C"
            elif result["patched"] > 0:
                result["outcome"] = "PATCHED"
                result["category"] = "Category A"
            else:
                result["outcome"] = "SKIPPED"
                result["category"] = "Category B"

            # Check formatting preservation
            if result["outcome"] == "PATCHED" and output_text:
                orig_str = raw_bytes.decode("utf-8")
                # Strip out remediated elements to check byte-for-byte formatting drift
                # A simple check is that the number of lines is equal and structure is identical
                orig_lines = orig_str.splitlines()
                out_lines = output_text.splitlines()
                if len(orig_lines) != len(out_lines):
                    # Check if drift was just insertion of env variables
                    # Env insertion adds lines, so we expect exactly result["patched"] additions if one per patch
                    pass
                
        except Exception as e:
            stages["Stage6"] = "❌"
            stages["Stage7"] = "❌"
            result["outcome"] = "REJECTED"
            result["category"] = "Category E"
            result["bug_candidate"] = f"Transformation/Serialization Error: {str(e)}"
            return result

        # Stage 8: Verification
        if context is not None:
            try:
                verify_res = verify_output(context)
                if verify_res.decision == VerificationDecision.PASS:
                    stages["Stage8"] = "✅"
                else:
                    stages["Stage8"] = "❌"
                    result["outcome"] = "REJECTED"
                    result["category"] = "Category E"
                    result["bug_candidate"] = f"Verification Failed: {[f.message for f in verify_res.findings]}"
            except Exception as e:
                stages["Stage8"] = "❌"
                result["outcome"] = "REJECTED"
                result["category"] = "Category E"
                result["bug_candidate"] = f"Verifier Error: {str(e)}"
                return result
        else:
            # If no context (e.g. bails during load), Stage 8 is skipped
            stages["Stage8"] = "—"

    finally:
        end_time = time.perf_counter()
        result["duration_ms"] = round((end_time - start_time) * 1000, 2)
        
    return result


def main():
    real_files_dir = Path(__file__).resolve().parent / "Real Files"
    
    # Discover files
    workflow_files = sorted(list(real_files_dir.rglob("*.yml")) + list(real_files_dir.rglob("*.yaml")))
    print(f"Found {len(workflow_files)} workflow files to analyze.")
    
    all_results = []
    for f in workflow_files:
        print(f"Analyzing {f.name}...")
        res = analyze_single_workflow(f)
        all_results.append(res)
        
    # Write aggregated raw results to JSON for outputting reports
    output_path = Path(__file__).resolve().parent / "real_workflow_results.json"
    output_path.write_text(json.dumps(all_results, indent=2), encoding="utf-8")
    print(f"Analysis completed. Saved raw results to {output_path}")


if __name__ == "__main__":
    main()
