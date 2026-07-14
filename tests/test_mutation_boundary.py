import pytest
from cst_auto_remediator.gha_verify.report import VerificationContext, VerificationFinding, VerificationDecision
from cst_auto_remediator.gha_verify.passes.mutation_boundary_pass import MutationBoundaryPass, get_differences

def test_get_differences():
    d1 = {"jobs": {"build": {"steps": [{"run": "echo $FOO"}]}}}
    d2 = {"jobs": {"build": {"steps": [{"run": "echo $FOO", "env": {"BAR": "baz"}}]}}}
    
    diffs = get_differences(d1, d2)
    assert "jobs.build.steps[0].env" in diffs
    assert "jobs.build.steps[0].env.BAR" in diffs
    
    d3 = {"jobs": {"build": {"steps": [{"run": "echo $BAR", "env": {"BAR": "baz"}}]}}}
    diffs = get_differences(d2, d3)
    assert diffs == ["jobs.build.steps[0].run"]
    
    d4 = {"jobs": {"build": {"steps": [{"run": "echo $BAR", "env": {"BAR": "baz", "NEW": "1"}}]}}}
    diffs = get_differences(d3, d4)
    assert diffs == ["jobs.build.steps[0].env.NEW"]

def test_mutation_boundary_pass_success():
    context = VerificationContext(
        original_yaml="dummy1",
        remediated_yaml="dummy2",
        original_cst=None,
        remediated_cst=None,
        original_ruamel={"jobs": {"build": {"steps": [{"run": "echo ${{ github.event.issue.body }}"}]}}},
        remediated_ruamel={"jobs": {"build": {"steps": [{"run": "echo $BODY", "env": {"BODY": "${{ github.event.issue.body }}"}}]}}},
        remediation_manifest=[{
            "job_id": "build",
            "step_index": 0,
            "expression_text": "${{ github.event.issue.body }}",
            "env_var_name": "BODY",
            "original_run": "echo ${{ github.event.issue.body }}",
            "patched_run": "echo $BODY",
            "env_scope": "step"
        }]
    )
    
    findings = []
    p = MutationBoundaryPass()
    p.run(context, findings, [])
    
    assert p.pass_metrics["status"] == "PASS"
    assert len(findings) == 0

def test_mutation_boundary_pass_fail_unrelated_env():
    context = VerificationContext(
        original_yaml="dummy1",
        remediated_yaml="dummy2",
        original_cst=None,
        remediated_cst=None,
        original_ruamel={"jobs": {"build": {"steps": [{"run": "echo ${{ github.event.issue.body }}"}]}}},
        # Added UNRELATED env var
        remediated_ruamel={"jobs": {"build": {"steps": [{"run": "echo $BODY", "env": {"BODY": "${{ github.event.issue.body }}", "UNRELATED": "1"}}]}}},
        remediation_manifest=[{
            "job_id": "build",
            "step_index": 0,
            "expression_text": "${{ github.event.issue.body }}",
            "env_var_name": "BODY",
            "original_run": "echo ${{ github.event.issue.body }}",
            "patched_run": "echo $BODY",
            "env_scope": "step"
        }]
    )
    
    findings = []
    p = MutationBoundaryPass()
    p.run(context, findings, [])
    
    assert p.pass_metrics["status"] == "FAIL"
    assert "NON_TARGET_STRUCTURE_CHANGED" in p.pass_metrics["failure_reasons"]
    assert "jobs.build.steps[0].env.UNRELATED" in p.pass_metrics["unexpected_paths"]

def test_mutation_boundary_pass_fail_unrelated_job():
    context = VerificationContext(
        original_yaml="dummy1",
        remediated_yaml="dummy2",
        original_cst=None,
        remediated_cst=None,
        original_ruamel={"jobs": {"build": {"steps": [{"run": "echo ${{ github.event.issue.body }}"}]}}},
        remediated_ruamel={"jobs": {"build": {"steps": [{"run": "echo $BODY", "env": {"BODY": "${{ github.event.issue.body }}"}}]}, "other": {}}},
        remediation_manifest=[{
            "job_id": "build",
            "step_index": 0,
            "expression_text": "${{ github.event.issue.body }}",
            "env_var_name": "BODY",
            "original_run": "echo ${{ github.event.issue.body }}",
            "patched_run": "echo $BODY",
            "env_scope": "step"
        }]
    )
    
    findings = []
    p = MutationBoundaryPass()
    p.run(context, findings, [])
    
    assert p.pass_metrics["status"] == "FAIL"
    assert "NON_TARGET_STRUCTURE_CHANGED" in p.pass_metrics["failure_reasons"]
    assert "jobs.other" in p.pass_metrics["unexpected_paths"]

def test_mutation_boundary_pass_skipped():
    context = VerificationContext(
        original_yaml="same",
        remediated_yaml="same",
        original_cst=None,
        remediated_cst=None,
        original_ruamel={},
        remediated_ruamel={},
        remediation_manifest=[]
    )
    
    findings = []
    p = MutationBoundaryPass()
    p.run(context, findings, [])
    
    assert p.pass_metrics["status"] == "SKIPPED"
    assert "NO_APPLIED_REMEDIATION" in p.pass_metrics["failure_reasons"]

def test_mutation_boundary_pass_missing_manifest():
    context = VerificationContext(
        original_yaml="diff1",
        remediated_yaml="diff2",
        original_cst=None,
        remediated_cst=None,
        original_ruamel={},
        remediated_ruamel={},
        remediation_manifest=None
    )
    
    findings = []
    p = MutationBoundaryPass()
    p.run(context, findings, [])
    
    assert p.pass_metrics["status"] == "FAIL"
    assert "MUTATION_MANIFEST_MISSING" in p.pass_metrics["failure_reasons"]
