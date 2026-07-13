import sys
from pathlib import Path

# Add src/ to Python path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from cst_auto_remediator import remediate_file
from cst_auto_remediator.gha_verify import verify_output

file_path = Path("c:/CST/testing/Real Files/multi line/67.cron-cd.yaml")
yaml_out, report, context = remediate_file(file_path, return_context=True)

print("--- REPORT ---")
for entry in report:
    print(f"Action: {entry['action']}, Reason: {entry.get('reason')}, EnvVar: {entry.get('env_var_added')}")

print("\n--- YAML OUT ---")
print(yaml_out)

if context:
    verify_res = verify_output(context)
    print("\n--- VERIFICATION DECISION ---")
    print(verify_res.decision)
    for f in verify_res.findings:
        print(f"Code: {f.code}, Message: {f.message}")
