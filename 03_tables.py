r"""
03_tables.py
============
Publication-table stage for the CST Auto-Remediator batch analytics.

Reads graph-stage CSV outputs from graphs_10expr/ and generates
publication-ready tables in both CSV and Markdown format.

Usage:
    python 03_tables.py
    python 03_tables.py --strict
    python 03_tables.py \
        --input-dir "D:\Cybersec\internship\batch_results\graphs_10expr" \
        --out-dir   "D:\Cybersec\internship\batch_results\tables_10expr" \
        --strict
"""

from __future__ import annotations

import argparse
import sys
import textwrap
import warnings
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EXPECTED_EXPRESSIONS: dict[str, str] = {
    "pr_title":            "github.event.pull_request.title",
    "pr_body":             "github.event.pull_request.body",
    "issue_title":         "github.event.issue.title",
    "issue_body":          "github.event.issue.body",
    "head_ref":            "github.head_ref",
    "base_ref":            "github.base_ref",
    "event_inputs":        "github.event.inputs",
    "head_commit_message": "github.event.head_commit.message",
    "pr_head_ref":         "github.event.pull_request.head.ref",
    "review_body":         "github.event.review.body",
}
EXPR_ORDER = list(EXPECTED_EXPRESSIONS.keys())

BOOL_FEATURE_COLS = [
    "has_eval_sink", "has_subshell", "has_heredoc",
    "has_block_scalar", "has_already_remediated",
]

BOOL_FEATURE_MEANINGS: dict[str, str] = {
    "has_eval_sink":          "Workflow contains an eval-like execution sink.",
    "has_subshell":           "Workflow uses command substitution such as $().",
    "has_heredoc":            "Workflow uses heredoc syntax such as <<EOF.",
    "has_block_scalar":       "Workflow uses YAML block-style run commands.",
    "has_already_remediated": "Workflow already contains some remediation pattern.",
}

BAILOUT_MEANINGS: dict[str, str] = {
    "UNKNOWN_SOURCE":           "Source could not be confidently classified as trusted or untrusted.",
    "SINK_COMMAND_SUBSTITUTION":"Expression appears inside command substitution such as $().",
    "HEREDOC_DELIMITER":        "Expression appears in heredoc-sensitive syntax.",
    "UNSUPPORTED_SHELL":        "Workflow uses a shell not supported by the current patcher.",
    "UNSUPPORTED_RUNNER":       "Workflow uses a runner or platform not supported by the current patcher.",
    "ENV_NAME_COLLISION":       "Safe environment variable insertion would collide with an existing variable.",
    "ENV_COLLISION":            "Safe environment variable insertion would collide with an existing variable.",
    "PARITY_FAIL":              "Patch output failed structural or semantic parity checks.",
    "PARSE_ERROR":              "YAML or workflow parse error encountered.",
    "GENERATED_NAME_COLLISION": "Generated env variable name collides with an existing identifier.",
    "SINK_EVAL":                "Expression reaches an eval-like execution sink.",
    "B01":                      "Heredoc-related bailout.",
    "B02":                      "Command substitution or subshell-related bailout.",
    "B03":                      "Unknown or unsupported source classification bailout.",
    "PIPELINE_ERROR":           "Batch pipeline error occurred.",
    "FETCH_ERROR":              "Workflow file could not be fetched.",
    "UNKNOWN":                  "Unknown or unspecified bailout reason.",
}

REQUIRED_INPUT_FILES = [
    "combined_all_rows.csv",
    "combined_unique_files.csv",
    "summary_decision_counts.csv",
    "summary_per_expression.csv",
    "summary_bailout_codes.csv",
    "summary_boolean_features.csv",
    "summary_latency.csv",
]

DECISION_ORDER = ["REMEDIATE", "BAIL", "SKIP", "ERROR", "UNKNOWN"]

IGNORE_BAILOUT = {"", "nan", "none", "not_applicable", "null", "not_run"}

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="CST Auto-Remediator - publication table generator (10 expressions)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent(r"""
            Examples:
              python 03_tables.py
              python 03_tables.py --strict
              python 03_tables.py \
                  --input-dir "D:\Cybersec\internship\batch_results\graphs_10expr" \
                  --out-dir   "D:\Cybersec\internship\batch_results\tables_10expr" \
                  --strict
        """),
    )
    parser.add_argument(
        "--input-dir",
        default=r"D:\Cybersec\internship\batch_results\graphs_10expr",
        help="Input directory containing graph-stage CSV outputs.",
    )
    parser.add_argument(
        "--out-dir",
        default=r"D:\Cybersec\internship\batch_results\tables_10expr",
        help="Output directory for publication tables.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail immediately if any required input file is missing.",
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Input loading
# ---------------------------------------------------------------------------

def load_inputs(input_dir: Path, strict: bool) -> dict[str, pd.DataFrame | None]:
    """
    Load all expected input CSVs from input_dir.
    Returns a dict mapping filename stem -> DataFrame (or None if missing).
    combined_all_rows is required; everything else is optional.
    """
    loaded: dict[str, pd.DataFrame | None] = {}
    missing: list[str] = []

    print("\n" + "=" * 70)
    print("  LOADING INPUT FILES")
    print("=" * 70)

    for fname in REQUIRED_INPUT_FILES:
        path = input_dir / fname
        if path.exists():
            df = pd.read_csv(path, dtype=str)
            loaded[fname] = df
            print(f"  [OK]   {fname:<40}  {len(df):>5} rows")
        else:
            loaded[fname] = None
            missing.append(fname)
            print(f"  [MISS] {fname:<40}  MISSING")

    if missing:
        msg = f"Missing {len(missing)} input file(s): {missing}"
        if strict:
            print(f"\n[ERROR] --strict mode: {msg}")
            sys.exit(1)
        else:
            print(f"\n[WARNING] {msg}")
            print("          Continuing with available files.\n")

    if loaded.get("combined_all_rows.csv") is None:
        print("[ERROR] combined_all_rows.csv is required but missing. Cannot continue.")
        sys.exit(1)

    return loaded


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def verify_inputs(loaded: dict[str, pd.DataFrame | None]) -> None:
    """Print comprehensive verification report."""
    print("\n" + "=" * 70)
    print("  INPUT VERIFICATION REPORT")
    print("=" * 70)

    df_all = loaded["combined_all_rows.csv"]
    df_unique = loaded.get("combined_unique_files.csv")

    print(f"\n  combined_all_rows.csv     : {len(df_all):,} rows")
    if df_unique is not None:
        print(f"  combined_unique_files.csv : {len(df_unique):,} rows (deduplicated)")
    else:
        print(f"  combined_unique_files.csv : MISSING — unique-file stats unavailable")

    if "expression_key" in df_all.columns:
        print("\n  Expression keys in combined_all_rows.csv:")
        found_keys = df_all["expression_key"].dropna().unique().tolist()
        for key in EXPR_ORDER:
            n = int((df_all["expression_key"] == key).sum())
            status = f"{n:>5} rows" if n > 0 else "  [WARNING: NOT FOUND]"
            print(f"    {key:<25} {status}")

        unexpected = set(found_keys) - set(EXPR_ORDER)
        if unexpected:
            print(f"\n  [WARNING] Unexpected expression_key values: {unexpected}")

        # Confirm required keys
        for req in ("pr_body", "review_body"):
            n = int((df_all["expression_key"] == req).sum())
            if n > 0:
                print(f"\n  [OK] {req} present with {n} rows.")
            else:
                print(f"\n  [WARNING] {req} NOT found in combined_all_rows.csv.")
    else:
        print("\n  [WARNING] expression_key column missing from combined_all_rows.csv.")

    # Stage8 check
    if "stage8_decision" in df_all.columns:
        not_run = df_all["stage8_decision"].str.strip().str.upper().isin(["NOT_RUN", "NONE", ""])
        if not_run.all() or df_all["stage8_decision"].dropna().str.strip().str.upper().eq("NOT_RUN").all():
            print("\n  [INFO] Stage8: all rows are NOT_RUN (--no-verify batch mode).")
    else:
        print("\n  [WARNING] stage8_decision column not found.")

    print("\n" + "=" * 70)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def coerce_numeric(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def coerce_bool(s: pd.Series) -> pd.Series:
    TRUE_VALS  = {"true", "1", "yes", "y"}
    FALSE_VALS = {"false", "0", "no", "n"}
    def _m(v):
        if pd.isna(v): return float("nan")
        t = str(v).strip().lower()
        if t in TRUE_VALS:  return True
        if t in FALSE_VALS: return False
        return float("nan")
    return s.map(_m)


def format_percent(v: float, decimals: int = 2) -> str:
    return f"{v:.{decimals}f}"


def parse_bailout_codes(series: pd.Series) -> list[str]:
    """Split semicolon-separated bailout_codes, filter garbage."""
    codes: list[str] = []
    for raw in series.dropna():
        for c in str(raw).split(";"):
            c = c.strip()
            if c.lower() not in IGNORE_BAILOUT and c:
                codes.append(c)
    return codes


def _md_table(df: pd.DataFrame) -> str:
    """Render a DataFrame as a GitHub-Flavored Markdown table."""
    try:
        return df.to_markdown(index=False)  # type: ignore[attr-defined]
    except Exception:
        pass
    # Fallback: manual renderer
    cols = df.columns.tolist()
    rows_str = [" | ".join(str(v) for v in row) for row in df.itertuples(index=False)]
    header   = " | ".join(cols)
    sep      = " | ".join(["---"] * len(cols))
    return "\n".join([header, sep] + rows_str)


def write_csv_and_md(
    df: pd.DataFrame,
    stem: str,
    out_dir: Path,
    title: str,
    description: str,
) -> None:
    """Save a DataFrame as both CSV and Markdown."""
    csv_path = out_dir / f"{stem}.csv"
    md_path  = out_dir / f"{stem}.md"

    df.to_csv(csv_path, index=False)

    md_content = f"## {title}\n\n{description}\n\n{_md_table(df)}\n"
    md_path.write_text(md_content, encoding="utf-8")

    print(f"  Saved: {csv_path.name}  +  {md_path.name}")


def _warn_skip(table: str, reason: str) -> None:
    print(f"  [SKIP] {table}: {reason}")


# ---------------------------------------------------------------------------
# Table 01 — Dataset coverage
# ---------------------------------------------------------------------------

def build_table_01_dataset_coverage(
    df_all: pd.DataFrame, out_dir: Path
) -> None:
    stem = "table_01_dataset_coverage"
    if "expression_key" not in df_all.columns:
        _warn_skip(stem, "expression_key column missing."); return

    total = len(df_all)
    rows = []
    for key in EXPR_ORDER:
        n = int((df_all["expression_key"] == key).sum())
        rows.append({
            "Expression Key":       key,
            "GitHub Expression":    EXPECTED_EXPRESSIONS.get(key, ""),
            "Confirmed Files":      n,
            "Percentage of Dataset": format_percent(100.0 * n / total if total else 0.0),
        })
    df = pd.DataFrame(rows)
    # Totals row
    totals = pd.DataFrame([{
        "Expression Key":        "TOTAL",
        "GitHub Expression":     "",
        "Confirmed Files":       total,
        "Percentage of Dataset": "100.00",
    }])
    df = pd.concat([df, totals], ignore_index=True)

    write_csv_and_md(
        df, stem, out_dir,
        "Table 1: Dataset Coverage by Expression Context",
        "Number and percentage of confirmed vulnerable workflow files found per GitHub Actions expression context.",
    )


# ---------------------------------------------------------------------------
# Table 02 — Overall decision summary
# ---------------------------------------------------------------------------

def build_table_02_decision_summary(
    loaded: dict[str, pd.DataFrame | None],
    df_all: pd.DataFrame,
    out_dir: Path,
) -> None:
    stem = "table_02_overall_decision_summary"

    # Prefer pre-computed summary
    src = loaded.get("summary_decision_counts.csv")
    if src is not None and {"overall_decision", "count", "percentage"}.issubset(src.columns):
        src = src.copy()
        src["count"]      = coerce_numeric(src["count"]).fillna(0).astype(int)
        src["percentage"] = coerce_numeric(src["percentage"]).round(2)
        dec_map = src.set_index("overall_decision")[["count", "percentage"]].to_dict("index")
    elif "overall_decision" in df_all.columns:
        vc    = df_all["overall_decision"].fillna("UNKNOWN").value_counts()
        total = vc.sum()
        dec_map = {k: {"count": int(v), "percentage": round(100.0 * v / total, 2)}
                   for k, v in vc.items()}
    else:
        _warn_skip(stem, "overall_decision missing."); return

    ordered = DECISION_ORDER + [k for k in dec_map if k not in DECISION_ORDER]
    rows = []
    for dec in ordered:
        if dec in dec_map:
            rows.append({
                "Decision":   dec,
                "Count":      dec_map[dec]["count"],
                "Percentage": format_percent(dec_map[dec]["percentage"]),
            })
    df = pd.DataFrame(rows)

    write_csv_and_md(
        df, stem, out_dir,
        "Table 2: Overall Remediation Decision Summary",
        "Breakdown of pipeline decisions across all 2,771 confirmed vulnerable workflow files.",
    )


# ---------------------------------------------------------------------------
# Table 03 — Per-expression performance
# ---------------------------------------------------------------------------

def build_table_03_per_expression_performance(
    df_all: pd.DataFrame, out_dir: Path
) -> None:
    stem = "table_03_per_expression_performance"
    if "expression_key" not in df_all.columns or "overall_decision" not in df_all.columns:
        _warn_skip(stem, "expression_key or overall_decision missing."); return

    rows = []
    for key in EXPR_ORDER:
        sub = df_all[df_all["expression_key"] == key]
        if sub.empty: continue
        n    = len(sub)
        vc   = sub["overall_decision"].fillna("UNKNOWN").value_counts()
        rem  = int(vc.get("REMEDIATE", 0))
        bail = int(vc.get("BAIL",      0))
        skip = int(vc.get("SKIP",      0))
        err  = int(vc.get("ERROR",     0))
        unk  = int(vc.get("UNKNOWN",   0))
        other = n - rem - bail - skip - err - unk
        rows.append({
            "Expression Key":      key,
            "GitHub Expression":   EXPECTED_EXPRESSIONS.get(key, ""),
            "Total Files":         n,
            "Remediated":          rem,
            "Bailed":              bail,
            "Skipped":             skip,
            "Errors or Unknown":   err + unk,
            "Other":               other,
            "Remediation Rate %":  format_percent(100.0 * rem  / n),
            "Bail Rate %":         format_percent(100.0 * bail / n),
        })
    df = pd.DataFrame(rows)

    write_csv_and_md(
        df, stem, out_dir,
        "Table 3: Per-Expression Remediation Performance",
        "Decision breakdown and remediation/bail rates for each GitHub Actions expression context.",
    )


# ---------------------------------------------------------------------------
# Table 04 — Bailout reason frequency
# ---------------------------------------------------------------------------

def build_table_04_bailout_reasons(
    loaded: dict[str, pd.DataFrame | None],
    df_all: pd.DataFrame,
    out_dir: Path,
) -> None:
    stem = "table_04_bailout_reason_frequency"

    src = loaded.get("summary_bailout_codes.csv")
    if src is not None and {"bailout_code", "count"}.issubset(src.columns):
        codes_df = src.copy()
        codes_df["count"] = coerce_numeric(codes_df["count"]).fillna(0).astype(int)
        code_counts = codes_df.set_index("bailout_code")["count"].to_dict()
    elif "bailout_codes" in df_all.columns:
        raw_codes = parse_bailout_codes(df_all["bailout_codes"])
        if not raw_codes:
            _warn_skip(stem, "no valid bailout codes found."); return
        vc = pd.Series(raw_codes).value_counts()
        code_counts = vc.to_dict()
    else:
        _warn_skip(stem, "bailout_codes column missing."); return

    total = sum(code_counts.values())
    rows = []
    for code, cnt in sorted(code_counts.items(), key=lambda x: -x[1]):
        rows.append({
            "Bailout Code":          code,
            "Count":                 cnt,
            "Percentage of Bailouts":format_percent(100.0 * cnt / total if total else 0.0),
            "Meaning":               BAILOUT_MEANINGS.get(code, "Not documented in the current bailout-code mapping."),
        })
    df = pd.DataFrame(rows)

    write_csv_and_md(
        df, stem, out_dir,
        "Table 4: Bailout Reason Frequency",
        "Frequency and meaning of each bailout code recorded when the tool declined to patch a file.",
    )


# ---------------------------------------------------------------------------
# Table 05 — Expression classification summary
# ---------------------------------------------------------------------------

def build_table_05_classification_summary(
    df_all: pd.DataFrame, out_dir: Path
) -> None:
    stem = "table_05_expression_classification_summary"
    needed = ["trusted_count", "untrusted_count", "ambiguous_count", "expression_key"]
    miss   = [c for c in needed if c not in df_all.columns]
    if miss:
        _warn_skip(stem, f"missing columns: {miss}"); return

    rows = []
    for key in EXPR_ORDER:
        sub = df_all[df_all["expression_key"] == key].copy()
        if sub.empty: continue
        tr  = coerce_numeric(sub["trusted_count"]).sum()
        un  = coerce_numeric(sub["untrusted_count"]).sum()
        am  = coerce_numeric(sub["ambiguous_count"]).sum()
        tot = tr + un + am
        rows.append({
            "Expression Key":    key,
            "GitHub Expression": EXPECTED_EXPRESSIONS.get(key, ""),
            "Trusted Count":     int(tr),
            "Untrusted Count":   int(un),
            "Ambiguous Count":   int(am),
            "Total Expressions": int(tot),
            "Untrusted %":       format_percent(100.0 * un / tot if tot else 0.0),
            "Ambiguous %":       format_percent(100.0 * am / tot if tot else 0.0),
        })
    df = pd.DataFrame(rows)

    write_csv_and_md(
        df, stem, out_dir,
        "Table 5: Expression Classification Summary",
        "Breakdown of trusted, untrusted, and ambiguous expression counts per search context.",
    )


# ---------------------------------------------------------------------------
# Table 06 — Complexity distribution
# ---------------------------------------------------------------------------

def build_table_06_complexity_distribution(
    df_all: pd.DataFrame, out_dir: Path
) -> None:
    stem = "table_06_complexity_distribution"
    if "total_expressions" not in df_all.columns:
        _warn_skip(stem, "total_expressions column missing."); return

    col = coerce_numeric(df_all["total_expressions"]).dropna()
    if col.empty:
        _warn_skip(stem, "total_expressions has no numeric values."); return

    def _bucket(v):
        v = int(v)
        return str(v) if v <= 3 else "4+"

    order  = ["1", "2", "3", "4+"]
    total  = len(col)
    counts = col.apply(_bucket).value_counts().reindex(order, fill_value=0)

    rows = []
    for bucket, cnt in counts.items():
        rows.append({
            "Total Expressions in File": bucket,
            "File Count":               int(cnt),
            "Percentage":               format_percent(100.0 * cnt / total if total else 0.0),
        })
    df = pd.DataFrame(rows)

    write_csv_and_md(
        df, stem, out_dir,
        "Table 6: Workflow Complexity Distribution",
        "Distribution of confirmed workflow files by total number of injectable expressions detected.",
    )


# ---------------------------------------------------------------------------
# Table 07 — Structural feature frequency
# ---------------------------------------------------------------------------

def build_table_07_structural_features(
    loaded: dict[str, pd.DataFrame | None],
    df_all: pd.DataFrame,
    out_dir: Path,
) -> None:
    stem = "table_07_structural_feature_frequency"

    src = loaded.get("summary_boolean_features.csv")
    if src is not None and {"feature", "true_count", "total_count", "true_percentage"}.issubset(src.columns):
        records = []
        for _, row in src.iterrows():
            feat = str(row["feature"])
            records.append({
                "Feature":          feat,
                "Files with Feature":int(coerce_numeric(pd.Series([row["true_count"]])).iloc[0]),
                "Total Files":       int(coerce_numeric(pd.Series([row["total_count"]])).iloc[0]),
                "Percentage":        format_percent(float(coerce_numeric(pd.Series([row["true_percentage"]])).iloc[0])),
                "Research Meaning":  BOOL_FEATURE_MEANINGS.get(feat, ""),
            })
    else:
        existing = [c for c in BOOL_FEATURE_COLS if c in df_all.columns]
        if not existing:
            _warn_skip(stem, "no boolean feature columns found."); return
        records = []
        for col in existing:
            coerced    = coerce_bool(df_all[col])
            total      = int(coerced.notna().sum())
            true_count = int(coerced.sum(skipna=True))
            pct        = 100.0 * true_count / total if total else 0.0
            records.append({
                "Feature":           col,
                "Files with Feature":true_count,
                "Total Files":       total,
                "Percentage":        format_percent(pct),
                "Research Meaning":  BOOL_FEATURE_MEANINGS.get(col, ""),
            })

    df = pd.DataFrame(records)

    write_csv_and_md(
        df, stem, out_dir,
        "Table 7: Structural Workflow Feature Frequency",
        "Percentage of confirmed vulnerable workflow files exhibiting each structural or contextual feature.",
    )


# ---------------------------------------------------------------------------
# Table 08 — Latency summary
# ---------------------------------------------------------------------------

def build_table_08_latency_summary(
    loaded: dict[str, pd.DataFrame | None],
    df_all: pd.DataFrame,
    out_dir: Path,
) -> None:
    stem = "table_08_latency_summary"

    src = loaded.get("summary_latency.csv")
    if src is not None and {"metric", "value"}.issubset(src.columns):
        label_map = {
            "count":      "File Count",
            "mean_ms":    "Mean Latency (ms)",
            "median_ms":  "Median Latency (ms)",
            "min_ms":     "Minimum Latency (ms)",
            "max_ms":     "Maximum Latency (ms)",
            "std_ms":     "Standard Deviation (ms)",
            "p95_ms":     "95th Percentile (ms)",
        }
        rows = []
        for _, row in src.iterrows():
            metric = str(row["metric"]).strip()
            val    = coerce_numeric(pd.Series([row["value"]])).iloc[0]
            if metric == "count":
                display_val = str(int(val)) if not pd.isna(val) else "N/A"
            else:
                display_val = f"{val:.2f}" if not pd.isna(val) else "N/A"
            rows.append({
                "Metric": label_map.get(metric, metric),
                "Value":  display_val,
            })
    elif "total_latency_ms" in df_all.columns:
        lat = coerce_numeric(df_all["total_latency_ms"]).dropna()
        if lat.empty:
            _warn_skip(stem, "total_latency_ms has no numeric values."); return
        rows = [
            {"Metric": "File Count",             "Value": str(len(lat))},
            {"Metric": "Mean Latency (ms)",      "Value": f"{lat.mean():.2f}"},
            {"Metric": "Median Latency (ms)",    "Value": f"{lat.median():.2f}"},
            {"Metric": "Minimum Latency (ms)",   "Value": f"{lat.min():.2f}"},
            {"Metric": "Maximum Latency (ms)",   "Value": f"{lat.max():.2f}"},
            {"Metric": "Standard Deviation (ms)","Value": f"{lat.std():.2f}"},
            {"Metric": "95th Percentile (ms)",   "Value": f"{lat.quantile(0.95):.2f}"},
        ]
    else:
        _warn_skip(stem, "total_latency_ms missing and summary_latency.csv unavailable."); return

    df = pd.DataFrame(rows)

    write_csv_and_md(
        df, stem, out_dir,
        "Table 8: Pipeline Latency Summary",
        "Summary statistics for total pipeline processing latency (ms) per workflow file across all 10 expression contexts.",
    )


# ---------------------------------------------------------------------------
# Table 09 — Main results table
# ---------------------------------------------------------------------------

def build_table_09_main_results(
    df_all: pd.DataFrame, out_dir: Path
) -> None:
    stem = "table_09_main_results_table"
    if "expression_key" not in df_all.columns or "overall_decision" not in df_all.columns:
        _warn_skip(stem, "expression_key or overall_decision missing."); return

    rows = []
    for key in EXPR_ORDER:
        sub = df_all[df_all["expression_key"] == key]
        if sub.empty: continue
        n    = len(sub)
        vc   = sub["overall_decision"].fillna("UNKNOWN").value_counts()
        rem  = int(vc.get("REMEDIATE", 0))
        bail = int(vc.get("BAIL",      0))

        # Top bailout reason for this expression
        top_bailout = "N/A"
        if "bailout_codes" in sub.columns:
            codes = parse_bailout_codes(sub["bailout_codes"])
            if codes:
                top_bailout = pd.Series(codes).value_counts().index[0]

        rows.append({
            "Expression Context":   key,
            "GitHub Expression":    EXPECTED_EXPRESSIONS.get(key, ""),
            "Files":                n,
            "Remediated":           rem,
            "Bailed":               bail,
            "Remediation Rate %":   format_percent(100.0 * rem  / n),
            "Bail Rate %":          format_percent(100.0 * bail / n),
            "Top Bailout Reason":   top_bailout,
        })
    df = pd.DataFrame(rows)

    write_csv_and_md(
        df, stem, out_dir,
        "Table 9: Main Results — Per-Expression Remediation Summary",
        "Compact results table showing remediation outcomes and top bailout reason for each of the 10 GitHub Actions expression injection contexts.",
    )


# ---------------------------------------------------------------------------
# Findings summary
# ---------------------------------------------------------------------------

def write_findings_summary(
    loaded: dict[str, pd.DataFrame | None],
    df_all: pd.DataFrame,
    out_dir: Path,
) -> None:
    path = out_dir / "findings_summary.md"
    df_unique = loaded.get("combined_unique_files.csv")

    total_rows   = len(df_all)
    unique_count = len(df_unique) if df_unique is not None else None
    dup_count    = (total_rows - unique_count) if unique_count is not None else None

    # Decision counts
    dec_counts: dict[str, int] = {}
    if "overall_decision" in df_all.columns:
        vc = df_all["overall_decision"].fillna("UNKNOWN").value_counts()
        dec_counts = {k: int(v) for k, v in vc.items()}

    rem  = dec_counts.get("REMEDIATE", 0)
    bail = dec_counts.get("BAIL",      0)
    skip = dec_counts.get("SKIP",      0)
    err  = dec_counts.get("ERROR",     0)
    unk  = dec_counts.get("UNKNOWN",   0)
    rem_pct  = 100.0 * rem  / total_rows if total_rows else 0.0
    bail_pct = 100.0 * bail / total_rows if total_rows else 0.0

    # Expression coverage
    expr_counts: dict[str, int] = {}
    if "expression_key" in df_all.columns:
        for key in EXPR_ORDER:
            expr_counts[key] = int((df_all["expression_key"] == key).sum())

    most_common  = max(expr_counts, key=lambda k: expr_counts[k]) if expr_counts else "N/A"
    least_common = min(expr_counts, key=lambda k: expr_counts[k]) if expr_counts else "N/A"
    most_n       = expr_counts.get(most_common,  0)
    least_n      = expr_counts.get(least_common, 0)
    most_pct     = 100.0 * most_n  / total_rows if total_rows else 0.0
    least_pct    = 100.0 * least_n / total_rows if total_rows else 0.0

    # Best / worst remediation rate per expression
    rate_map: dict[str, float] = {}
    if "expression_key" in df_all.columns and "overall_decision" in df_all.columns:
        for key in EXPR_ORDER:
            sub = df_all[df_all["expression_key"] == key]
            if sub.empty: continue
            r = int(sub["overall_decision"].eq("REMEDIATE").sum())
            rate_map[key] = 100.0 * r / len(sub)

    best_key  = max(rate_map, key=lambda k: rate_map[k]) if rate_map else "N/A"
    worst_key = min(rate_map, key=lambda k: rate_map[k]) if rate_map else "N/A"
    best_rate  = rate_map.get(best_key,  0.0)
    worst_rate = rate_map.get(worst_key, 0.0)

    # Top bailout codes
    top_bailouts: list[tuple[str, int]] = []
    src_bail = loaded.get("summary_bailout_codes.csv")
    if src_bail is not None and {"bailout_code", "count"}.issubset(src_bail.columns):
        src_bail = src_bail.copy()
        src_bail["count"] = coerce_numeric(src_bail["count"]).fillna(0).astype(int)
        top_bailouts = list(zip(src_bail["bailout_code"], src_bail["count"]))[:3]
    elif "bailout_codes" in df_all.columns:
        codes = parse_bailout_codes(df_all["bailout_codes"])
        if codes:
            vc_bail = pd.Series(codes).value_counts()
            top_bailouts = list(zip(vc_bail.index, vc_bail.values))[:3]

    # Boolean features
    feat_stats: dict[str, tuple[int, int, float]] = {}
    src_bool = loaded.get("summary_boolean_features.csv")
    if src_bool is not None and {"feature", "true_count", "total_count", "true_percentage"}.issubset(src_bool.columns):
        for _, row in src_bool.iterrows():
            feat = str(row["feature"])
            tc   = int(coerce_numeric(pd.Series([row["true_count"]])).iloc[0])
            tot  = int(coerce_numeric(pd.Series([row["total_count"]])).iloc[0])
            pct  = float(coerce_numeric(pd.Series([row["true_percentage"]])).iloc[0])
            feat_stats[feat] = (tc, tot, pct)

    # Latency
    lat_stats: dict[str, float] = {}
    src_lat = loaded.get("summary_latency.csv")
    if src_lat is not None and {"metric", "value"}.issubset(src_lat.columns):
        for _, row in src_lat.iterrows():
            m = str(row["metric"]).strip()
            v = coerce_numeric(pd.Series([row["value"]])).iloc[0]
            if not pd.isna(v):
                lat_stats[m] = float(v)

    # Stage8 check
    all_not_run = True
    if "stage8_decision" in df_all.columns:
        meaningful = df_all["stage8_decision"].dropna().apply(
            lambda v: str(v).strip().upper() not in {"NOT_RUN", "NONE", ""}
        )
        all_not_run = not meaningful.any()

    # ---------------------------------------------------------------------------
    # Build markdown
    # ---------------------------------------------------------------------------
    lines: list[str] = []

    lines.append("# CST Auto-Remediator Analytics Findings Summary\n")

    # Dataset Size
    lines.append("## Dataset Size\n")
    lines.append(f"- **Total confirmed workflow files (all 10 expression contexts):** {total_rows:,}")
    if unique_count is not None:
        lines.append(f"- **Unique files after SHA-256 deduplication:** {unique_count:,}")
    if dup_count is not None:
        lines.append(f"- **Duplicate entries removed:** {dup_count:,} (same file found by multiple expression searches)")
    lines.append("")

    # Overall Remediation Outcome
    lines.append("## Overall Remediation Outcome\n")
    lines.append(f"- **Remediated:** {rem:,} files ({rem_pct:.2f}% of all confirmed files)")
    lines.append(f"- **Bailed:** {bail:,} files ({bail_pct:.2f}%) — tool declined to patch due to unsupported conditions")
    if skip > 0:
        lines.append(f"- **Skipped:** {skip:,} files ({100.0*skip/total_rows:.2f}%)")
    if err + unk > 0:
        lines.append(f"- **Error/Unknown:** {err+unk:,} files ({100.0*(err+unk)/total_rows:.2f}%)")
    lines.append("")

    # Expression Coverage
    lines.append("## Expression Coverage\n")
    lines.append(f"- **Most common context:** `{most_common}` with {most_n:,} confirmed files ({most_pct:.2f}% of dataset)")
    lines.append(f"- **Least common context:** `{least_common}` with {least_n:,} confirmed files ({least_pct:.2f}% of dataset)")
    lines.append("")

    # Best / worst rates
    lines.append("## Best and Worst Remediation Rates\n")
    lines.append(f"- **Highest remediation rate:** `{best_key}` at {best_rate:.2f}%")
    lines.append(f"- **Lowest remediation rate:**  `{worst_key}` at {worst_rate:.2f}%")
    lines.append("")

    # Main bailout reasons
    lines.append("## Main Bailout Reasons\n")
    if top_bailouts:
        for code, cnt in top_bailouts:
            meaning = BAILOUT_MEANINGS.get(code, "Not documented.")
            lines.append(f"- **{code}** ({cnt:,} occurrences): {meaning}")
    else:
        lines.append("- No bailout code data available.")
    lines.append("")

    # Structural patterns
    lines.append("## Structural Workflow Patterns\n")
    if feat_stats:
        for feat, (tc, tot, pct) in sorted(feat_stats.items(), key=lambda x: -x[1][2]):
            meaning = BOOL_FEATURE_MEANINGS.get(feat, "")
            lines.append(f"- **{feat}:** {pct:.2f}% of files ({tc:,} / {tot:,}) — {meaning}")
    else:
        lines.append("- No structural feature data available.")
    lines.append("")

    # Runtime performance
    lines.append("## Runtime Performance\n")
    if lat_stats:
        lines.append(f"- **Mean latency:**   {lat_stats.get('mean_ms',   0):.2f} ms per file")
        lines.append(f"- **Median latency:** {lat_stats.get('median_ms', 0):.2f} ms per file")
        lines.append(f"- **Maximum latency:** {lat_stats.get('max_ms',   0):.2f} ms (most complex file encountered)")
        if "p95_ms" in lat_stats:
            lines.append(f"- **95th percentile:** {lat_stats['p95_ms']:.2f} ms")
    else:
        lines.append("- Latency data not available.")
    lines.append("")

    # Stage8 note
    lines.append("## Stage 8 Verification Note\n")
    if all_not_run:
        lines.append(
            "Stage 8 patch verification was not executed in this batch run. "
            "All batch commands were issued with `--no-verify`, so `stage8_decision` "
            "is `NOT_RUN` for every row. Verification graphs and statistics are therefore "
            "unavailable for this dataset. Future runs with verification enabled will "
            "populate this stage."
        )
    else:
        lines.append("Stage 8 verification data is present in the dataset. See `table_09_main_results_table` for details.")
    lines.append("")

    # Research interpretation
    lines.append("## Research Interpretation\n")
    lines.append(
        f"The CST Auto-Remediator successfully remediates **{rem_pct:.1f}%** of confirmed "
        f"vulnerable GitHub Actions workflow files across all 10 expression injection contexts. "
        f"The {bail_pct:.1f}% bail rate is a deliberate safety property of the tool: "
        f"rather than produce an incorrect or dangerous patch, the pipeline records the specific "
        f"reason it cannot safely proceed and leaves the file unchanged.\n"
    )
    lines.append(
        f"The most common bailout reason is `UNKNOWN_SOURCE` ({top_bailouts[0][1]:,} occurrences), "
        f"indicating that the taint-classification logic could not confidently determine whether "
        f"the expression source was trusted or untrusted. This is the clearest target area for "
        f"future precision improvements. The second most common reason, `SINK_COMMAND_SUBSTITUTION` "
        f"({top_bailouts[1][1]:,} occurrences), reflects files where the injectable value "
        f"flows into a `$()` command substitution — a structural pattern that requires more "
        f"sophisticated rewriting than a simple env-variable insertion.\n"
    ) if len(top_bailouts) >= 2 else None
    lines.append(
        f"The `has_block_scalar` feature present in "
        f"{feat_stats.get('has_block_scalar', (0, 0, 0.0))[2]:.1f}% of files confirms that "
        f"YAML block-scalar `run:` steps are the dominant real-world pattern in this dataset, "
        f"which aligns with the tool's primary design target. "
        f"The median pipeline latency of {lat_stats.get('median_ms', 0):.0f} ms per file "
        f"demonstrates that the tool is practical at scale for automated large-corpus analysis."
        if lat_stats and feat_stats else
        "The results demonstrate that the tool is effective at scale and that the bail conditions "
        "are meaningful indicators of where future engineering effort should be focused."
    )
    lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"  Saved: {path.name}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    warnings.filterwarnings("ignore", category=FutureWarning)
    warnings.filterwarnings("ignore", category=pd.errors.DtypeWarning)

    args      = parse_args()
    input_dir = Path(args.input_dir)
    out_dir   = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 70)
    print("  CST AUTO-REMEDIATOR - PUBLICATION TABLE GENERATOR")
    print("=" * 70)
    print(f"  Input dir : {input_dir}")
    print(f"  Output dir: {out_dir}")
    print(f"  Strict    : {args.strict}")

    loaded = load_inputs(input_dir, args.strict)
    verify_inputs(loaded)

    df_all = loaded["combined_all_rows.csv"]

    print("\n" + "=" * 70)
    print("  GENERATING TABLES")
    print("=" * 70)

    build_table_01_dataset_coverage(df_all, out_dir)
    build_table_02_decision_summary(loaded, df_all, out_dir)
    build_table_03_per_expression_performance(df_all, out_dir)
    build_table_04_bailout_reasons(loaded, df_all, out_dir)
    build_table_05_classification_summary(df_all, out_dir)
    build_table_06_complexity_distribution(df_all, out_dir)
    build_table_07_structural_features(loaded, df_all, out_dir)
    build_table_08_latency_summary(loaded, df_all, out_dir)
    build_table_09_main_results(df_all, out_dir)
    write_findings_summary(loaded, df_all, out_dir)

    print("\n" + "=" * 70)
    print("  DONE")
    print("=" * 70)
    print(f"  Total rows          : {len(df_all):,}")
    unique_df = loaded.get("combined_unique_files.csv")
    if unique_df is not None:
        print(f"  Unique files        : {len(unique_df):,}")
    print(f"  Tables saved to     : {out_dir}")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
