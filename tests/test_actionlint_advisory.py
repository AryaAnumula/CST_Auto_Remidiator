import pytest
from cst_auto_remediator.gha_verify.report import VerificationContext, VerificationDecision
from cst_auto_remediator.gha_verify.verify import verify_output

from cst_auto_remediator.yaml_cst.parser import parse_yaml
from cst_auto_remediator.yaml_cst.builder import build_cst
from cst_auto_remediator.gha_semantic.builder import build_semantic_model

def test_actionlint_advisory_mode():
    content = "name: dummy\n"
    doc, meta = parse_yaml(content.encode("utf-8"))
    cst = build_cst(doc, meta)
    semantic = build_semantic_model(cst)
    
    context = VerificationContext(
        original_yaml=content,
        remediated_yaml=content,
        original_cst=cst,
        remediated_cst=cst,
        original_ruamel=doc,
        remediated_ruamel=doc,
        original_semantic=semantic,
        remediated_semantic=semantic,
        original_metadata=meta,
        remediation_manifest=[]
    )
    
    # Run with default (strict_actionlint=False)
    report = verify_output(context, strict_actionlint=False)
    # Since mutation boundary is skipped, and other passes pass/skip (they are dummy here so they probably skip/pass)
    # The key is actionlint does not cause failure
    # Actionlint will be SKIPPED if not installed, or PASS if installed. Either way, no failure.
    assert "actionlint_pass" in report.advisory_passes
    assert report.decision != VerificationDecision.FAIL

    # Run with strict_actionlint=True. If actionlint is missing, it will FAIL.
    report = verify_output(context, strict_actionlint=True)
    if report.advisory_passes["actionlint_pass"]["status"] == "SKIPPED":
        assert report.decision == VerificationDecision.FAIL
