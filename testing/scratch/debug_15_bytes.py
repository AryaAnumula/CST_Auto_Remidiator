import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from cst_auto_remediator import remediate_file
from cst_auto_remediator.yaml_cst.parser import parse_yaml
from cst_auto_remediator.yaml_cst.builder import build_cst

file_path = Path("c:/CST/testing/Real Files/single line/27.filter-files.yml")
yaml_out, report, context = remediate_file(file_path, return_context=True)

# Replicate get_step_lines
def get_step_lines(yaml_text: str, step_node, next_node_line: int | None) -> list[str]:
    lines = yaml_text.splitlines()
    start_line = step_node.span.line if step_node.span else 0
    
    step_indent = 0
    if start_line < len(lines):
        step_indent = len(lines[start_line]) - len(lines[start_line].lstrip())
        
    end_line = len(lines)
    if next_node_line is not None:
        end_line = next_node_line
    else:
        for idx in range(start_line + 1, len(lines)):
            line = lines[idx]
            stripped = line.lstrip()
            if stripped and not stripped.startswith("#"):
                if len(line) - len(stripped) < step_indent:
                    end_line = idx
                    break
                    
    raw_slice = lines[start_line:end_line]
    res = []
    for l in raw_slice:
        stripped = l.strip()
        if not stripped or stripped.startswith("#"):
            continue
        # Strip inline comment separated by space
        if " #" in stripped:
            stripped = stripped.split(" #", 1)[0].rstrip()
        # Normalize block scalar headers
        if ":" in stripped:
            parts = stripped.split(":", 1)
            val = parts[1].strip()
            if val in ("|", "|-", "|+", ">", ">-", ">+"):
                stripped = parts[0] + ": |"
        res.append(stripped)
    return res

orig_wf = context.original_semantic.workflow
# Parse remediated
rem_doc, rem_meta = parse_yaml(yaml_out.encode("utf-8"))
rem_cst = build_cst(rem_doc, rem_meta)
from cst_auto_remediator.gha_semantic.builder import build_semantic_model
rem_sem = build_semantic_model(rem_cst)
rem_wf = rem_sem.workflow

oj = orig_wf.jobs["files-changed"]
rj = rem_wf.jobs["files-changed"]

orig_start_lines = [step.node.span.line for step in oj.steps if step.node.span is not None]
rem_start_lines = [step.node.span.line for step in rj.steps if step.node.span is not None]

orig_next = orig_start_lines[12] if 12 < len(orig_start_lines) else None
rem_next = rem_start_lines[12] if 12 < len(rem_start_lines) else None

from cst_auto_remediator.gha_verify.utils import get_mutated_step_indices
mutated_steps = get_mutated_step_indices(context)

orig_lines = get_step_lines(context.original_yaml, oj.steps[11].node, orig_next)
rem_lines = get_step_lines(yaml_out, rj.steps[11].node, rem_next)

print("mutated_steps:", mutated_steps)
print("orig_lines:", orig_lines)
print("rem_lines:", rem_lines)

