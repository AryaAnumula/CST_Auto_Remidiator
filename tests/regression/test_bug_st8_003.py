from __future__ import annotations

from cst_auto_remediator.gha_verify import verify_output
from cst_auto_remediator.gha_verify.report import VerificationDecision, VerificationContext
from cst_auto_remediator.yaml_cst.parser import parse_yaml
from cst_auto_remediator.yaml_cst.builder import build_cst
from cst_auto_remediator.gha_semantic.builder import build_semantic_model
from cst_auto_remediator.gha_metadata.engine import MetadataWrapper


def test_bug_st8_003_untouched_step_formatting(tmp_path) -> None:
    """BUG-ST8-003: Verify that comment spacing and block scalar folding on untouched steps do not fail verification."""
    original_yaml = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - name: Step 0  # Inline Comment
        run: |
          echo "Untrusted: ${{ github.event.issue.title }}"
      - name: Step 1  # Other Inline Comment
        run:  yes | bash bin/build
          --src main
          --deploy production
"""
    file_path = tmp_path / "workflow.yml"
    file_path.write_text(original_yaml, encoding="utf-8")

    from cst_auto_remediator import remediate_file
    yaml_out, report_entries, context = remediate_file(file_path, return_context=True)

    assert context is not None
    from cst_auto_remediator.gha_verify import verify_output
    verify_res = verify_output(context)
    assert verify_res.decision in (VerificationDecision.PASS, VerificationDecision.PASS_WITH_WARNINGS)
