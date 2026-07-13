from __future__ import annotations

from cst_auto_remediator.gha_analysis.analyzer import analyze_workflow
from cst_auto_remediator.gha_metadata.engine import MetadataWrapper
from cst_auto_remediator.yaml_cst.parser import parse_yaml
from cst_auto_remediator.yaml_cst.builder import build_cst
from cst_auto_remediator.gha_semantic.builder import build_semantic_model
from cst_auto_remediator.gha_analysis.nodes import AnalysisDecision, BailoutReason
from cst_auto_remediator.gha_metadata.providers import ExpressionProvider


def test_bug_st8_001_bailout_propagation() -> None:
    """BUG-ST8-001: Ensure step-level bailout propagation executes correctly inside the analyzer."""
    content = """
    name: Regression Test BUG-ST8-001
    on: push
    jobs:
      test:
        runs-on: ubuntu-latest
        steps:
          - name: Mixed step
            run: |
              echo "Untrusted: ${{ github.event.issue.title }}"
              eval "${{ github.event.issue.body }}"
    """
    doc, meta = parse_yaml(content.encode("utf-8"))
    cst = build_cst(doc, meta)
    semantic = build_semantic_model(cst)
    wrapper = MetadataWrapper(semantic.workflow)
    analysis = analyze_workflow(semantic.workflow, wrapper)

    exprs = semantic.workflow.jobs["test"].steps[0].run_command.expression_sites
    
    # First expression (github.event.issue.title) should be propagated to BAILOUT due to the eval block
    meta_title = wrapper.get(ExpressionProvider, exprs[0])
    classif_title = analysis.expression_classifications[meta_title.stable_id]
    assert classif_title.decision == AnalysisDecision.BAILOUT
    assert classif_title.bailout_reason == BailoutReason.EVAL_SINK

    # Second expression (github.event.issue.body) should be directly BAILOUT
    meta_body = wrapper.get(ExpressionProvider, exprs[1])
    classif_body = analysis.expression_classifications[meta_body.stable_id]
    assert classif_body.decision == AnalysisDecision.BAILOUT
    assert classif_body.bailout_reason == BailoutReason.EVAL_SINK
