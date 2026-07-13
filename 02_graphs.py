r"""
02_graphs.py
============
Publication-quality data analytics for the CST Auto-Remediator batch experiment.

Reads 10 per_file_results.csv files (one per GitHub Actions expression context),
produces graphs and summary CSV tables, and prints a full verification report.

Expression contexts (10 total):
    pr_title, pr_body, issue_title, issue_body, head_ref, base_ref,
    event_inputs, head_commit_message, pr_head_ref, review_body

Usage:
    python 02_graphs.py
    python 02_graphs.py --strict
    python 02_graphs.py \
        --batch-dir "D:\Cybersec\internship\batch_results" \
        --out-dir   "D:\Cybersec\internship\batch_results\graphs_10expr" \
        --strict
"""

from __future__ import annotations

import argparse
import sys
import textwrap
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # non-interactive backend – safe for headless scripts
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import seaborn as sns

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

# Ordered list for consistent axis ordering
EXPR_ORDER = list(EXPECTED_EXPRESSIONS.keys())

IMPORTANT_COLS = [
    "query_expression", "repo", "file_path", "sha256",
    "total_expressions", "trusted_count", "untrusted_count", "ambiguous_count",
    "patched_count", "skipped_count", "bailed_count",
    "overall_decision", "bailout_codes",
    "has_eval_sink", "has_subshell", "has_heredoc",
    "has_block_scalar", "has_already_remediated",
    "stage8_decision", "total_latency_ms",
]

BOOL_FEATURE_COLS = [
    "has_eval_sink", "has_subshell", "has_heredoc",
    "has_block_scalar", "has_already_remediated",
]

sns.set_theme(style="whitegrid", palette="muted", font_scale=1.1)
PALETTE = sns.color_palette("tab10")

DECISION_COLORS: dict[str, str] = {
    "REMEDIATE": "#2ecc71",
    "BAIL":      "#e74c3c",
    "SKIP":      "#f39c12",
    "ERROR":     "#9b59b6",
    "NOT_RUN":   "#95a5a6",
}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="CST Auto-Remediator - batch analytics & publication graphs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Examples:
              python 02_graphs.py
              python 02_graphs.py --strict
              python 02_graphs.py \\
                  --batch-dir "D:\\Cybersec\\internship\\batch_results" \\
                  --out-dir   "D:\\Cybersec\\internship\\batch_results\\graphs" \\
                  --strict
        """),
    )
    parser.add_argument(
        "--batch-dir",
        default=r"D:\Cybersec\internship\batch_results",
        help="Root directory containing the 10 expression sub-folders.",
    )
    parser.add_argument(
        "--out-dir",
        default=r"D:\Cybersec\internship\batch_results\graphs_10expr",
        help="Output directory for PNGs and summary CSVs.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail immediately if any of the 10 expected CSV files are missing.",
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Input loading
# ---------------------------------------------------------------------------

def load_inputs(batch_dir: Path, strict: bool) -> pd.DataFrame:
    """Load all 10 expected per_file_results.csv files."""
    frames: list[pd.DataFrame] = []
    missing: list[str] = []

    print("\n" + "=" * 70)
    print("  LOADING INPUT FILES")
    print("=" * 70)

    for key in EXPR_ORDER:
        csv_path = batch_dir / key / "per_file_results.csv"
        if csv_path.exists():
            df = pd.read_csv(csv_path, dtype=str)
            df["expression_key"] = key
            frames.append(df)
            print(f"  [OK]   {key:<25}  {len(df):>5} rows   -> {csv_path}")
        else:
            missing.append(key)
            print(f"  [MISS] {key:<25}  MISSING  -> {csv_path}")

    if missing:
        msg = f"Missing {len(missing)} expected CSV(s): {missing}"
        if strict:
            print(f"\n[ERROR] --strict mode: {msg}")
            sys.exit(1)
        else:
            print(f"\n[WARNING] {msg}")
            print("          Continuing with available files (--strict not set).\n")

    if not frames:
        print("[ERROR] No input files found. Cannot continue.")
        sys.exit(1)

    return pd.concat(frames, ignore_index=True)


# ---------------------------------------------------------------------------
# Verification
# ---------------------------------------------------------------------------

def verify_inputs(df: pd.DataFrame) -> None:
    """Print comprehensive input verification report."""
    print("\n" + "=" * 70)
    print("  INPUT VERIFICATION REPORT")
    print("=" * 70)

    print(f"\n  Total rows (all files)   : {len(df):,}")
    print(f"  Columns found            : {len(df.columns)}")
    print(f"\n  Column names:")
    cols = df.columns.tolist()
    for i in range(0, len(cols), 6):
        print("    " + ", ".join(cols[i:i+6]))

    print("\n  Rows per expression_key:")
    for key in EXPR_ORDER:
        n = int((df["expression_key"] == key).sum())
        status = "  [WARNING: ZERO ROWS]" if n == 0 else ""
        print(f"    {key:<25} {n:>5} rows{status}")

    print("\n  Important column check:")
    missing_cols = [c for c in IMPORTANT_COLS if c not in df.columns]
    if missing_cols:
        print(f"    [WARNING] Missing important columns: {missing_cols}")
    else:
        print("    All important columns are present.")

    if "query_expression" in df.columns:
        print("\n  query_expression match check:")
        any_mismatch = False
        for key, expected_expr in EXPECTED_EXPRESSIONS.items():
            subset = df[df["expression_key"] == key]
            if len(subset) == 0:
                continue
            for val in subset["query_expression"].dropna().unique():
                if str(val).strip() != expected_expr:
                    print(f"    [WARNING] {key}: expected '{expected_expr}' but found '{val}'")
                    any_mismatch = True
        if not any_mismatch:
            print("    All query_expression values match expected mappings.")

    unexpected = set(df["expression_key"].unique()) - set(EXPR_ORDER)
    if unexpected:
        print(f"\n  [WARNING] Unexpected expression_key values: {unexpected}")

    # Confirm both pr_body and review_body are present (both are required in the 10-expression run)
    for required_key in ("pr_body", "review_body"):
        if required_key in df["expression_key"].unique():
            n = int((df["expression_key"] == required_key).sum())
            print(f"\n  [OK] {required_key} included with {n} rows.")
        else:
            print(f"\n  [WARNING] {required_key} NOT in loaded data.")

    print("\n" + "=" * 70)


# ---------------------------------------------------------------------------
# Deduplication & combined CSVs
# ---------------------------------------------------------------------------

def deduplicate(df: pd.DataFrame) -> pd.DataFrame:
    """Deduplicate by sha256, or fall back to repo+file_path."""
    if (
        "sha256" in df.columns
        and df["sha256"].notna().any()
        and (df["sha256"].str.strip() != "").any()
    ):
        mask = df["sha256"].notna() & (df["sha256"].str.strip() != "")
        deduped = pd.concat(
            [df[mask].drop_duplicates(subset=["sha256"]), df[~mask]],
            ignore_index=True,
        )
        method = "sha256"
    elif "repo" in df.columns and "file_path" in df.columns:
        deduped = df.drop_duplicates(subset=["repo", "file_path"])
        method = "repo + file_path"
    else:
        deduped = df.copy()
        method = "none (no key columns found)"

    print(f"  Deduplication method     : {method}")
    print(f"  Rows before dedup        : {len(df):,}")
    print(f"  Rows after dedup         : {len(deduped):,}")
    return deduped


def save_combined_csvs(df_all: pd.DataFrame, df_unique: pd.DataFrame, out_dir: Path) -> None:
    p_all    = out_dir / "combined_all_rows.csv"
    p_unique = out_dir / "combined_unique_files.csv"
    df_all.to_csv(p_all, index=False)
    df_unique.to_csv(p_unique, index=False)
    print(f"\n  Saved: {p_all}")
    print(f"  Saved: {p_unique}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _coerce_numeric(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def _coerce_bool(s: pd.Series) -> pd.Series:
    TRUE_VALS  = {"true", "1", "yes", "y"}
    FALSE_VALS = {"false", "0", "no", "n"}
    def _m(v):
        if pd.isna(v): return float("nan")
        t = str(v).strip().lower()
        if t in TRUE_VALS:  return True
        if t in FALSE_VALS: return False
        return float("nan")
    return s.map(_m)


def _dcolors(decisions: list) -> list:
    return [DECISION_COLORS.get(d, "#7f8c8d") for d in decisions]


def _save(fig: plt.Figure, path: Path, dpi: int = 300) -> None:
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    print(f"  Saved: {path.name}")


def _skip(graph: str, reason: str) -> None:
    print(f"  [SKIP] {graph}: {reason}")


def _need(df: pd.DataFrame, col: str, graph: str) -> bool:
    """Return True (missing) if col not in df."""
    if col not in df.columns:
        _skip(graph, f"column '{col}' not found.")
        return True
    return False


# ---------------------------------------------------------------------------
# Graph 01 – Overall decision donut
# ---------------------------------------------------------------------------

def plot_overall_decision(df: pd.DataFrame, out_dir: Path) -> None:
    g = "01_overall_decision_breakdown.png"
    if _need(df, "overall_decision", g): return
    counts = df["overall_decision"].fillna("UNKNOWN").value_counts()
    if counts.empty:
        _skip(g, "no data."); return
    labels = counts.index.tolist()
    sizes  = counts.values.tolist()
    fig, ax = plt.subplots(figsize=(8, 6))
    wedges, _, autotexts = ax.pie(
        sizes, labels=labels, colors=_dcolors(labels),
        autopct="%1.1f%%", pctdistance=0.80, startangle=140,
        wedgeprops={"width": 0.55, "edgecolor": "white", "linewidth": 2},
    )
    for at in autotexts:
        at.set_fontsize(10); at.set_fontweight("bold")
    ax.text(0, 0, f"n={sum(sizes):,}", ha="center", va="center",
            fontsize=14, fontweight="bold", color="#2c3e50")
    ax.set_title("Overall Decision Breakdown\n(All Confirmed Workflow Files)",
                 fontsize=14, fontweight="bold", pad=20)
    ax.legend(wedges, [f"{l} ({v:,})" for l, v in zip(labels, sizes)],
              loc="lower center", bbox_to_anchor=(0.5, -0.12),
              ncol=min(len(labels), 4), fontsize=9)
    _save(fig, out_dir / g)


# ---------------------------------------------------------------------------
# Graph 02 – Per-expression decision grouped bar
# ---------------------------------------------------------------------------

def plot_per_expression_decision(df: pd.DataFrame, out_dir: Path) -> None:
    g = "02_per_expression_decision_breakdown.png"
    if _need(df, "overall_decision", g): return
    pivot = (df.groupby(["expression_key", "overall_decision"])
               .size().reset_index(name="count"))
    decisions    = pivot["overall_decision"].unique().tolist()
    keys_present = [k for k in EXPR_ORDER if k in df["expression_key"].unique()]
    x     = np.arange(len(keys_present))
    n_dec = len(decisions)
    width = 0.7 / max(n_dec, 1)
    fig, ax = plt.subplots(figsize=(max(10, len(keys_present) * 1.3), 6))
    for i, dec in enumerate(decisions):
        sub  = pivot[pivot["overall_decision"] == dec].set_index("expression_key")
        vals = [int(sub.loc[k, "count"]) if k in sub.index else 0 for k in keys_present]
        offset = (i - n_dec / 2 + 0.5) * width
        bars = ax.bar(x + offset, vals, width, label=dec,
                      color=DECISION_COLORS.get(dec, PALETTE[i % len(PALETTE)]),
                      edgecolor="white", linewidth=0.8)
        for bar, v in zip(bars, vals):
            if v > 0:
                ax.text(bar.get_x() + bar.get_width() / 2,
                        bar.get_height() + 0.5, str(v),
                        ha="center", va="bottom", fontsize=7)
    ax.set_xticks(x)
    ax.set_xticklabels(keys_present, rotation=30, ha="right", fontsize=9)
    ax.set_xlabel("Expression Key", fontsize=11)
    ax.set_ylabel("Count", fontsize=11)
    ax.set_title("Decision Counts per Expression (Grouped Bar)",
                 fontsize=13, fontweight="bold")
    ax.legend(title="Decision", bbox_to_anchor=(1.01, 1), loc="upper left")
    ax.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    _save(fig, out_dir / g)


# ---------------------------------------------------------------------------
# Graph 03 – Bailout code frequency
# ---------------------------------------------------------------------------

def plot_bailout_codes(df: pd.DataFrame, out_dir: Path) -> None:
    g = "03_bailout_code_frequency.png"
    if _need(df, "bailout_codes", g): return
    IGNORE = {"", "nan", "none", "not_applicable", "null", "not_run"}
    codes: list = []
    for raw in df["bailout_codes"].dropna():
        for c in str(raw).split(";"):
            c = c.strip()
            if c.lower() not in IGNORE and c:
                codes.append(c)
    if not codes:
        _skip(g, "no valid bailout codes found."); return
    cc = pd.Series(codes).value_counts().sort_values(ascending=True)
    fig, ax = plt.subplots(figsize=(9, max(4, len(cc) * 0.45)))
    bars = ax.barh(cc.index, cc.values,
                   color=sns.color_palette("flare", len(cc)), edgecolor="white")
    for bar, v in zip(bars, cc.values):
        ax.text(v + 0.1, bar.get_y() + bar.get_height() / 2,
                str(v), va="center", fontsize=9)
    ax.set_xlabel("Frequency", fontsize=11)
    ax.set_ylabel("Bailout Code", fontsize=11)
    ax.set_title("Bailout Code Frequency\n(All Files)", fontsize=13, fontweight="bold")
    ax.xaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    _save(fig, out_dir / g)


# ---------------------------------------------------------------------------
# Graph 04 – Classification stacked bar
# ---------------------------------------------------------------------------

def plot_classification_breakdown(df: pd.DataFrame, out_dir: Path) -> None:
    g = "04_expression_classification_breakdown.png"
    needed = ["trusted_count", "untrusted_count", "ambiguous_count"]
    miss   = [c for c in needed if c not in df.columns]
    if miss:
        _skip(g, f"missing columns: {miss}"); return
    keys = [k for k in EXPR_ORDER if k in df["expression_key"].unique()]
    sub  = df[df["expression_key"].isin(keys)].copy()
    for col in needed:
        sub[col] = pd.to_numeric(sub[col], errors="coerce")
    sums = sub.groupby("expression_key")[needed].sum().reindex(keys)
    col_colors = {"trusted_count": "#2ecc71",
                  "untrusted_count": "#e74c3c",
                  "ambiguous_count": "#f39c12"}
    x      = np.arange(len(keys))
    bottom = np.zeros(len(keys))
    fig, ax = plt.subplots(figsize=(max(10, len(keys) * 1.2), 6))
    for col in needed:
        vals = sums[col].fillna(0).values
        bars = ax.bar(x, vals, bottom=bottom,
                      label=col.replace("_count", "").capitalize(),
                      color=col_colors[col], edgecolor="white", linewidth=0.8)
        for bar, v, b in zip(bars, vals, bottom):
            if v > 0:
                ax.text(bar.get_x() + bar.get_width() / 2, b + v / 2,
                        f"{int(v)}", ha="center", va="center",
                        fontsize=8, fontweight="bold", color="white")
        bottom += vals
    ax.set_xticks(x)
    ax.set_xticklabels(keys, rotation=30, ha="right", fontsize=9)
    ax.set_xlabel("Expression Key", fontsize=11)
    ax.set_ylabel("Expression Count", fontsize=11)
    ax.set_title("Expression Classification per Search Context\n"
                 "(Trusted / Untrusted / Ambiguous)",
                 fontsize=13, fontweight="bold")
    ax.legend(title="Type", bbox_to_anchor=(1.01, 1), loc="upper left")
    ax.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    _save(fig, out_dir / g)


# ---------------------------------------------------------------------------
# Graph 05 – Total expressions distribution
# ---------------------------------------------------------------------------

def plot_total_expressions_distribution(df: pd.DataFrame, out_dir: Path) -> None:
    g = "05_total_expressions_distribution.png"
    if _need(df, "total_expressions", g): return
    col = _coerce_numeric(df["total_expressions"]).dropna()
    if col.empty:
        _skip(g, "no numeric values."); return

    def _b(v):
        v = int(v)
        return str(v) if v <= 3 else "4+"

    order  = ["1", "2", "3", "4+"]
    counts = col.apply(_b).value_counts().reindex(order, fill_value=0)
    fig, ax = plt.subplots(figsize=(7, 5))
    bars = ax.bar(counts.index, counts.values,
                  color=sns.color_palette("Blues_d", len(counts)), edgecolor="white")
    for bar, v in zip(bars, counts.values):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                str(v), ha="center", va="bottom", fontsize=10, fontweight="bold")
    ax.set_xlabel("Total Expressions in File", fontsize=11)
    ax.set_ylabel("Number of Files", fontsize=11)
    ax.set_title("Distribution of Total Expressions per Workflow File",
                 fontsize=13, fontweight="bold")
    ax.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    _save(fig, out_dir / g)


# ---------------------------------------------------------------------------
# Graph 06 – File count per expression
# ---------------------------------------------------------------------------

def plot_file_count_per_expression(df_all: pd.DataFrame, out_dir: Path) -> None:
    g = "06_confirmed_file_count_per_expression.png"
    counts = df_all["expression_key"].value_counts().sort_values(ascending=True)
    if counts.empty:
        _skip(g, "no data."); return
    fig, ax = plt.subplots(figsize=(9, max(4, len(counts) * 0.55)))
    bars = ax.barh(counts.index, counts.values,
                   color=sns.color_palette("viridis", len(counts)), edgecolor="white")
    for bar, v in zip(bars, counts.values):
        ax.text(v + 1, bar.get_y() + bar.get_height() / 2,
                str(v), va="center", fontsize=9)
    ax.set_xlabel("Number of Confirmed Workflow Files", fontsize=11)
    ax.set_ylabel("Expression Key", fontsize=11)
    ax.set_title("Confirmed File Count per Expression Context",
                 fontsize=13, fontweight="bold")
    ax.xaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    _save(fig, out_dir / g)


# ---------------------------------------------------------------------------
# Graph 07 – Complexity vs patch scatter
# ---------------------------------------------------------------------------

def plot_complexity_vs_patch(df: pd.DataFrame, out_dir: Path) -> None:
    g = "07_complexity_vs_patch_outcome.png"
    for col in ("total_expressions", "patched_count", "overall_decision"):
        if _need(df, col, g): return
    pf = df.copy()
    pf["total_expressions"] = _coerce_numeric(pf["total_expressions"])
    pf["patched_count"]     = _coerce_numeric(pf["patched_count"])
    pf = pf.dropna(subset=["total_expressions", "patched_count"])
    if pf.empty:
        _skip(g, "no numeric rows."); return
    decisions = pf["overall_decision"].fillna("UNKNOWN").unique().tolist()
    fig, ax = plt.subplots(figsize=(9, 6))
    for dec in decisions:
        sub = pf[pf["overall_decision"] == dec]
        ax.scatter(sub["total_expressions"], sub["patched_count"],
                   label=dec, alpha=0.65,
                   color=DECISION_COLORS.get(dec, "#7f8c8d"),
                   edgecolors="white", linewidths=0.5, s=50)
    ax.set_xlabel("Total Expressions in File", fontsize=11)
    ax.set_ylabel("Patched Count", fontsize=11)
    ax.set_title("File Complexity vs. Patch Outcome\n(per workflow file)",
                 fontsize=13, fontweight="bold")
    ax.legend(title="Decision", bbox_to_anchor=(1.01, 1), loc="upper left")
    ax.xaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    ax.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    _save(fig, out_dir / g)


# ---------------------------------------------------------------------------
# Graph 08 – Boolean feature frequency
# ---------------------------------------------------------------------------

def plot_boolean_features(df: pd.DataFrame, out_dir: Path) -> None:
    g = "08_boolean_feature_frequency.png"
    existing = [c for c in BOOL_FEATURE_COLS if c in df.columns]
    if not existing:
        _skip(g, "no boolean feature columns found."); return
    records = []
    for col in existing:
        coerced    = _coerce_bool(df[col])
        total      = int(coerced.notna().sum())
        true_count = int(coerced.sum(skipna=True))
        pct        = 100.0 * true_count / total if total > 0 else 0.0
        records.append({"feature": col, "true_count": true_count,
                         "total_count": total, "true_percentage": round(pct, 2)})
    feat_df = pd.DataFrame(records).sort_values("true_percentage", ascending=False)
    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.bar(feat_df["feature"], feat_df["true_percentage"],
                  color=sns.color_palette("coolwarm", len(feat_df)), edgecolor="white")
    for bar, pct, cnt in zip(bars, feat_df["true_percentage"], feat_df["true_count"]):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                f"{pct:.1f}%\n(n={int(cnt)})", ha="center", va="bottom", fontsize=9)
    ax.set_ylim(0, min(110, feat_df["true_percentage"].max() + 15))
    ax.set_xlabel("Feature", fontsize=11)
    ax.set_ylabel("% of Files where Feature = True", fontsize=11)
    ax.set_title("Boolean Feature Prevalence\n(% of confirmed workflow files)",
                 fontsize=13, fontweight="bold")
    ax.set_xticks(range(len(feat_df)))
    ax.set_xticklabels(feat_df["feature"], rotation=20, ha="right", fontsize=9)
    _save(fig, out_dir / g)


# ---------------------------------------------------------------------------
# Graph 09 – Latency distribution violin
# ---------------------------------------------------------------------------

def plot_latency_distribution(df: pd.DataFrame, out_dir: Path) -> None:
    g = "09_latency_distribution.png"
    if _need(df, "total_latency_ms", g): return
    pf = df.copy()
    pf["total_latency_ms"] = _coerce_numeric(pf["total_latency_ms"])
    pf = pf.dropna(subset=["total_latency_ms"])
    if pf.empty:
        _skip(g, "no numeric values."); return
    keys = [k for k in EXPR_ORDER if k in pf["expression_key"].unique()]
    pf   = pf[pf["expression_key"].isin(keys)].copy()
    pf["expression_key"] = pd.Categorical(pf["expression_key"],
                                          categories=keys, ordered=True)
    fig, ax = plt.subplots(figsize=(max(10, len(keys) * 1.3), 6))
    sns.violinplot(data=pf, x="expression_key", y="total_latency_ms",
                   palette="muted", inner="box", ax=ax, order=keys)
    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels(keys, rotation=30, ha="right", fontsize=9)
    ax.set_xlabel("Expression Key", fontsize=11)
    ax.set_ylabel("Total Latency (ms)", fontsize=11)
    ax.set_title("Pipeline Latency Distribution per Expression Context",
                 fontsize=13, fontweight="bold")
    _save(fig, out_dir / g)


# ---------------------------------------------------------------------------
# Graph 10 – Stage8 (conditional)
# ---------------------------------------------------------------------------

def plot_stage8_if_available(df: pd.DataFrame, out_dir: Path) -> None:
    g = "10_stage8_breakdown.png"
    if "stage8_decision" not in df.columns:
        print("  [INFO] Skipping Stage8 graph: column stage8_decision not found.")
        return
    SKIP_VALS = {"not_run", "none", "nan", ""}
    mask = df["stage8_decision"].dropna().apply(
        lambda v: str(v).strip().lower() not in SKIP_VALS
    )
    if not mask.any():
        print("  [INFO] Skipping Stage8 graph: all runs used --no-verify (stage8_decision=NOT_RUN).")
        return
    counts = df.loc[mask[mask].index, "stage8_decision"].value_counts()
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.bar(counts.index, counts.values,
           color=sns.color_palette("Set2", len(counts)), edgecolor="white")
    ax.set_xlabel("Stage8 Decision", fontsize=11)
    ax.set_ylabel("Count", fontsize=11)
    ax.set_title("Stage 8 (Verify) Decision Breakdown",
                 fontsize=13, fontweight="bold")
    ax.yaxis.set_major_locator(mticker.MaxNLocator(integer=True))
    _save(fig, out_dir / g)


# ---------------------------------------------------------------------------
# Summary tables
# ---------------------------------------------------------------------------

def write_summary_tables(df_all: pd.DataFrame, df_unique: pd.DataFrame,
                          out_dir: Path) -> None:
    print("\n" + "=" * 70)
    print("  WRITING SUMMARY TABLES")
    print("=" * 70)

    # summary_decision_counts.csv
    if "overall_decision" in df_all.columns:
        dc    = df_all["overall_decision"].fillna("UNKNOWN").value_counts()
        total = dc.sum()
        dec_df = pd.DataFrame({
            "overall_decision": dc.index,
            "count":            dc.values,
            "percentage":       (dc.values / total * 100).round(2),
        })
        p = out_dir / "summary_decision_counts.csv"
        dec_df.to_csv(p, index=False)
        print(f"  Saved: {p.name}")
        print("\n  Decision Counts:")
        for _, row in dec_df.iterrows():
            print(f"    {row['overall_decision']:<15} {int(row['count']):>5}  ({row['percentage']:.1f}%)")
    else:
        print("  [WARNING] overall_decision missing - skipping decision summary.")

    # summary_per_expression.csv
    rows = []
    for key in EXPR_ORDER:
        sub = df_all[df_all["expression_key"] == key]
        if sub.empty: continue
        n = len(sub)
        if "overall_decision" in sub.columns:
            vc    = sub["overall_decision"].value_counts()
            rem   = int(vc.get("REMEDIATE", 0))
            bail  = int(vc.get("BAIL",      0))
            skip  = int(vc.get("SKIP",      0))
            err   = int(vc.get("ERROR",     0))
            other = n - rem - bail - skip - err
            rate  = round(100.0 * rem / n, 2) if n else 0.0
        else:
            rem = bail = skip = err = other = 0; rate = 0.0
        rows.append({
            "expression_key":           key,
            "expected_expression":      EXPECTED_EXPRESSIONS.get(key, ""),
            "rows":                     n,
            "remediate_count":          rem,
            "bail_count":               bail,
            "skip_count":               skip,
            "error_count":              err,
            "other_count":              other,
            "remediation_rate_percent": rate,
        })
    per_df = pd.DataFrame(rows)
    p = out_dir / "summary_per_expression.csv"
    per_df.to_csv(p, index=False)
    print(f"  Saved: {p.name}")
    print("\n  Per-Expression Summary:")
    hdr = f"  {'Key':<25} {'Rows':>5} {'Remediate':>10} {'Bail':>6} {'Rate%':>7}"
    print(hdr)
    print("  " + "-" * 57)
    for _, row in per_df.iterrows():
        print(f"  {row['expression_key']:<25} {int(row['rows']):>5} "
              f"{int(row['remediate_count']):>10} {int(row['bail_count']):>6} "
              f"{row['remediation_rate_percent']:>7.1f}%")

    # summary_bailout_codes.csv
    if "bailout_codes" in df_all.columns:
        IGNORE = {"", "nan", "none", "not_applicable", "null", "not_run"}
        codes: list = []
        for raw in df_all["bailout_codes"].dropna():
            for c in str(raw).split(";"):
                c = c.strip()
                if c.lower() not in IGNORE and c:
                    codes.append(c)
        if codes:
            cs = pd.Series(codes).value_counts().reset_index()
            cs.columns = pd.Index(["bailout_code", "count"])
            p = out_dir / "summary_bailout_codes.csv"
            cs.to_csv(p, index=False)
            print(f"  Saved: {p.name}")
            print("\n  Top 10 Bailout Codes:")
            for _, row in cs.head(10).iterrows():
                print(f"    {row['bailout_code']:<35} {int(row['count']):>5}")
        else:
            print("  [INFO] No valid bailout codes to summarize.")
    else:
        print("  [WARNING] bailout_codes column missing.")

    # summary_boolean_features.csv
    existing = [c for c in BOOL_FEATURE_COLS if c in df_all.columns]
    if existing:
        bool_rows = []
        for col in existing:
            coerced    = _coerce_bool(df_all[col])
            total      = int(coerced.notna().sum())
            true_count = int(coerced.sum(skipna=True))
            pct        = round(100.0 * true_count / total, 2) if total else 0.0
            bool_rows.append({"feature": col, "true_count": true_count,
                               "total_count": total, "true_percentage": pct})
        bool_df = pd.DataFrame(bool_rows)
        p = out_dir / "summary_boolean_features.csv"
        bool_df.to_csv(p, index=False)
        print(f"  Saved: {p.name}")
        print("\n  Boolean Feature Percentages:")
        for _, row in bool_df.iterrows():
            print(f"    {row['feature']:<30} {row['true_percentage']:>6.1f}%  "
                  f"(n={row['true_count']}/{row['total_count']})")
    else:
        print("  [WARNING] No boolean feature columns found.")

    # summary_latency.csv
    if "total_latency_ms" in df_all.columns:
        lat = _coerce_numeric(df_all["total_latency_ms"]).dropna()
        if not lat.empty:
            lat_rows = [
                {"metric": "count",     "value": len(lat)},
                {"metric": "mean_ms",   "value": round(lat.mean(),          3)},
                {"metric": "median_ms", "value": round(lat.median(),        3)},
                {"metric": "min_ms",    "value": round(lat.min(),           3)},
                {"metric": "max_ms",    "value": round(lat.max(),           3)},
                {"metric": "std_ms",    "value": round(lat.std(),           3)},
                {"metric": "p95_ms",    "value": round(lat.quantile(0.95),  3)},
            ]
            lat_df = pd.DataFrame(lat_rows)
            p = out_dir / "summary_latency.csv"
            lat_df.to_csv(p, index=False)
            print(f"  Saved: {p.name}")
            print("\n  Latency Summary (total_latency_ms):")
            for _, row in lat_df.iterrows():
                print(f"    {row['metric']:<12} {row['value']}")
        else:
            print("  [INFO] total_latency_ms has no numeric values.")
    else:
        print("  [WARNING] total_latency_ms column missing.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    warnings.filterwarnings("ignore", category=FutureWarning)
    args      = parse_args()
    batch_dir = Path(args.batch_dir)
    out_dir   = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 70)
    print("  CST AUTO-REMEDIATOR - BATCH ANALYTICS")
    print("=" * 70)
    print(f"  Batch dir : {batch_dir}")
    print(f"  Output dir: {out_dir}")
    print(f"  Strict    : {args.strict}")

    df_all_raw = load_inputs(batch_dir, args.strict)
    verify_inputs(df_all_raw)

    print("\n" + "=" * 70)
    print("  DEDUPLICATION")
    print("=" * 70)
    df_unique = deduplicate(df_all_raw)

    print("\n" + "=" * 70)
    print("  SAVING COMBINED CSVs")
    print("=" * 70)
    save_combined_csvs(df_all_raw, df_unique, out_dir)

    print("\n" + "=" * 70)
    print("  GENERATING GRAPHS")
    print("=" * 70)
    plot_overall_decision(df_all_raw, out_dir)
    plot_per_expression_decision(df_all_raw, out_dir)
    plot_bailout_codes(df_all_raw, out_dir)
    plot_classification_breakdown(df_all_raw, out_dir)
    plot_total_expressions_distribution(df_all_raw, out_dir)
    plot_file_count_per_expression(df_all_raw, out_dir)
    plot_complexity_vs_patch(df_all_raw, out_dir)
    plot_boolean_features(df_all_raw, out_dir)
    plot_latency_distribution(df_all_raw, out_dir)
    plot_stage8_if_available(df_all_raw, out_dir)

    write_summary_tables(df_all_raw, df_unique, out_dir)

    print("\n" + "=" * 70)
    print("  DONE")
    print("=" * 70)
    print(f"  Total rows (all files)   : {len(df_all_raw):,}")
    print(f"  Unique files (deduped)   : {len(df_unique):,}")
    print(f"  Graphs + CSVs saved to   : {out_dir}")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()
