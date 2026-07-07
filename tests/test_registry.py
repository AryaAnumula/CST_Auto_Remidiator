"""
Dedicated registry unit tests covering all GHA expression trust classification mappings.
"""

import pytest
from cst_auto_remediator.gha_analysis.trust_registry import lookup_path_trust
from cst_auto_remediator.gha_analysis.nodes import TrustLevel, SourceKind
from cst_auto_remediator.classify import classify_expression
from cst_auto_remediator.models import Classification


@pytest.mark.parametrize(
    ("path", "trigger_events", "expected_trust", "expected_source"),
    [
        # Trusted exact GHA paths
        ("github.sha", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.repository", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.repository_owner", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.run_id", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.run_number", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.run_attempt", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.workflow", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.job", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.actor", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        
        # Untrusted exact GHA paths
        ("github.head_ref", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.base_ref", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        
        # Conditional ref/ref_name trust checks
        ("github.ref", {"push"}, TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.ref", {"pull_request"}, TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT),
        ("github.ref", {"pull_request_target"}, TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT),
        ("github.ref", set(), TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT),
        ("github.ref_name", {"push"}, TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.ref_name", {"pull_request"}, TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT),
        
        # Pull request fields (untrusted vs trusted)
        ("github.event.pull_request.title", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.pull_request.body", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.pull_request.number", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.pull_request.changed_files", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.pull_request.additions", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.pull_request.deletions", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.pull_request.merged", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.pull_request.draft", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        
        # Issue fields (untrusted vs trusted)
        ("github.event.issue.title", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.issue.body", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.issue.number", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        
        # Other GHA event payload fields (untrusted by default)
        ("github.event.comment.body", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.review.body", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.review_comment.body", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.sender.email", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.sender.login", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.workflow_run.head_branch", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        ("github.event.commits.0.message", set(), TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT),
        
        # Ambiguous release payload fields
        ("github.event.release.body", set(), TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT),
        ("github.event.release.tag_name", set(), TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT),
        
        # Wildcard contexts
        ("vars.MY_VAR", set(), TrustLevel.TRUSTED, SourceKind.VARS),
        ("secrets.MY_SECRET", set(), TrustLevel.TRUSTED, SourceKind.SECRET),
        ("runner.os", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("runner.arch", set(), TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT),
        ("runner.temp", set(), TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT),
        
        # Ambiguous/Unknown sources
        ("matrix.os", set(), TrustLevel.UNKNOWN, SourceKind.MATRIX),
        ("needs.build.outputs.status", set(), TrustLevel.UNKNOWN, SourceKind.NEEDS),
        ("steps.build.outputs.status", set(), TrustLevel.UNKNOWN, SourceKind.UNKNOWN),
        ("inputs.username", set(), TrustLevel.UNKNOWN, SourceKind.INPUTS),
        ("github.event.inputs.username", set(), TrustLevel.UNTRUSTED, SourceKind.INPUTS),
        ("env.VAR", set(), TrustLevel.UNKNOWN, SourceKind.ENVIRONMENT),
        ("github.foo.bar", set(), TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT),
        ("unknown.path", set(), TrustLevel.UNKNOWN, SourceKind.UNKNOWN),
    ]
)
def test_registry_lookup(path: str, trigger_events: set[str], expected_trust: TrustLevel, expected_source: SourceKind) -> None:
    trust, source = lookup_path_trust(path, trigger_events)
    assert trust is expected_trust
    assert source is expected_source


@pytest.mark.parametrize(
    ("expr", "expected"),
    [
        ("github.sha", Classification.TRUSTED),
        ("github.event.issue.title", Classification.UNTRUSTED),
        ("github.repository", Classification.TRUSTED),
        ("matrix.os", Classification.AMBIGUOUS),
        ("unknown.path", Classification.AMBIGUOUS),
        ("fromJSON(inputs.pr_title)", Classification.AMBIGUOUS),
        ("github.event.pull_request.very.deeply.nested.title", Classification.UNTRUSTED),
    ]
)
def test_classify_expression_registry_integration(expr: str, expected: Classification) -> None:
    assert classify_expression(expr) is expected
