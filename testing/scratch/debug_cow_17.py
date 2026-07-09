import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from cst_auto_remediator import remediate_file
from cst_auto_remediator.yaml_cst.parser import parse_yaml
from cst_auto_remediator.yaml_cst.builder import build_cst
from cst_auto_remediator.gha_semantic.builder import build_semantic_model
from cst_auto_remediator.gha_verify.utils import find_entry_value, to_primitive

file_path = Path("c:/CST/testing/Real Files/multi line/17.sub_create_pr.yml")
yaml_out, report, context = remediate_file(file_path, return_context=True)

def find_step(root, job_id, step_idx):
    jobs_entry = next(e for e in root.entries if e.key.value == "jobs")
    job_entry = next(e for e in jobs_entry.value.entries if e.key.value == job_id)
    steps_entry = next(e for e in job_entry.value.entries if e.key.value == "steps")
    return steps_entry.value.items[step_idx]

if context:
    orig_step = find_step(context.original_cst.root, "create_pr", 1)
    
    # Parse from remediated_yaml
    doc_rem, meta_rem = parse_yaml(context.remediated_yaml.encode("utf-8"))
    cst_rem = build_cst(doc_rem, meta_rem)
    rem_step = find_step(cst_rem.root, "create_pr", 1)

    run_orig = to_primitive(find_entry_value(orig_step, "run"))
    run_rem = to_primitive(find_entry_value(rem_step, "run"))

    print("run_orig == run_rem?", run_orig == run_rem)
    if run_orig != run_rem:
        print("run_orig len:", len(run_orig))
        print("run_rem len:", len(run_rem))
        print("run_orig:")
        print(repr(run_orig))
        print("run_rem:")
        print(repr(run_rem))
