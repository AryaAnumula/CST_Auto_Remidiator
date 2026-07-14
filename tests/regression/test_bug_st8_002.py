from __future__ import annotations

from cst_auto_remediator import remediate_file
from cst_auto_remediator.gha_verify import verify_output
from cst_auto_remediator.gha_verify.report import VerificationDecision, VerificationContext
from cst_auto_remediator.yaml_cst.parser import parse_yaml
from cst_auto_remediator.yaml_cst.builder import build_cst
from cst_auto_remediator.gha_semantic.builder import build_semantic_model
from cst_auto_remediator.gha_metadata.engine import MetadataWrapper


def test_bug_st8_002_crlf_trailing_spaces() -> None:
    """BUG-ST8-002: Ensure trailing whitespace and CRLF lines do not fail format verification."""
    # YAML text using CRLF and trailing spaces after the final line
    content = "name: Test\r\non: push\r\njobs:\r\n  test:\r\n    runs-on: ubuntu-latest\r\n    steps:\r\n      - run: echo 'hello'\r\n  "
    
    doc, meta = parse_yaml(content.encode("utf-8"))
    cst = build_cst(doc, meta)
    semantic = build_semantic_model(cst)
    metadata = MetadataWrapper(semantic.workflow)

    # Remediated content (no modifications needed, output matches input trailing pattern)
    remediated_yaml = content

    context = VerificationContext(
        original_yaml=content,
        remediated_yaml=remediated_yaml,
        original_cst=cst,
        remediated_cst=cst,
        original_ruamel=doc,
        remediated_ruamel=doc,
        original_semantic=semantic,
        remediated_semantic=semantic,
        original_metadata=metadata,
        remediation_manifest=[]
    )

    report = verify_output(context)
    assert report.decision in (VerificationDecision.PASS, VerificationDecision.PASS_WITH_WARNINGS)
