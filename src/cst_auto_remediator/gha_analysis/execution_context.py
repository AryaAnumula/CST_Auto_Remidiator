"""
Centralized execution context resolver and decision mappings.
"""

from __future__ import annotations

import re
from enum import Enum
from typing import Any
from cst_auto_remediator.gha_analysis.nodes import TrustLevel, BailoutReason

class ContextDecision(str, Enum):
    PATCHABLE = "PATCHABLE"
    SKIP = "SKIP"
    BAIL = "BAIL"

_EVAL_PATTERN = re.compile(r"\beval\b")
_BASH_C_PATTERN = re.compile(r"\bbash\s+-c\b")
_SH_C_PATTERN = re.compile(r"\bsh\s+-c\b")


def _find_dollar_paren_regions(text: str) -> list[tuple[int, int]]:
    regions: list[tuple[int, int]] = []
    index = 0
    while index < len(text):
        if text[index : index + 2] == "$(":
            depth = 1
            cursor = index + 2
            while cursor < len(text) and depth > 0:
                if text[cursor : cursor + 2] == "$(":
                    depth += 1
                    cursor += 2
                elif text[cursor] == ")":
                    depth -= 1
                    cursor += 1
                else:
                    cursor += 1
            regions.append((index, cursor))
            index = cursor
        else:
            index += 1
    return regions


def _find_backtick_regions(text: str) -> list[tuple[int, int]]:
    regions: list[tuple[int, int]] = []
    index = 0
    while index < len(text):
        if text[index] == "`":
            cursor = index + 1
            while cursor < len(text) and text[cursor] != "`":
                cursor += 1
            if cursor < len(text):
                regions.append((index, cursor + 1))
                cursor += 1
            index = cursor
        else:
            index += 1
    return regions


def _argument_region_after(text: str, start: int) -> tuple[int, int]:
    if start >= len(text):
        return start, start

    quote = text[start]
    if quote in "\"'":
        cursor = start + 1
        while cursor < len(text):
            if text[cursor] == "\\" and cursor + 1 < len(text):
                cursor += 2
                continue
            if text[cursor] == quote:
                return start, cursor + 1
            cursor += 1
        return start, len(text)

    return start, len(text)


def _expression_in_region(start: int, end: int, region: tuple[int, int]) -> bool:
    return region[0] <= start and end <= region[1]


def find_heredoc_line_indices(script_text: str) -> set[int]:
    """
    Parse script_text line-by-line to identify 0-indexed line numbers
    that lie inside heredoc blocks.
    """
    lines = script_text.splitlines()
    heredoc_lines = set()
    
    active_delimiter = None
    heredoc_start_pat = re.compile(r"<<-?\s*(?:['\"]?([a-zA-Z_][\w-]*)['\"]?)")
    
    for idx, line in enumerate(lines):
        if active_delimiter:
            if line.strip() == active_delimiter:
                active_delimiter = None
            else:
                heredoc_lines.add(idx)
        else:
            match = heredoc_start_pat.search(line)
            if match:
                active_delimiter = match.group(1)
    return heredoc_lines


def get_line_index_for_offset(script_text: str, offset: int) -> int:
    lines = script_text.splitlines(keepends=True)
    curr = 0
    for idx, line in enumerate(lines):
        if curr <= offset < curr + len(line):
            return idx
        curr += len(line)
    return len(lines) - 1 if lines else 0


def is_inside_subshell(script_text: str, start: int, end: int) -> bool:
    regions = _find_dollar_paren_regions(script_text) + _find_backtick_regions(script_text)
    for region in regions:
        if _expression_in_region(start, end, region):
            return True
    return False


def is_inside_eval(script_text: str, start: int, end: int) -> bool:
    for match in _EVAL_PATTERN.finditer(script_text):
        arg_start = match.end()
        whitespace = re.match(r"\s*", script_text[arg_start:])
        arg_begin = arg_start + (whitespace.end() if whitespace else 0)
        arg_region = _argument_region_after(script_text, arg_begin)
        if _expression_in_region(start, end, arg_region):
            return True

    for match in _BASH_C_PATTERN.finditer(script_text):
        arg_start = match.end()
        whitespace = re.match(r"\s*", script_text[arg_start:])
        arg_begin = arg_start + (whitespace.end() if whitespace else 0)
        arg_region = _argument_region_after(script_text, arg_begin)
        if _expression_in_region(start, end, arg_region):
            return True

    for match in _SH_C_PATTERN.finditer(script_text):
        arg_start = match.end()
        whitespace = re.match(r"\s*", script_text[arg_start:])
        arg_begin = arg_start + (whitespace.end() if whitespace else 0)
        arg_region = _argument_region_after(script_text, arg_begin)
        if _expression_in_region(start, end, arg_region):
            return True

    return False


class ExecutionContextResolver:
    @staticmethod
    def resolve_context_decision(
        expression_text: str,
        start_offset: int,
        end_offset: int,
        script_text: str,
        shell_meta: Any,
        style: str,
        trust_level: TrustLevel
    ) -> tuple[ContextDecision, BailoutReason | None]:
        """
        Evaluate GHA expression context safety.
        Returns a (ContextDecision, BailoutReason) tuple.
        """
        # Rule 1: Validate scalar style is supported
        from cst_auto_remediator.gha_analysis.validator import is_style_supported
        if not is_style_supported(style):
            return ContextDecision.BAIL, BailoutReason.BLOCK_SCALAR

        # Rule 2: Validate shell and runner environment is supported
        from cst_auto_remediator.gha_analysis.validator import is_runner_supported, is_shell_supported

        is_runner_ok = is_runner_supported(shell_meta.runner_default) if shell_meta else True
        if not is_runner_ok:
            return ContextDecision.BAIL, BailoutReason.UNSUPPORTED_RUNNER

        is_shell_ok = is_shell_supported(shell_meta.effective_shell) if shell_meta else True
        if not is_shell_ok:
            return ContextDecision.BAIL, BailoutReason.UNSUPPORTED_SHELL

        # Rule 3: Check if the expression is single-quoted in the script text
        from cst_auto_remediator.gha_analysis.validator import is_expression_single_quoted
        if is_expression_single_quoted(script_text, start_offset, end_offset):
            return ContextDecision.SKIP, None

        # Rule 4: Trusted GHA expressions always SKIP further context checks
        if trust_level is TrustLevel.TRUSTED:
            return ContextDecision.SKIP, None

        # Rule 5: Ambiguous / Unknown trust always BAIL
        if trust_level is TrustLevel.UNKNOWN:
            return ContextDecision.BAIL, BailoutReason.UNKNOWN_SOURCE

        # Rule 6: Detect dangerous execution constructs for untrusted expressions
        # Heredoc check
        line_idx = get_line_index_for_offset(script_text, start_offset)
        heredoc_lines = find_heredoc_line_indices(script_text)
        if line_idx in heredoc_lines:
            return ContextDecision.BAIL, BailoutReason.HEREDOC_DELIMITER

        # Subshell/command substitution check
        if is_inside_subshell(script_text, start_offset, end_offset):
            return ContextDecision.BAIL, BailoutReason.NESTED_SUBSHELL_MULTILINE

        # Eval check
        if is_inside_eval(script_text, start_offset, end_offset):
            return ContextDecision.BAIL, BailoutReason.EVAL_SINK

        # Folded scalar line-span ambiguity check
        if style == "FOLDED" and "\n" in expression_text:
            return ContextDecision.BAIL, BailoutReason.FOLDED_SCALAR_AMBIGUOUS

        # Rule 7: Remediable untrusted expression in safe context
        return ContextDecision.PATCHABLE, None
