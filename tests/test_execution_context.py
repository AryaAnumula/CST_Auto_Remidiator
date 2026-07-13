"""
Comprehensive unit tests for Stage 5 Execution Context analysis and resolvability.
"""

import pytest
from cst_auto_remediator.gha_metadata.engine import MetadataWrapper
from cst_auto_remediator.gha_analysis.analyzer import analyze_workflow
from cst_auto_remediator.gha_analysis.nodes import AnalysisDecision, BailoutReason
from cst_auto_remediator.gha_metadata.providers import ExpressionProvider
from cst_auto_remediator.gha_semantic.builder import build_semantic_model
from cst_auto_remediator.yaml_cst.builder import build_cst
from cst_auto_remediator.yaml_cst.parser import parse_yaml


def _get_analysis(workflow_content: str):
    doc, meta = parse_yaml(workflow_content.encode("utf-8"))
    cst = build_cst(doc, meta)
    semantic = build_semantic_model(cst)
    wrapper = MetadataWrapper(semantic.workflow)
    analysis = analyze_workflow(semantic.workflow, wrapper)
    return semantic.workflow, wrapper, analysis


def test_plain_scalar_patchable() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: 'echo "title: ${{ github.event.issue.title }}"'
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.REMEDIATE


def test_double_quote_patchable() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: 'echo "${{ github.event.issue.title }}"'
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.REMEDIATE


def test_single_quote_skip() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: "echo '${{ github.event.issue.title }}'"
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.SKIP


def test_literal_block_patchable() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: |
          echo "title: ${{ github.event.issue.title }}"
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.REMEDIATE


def test_folded_block_patchable() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: >
          echo "title: ${{ github.event.issue.title }}"
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.REMEDIATE


def test_multiple_commands() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: |
          echo "hello"
          echo "${{ github.event.issue.title }}"
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.REMEDIATE


def test_pipeline_patchable() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: 'echo "${{ github.event.issue.title }}" | grep -i "urgent"'
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.REMEDIATE


def test_unicode_patchable() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: 'echo "🚀 ${{ github.event.issue.title }} 🌟"'
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.REMEDIATE


def test_comments_and_blank_lines() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: |
          # This is a comment
          
          echo "${{ github.event.issue.title }}"
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.REMEDIATE


def test_shell_override_and_unsupported_shell() -> None:
    # Supported shell override
    content_ok = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - shell: bash
        run: echo "${{ github.event.issue.title }}"
"""
    wf, wrapper, analysis = _get_analysis(content_ok)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.REMEDIATE

    # Unsupported shell override
    content_fail = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - shell: python
        run: print("${{ github.event.issue.title }}")
"""
    wf, wrapper, analysis = _get_analysis(content_fail)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.BAILOUT
    assert classif.bailout_reason == BailoutReason.UNSUPPORTED_SHELL


def test_heredoc_untrusted_bail() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: |
          cat <<EOF
          ${{ github.event.issue.title }}
          EOF
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.BAILOUT
    assert classif.bailout_reason == BailoutReason.HEREDOC_DELIMITER


def test_heredoc_trusted_skip() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: |
          cat <<EOF
          ${{ github.sha }}
          EOF
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.SAFE
    assert classif.bailout_reason == BailoutReason.NONE


def test_eval_untrusted_bail() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: eval "echo ${{ github.event.issue.title }}"
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.BAILOUT
    assert classif.bailout_reason == BailoutReason.EVAL_SINK


def test_eval_trusted_skip() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: eval "echo ${{ github.sha }}"
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.SAFE


def test_subshell_untrusted_bail() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo $(echo ${{ github.event.issue.title }})
"""
    wf, wrapper, analysis = _get_analysis(content)
    expr = wf.jobs["test"].steps[0].run_command.expression_sites[0]
    expr_meta = wrapper.get(ExpressionProvider, expr)
    classif = analysis.expression_classifications[expr_meta.stable_id]
    assert classif.decision == AnalysisDecision.BAILOUT
    assert classif.bailout_reason == BailoutReason.NESTED_SUBSHELL_MULTILINE


def test_mixed_decisions_single_block() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: |
          echo "${{ github.sha }}"
          echo "${{ github.event.issue.title }}"
          eval "${{ github.event.issue.body }}"
"""
    wf, wrapper, analysis = _get_analysis(content)
    exprs = wf.jobs["test"].steps[0].run_command.expression_sites
    
    # sha -> safe
    meta_sha = wrapper.get(ExpressionProvider, exprs[0])
    assert analysis.expression_classifications[meta_sha.stable_id].decision == AnalysisDecision.SAFE
    
    # title -> remediate
    meta_title = wrapper.get(ExpressionProvider, exprs[1])
    assert analysis.expression_classifications[meta_title.stable_id].decision == AnalysisDecision.BAILOUT
    
    # body -> bail (eval)
    meta_body = wrapper.get(ExpressionProvider, exprs[2])
    assert analysis.expression_classifications[meta_body.stable_id].decision == AnalysisDecision.BAILOUT
    assert analysis.expression_classifications[meta_body.stable_id].bailout_reason == BailoutReason.EVAL_SINK


def test_multiple_expressions_logical_and_concat() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: echo "${{ github.event.issue.title }} || ${{ github.event.issue.body }}"
      - run: echo "${{ github.event.issue.title }}${{ github.event.issue.body }}"
"""
    wf, wrapper, analysis = _get_analysis(content)
    
    # Logic chain run
    exprs_chain = wf.jobs["test"].steps[0].run_command.expression_sites
    for e in exprs_chain:
        meta = wrapper.get(ExpressionProvider, e)
        assert analysis.expression_classifications[meta.stable_id].decision == AnalysisDecision.REMEDIATE
        
    # Concat run
    exprs_concat = wf.jobs["test"].steps[1].run_command.expression_sites
    for e in exprs_concat:
        meta = wrapper.get(ExpressionProvider, e)
        assert analysis.expression_classifications[meta.stable_id].decision == AnalysisDecision.REMEDIATE


def test_p201_same_line_two_untrusted() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: 'echo "${{ github.event.issue.title }} and ${{ github.event.issue.body }}"'
"""
    wf, wrapper, analysis = _get_analysis(content)
    exprs = wf.jobs["test"].steps[0].run_command.expression_sites
    assert len(exprs) == 2
    for e in exprs:
        meta = wrapper.get(ExpressionProvider, e)
        assert analysis.expression_classifications[meta.stable_id].decision == AnalysisDecision.REMEDIATE


def test_p202_trusted_untrusted_same_command() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: 'echo "${{ github.sha }} and ${{ github.event.issue.title }}"'
"""
    wf, wrapper, analysis = _get_analysis(content)
    exprs = wf.jobs["test"].steps[0].run_command.expression_sites
    assert len(exprs) == 2
    
    meta_sha = wrapper.get(ExpressionProvider, exprs[0])
    assert analysis.expression_classifications[meta_sha.stable_id].decision == AnalysisDecision.SAFE
    
    meta_title = wrapper.get(ExpressionProvider, exprs[1])
    assert analysis.expression_classifications[meta_title.stable_id].decision == AnalysisDecision.REMEDIATE


def test_p203_three_duplicates() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: |
          echo "${{ github.event.issue.title }}"
          echo "${{ github.event.issue.title }}"
          echo "${{ github.event.issue.title }}"
"""
    wf, wrapper, analysis = _get_analysis(content)
    exprs = wf.jobs["test"].steps[0].run_command.expression_sites
    assert len(exprs) == 3
    for e in exprs:
        meta = wrapper.get(ExpressionProvider, e)
        assert analysis.expression_classifications[meta.stable_id].decision == AnalysisDecision.REMEDIATE


def test_p204_adjacent_expressions() -> None:
    content = """
name: Test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: 'echo "${{ github.event.issue.title }}${{ github.event.issue.body }}"'
"""
    wf, wrapper, analysis = _get_analysis(content)
    exprs = wf.jobs["test"].steps[0].run_command.expression_sites
    assert len(exprs) == 2
    for e in exprs:
        meta = wrapper.get(ExpressionProvider, e)
        assert analysis.expression_classifications[meta.stable_id].decision == AnalysisDecision.REMEDIATE
