import sys
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')

# Add src/ to Python path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from cst_auto_remediator import remediate_file
from cst_auto_remediator.gha_verify import verify_output

file_path = Path("c:/CST/testing/Real Files/multi line/38.project-automation.yml")
yaml_out, report, context = remediate_file(file_path, return_context=True)

if context:
    report = verify_output(context)
    print("--- DECISION ---")
    print(report.decision)
    print("--- FINDINGS ---")
    for f in report.findings:
        print(f"Code: {f.code}, Message: {f.message}")
    
    from cst_auto_remediator.gha_analysis.analyzer import analyze_workflow
    from cst_auto_remediator.gha_metadata.providers import ExpressionProvider
    from cst_auto_remediator.gha_metadata.engine import MetadataWrapper
    wrapper = MetadataWrapper(context.original_semantic.workflow)
    analysis = analyze_workflow(context.original_semantic.workflow, wrapper)
    
    print("--- EXPRESSIONS ---")
    for job_id, job in context.original_semantic.workflow.jobs.items():
        for step in job.steps:
            if step.run_command:
                for site in step.run_command.expression_sites:
                    meta = wrapper.get(ExpressionProvider, site)
                    classif = analysis.expression_classifications[meta.stable_id]
                    print(f"Step '{step.step_index}' | Expr: {site.expression_text} | Decision: {classif.decision} | Reason: {classif.bailout_reason}")
    print("--- REMEDIATED YAML ---")
    print(yaml_out)
