import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
raw_path = Path("c:/Users/user/.gemini/antigravity-ide/brain/a6734a41-c411-43f0-8d53-e5943a258f59/phase4_catalog_raw.json")
data = json.loads(raw_path.read_text(encoding="utf-8"))

targets = {
    '41.ai-trigger.yml',
    '46.ai-fix-bot-issues.yml',
    '27.filter-files.yml'
}

for w in data:
    if w["file"] in targets:
        print(f"--- {w['file']} ---")
        print("Bug Candidate:", w.get("bug_candidate"))
        if w["file"] == "25.rwf-auto-pull-request.yaml":
            # Re-run to get context
            file_path = Path("c:/CST/testing/Real Files/multi line/25.rwf-auto-pull-request.yaml")
            from cst_auto_remediator import remediate_file
            yaml_out, report, context = remediate_file(file_path, return_context=True)
            if context:
                print("Original trailing:", repr(context.original_yaml[-20:]))
                print("Remediated trailing:", repr(yaml_out[-20:]))
        print()
