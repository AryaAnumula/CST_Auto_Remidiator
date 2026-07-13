"""
Centralized Authoritative Trust Registry for GitHub Actions Expressions.
"""

from __future__ import annotations

from cst_auto_remediator.gha_analysis.nodes import TrustLevel, SourceKind

# Authoritative lists of canonical paths
TRUSTED_EXACT = {
    "github.sha",
    "github.repository",
    "github.repository_owner",
    "github.run_id",
    "github.run_number",
    "github.run_attempt",
    "github.workflow",
    "github.job",
    "github.actor",
    "github.event_name",
    "github.event_path",
}

UNTRUSTED_EXACT = {
    "github.head_ref",
    "github.base_ref",
}

TRUSTED_PR_FIELDS = {"number", "changed_files", "additions", "deletions", "merged", "draft"}
TRUSTED_ISSUE_FIELDS = {"number"}


def lookup_path_trust(normalized_path: str, trigger_events: set[str]) -> tuple[TrustLevel, SourceKind]:
    """
    Lookup GHA context path trust level using structured canonical lookup.
    No heuristic matching is performed. Unknown paths default to TrustLevel.UNKNOWN.
    """
    segments = normalized_path.split(".")
    if not segments:
        return TrustLevel.UNKNOWN, SourceKind.UNKNOWN

    first = segments[0]

    if first == "github":
        if len(segments) == 1:
            return TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT

        if normalized_path in TRUSTED_EXACT:
            return TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT

        if normalized_path in UNTRUSTED_EXACT:
            return TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT

        # Check for ref/ref_name trigger conditional trust
        if normalized_path in ("github.ref", "github.ref_name"):
            if "pull_request_target" in trigger_events or "pull_request" in trigger_events or not trigger_events:
                return TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT
            return TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT

        # Event payload checks
        if len(segments) >= 2 and segments[1] == "event":
            if len(segments) >= 4 and segments[2] == "pull_request":
                if segments[3] in TRUSTED_PR_FIELDS:
                    return TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT
                return TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT

            if len(segments) >= 4 and segments[2] == "issue":
                if segments[3] in TRUSTED_ISSUE_FIELDS:
                    return TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT
                return TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT

            if len(segments) >= 3 and segments[2] == "inputs":
                return TrustLevel.UNTRUSTED, SourceKind.INPUTS

            if len(segments) >= 3 and segments[2] == "release":
                return TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT

            return TrustLevel.UNTRUSTED, SourceKind.GITHUB_CONTEXT

        return TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT

    elif first == "runner":
        if normalized_path in ("runner.os", "runner.arch"):
            return TrustLevel.TRUSTED, SourceKind.GITHUB_CONTEXT
        return TrustLevel.UNKNOWN, SourceKind.GITHUB_CONTEXT

    elif first == "vars":
        return TrustLevel.TRUSTED, SourceKind.VARS

    elif first == "secrets":
        return TrustLevel.TRUSTED, SourceKind.SECRET

    elif first == "inputs":
        return TrustLevel.UNKNOWN, SourceKind.INPUTS

    elif first == "matrix":
        return TrustLevel.UNKNOWN, SourceKind.MATRIX

    elif first == "needs":
        return TrustLevel.UNKNOWN, SourceKind.NEEDS

    elif first == "steps":
        return TrustLevel.UNKNOWN, SourceKind.UNKNOWN

    elif first == "env":
        return TrustLevel.UNKNOWN, SourceKind.ENVIRONMENT

    return TrustLevel.UNKNOWN, SourceKind.UNKNOWN
