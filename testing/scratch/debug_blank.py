import sys
from pathlib import Path
import difflib

# Read original
orig_file = Path("c:/CST/testing/Real Files/multi line/54.update.yaml")
original_text = orig_file.read_text(encoding="utf-8")

# Let's run remediate to get raw serialized_text before restore_blank_lines
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from cst_auto_remediator.yaml_cst.parser import parse_yaml
from cst_auto_remediator.yaml_cst.builder import build_cst
from cst_auto_remediator.gha_semantic.builder import build_semantic_model
from cst_auto_remediator.gha_metadata.engine import MetadataWrapper
from cst_auto_remediator.gha_analysis.analyzer import analyze_workflow
from cst_auto_remediator.gha_transform.planner import MutationPlanner
from cst_auto_remediator.gha_transform.transformer import CSTTransformer
from cst_auto_remediator.gha_transform.serializer import serialize_document

doc, meta = parse_yaml(original_text.encode("utf-8"))
cst = build_cst(doc, meta)
semantic = build_semantic_model(cst)
wrapper = MetadataWrapper(semantic.workflow)
analysis = analyze_workflow(semantic.workflow, wrapper)
plan = MutationPlanner(wrapper).build_plan(analysis)
transform_res = CSTTransformer().transform(plan)

# We can call serialize_document with original_text=None to get raw serialized_str
from ruamel.yaml import YAML
from io import StringIO
yaml_printer = YAML(typ="rt")
yaml_printer.preserve_quotes = True
yaml_printer.default_flow_style = False
yaml_printer.width = 4096
final_ruamel = doc # or copy
import copy
final_ruamel = copy.deepcopy(doc)
from cst_auto_remediator.gha_transform.serializer import sync_cst_to_ruamel
orig_to_copy = {}
from cst_auto_remediator.gha_transform.serializer import _build_orig_to_copy
_build_orig_to_copy(doc, final_ruamel, orig_to_copy)
context_mapping = {}
# Build mock cst_to_ruamel
from cst_auto_remediator.gha_transform.serializer import SerializationContext
s_ctx = SerializationContext(doc, cst)
sync_cst_to_ruamel(transform_res.cst.root, final_ruamel, s_ctx.cst_to_ruamel, orig_to_copy)

out_stream = StringIO()
yaml_printer.dump(final_ruamel, out_stream)
serialized_text = out_stream.getvalue()

orig_lines = original_text.splitlines()
ser_lines = serialized_text.splitlines()

orig_non_blank = []
orig_blanks = []
current_blanks = []
for line in orig_lines:
    if not line.strip():
        current_blanks.append(line)
    else:
        orig_non_blank.append(line)
        orig_blanks.append(current_blanks)
        current_blanks = []

ser_non_blank = []
for line in ser_lines:
    if line.strip():
        ser_non_blank.append(line)

orig_stripped = [line.strip() for line in orig_non_blank]
ser_stripped = [line.strip() for line in ser_non_blank]

print("--- ALIGNMENT ---")
i, j = 0, 0
while i < len(orig_stripped) and j < len(ser_stripped):
    if orig_stripped[i] == ser_stripped[j]:
        print(f"Match: orig[{i}]={orig_stripped[i]!r} -> ser[{j}]={ser_stripped[j]!r}, blanks={orig_blanks[i]}")
        i += 1
        j += 1
    else:
        matched = False
        for w in range(1, 10):
            if j + w < len(ser_stripped) and orig_stripped[i] == ser_stripped[j + w]:
                print(f"Insert in ser: skipping {ser_stripped[j:j+w]}")
                j += w
                print(f"Match: orig[{i}]={orig_stripped[i]!r} -> ser[{j}]={ser_stripped[j]!r}, blanks={orig_blanks[i]}")
                i += 1
                j += 1
                matched = True
                break
            elif i + w < len(orig_stripped) and orig_stripped[i + w] == ser_stripped[j]:
                print(f"Delete in orig: skipping {orig_stripped[i:i+w]}")
                i += w
                print(f"Match: orig[{i}]={orig_stripped[i]!r} -> ser[{j}]={ser_stripped[j]!r}, blanks={orig_blanks[i]}")
                i += 1
                j += 1
                matched = True
                break
        if not matched:
            print(f"Mutate/Mismatch: orig[{i}]={orig_stripped[i]!r} vs ser[{j}]={ser_stripped[j]!r}, blanks={orig_blanks[i]}")
            i += 1
            j += 1
