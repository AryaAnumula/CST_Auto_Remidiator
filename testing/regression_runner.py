import sys
import json
import argparse
from pathlib import Path

# Add src to python path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cst_auto_remediator import remediate_file

def main():
    parser = argparse.ArgumentParser(description="Gold Standard Regression Test Runner")
    parser.add_argument("--generate", action="store_true", help="Generate expected output files (golden master)")
    parser.add_argument("--verify", action="store_true", help="Verify actual outputs against expected golden master files")
    args = parser.parse_args()

    if not args.generate and not args.verify:
        parser.print_help()
        sys.exit(1)

    inputs_dir = Path(__file__).resolve().parent / "inputs"
    expected_dir = Path(__file__).resolve().parent / "expected"
    expected_dir.mkdir(parents=True, exist_ok=True)

    test_files = sorted(list(inputs_dir.glob("*.yml")))
    if not test_files:
        print("No test files found in testing/inputs/")
        sys.exit(1)

    passed_count = 0
    failed_count = 0

    print(f"Discovered {len(test_files)} test files.")

    for test_file in test_files:
        name = test_file.name
        expected_yml_path = expected_dir / f"{test_file.stem}.expected.yml"
        expected_json_path = expected_dir / f"{test_file.stem}.expected.json"

        # Initialize default values
        actual_yml = None
        actual_report = []

        try:
            actual_yml, actual_report, context = remediate_file(test_file, return_context=True)
        except Exception as exc:
            # For known parsing failures, wrap the exception in the report
            actual_report = [{
                "file": name,
                "action": "BAILED",
                "reason": str(exc.__class__.__name__)
            }]
            actual_yml = test_file.read_text(encoding="utf-8")

        # Clean/normalize absolute paths in report for deterministic comparison
        clean_report = []
        for entry in actual_report:
            entry_copy = dict(entry)
            # Make temp files or absolute paths relative to testing context
            if "file" in entry_copy and entry_copy["file"]:
                entry_copy["file"] = Path(entry_copy["file"]).name
            clean_report.append(entry_copy)

        if args.generate:
            # Golden master generation pass
            if actual_yml is not None:
                expected_yml_path.write_bytes(actual_yml.encode("utf-8"))
            else:
                expected_yml_path.write_bytes(test_file.read_bytes())
            expected_json_path.write_bytes(json.dumps(clean_report, indent=2).encode("utf-8"))
            print(f"[GENERATE] Created expected outputs for {name}")
            passed_count += 1
        
        elif args.verify:
            # Verification check pass
            if not expected_yml_path.exists() or not expected_json_path.exists():
                print(f"[FAIL] Missing golden master files for {name}")
                failed_count += 1
                continue

            expected_yml = expected_yml_path.read_bytes().decode("utf-8")
            expected_report = json.loads(expected_json_path.read_bytes().decode("utf-8"))

            # Byte-for-byte comparison of output YAML
            actual_to_compare = actual_yml if actual_yml is not None else test_file.read_bytes().decode("utf-8")
            if actual_to_compare != expected_yml:
                print(f"[FAIL] Byte-for-byte YAML mismatch in {name}")
                print(f"Expected:\n{expected_yml}\nActual:\n{actual_yml}")
                failed_count += 1
                continue

            # Key-by-key comparison of report JSON
            if clean_report != expected_report:
                print(f"[FAIL] Report JSON mismatch in {name}")
                print(f"Expected:\n{json.dumps(expected_report, indent=2)}")
                print(f"Actual:\n{json.dumps(clean_report, indent=2)}")
                failed_count += 1
                continue

            print(f"[PASS] {name}")
            passed_count += 1

    print("\n--- RESULTS ---")
    print(f"Passed: {passed_count}")
    print(f"Failed: {failed_count}")
    
    if failed_count > 0:
        sys.exit(1)

if __name__ == "__main__":
    main()
