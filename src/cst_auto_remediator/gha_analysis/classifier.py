"""
Stage 5 — GitHub Actions Security Analysis Classifier.

Implements trust and source context classification rules based on V1 threat model.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from cst_auto_remediator.gha_analysis.nodes import TrustLevel, SourceKind
from cst_auto_remediator.gha_analysis.trust_registry import lookup_path_trust

if TYPE_CHECKING:
    from cst_auto_remediator.gha_metadata.nodes import ScopeMetadata

# Matches GHA contexts and paths: github.event.issue.title, env.VAR, secrets.X, etc.
_PATH_PATTERN = re.compile(
    r"\b[a-zA-Z_][\w-]*(?:\.[\w-]+|\[\s*['\"][\w-]+['\"]\s*\])+",
    re.IGNORECASE,
)

# Bracket replacement helpers
_BRACKET_PATTERN = re.compile(r"\[\s*['\"]([\w-]+)['\"]\s*\]")


def normalize_path(path_str: str) -> str:
    """Normalize brackets to dots and convert to lowercase for prefix checks."""
    normalized = _BRACKET_PATTERN.sub(r".\1", path_str)
    return normalized.lower()


def _unwrap_balanced_outer_parens(text: str) -> str | None:
    """Return inner text only when parentheses wrap the entire string."""
    stripped = text.strip()
    if not stripped.startswith("("):
        return None
    depth = 0
    for index, char in enumerate(stripped):
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                if index == len(stripped) - 1:
                    return stripped[1:-1].strip()
                return None
    return None


def _strip_inline_path_parens(text: str) -> str:
    """Remove parens wrapping a segment: ``(github.event).x``."""
    pattern = re.compile(r"\(\s*(github\.[\w.]+)\s*\)")
    previous = None
    while previous != text:
        previous = text
        text = pattern.sub(r"\1", text)
    return text


def normalize_for_classification(body: str) -> str:
    """
    Canonicalize an expression body for deterministic prefix / path matching.
    """
    text = body.strip()
    while True:
        inner = _unwrap_balanced_outer_parens(text)
        if inner is None:
            break
        text = inner

    text = _strip_inline_path_parens(text)

    # Convert brackets and indices
    previous = None
    while previous != text:
        previous = text
        text = re.sub(r"([\w]+)\[\s*['\"]([\w-]+)['\"]\s*\]", r"\1.\2", text)
    text = re.sub(r"\[(\d+)\]", r".\1", text)
    return text


def extract_paths(expr_body: str) -> list[str]:
    """Find all context paths inside the expression body."""
    results = []
    for match in _PATH_PATTERN.finditer(expr_body):
        results.append(match.group(0))
    return results


def classify_single_path(normalized_path: str, scope: ScopeMetadata | None, visited_vars: set[str] | None = None) -> tuple[TrustLevel, SourceKind]:
    """Determine trust level and source kind for a single normalized dot-path."""
    segments = normalized_path.split(".")
    if not segments:
        return TrustLevel.UNKNOWN, SourceKind.UNKNOWN

    first = segments[0]

    if first == "env":
        if len(segments) >= 2:
            var_name = segments[1]
            trust = classify_env_variable(var_name, scope, visited_vars)
            if trust in (TrustLevel.UNTRUSTED, TrustLevel.TRUSTED):
                return trust, SourceKind.ENVIRONMENT
        return TrustLevel.UNKNOWN, SourceKind.ENVIRONMENT

    # Walk parent scopes to find trigger events
    trigger_events = set()
    curr = scope
    while curr is not None:
        if curr.scope_type == "workflow":
            trigger_events = getattr(curr, "trigger_events", set())
            break
        curr = curr.parent_scope

    return lookup_path_trust(normalized_path, trigger_events)


def classify_env_variable(var_name: str, scope: ScopeMetadata | None, visited_vars: set[str] | None = None) -> TrustLevel:
    """
    Perform analytical data-flow classification on environment variables.
    """
    if visited_vars is None:
        visited_vars = set()

    var_key = var_name.upper()
    if var_key in visited_vars:
        return TrustLevel.UNKNOWN

    visited_vars = visited_vars | {var_key}

    current_scope = scope
    while current_scope is not None:
        matched_key = None
        for key in current_scope.env:
            if key.upper() == var_name.upper():
                matched_key = key
                break

        if matched_key is not None:
            val_node = current_scope.env[matched_key]
            val_text = val_node.value
            if not isinstance(val_text, str):
                return TrustLevel.TRUSTED  # Literal non-string is safe

            # Recursively check expression sites inside the variable declaration
            from cst_auto_remediator.gha_semantic.scanner import extract_expression_sites
            sites = extract_expression_sites(val_node)
            if not sites:
                return TrustLevel.TRUSTED  # Static string is safe

            # Classify nested sites
            untrusted_found = False
            unknown_found = False
            for site in sites:
                normalized_site_body = normalize_for_classification(site.expression_body)
                sub_paths = extract_paths(normalized_site_body)
                for p in sub_paths:
                    p_norm = normalize_path(p)
                    # Avoid infinite recursion if env.A references env.A
                    p_segs = p_norm.split(".")
                    if len(p_segs) >= 2 and p_segs[0] == "env" and p_segs[1].upper() == var_name.upper():
                        continue
                    sub_trust, _ = classify_single_path(p_norm, current_scope, visited_vars)
                    if sub_trust is TrustLevel.UNTRUSTED or sub_trust is TrustLevel.MIXED:
                        untrusted_found = True
                    elif sub_trust is TrustLevel.UNKNOWN:
                        unknown_found = True

            if untrusted_found:
                return TrustLevel.UNTRUSTED
            if unknown_found:
                return TrustLevel.UNKNOWN
            return TrustLevel.TRUSTED
        current_scope = current_scope.parent_scope

    return TrustLevel.UNKNOWN


def classify_expression(expr_body: str, scope: ScopeMetadata | None) -> tuple[TrustLevel, SourceKind]:
    """
    Classify the trust level and dominant source kind of an expression body.
    """
    normalized_body = normalize_for_classification(expr_body)
    paths = extract_paths(normalized_body)
    if not paths:
        return TrustLevel.TRUSTED, SourceKind.LITERAL

    trust_set = set()
    source_kinds = set()

    for p in paths:
        norm = normalize_path(p)
        t, s = classify_single_path(norm, scope)
        trust_set.add(t)
        source_kinds.add(s)

    # Determine overall trust level
    if TrustLevel.UNTRUSTED in trust_set:
        if TrustLevel.TRUSTED in trust_set:
            overall_trust = TrustLevel.MIXED
        else:
            overall_trust = TrustLevel.UNTRUSTED
    elif TrustLevel.UNKNOWN in trust_set:
        overall_trust = TrustLevel.UNKNOWN
    else:
        overall_trust = TrustLevel.TRUSTED

    # Determine dominant source kind
    if len(source_kinds) == 1:
        dominant_source = list(source_kinds)[0]
    elif len(source_kinds) > 1:
        non_literals = [s for s in source_kinds if s is not SourceKind.LITERAL]
        dominant_source = non_literals[0] if non_literals else SourceKind.GITHUB_CONTEXT
    else:
        dominant_source = SourceKind.UNKNOWN

    return overall_trust, dominant_source
