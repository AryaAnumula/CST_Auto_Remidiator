"""
Stage 4 — hardened taint-source classification.

Pure functions: find ${{ ... }} spans (balanced closing) and classify expression
bodies against UNTRUSTED / TRUSTED / AMBIGUOUS rules with normalization.

MAINTAINER NOTE: When you change this file, update explanation.md at the project root.
"""

import warnings

warnings.warn(
    "Module cst_auto_remediator.classify is deprecated and will be removed in a future release.",
    DeprecationWarning,
    stacklevel=2,
)

import re

from cst_auto_remediator.models import Classification
from cst_auto_remediator.gha_analysis.nodes import TrustLevel
from cst_auto_remediator.gha_analysis.trust_registry import lookup_path_trust

_BRACKET_SEGMENT = re.compile(r"([\w]+)\[\s*['\"]([\w-]+)['\"]\s*\]")
_NUMERIC_INDEX = re.compile(r"\[(\d+)\]")

_PATH_PATTERN = re.compile(
    r"\b[a-zA-Z_][\w-]*(?:\.[\w-]+|\[\s*['\"][\w-]+['\"]\s*\])+",
    re.IGNORECASE,
)


def extract_expression_body(expression_text: str) -> str:
    """Strip the ``${{ ... }}`` wrapper and outer whitespace."""
    inner = expression_text[3:-2] if expression_text.startswith("${{") else expression_text
    return inner.strip()


def _find_expression_close(text: str, start: int) -> int:
    """
    Return the exclusive end index of a ``${{ ... }}`` span starting at *start*.
    Uses balanced ``}}`` scanning.
    """
    if start + 3 > len(text) or text[start : start + 3] != "${{":
        return -1

    pos = start + 3
    depth = 1
    while pos < len(text):
        if text.startswith("${{", pos):
            depth += 1
            pos += 3
        elif text.startswith("}}", pos):
            depth -= 1
            pos += 2
            if depth == 0:
                return pos
        else:
            pos += 1
    return -1


def find_expressions(value: str) -> list[tuple[str, int, int]]:
    """
    Find all ``${{ ... }}`` spans in *value*.
    """
    results: list[tuple[str, int, int]] = []
    offset = 0
    for line in value.splitlines(keepends=True):
        cursor = 0
        while cursor < len(line):
            start = line.find("${{", cursor)
            if start == -1:
                break
            end = _find_expression_close(line, start)
            if end == -1:
                cursor = start + 3
                continue
            results.append(
                (
                    line[start:end],
                    offset + start,
                    offset + end,
                )
            )
            cursor = end
        offset += len(line)
    return results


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

    previous = None
    while previous != text:
        previous = text
        text = _BRACKET_SEGMENT.sub(r"\1.\2", text)
    text = _NUMERIC_INDEX.sub(r".\1", text)
    return text


def extract_paths(expr_body: str) -> list[str]:
    """Find all context paths inside the expression body."""
    results = []
    for match in _PATH_PATTERN.finditer(expr_body):
        results.append(match.group(0))
    return results


def classify_expression(expression_body: str) -> Classification:
    """
    Classify a single expression body using centralized registry lookup.
    """
    body = expression_body.strip()
    normalized_body = normalize_for_classification(body)
    paths = extract_paths(normalized_body)
    if not paths:
        return Classification.TRUSTED

    trusts = set()
    for p in paths:
        norm = normalize_for_classification(p)
        t, _ = lookup_path_trust(norm, trigger_events=set())

        if t is TrustLevel.TRUSTED:
            trusts.add(Classification.TRUSTED)
        elif t is TrustLevel.UNTRUSTED:
            trusts.add(Classification.UNTRUSTED)
        else:
            trusts.add(Classification.AMBIGUOUS)

    if Classification.UNTRUSTED in trusts:
        return Classification.UNTRUSTED
    elif Classification.AMBIGUOUS in trusts:
        return Classification.AMBIGUOUS
    else:
        return Classification.TRUSTED
