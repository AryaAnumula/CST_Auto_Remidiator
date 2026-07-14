"""
Regression tests for block scalar chomping and style preservation in Stage 7 Serializer & Stage 8 Verifier.
"""

from __future__ import annotations

import pytest
from pathlib import Path
from typing import Any
from cst_auto_remediator.yaml_cst.parser import parse_yaml
from cst_auto_remediator.yaml_cst.builder import build_cst
from cst_auto_remediator.gha_semantic.builder import build_semantic_model
from cst_auto_remediator.gha_metadata.engine import MetadataWrapper
from cst_auto_remediator.gha_analysis.analyzer import analyze_workflow
from cst_auto_remediator.gha_transform.planner import MutationPlanner
from cst_auto_remediator.gha_transform.transformer import CSTTransformer
from cst_auto_remediator.gha_transform.serializer import serialize_document
from cst_auto_remediator.gha_verify.verify import verify_output, VerificationContext, VerificationDecision


def run_pipeline(content: bytes) -> tuple[bytes, bytes, Any, Any, Any, Any, Any, Any]:
    """Helper to run Stage 1-7 and return execution results and CST trees."""
    # Pass 1
    doc, meta = parse_yaml(content)
    cst = build_cst(doc, meta, content.decode("utf-8"))
    semantic = build_semantic_model(cst)
    wrapper = MetadataWrapper(semantic.workflow)
    analysis = analyze_workflow(semantic.workflow, wrapper)
    plan = MutationPlanner(wrapper).build_plan(analysis)
    transform_res = CSTTransformer().transform(plan)
    output_a = serialize_document(transform_res.cst, doc, cst, content.decode("utf-8"))

    # Pass 2
    doc2, meta2 = parse_yaml(output_a)
    cst2 = build_cst(doc2, meta2, output_a.decode("utf-8"))
    semantic2 = build_semantic_model(cst2)
    wrapper2 = MetadataWrapper(semantic2.workflow)
    analysis2 = analyze_workflow(semantic2.workflow, wrapper2)
    plan2 = MutationPlanner(wrapper2).build_plan(analysis2)
    transform_res2 = CSTTransformer().transform(plan2)
    output_b = serialize_document(transform_res2.cst, doc2, cst2, output_a.decode("utf-8"))

    remediation_manifest = []
    for mutation in transform_res.applied_step_mutations:
        job_id = mutation.job_id
        step_idx = mutation.step_index
        orig_run = ""
        if semantic.workflow and job_id in semantic.workflow.jobs:
            s = semantic.workflow.jobs[job_id].steps
            if step_idx < len(s) and s[step_idx].run_command:
                orig_run = str(s[step_idx].run_command.command.value) if hasattr(s[step_idx].run_command.command, 'value') else str(s[step_idx].run_command.command)
        
        patched_run = ""
        if job_id in semantic2.workflow.jobs:
            s = semantic2.workflow.jobs[job_id].steps
            if step_idx < len(s) and s[step_idx].run_command:
                patched_run = str(s[step_idx].run_command.command.value) if hasattr(s[step_idx].run_command.command, 'value') else str(s[step_idx].run_command.command)

        for replacement in mutation.replacements:
            remediation_manifest.append({
                "job_id": job_id,
                "step_index": step_idx,
                "expression_text": replacement.original_text,
                "env_var_name": replacement.env_var_name,
                "original_run": orig_run,
                "patched_run": patched_run,
                "env_scope": "step"
            })
    
    return output_a, output_b, doc, cst, transform_res.cst, semantic, meta, remediation_manifest


def test_block_scalar_variants() -> None:
    """Test all six block scalar variants under active remediation."""
    variants = {
        "clip_literal": (
            b"name: Test\n"
            b"on: push\n"
            b"jobs:\n"
            b"  test:\n"
            b"    runs-on: ubuntu-latest\n"
            b"    steps:\n"
            b"      - run: |\n"
            b"          echo \"Vulnerable: ${{ github.event.issue.title }}\"\n"
        ),
        "strip_literal": (
            b"name: Test\n"
            b"on: push\n"
            b"jobs:\n"
            b"  test:\n"
            b"    runs-on: ubuntu-latest\n"
            b"    steps:\n"
            b"      - run: |-\n"
            b"          echo \"Vulnerable: ${{ github.event.issue.title }}\"\n"
        ),
        "keep_literal": (
            b"name: Test\n"
            b"on: push\n"
            b"jobs:\n"
            b"  test:\n"
            b"    runs-on: ubuntu-latest\n"
            b"    steps:\n"
            b"      - run: |+\n"
            b"          echo \"Vulnerable: ${{ github.event.issue.title }}\"\n"
            b"\n"
            b"\n"
        ),
        "clip_folded": (
            b"name: Test\n"
            b"on: push\n"
            b"jobs:\n"
            b"  test:\n"
            b"    runs-on: ubuntu-latest\n"
            b"    steps:\n"
            b"      - run: >\n"
            b"          echo \"Vulnerable: ${{ github.event.issue.title }}\"\n"
        ),
        "strip_folded": (
            b"name: Test\n"
            b"on: push\n"
            b"jobs:\n"
            b"  test:\n"
            b"    runs-on: ubuntu-latest\n"
            b"    steps:\n"
            b"      - run: >-\n"
            b"          echo \"Vulnerable: ${{ github.event.issue.title }}\"\n"
        ),
        "keep_folded": (
            b"name: Test\n"
            b"on: push\n"
            b"jobs:\n"
            b"  test:\n"
            b"    runs-on: ubuntu-latest\n"
            b"    steps:\n"
            b"      - run: >+\n"
            b"          echo \"Vulnerable: ${{ github.event.issue.title }}\"\n"
            b"\n"
            b"\n"
        ),
        "nasty_strip_literal_empty_lines": (
            b"name: Test\n"
            b"on: push\n"
            b"jobs:\n"
            b"  test:\n"
            b"    runs-on: ubuntu-latest\n"
            b"    steps:\n"
            b"      - run: |-\n"
            b"          echo \"one\"\n"
            b"\n"
            b"          echo \"Vulnerable: ${{ github.event.issue.title }}\"\n"
        ),
        "nasty_strip_folded_empty_lines": (
            b"name: Test\n"
            b"on: push\n"
            b"jobs:\n"
            b"  test:\n"
            b"    runs-on: ubuntu-latest\n"
            b"    steps:\n"
            b"      - run: >-\n"
            b"          echo \"one\"\n"
            b"\n"
            b"          echo \"Vulnerable: ${{ github.event.issue.title }}\"\n"
        ),
    }

    for name, content in variants.items():
        out_a, out_b, doc_orig, cst_orig, rem_cst_transform, semantic_orig, meta_orig, applied_mutations = run_pipeline(content)

        # 1. Idempotency Check: Output A must be identical to Output B
        assert out_a == out_b, f"Idempotency failed for {name}"

        # 2. Block indicator preservation (chomping only — explicit indent
        #    indicators like |2 are position-dependent and intentionally
        #    dropped when env injection changes the tree structure)
        orig_header = ""
        rem_header = ""
        for line in content.decode("utf-8").splitlines():
            if "run:" in line:
                orig_header = line.strip()
                break
        for line in out_a.decode("utf-8").splitlines():
            if "run:" in line:
                rem_header = line.strip()
                break

        # Extract only the block scalar symbol and chomping indicator
        orig_suffix = orig_header.split("run:")[1].strip()
        rem_suffix = rem_header.split("run:")[1].strip()
        # Extract type char (| or >) and chomping char (- or + or empty)
        def extract_type_and_chomping(s: str) -> tuple[str, str]:
            if not s:
                return ("", "")
            type_char = s[0]  # | or >
            chomping = ""
            for c in s[1:]:
                if c in ("-", "+"):
                    chomping = c
            return type_char, chomping
        orig_type, orig_chomp = extract_type_and_chomping(orig_suffix)
        rem_type, rem_chomp = extract_type_and_chomping(rem_suffix)
        assert orig_type == rem_type, f"Scalar type mismatch for {name}: expected {orig_type!r}, got {rem_type!r}"
        assert orig_chomp == rem_chomp, f"Chomping mismatch for {name}: expected {orig_chomp!r}, got {rem_chomp!r}"

        # 3. Stage 8 Verification
        doc_rem, meta_rem = parse_yaml(out_a)
        semantic_rem = build_semantic_model(rem_cst_transform) # verify with transform cst

        context = VerificationContext(
            original_yaml=content.decode("utf-8"),
            remediated_yaml=out_a.decode("utf-8"),
            original_cst=cst_orig,
            remediated_cst=rem_cst_transform,
            original_ruamel=doc_orig,
            remediated_ruamel=doc_rem,
            remediated_semantic=semantic_rem,
            original_metadata=meta_orig,
            remediation_manifest=applied_mutations
        )
        report = verify_output(context)
        assert report.decision != VerificationDecision.FAIL, f"Verification failed for {name}: {report.summary}"
        
        # Verify formatting metrics were populated
        metrics = report.block_scalar_metrics
        assert metrics is not None
        assert metrics["literal_preserved"] + metrics["folded_preserved"] > 0
        assert metrics["scalar_drift"] == 0
