import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from cst_auto_remediator import remediate_file
from cst_auto_remediator.yaml_cst.parser import parse_yaml
from cst_auto_remediator.yaml_cst.builder import build_cst
from cst_auto_remediator.gha_verify.utils import find_entry_value, to_primitive

file_path = Path("c:/CST/testing/Real Files/multi line/67.cron-cd.yaml")
yaml_out, report, context = remediate_file(file_path, return_context=True)

# Let's run the verifier manually and print the mismatch details
orig_step = context.original_semantic.workflow.jobs["api-cd"].steps[5]
rem_doc, rem_meta = parse_yaml(context.remediated_yaml.encode("utf-8"))
rem_cst = build_cst(rem_doc, rem_meta)
from cst_auto_remediator.gha_semantic.builder import build_semantic_model
rem_sem = build_semantic_model(rem_cst)
rem_step = rem_sem.workflow.jobs["api-cd"].steps[5]

run_orig = to_primitive(find_entry_value(orig_step.node, "run"))
run_rem = to_primitive(find_entry_value(rem_step.node, "run"))

# Normalization
run_orig_norm = "\n".join("" if not l.strip() else l for l in run_orig.splitlines()) + ("\n" if run_orig.endswith("\n") else "")
run_rem_norm = "\n".join("" if not l.strip() else l for l in run_rem.splitlines()) + ("\n" if run_rem.endswith("\n") else "")

print("Normalized run_orig:")
print(repr(run_orig_norm))
print("Normalized run_rem:")
print(repr(run_rem_norm))
