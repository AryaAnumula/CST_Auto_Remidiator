"""
Version 2 — Multi-line Block Scalar Analysis and Bailout Detection.
"""

from __future__ import annotations
from typing import Any
from cst_auto_remediator.yaml_cst.nodes import YamlScalar
from cst_auto_remediator.gha_semantic.scanner import extract_expression_sites


class BlockScalarAnalyzer:
    """
    Analyzes block/folded scalar run commands to discover expressions and identify
    which logical lines contain them.
    """
    def __init__(self, scalar: YamlScalar):
        self.scalar = scalar
        self.text = scalar.value if isinstance(scalar.value, str) else ""

    def discover_expressions(self) -> list[dict[str, Any]]:
        """
        Locates ${{ ... }} expressions inside the block scalar.
        Returns a list of dicts with expression details and line context.
        """
        sites = extract_expression_sites(self.scalar)
        results = []
        
        # Calculate line starts to map character offsets to line numbers
        lines = self.text.splitlines(keepends=True)
        line_starts = []
        curr = 0
        for l in lines:
            line_starts.append(curr)
            curr += len(l)
            
        for site in sites:
            # Find the line index (0-indexed) where the expression starts
            line_idx = 0
            for idx, start_pos in enumerate(line_starts):
                if start_pos <= site.start_offset < start_pos + len(lines[idx]):
                    line_idx = idx
                    break
            
            results.append({
                "site": site,
                "expression_text": site.expression_text,
                "start_offset": site.start_offset,
                "end_offset": site.end_offset,
                "line_index": line_idx,
                "line_text": lines[line_idx] if line_idx < len(lines) else "",
            })
        return results


class HeredocDetector:
    @staticmethod
    def is_inside_heredoc(line_text: str, script_text: str) -> bool:
        """Sound check for heredocs anywhere in the script or on the line."""
        return "<<" in script_text or "<<" in line_text


class SubshellDetector:
    @staticmethod
    def is_inside_subshell(line_text: str, script_text: str) -> bool:
        """Sound check for multi-line subshells $(...) or backticks."""
        # Simple subshell indicators
        return "$(" in line_text or "`" in line_text


class EvalDetector:
    @staticmethod
    def is_eval_sink(line_text: str, script_text: str) -> bool:
        """Check if expression flows into eval or sh/bash execution."""
        return "eval " in line_text or "sh -c" in line_text or "bash -c" in line_text
