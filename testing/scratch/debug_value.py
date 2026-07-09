import sys
from pathlib import Path

# Add src/ to Python path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from cst_auto_remediator import remediate_file
from cst_auto_remediator.yaml_cst.parser import parse_yaml
from cst_auto_remediator.yaml_cst.builder import build_cst
from cst_auto_remediator.gha_semantic.builder import build_semantic_model

file_path = Path("c:/CST/testing/Real Files/multi line/36.archive-closer.yml")
yaml_out, report, context = remediate_file(file_path, return_context=True)

# Parse original
doc_orig, meta_orig = parse_yaml(file_path.read_bytes())
sem_orig = build_semantic_model(build_cst(doc_orig, meta_orig))
run_orig = sem_orig.workflow.jobs["close-original"].steps[0].run_command.command.value

# Parse remediated
doc_rem, meta_rem = parse_yaml(yaml_out.encode("utf-8"))
sem_rem = build_semantic_model(build_cst(doc_rem, meta_rem))
run_rem = sem_rem.workflow.jobs["close-original"].steps[0].run_command.command.value

print("--- ORIGINAL VALUE ---")
print(repr(run_orig))
print("\n--- REMEDIATED VALUE ---")
print(repr(run_rem))
