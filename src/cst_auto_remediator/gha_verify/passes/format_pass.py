"""
Pass 3: Layout and Spacing Preservation.
"""

from __future__ import annotations

import re

from cst_auto_remediator.gha_verify.report import (
    VerificationContext,
    VerificationFinding,
    InvariantResult,
    VerificationDecision,
    InvariantCode,
)


def extract_comments(text: str) -> list[str]:
    """Extract comment contents ignoring '#' inside quotes."""
    comments = []
    for line in text.splitlines():
        in_quote = None
        for idx, char in enumerate(line):
            if char in ("'", '"'):
                if in_quote is None:
                    in_quote = char
                elif in_quote == char:
                    in_quote = None
            elif char == '#' and in_quote is None:
                comments.append(line[idx:].strip())
                break
    return comments


class FormatPass:
    def run(
        self,
        context: VerificationContext,
        findings: list[VerificationFinding],
        invariant_results: list[InvariantResult],
    ) -> None:
        # 1. Verify CRLF/LF Line Endings
        orig_crlf = "\r\n" in context.original_yaml
        rem_crlf = "\r\n" in context.remediated_yaml

        if orig_crlf != rem_crlf:
            findings.append(
                VerificationFinding(
                    code="VER006",
                    severity=VerificationDecision.WARNING,
                    message=f"Line endings not preserved. Original CRLF: {orig_crlf}, Output CRLF: {rem_crlf}",
                )
            )
            invariant_results.append(
                InvariantResult(
                    code=InvariantCode.INV_LINE,
                    name="Line Endings Preservation",
                    decision=VerificationDecision.WARNING,
                    details=f"Line endings mismatch (CRLF vs LF).",
                )
            )
        else:
            invariant_results.append(
                InvariantResult(
                    code=InvariantCode.INV_LINE,
                    name="Line Endings Preservation",
                    decision=VerificationDecision.PASS,
                    details="Line ending structure is fully preserved.",
                )
            )

        # 2. Verify Comments Preservation
        orig_comments = extract_comments(context.original_yaml)
        rem_comments = extract_comments(context.remediated_yaml)

        if orig_comments != rem_comments:
            findings.append(
                VerificationFinding(
                    code="VER005",
                    severity=VerificationDecision.WARNING,
                    message=f"Comments drift/loss detected. Original comment count: {len(orig_comments)}, Output count: {len(rem_comments)}",
                )
            )
            invariant_results.append(
                InvariantResult(
                    code=InvariantCode.INV_COMM,
                    name="Comments Preservation",
                    decision=VerificationDecision.WARNING,
                    details=f"Original comments count: {len(orig_comments)}, Output comments count: {len(rem_comments)}",
                )
            )
        else:
            invariant_results.append(
                InvariantResult(
                    code=InvariantCode.INV_COMM,
                    name="Comments Preservation",
                    decision=VerificationDecision.PASS,
                    details="All comments and inline documentation are preserved exactly.",
                )
            )

        # 3. Verify Anchors, Aliases, and Merge Keys
        format_checks = []
        for symbol, name in (("&", "Anchor"), ("*", "Alias"), ("<<", "Merge Key")):
            orig_has = symbol in context.original_yaml
            rem_has = symbol in context.remediated_yaml
            if orig_has != rem_has:
                format_checks.append(f"{name} presence mismatch")

        if format_checks:
            for check in format_checks:
                findings.append(
                    VerificationFinding(
                        code="VER004",
                        severity=VerificationDecision.FAIL,
                        message=f"Formatting defect: {check}",
                    )
                )
            # Layout/Formatting invariant result
            invariant_results.append(
                InvariantResult(
                    code=InvariantCode.INV_BYTE,
                    name="Formatting Preservation",
                    decision=VerificationDecision.FAIL,
                    details="Anchors, aliases, or merge keys presence was altered.",
                )
            )
        else:
            orig_stripped = context.original_yaml.rstrip(" \t")
            rem_stripped = context.remediated_yaml.rstrip(" \t")
            orig_trailing = orig_stripped.endswith("\n") or orig_stripped.endswith("\r")
            rem_trailing = rem_stripped.endswith("\n") or rem_stripped.endswith("\r")
            if orig_trailing != rem_trailing:
                findings.append(
                    VerificationFinding(
                        code="VER004",
                        severity=VerificationDecision.WARNING,
                        message="Trailing newline presence was altered.",
                    )
                )

        # 4. Verify Block Scalar Style and Chomping/Indentation preservation
        self.block_scalar_metrics = {
            "literal_preserved": 0,
            "folded_preserved": 0,
            "chomping_preserved": 0,
            "indent_preserved": 0,
            "scalar_drift": 0,
        }
        
        orig_scalars = get_all_scalars(context.original_cst)
        try:
            from cst_auto_remediator.yaml_cst.parser import parse_yaml
            from cst_auto_remediator.yaml_cst.builder import build_cst
            rem_doc_parsed, rem_meta_parsed = parse_yaml(context.remediated_yaml.encode("utf-8"))
            rem_cst_parsed = build_cst(rem_doc_parsed, rem_meta_parsed, context.remediated_yaml)
            rem_scalars = get_all_scalars(rem_cst_parsed)
        except Exception:
            rem_scalars = get_all_scalars(context.remediated_cst)
        
        for path, orig_scalar in orig_scalars.items():
            if path in rem_scalars:
                rem_scalar = rem_scalars[path]
                if orig_scalar.style in ("LITERAL", "FOLDED") or rem_scalar.style in ("LITERAL", "FOLDED"):
                    orig_line = orig_scalar.span.line if orig_scalar.span else None
                    rem_line = rem_scalar.span.line if rem_scalar.span else None
                    
                    orig_style, orig_chomp, orig_indent = "", "", ""
                    if orig_line is not None:
                        orig_style, orig_chomp, orig_indent = find_block_scalar_header_info(context.original_yaml, orig_line)
                    if not orig_style and orig_scalar.style == "LITERAL":
                        orig_style = "|"
                    elif not orig_style and orig_scalar.style == "FOLDED":
                        orig_style = ">"
                        
                    rem_style, rem_chomp, rem_indent = "", "", ""
                    if rem_line is not None:
                        rem_style, rem_chomp, rem_indent = find_block_scalar_header_info(context.remediated_yaml, rem_line)
                    if not rem_style and rem_scalar.style == "LITERAL":
                        rem_style = "|"
                    elif not rem_style and rem_scalar.style == "FOLDED":
                        rem_style = ">"
                    
                    # Fallback to value-derived chomping if style is found but chomp is empty
                    if orig_style and not orig_chomp:
                        orig_chomp = get_chomping_indicator_from_val(orig_scalar.value)
                    if rem_style and not rem_chomp:
                        rem_chomp = get_chomping_indicator_from_val(rem_scalar.value)
                        
                    mismatches = []
                    if orig_style != rem_style:
                        mismatches.append(f"style ('{orig_style}' vs '{rem_style}')")
                    else:
                        if orig_style == "|":
                            self.block_scalar_metrics["literal_preserved"] += 1
                        else:
                            self.block_scalar_metrics["folded_preserved"] += 1
                            
                    if orig_chomp != rem_chomp:
                        mismatches.append(f"chomping ('{orig_chomp}' vs '{rem_chomp}')")
                    else:
                        self.block_scalar_metrics["chomping_preserved"] += 1
                        
                    if orig_indent != rem_indent:
                        mismatches.append(f"indentation indicator ('{orig_indent}' vs '{rem_indent}')")
                    else:
                        self.block_scalar_metrics["indent_preserved"] += 1
                        
                    if mismatches:
                        self.block_scalar_metrics["scalar_drift"] += 1
                        findings.append(
                            VerificationFinding(
                                code="VER004",
                                severity=VerificationDecision.WARNING,
                                message=f"Block scalar format drift at {path}: " + ", ".join(mismatches),
                            )
                        )

        if self.block_scalar_metrics["scalar_drift"] > 0:
            invariant_results.append(
                InvariantResult(
                    code=InvariantCode.INV_SCALAR,
                    name="Block Scalar Preservation",
                    decision=VerificationDecision.FAIL,
                    details=f"Block scalar format drift detected: {self.block_scalar_metrics['scalar_drift']} mismatches.",
                )
            )
        else:
            invariant_results.append(
                InvariantResult(
                    code=InvariantCode.INV_SCALAR,
                    name="Block Scalar Preservation",
                    decision=VerificationDecision.PASS,
                    details="All block scalar styles, chomping indicators, and indentation indicators are preserved.",
                )
            )


def get_chomping_indicator_from_val(value: Any) -> str:
    if not isinstance(value, str) or not value:
        return ""
    if not value.endswith("\n"):
        return "-"
    elif len(value) == 1 or value[-2] == "\n":
        return "+"
    return ""


def parse_block_scalar_header(line: str) -> tuple[str, str, str]:
    # Returns (style, chomping, indent)
    # Anchored to the end of the line (allowing trailing whitespace or comments)
    # to prevent false matches on command lines or redirects (e.g. '>>').
    match = re.search(r'([|>])([+-]?)([2-9]?)(?:\s*(?:#.*)?)$', line)
    if match:
        style, chomp, indent = match.groups()
        return style, chomp or "", indent or ""
    match2 = re.search(r'([|>])([2-9]?)([+-]?)(?:\s*(?:#.*)?)$', line)
    if match2:
        style, indent, chomp = match2.groups()
        return style, chomp or "", indent or ""
    return "", "", ""


def find_block_scalar_header_info(text: str, line_no: int) -> tuple[str, str, str]:
    lines = text.splitlines()
    # Check lines around line_no using offsets.
    # Offset tolerance accounts for env: block insertion adding 1-2 lines
    # above the run: key during remediation. Maximum expected offset is +2
    # (one line for env: key, one line for the env variable binding).
    for offset in (0, 1, -1, 2):
        idx = line_no + offset
        if 0 <= idx < len(lines):
            line = lines[idx]
            style, chomp, indent = parse_block_scalar_header(line)
            if style:
                return style, chomp, indent
    return "", "", ""


def get_all_scalars(node: Any, path: str = "root") -> dict[str, Any]:
    from cst_auto_remediator.yaml_cst.nodes import YamlScalar, YamlMapping, YamlSequence, YamlDocument
    res = {}
    if node is None:
        return res
    if isinstance(node, YamlDocument):
        return get_all_scalars(node.root, path)
    if isinstance(node, YamlScalar):
        res[path] = node
    elif isinstance(node, YamlMapping):
        for entry in node.entries:
            k = entry.key.value if isinstance(entry.key, YamlScalar) else str(entry.key)
            res.update(get_all_scalars(entry.value, f"{path}.{k}"))
    elif isinstance(node, YamlSequence):
        for i, item in enumerate(node.items):
            res.update(get_all_scalars(item, f"{path}[{i}]"))
    return res
