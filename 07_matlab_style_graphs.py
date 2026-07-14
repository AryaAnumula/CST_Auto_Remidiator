r"""
07_matlab_style_graphs.py
=========================
MATLAB-style advanced graph stage for the CST Auto-Remediator 10-expression dataset.

Reads the combined analytics CSVs produced by the graph stage and emits a set of
advanced technical figures (stacked bars, heatmaps, Pareto, radar, 3D bar, 3D
scatter, bubble, boxplot, correlation, treemap-style, Sankey-style) plus the
transformed data behind each figure.

No MATLAB required — pure matplotlib/seaborn.

Usage:
    python 07_matlab_style_graphs.py
    python 07_matlab_style_graphs.py \
        --input-dir "D:\Cybersec\internship\batch_results\graphs_10expr" \
        --out-dir   "D:\Cybersec\internship\batch_results\matlab_style_graphs_10expr" \
        --strict --format png --dpi 300
"""

from __future__ import annotations

import argparse
import sys
import warnings
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # headless-safe
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401  (registers 3d projection)

try:
    import squarify  # optional
    HAS_SQUARIFY = True
except ImportError:
    HAS_SQUARIFY = False

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EXPR_ORDER = [
    "pr_title", "pr_body", "issue_title", "issue_body", "head_ref",
    "base_ref", "event_inputs", "head_commit_message", "pr_head_ref", "review_body",
]

DECISION_ORDER = ["REMEDIATE", "BAIL", "SKIP", "UNKNOWN/ERROR"]
DECISION_COLORS = {
    "REMEDIATE": "#2ca02c",     # green
    "BAIL": "#d62728",          # red
    "SKIP": "#ff7f0e",          # orange
    "UNKNOWN/ERROR": "#7f7f7f",  # gray
}

NUMERIC_CANDIDATES = [
    "total_expressions", "trusted_count", "untrusted_count", "ambiguous_count",
    "patched_count", "skipped_count", "bailed_count", "file_size_bytes",
    "pipeline_latency_ms", "total_latency_ms", "steps_affected", "jobs_affected",
]
BOOL_FEATURES = [
    "has_eval_sink", "has_subshell", "has_heredoc",
    "has_block_scalar", "has_already_remediated",
]

DEFAULT_INPUT = r"D:\Cybersec\internship\batch_results\graphs_10expr"
DEFAULT_OUT = r"D:\Cybersec\internship\batch_results\matlab_style_graphs_10expr"
AUDIT_CSV = r"D:\Cybersec\internship\batch_results\high_level_audit_10expr\combined_all_rows_high_level_audit.csv"
STAGE2_CSV = r"D:\Cybersec\internship\batch_results\workflow_scope_stage2_10expr\combined_all_rows_with_workflow_scope_stage2.csv"

sns.set_theme(style="whitegrid")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="MATLAB-style advanced graphs for CST Auto-Remediator.")
    p.add_argument("--input-dir", default=DEFAULT_INPUT)
    p.add_argument("--out-dir", default=DEFAULT_OUT)
    p.add_argument("--strict", action="store_true", help="Fail if required input CSVs are missing.")
    p.add_argument("--format", default="png", choices=["png", "svg", "pdf"])
    p.add_argument("--dpi", type=int, default=300)
    return p.parse_args()


def norm_decision(s: pd.Series) -> pd.Series:
    """Map raw overall_decision into the 4 canonical buckets."""
    up = s.astype(str).str.upper().str.strip()
    return up.where(up.isin(["REMEDIATE", "BAIL", "SKIP"]), "UNKNOWN/ERROR")


def coerce_numeric(df: pd.DataFrame, cols: list[str]) -> list[str]:
    present = []
    for c in cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
            if df[c].notna().any():
                present.append(c)
    return present


def coerce_bool(series: pd.Series) -> pd.Series:
    truthy = {"true", "1", "yes", "t"}
    return series.astype(str).str.strip().str.lower().isin(truthy)


def parse_bailout_codes(series: pd.Series) -> Counter:
    c: Counter = Counter()
    for val in series.dropna():
        for code in str(val).split(";"):
            code = code.strip()
            if code:
                c[code] += 1
    return c


def save_fig(fig, out_dir: Path, name: str, fmt: str, dpi: int) -> None:
    path = out_dir / f"{name}.{fmt}"
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    plt.close(fig)
    print(f"  [saved] {path.name}")


def write_data_csv(df: pd.DataFrame, out_dir: Path, name: str) -> None:
    path = out_dir / f"{name}.csv"
    df.to_csv(path, index=True)
    print(f"  [data]  {path.name}")


def load_inputs(input_dir: Path, strict: bool) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    all_rows_p = input_dir / "combined_all_rows.csv"
    unique_p = input_dir / "combined_unique_files.csv"
    if not all_rows_p.exists():
        msg = f"Required input missing: {all_rows_p}"
        if strict:
            sys.exit(f"[FATAL] {msg}")
        sys.exit(f"[FATAL] {msg} (combined_all_rows.csv is mandatory)")
    df = pd.read_csv(all_rows_p, low_memory=False)
    df["decision"] = norm_decision(df["overall_decision"])
    unique = pd.read_csv(unique_p, low_memory=False) if unique_p.exists() else None
    if unique is not None:
        unique["decision"] = norm_decision(unique["overall_decision"])
    elif strict:
        print(f"[WARN] {unique_p} missing; using all-rows for unique-file metrics.")
    return df, unique


def load_optional_csv(path_str: str) -> pd.DataFrame | None:
    p = Path(path_str)
    if p.exists():
        try:
            return pd.read_csv(p, low_memory=False)
        except Exception as e:  # noqa: BLE001
            print(f"[WARN] could not read {p}: {e}")
    return None


def expr_cat(df: pd.DataFrame) -> pd.DataFrame:
    """Return df with expression_key ordered categorically to the canonical order."""
    keys = [k for k in EXPR_ORDER if k in set(df["expression_key"].dropna())]
    df = df[df["expression_key"].isin(keys)].copy()
    df["expression_key"] = pd.Categorical(df["expression_key"], categories=keys, ordered=True)
    return df


# ---------------------------------------------------------------------------
# Derived tables
# ---------------------------------------------------------------------------

def decision_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """expression_key x decision counts, ordered."""
    m = (df.groupby(["expression_key", "decision"], observed=True)
           .size().unstack(fill_value=0))
    m = m.reindex(index=[k for k in EXPR_ORDER if k in m.index])
    for d in DECISION_ORDER:
        if d not in m.columns:
            m[d] = 0
    return m[DECISION_ORDER]


def rate_table(df: pd.DataFrame) -> pd.DataFrame:
    m = decision_matrix(df)
    total = m.sum(axis=1).replace(0, np.nan)
    out = pd.DataFrame({
        "remediation_rate_percent": m["REMEDIATE"] / total * 100,
        "bail_rate_percent": m["BAIL"] / total * 100,
        "skip_rate_percent": m["SKIP"] / total * 100,
        "unknown_error_percent": m["UNKNOWN/ERROR"] / total * 100,
    }).round(2)
    return out


# ---------------------------------------------------------------------------
# Plots
# ---------------------------------------------------------------------------

def plot_decision_percentage_stacked_bar(u, out, fmt, dpi):
    m = decision_matrix(u)
    pct = m.div(m.sum(axis=1).replace(0, np.nan), axis=0) * 100
    fig, ax = plt.subplots(figsize=(12, 6))
    bottom = np.zeros(len(pct))
    for d in DECISION_ORDER:
        ax.bar(pct.index, pct[d], bottom=bottom, label=d, color=DECISION_COLORS[d])
        bottom += pct[d].values
    ax.set_ylabel("Percentage of confirmed files (%)")
    ax.set_xlabel("Expression context")
    ax.set_title("Decision distribution per expression context (100% stacked)")
    ax.set_ylim(0, 100)
    ax.legend(title="Decision", bbox_to_anchor=(1.01, 1), loc="upper left")
    plt.setp(ax.get_xticklabels(), rotation=40, ha="right")
    fig.tight_layout()
    save_fig(fig, out, "21_decision_percentage_stacked_bar", fmt, dpi)
    write_data_csv(pct.round(2), out, "21_decision_percentage_stacked_bar_data")


def plot_remediation_rate_heatmap(u, out, fmt, dpi):
    rt = rate_table(u)
    fig, ax = plt.subplots(figsize=(9, 7))
    sns.heatmap(rt, annot=True, fmt=".1f", cmap="RdYlGn",
                cbar_kws={"label": "Percent (%)"}, ax=ax, vmin=0, vmax=100)
    ax.set_title("Decision rate (%) by expression context")
    ax.set_ylabel("Expression context")
    ax.set_xlabel("")
    fig.tight_layout()
    save_fig(fig, out, "22_remediation_rate_heatmap", fmt, dpi)
    write_data_csv(rt, out, "22_remediation_rate_heatmap_data")


def plot_bailout_code_by_expression_heatmap(df, out, fmt, dpi):
    if "bailout_codes" not in df.columns:
        print("  [skip] 23: bailout_codes column missing")
        return
    overall = parse_bailout_codes(df["bailout_codes"])
    if not overall:
        print("  [skip] 23: no bailout codes present")
        return
    top = [c for c, _ in overall.most_common(max(8, 8))]
    rows = {}
    for key in [k for k in EXPR_ORDER if k in set(df["expression_key"])]:
        cnt = parse_bailout_codes(df[df["expression_key"] == key]["bailout_codes"])
        rows[key] = {code: cnt.get(code, 0) for code in top}
    mat = pd.DataFrame(rows).T.reindex([k for k in EXPR_ORDER if k in rows])
    fig, ax = plt.subplots(figsize=(max(10, len(top) * 1.2), 7))
    sns.heatmap(mat, annot=True, fmt="d", cmap="viridis",
                cbar_kws={"label": "Count"}, ax=ax)
    ax.set_title(f"Top {len(top)} bailout codes by expression context")
    ax.set_ylabel("Expression context")
    ax.set_xlabel("Bailout code")
    plt.setp(ax.get_xticklabels(), rotation=40, ha="right")
    fig.tight_layout()
    save_fig(fig, out, "23_bailout_code_by_expression_heatmap", fmt, dpi)
    write_data_csv(mat, out, "23_bailout_code_by_expression_heatmap_data")


def plot_bailout_pareto_chart(df, audit, out, fmt, dpi):
    if audit is not None and "refined_bailout_codes" in audit.columns:
        codes = parse_bailout_codes(audit["refined_bailout_codes"])
        src = "refined_bailout_codes (high-level audit)"
    elif "bailout_codes" in df.columns:
        codes = parse_bailout_codes(df["bailout_codes"])
        src = "bailout_codes"
    else:
        print("  [skip] 24: no bailout code source available")
        return
    if not codes:
        print("  [skip] 24: no bailout codes present")
        return
    ser = pd.Series(dict(codes.most_common())).sort_values(ascending=False)
    cum = ser.cumsum() / ser.sum() * 100
    fig, ax1 = plt.subplots(figsize=(12, 6))
    ax1.bar(range(len(ser)), ser.values, color="#4c72b0")
    ax1.set_xticks(range(len(ser)))
    ax1.set_xticklabels(ser.index, rotation=45, ha="right")
    ax1.set_ylabel("Count", color="#4c72b0")
    ax1.set_xlabel("Bailout code")
    ax2 = ax1.twinx()
    ax2.plot(range(len(ser)), cum.values, color="#d62728", marker="o")
    ax2.axhline(80, color="gray", ls="--", lw=1)
    ax2.set_ylabel("Cumulative %", color="#d62728")
    ax2.set_ylim(0, 105)
    ax1.set_title(f"Bailout code Pareto chart\nsource: {src}")
    fig.tight_layout()
    save_fig(fig, out, "24_bailout_pareto_chart", fmt, dpi)
    write_data_csv(pd.DataFrame({"count": ser, "cumulative_percent": cum.round(2)}),
                   out, "24_bailout_pareto_chart_data")


def plot_expression_radar_profile(u, df, out, fmt, dpi):
    m = decision_matrix(u)
    total = m.sum(axis=1).replace(0, np.nan)
    numcols = coerce_numeric(df.copy(), ["total_expressions", "total_latency_ms"])
    agg = df.groupby("expression_key", observed=True).agg(
        avg_total_expr=("total_expressions", lambda s: pd.to_numeric(s, errors="coerce").mean()),
        avg_latency=("total_latency_ms", lambda s: pd.to_numeric(s, errors="coerce").mean()),
    )
    prof = pd.DataFrame({
        "confirmed_files": m.sum(axis=1),
        "remediation_rate": m["REMEDIATE"] / total * 100,
        "bail_rate": m["BAIL"] / total * 100,
        "avg_total_expr": agg["avg_total_expr"],
        "avg_latency": agg["avg_latency"],
    }).dropna(how="all")
    top5 = prof.sort_values("confirmed_files", ascending=False).head(5)
    norm = (top5 - top5.min()) / (top5.max() - top5.min()).replace(0, np.nan)
    norm = norm.fillna(0.0)
    labels = list(norm.columns)
    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False).tolist()
    angles += angles[:1]
    fig, ax = plt.subplots(figsize=(9, 9), subplot_kw=dict(polar=True))
    cmap = plt.get_cmap("tab10")
    for i, (key, row) in enumerate(norm.iterrows()):
        vals = row.tolist() + row.tolist()[:1]
        ax.plot(angles, vals, label=key, color=cmap(i))
        ax.fill(angles, vals, alpha=0.08, color=cmap(i))
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels)
    ax.set_title("Normalized expression profile (top 5 by confirmed files)")
    ax.legend(bbox_to_anchor=(1.15, 1.1))
    fig.tight_layout()
    save_fig(fig, out, "25_expression_radar_profile", fmt, dpi)
    write_data_csv(top5.round(3), out, "25_expression_radar_profile_data")


def plot_3d_decision_count_bar(u, out, fmt, dpi):
    try:
        m = decision_matrix(u)
        fig = plt.figure(figsize=(13, 8))
        ax = fig.add_subplot(111, projection="3d")
        xs = np.arange(len(m.index))
        ys = np.arange(len(DECISION_ORDER))
        for yi, d in enumerate(DECISION_ORDER):
            ax.bar3d(xs, np.full(len(xs), yi), np.zeros(len(xs)),
                     0.6, 0.6, m[d].values, color=DECISION_COLORS[d], shade=True)
        ax.set_xticks(xs + 0.3)
        ax.set_xticklabels(m.index, rotation=45, ha="right", fontsize=8)
        ax.set_yticks(ys + 0.3)
        ax.set_yticklabels(DECISION_ORDER, fontsize=8)
        ax.set_zlabel("Count")
        ax.set_title("3D decision counts by expression context")
        ax.view_init(elev=25, azim=-60)
        fig.tight_layout()
        save_fig(fig, out, "26_3d_decision_count_bar", fmt, dpi)
        write_data_csv(m, out, "26_3d_decision_count_bar_data")
    except Exception as e:  # noqa: BLE001
        print(f"  [skip] 26: 3D bar failed: {e}")


def plot_3d_complexity_patch_latency_scatter(df, out, fmt, dpi):
    need = ["total_expressions", "patched_count", "total_latency_ms"]
    present = coerce_numeric(df, need)
    if set(need) - set(present):
        print(f"  [skip] 27: missing numeric cols {set(need) - set(present)}")
        return
    d = df.dropna(subset=need)
    data = d[need + ["decision"]].copy()
    write_data_csv(data.reset_index(drop=True), out, "27_3d_complexity_patch_latency_scatter_data")

    def _render(sub, tag, title):
        try:
            fig = plt.figure(figsize=(12, 9))
            ax = fig.add_subplot(111, projection="3d")
            for dec in DECISION_ORDER:
                s = sub[sub["decision"] == dec]
                if len(s):
                    ax.scatter(s["total_expressions"], s["patched_count"], s["total_latency_ms"],
                               c=DECISION_COLORS[dec], label=dec, alpha=0.5, s=14)
            ax.set_xlabel("total_expressions")
            ax.set_ylabel("patched_count")
            ax.set_zlabel("total_latency_ms")
            ax.set_title(title)
            ax.view_init(elev=22, azim=-55)
            ax.legend()
            fig.tight_layout()
            save_fig(fig, out, tag, fmt, dpi)
        except Exception as e:  # noqa: BLE001
            print(f"  [skip] 27 ({tag}): 3D scatter failed: {e}")

    _render(d, "27_3d_complexity_patch_latency_scatter",
            "3D complexity vs patch vs latency")
    p95 = d["total_latency_ms"].quantile(0.95)
    mx = d["total_latency_ms"].max()
    if mx > p95 * 3:
        clipped = d[d["total_latency_ms"] <= p95]
        _render(clipped, "27_3d_complexity_patch_latency_scatter_clipped_p95",
                f"3D complexity vs patch vs latency (clipped at p95={p95:.0f}ms)")


def plot_bubble_expression_performance(u, out, fmt, dpi):
    m = decision_matrix(u)
    total = m.sum(axis=1).replace(0, np.nan)
    prof = pd.DataFrame({
        "remediation_rate": (m["REMEDIATE"] / total * 100).round(2),
        "bail_rate": (m["BAIL"] / total * 100).round(2),
        "confirmed_files": m.sum(axis=1),
    }).dropna()
    fig, ax = plt.subplots(figsize=(11, 8))
    sizes = prof["confirmed_files"] / prof["confirmed_files"].max() * 2500 + 60
    ax.scatter(prof["remediation_rate"], prof["bail_rate"], s=sizes,
               alpha=0.55, c=range(len(prof)), cmap="tab10", edgecolors="k")
    for key, row in prof.iterrows():
        ax.annotate(key, (row["remediation_rate"], row["bail_rate"]),
                    fontsize=8, ha="center", va="center")
    ax.set_xlabel("Remediation rate (%)")
    ax.set_ylabel("Bail rate (%)")
    ax.set_title("Expression performance (bubble size = confirmed files)")
    fig.tight_layout()
    save_fig(fig, out, "28_bubble_expression_performance", fmt, dpi)
    write_data_csv(prof, out, "28_bubble_expression_performance_data")


def plot_latency_by_decision_boxplot(df, out, fmt, dpi):
    if "total_latency_ms" not in df.columns:
        print("  [skip] 29: total_latency_ms missing")
        return
    d = df.copy()
    d["total_latency_ms"] = pd.to_numeric(d["total_latency_ms"], errors="coerce")
    d = d.dropna(subset=["total_latency_ms"])
    d = d[d["total_latency_ms"] > 0]
    if d.empty:
        print("  [skip] 29: no positive latency values")
        return
    skew = d["total_latency_ms"].skew()
    log = abs(skew) > 2
    order = [x for x in DECISION_ORDER if x in set(d["decision"])]
    fig, ax = plt.subplots(figsize=(10, 6))
    sns.boxplot(data=d, x="decision", y="total_latency_ms", order=order,
                palette=DECISION_COLORS, ax=ax)
    if log:
        ax.set_yscale("log")
    ax.set_xlabel("Decision")
    ax.set_ylabel("total_latency_ms" + (" (log scale)" if log else ""))
    ax.set_title("Latency by decision" + (" (log y-scale)" if log else ""))
    fig.tight_layout()
    save_fig(fig, out, "29_latency_by_decision_boxplot", fmt, dpi)
    stats = d.groupby("decision", observed=True)["total_latency_ms"].describe()
    write_data_csv(stats, out, "29_latency_by_decision_boxplot_data")


def plot_numeric_correlation_heatmap(df, out, fmt, dpi):
    present = coerce_numeric(df, NUMERIC_CANDIDATES)
    if len(present) < 2:
        print("  [skip] 30: fewer than 2 numeric columns")
        return
    corr = df[present].corr()
    fig, ax = plt.subplots(figsize=(11, 9))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0,
                square=True, cbar_kws={"label": "Pearson r"}, ax=ax)
    ax.set_title("Numeric feature correlation")
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    fig.tight_layout()
    save_fig(fig, out, "30_numeric_correlation_heatmap", fmt, dpi)
    write_data_csv(corr.round(3), out, "30_numeric_correlation_heatmap_data")


def plot_boolean_feature_matrix_heatmap(df, out, fmt, dpi):
    feats = [c for c in BOOL_FEATURES if c in df.columns]
    if not feats:
        print("  [skip] 31: no boolean feature columns")
        return
    d = df.copy()
    for c in feats:
        d[c] = coerce_bool(d[c])
    mat = (d.groupby("expression_key", observed=True)[feats].mean() * 100)
    mat = mat.reindex([k for k in EXPR_ORDER if k in mat.index]).round(1)
    fig, ax = plt.subplots(figsize=(10, 7))
    sns.heatmap(mat, annot=True, fmt=".1f", cmap="magma",
                cbar_kws={"label": "% true"}, ax=ax)
    ax.set_title("Structural feature prevalence (% true) by expression")
    ax.set_ylabel("Expression context")
    ax.set_xlabel("Feature")
    plt.setp(ax.get_xticklabels(), rotation=40, ha="right")
    fig.tight_layout()
    save_fig(fig, out, "31_boolean_feature_matrix_heatmap", fmt, dpi)
    write_data_csv(mat, out, "31_boolean_feature_matrix_heatmap_data")


def plot_expression_dataset_share_treemap_style(u, out, fmt, dpi):
    counts = (u.groupby("expression_key", observed=True).size()
                .reindex([k for k in EXPR_ORDER if k in set(u["expression_key"])])
                .sort_values(ascending=False))
    share = (counts / counts.sum() * 100).round(2)
    fig, ax = plt.subplots(figsize=(12, 7))
    cmap = plt.get_cmap("tab20")
    colors = [cmap(i) for i in range(len(counts))]
    if HAS_SQUARIFY:
        squarify.plot(sizes=counts.values, ax=ax, color=colors,
                      label=[f"{k}\n{v} ({share[k]}%)" for k, v in counts.items()],
                      text_kwargs={"fontsize": 8})
        ax.axis("off")
        ax.set_title("Expression share of confirmed files (treemap)")
    else:
        ax.barh(range(len(counts)), counts.values, color=colors)
        ax.set_yticks(range(len(counts)))
        ax.set_yticklabels([f"{k} ({share[k]}%)" for k in counts.index])
        ax.invert_yaxis()
        ax.set_xlabel("Confirmed files")
        ax.set_title("Expression share of confirmed files (squarify unavailable — bar fallback)")
    fig.tight_layout()
    save_fig(fig, out, "32_expression_dataset_share_treemap_style", fmt, dpi)
    write_data_csv(pd.DataFrame({"confirmed_files": counts, "share_percent": share}),
                   out, "32_expression_dataset_share_data")


def plot_decision_sankey_style_flow(u, out, fmt, dpi):
    try:
        from matplotlib.sankey import Sankey
        m = decision_matrix(u)
        totals = m.sum(axis=0)
        total_in = totals.sum()
        if total_in == 0:
            print("  [skip] 33: no data for Sankey")
            return
        fig, ax = plt.subplots(figsize=(11, 7))
        flows = [1.0] + [-(totals[d] / total_in) for d in DECISION_ORDER]
        labels = [f"All files\n({int(total_in)})"] + \
                 [f"{d}\n({int(totals[d])})" for d in DECISION_ORDER]
        orient = [0] + [1, 0, -1, 0][:len(DECISION_ORDER)]
        sankey = Sankey(ax=ax, scale=1.0, offset=0.3, head_angle=120, unit=None)
        sankey.add(flows=flows, labels=labels, orientations=orient,
                   pathlengths=[0.4] * len(flows),
                   facecolor="#4c72b0")
        sankey.finish()
        ax.set_title("Decision flow (Sankey-style)")
        ax.axis("off")
        fig.tight_layout()
        save_fig(fig, out, "33_decision_sankey_style_flow", fmt, dpi)
    except Exception as e:  # noqa: BLE001
        print(f"  [skip] 33: Sankey-style flow failed ({e})")


def plot_cicd_scope_distribution_if_available(scope_df, scope_col, out, fmt, dpi):
    if scope_df is None or scope_col is None:
        print("  [skip] 34: no workflow scope data available")
        return
    counts = scope_df[scope_col].dropna().value_counts()
    if counts.empty:
        print("  [skip] 34: workflow scope column empty")
        return
    fig, ax = plt.subplots(figsize=(8, 8))
    colors = ["#2ca02c" if "CI" in str(k) and "Non" not in str(k) else "#7f7f7f"
              for k in counts.index]
    ax.pie(counts.values, labels=[f"{k}\n{v}" for k, v in counts.items()],
           colors=colors, autopct="%1.1f%%", startangle=90,
           wedgeprops=dict(width=0.4))
    ax.set_title(f"Workflow scope distribution ({scope_col})")
    fig.tight_layout()
    save_fig(fig, out, "34_cicd_scope_distribution_if_available", fmt, dpi)
    write_data_csv(counts.to_frame("count"), out, "34_cicd_scope_distribution_data")


def plot_remediation_by_cicd_scope_if_available(scope_df, scope_col, out, fmt, dpi):
    if scope_df is None or scope_col is None:
        print("  [skip] 35: no workflow scope data available")
        return
    d = scope_df.copy()
    d["decision"] = norm_decision(d["overall_decision"])
    grp = d.groupby([scope_col, "decision"], observed=True).size().unstack(fill_value=0)
    for col in DECISION_ORDER:
        if col not in grp.columns:
            grp[col] = 0
    total = grp[DECISION_ORDER].sum(axis=1).replace(0, np.nan)
    rates = pd.DataFrame({
        "remediation_rate": grp["REMEDIATE"] / total * 100,
        "bail_rate": grp["BAIL"] / total * 100,
    }).round(2).dropna()
    if rates.empty:
        print("  [skip] 35: no scope rate data")
        return
    x = np.arange(len(rates.index))
    w = 0.35
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.bar(x - w / 2, rates["remediation_rate"], w, label="Remediation rate", color="#2ca02c")
    ax.bar(x + w / 2, rates["bail_rate"], w, label="Bail rate", color="#d62728")
    ax.set_xticks(x)
    ax.set_xticklabels(rates.index)
    ax.set_ylabel("Rate (%)")
    ax.set_title(f"Remediation vs bail rate by workflow scope ({scope_col})")
    ax.legend()
    fig.tight_layout()
    save_fig(fig, out, "35_remediation_by_cicd_scope_if_available", fmt, dpi)
    write_data_csv(rates, out, "35_remediation_by_cicd_scope_data")


# ---------------------------------------------------------------------------
# Verification report
# ---------------------------------------------------------------------------

def verification_report(df, unique, input_dir, out_dir, audit, scope_df, scope_col):
    u = unique if unique is not None else df
    codes = parse_bailout_codes(df["bailout_codes"]) if "bailout_codes" in df.columns else Counter()
    print("=" * 70)
    print("VERIFICATION REPORT")
    print("=" * 70)
    print(f" 1. input directory        : {input_dir}")
    print(f" 2. output directory       : {out_dir}")
    print(f" 3. combined_all_rows.csv  : {'present' if df is not None else 'MISSING'}")
    print(f" 4. combined_unique_files  : {'present' if unique is not None else 'missing (fallback to all-rows)'}")
    print(f" 5. total rows             : {len(df)}")
    print(f" 6. unique rows            : {len(u)}")
    print(f" 7. expression keys found  : {sorted(set(df['expression_key'].dropna()))}")
    print(f" 8. decision values found  : {df['decision'].value_counts().to_dict()}")
    print(f" 9. distinct bailout codes : {len(codes)}")
    print(f"10. refined bailout audit  : {'present' if (audit is not None and 'refined_bailout_codes' in audit.columns) else 'absent'}")
    print(f"11. workflow scope data    : {'present (%s)' % scope_col if scope_col else 'absent'}")
    print(f"12. squarify available     : {HAS_SQUARIFY}")
    print("13. graphs to generate     : 21-32 core; 33 Sankey (best-effort);"
          f" 34/35 {'enabled' if scope_col else 'SKIPPED (no scope data)'}")
    print("=" * 70)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    args = parse_args()
    warnings.filterwarnings("ignore", category=FutureWarning)
    input_dir = Path(args.input_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    df, unique = load_inputs(input_dir, args.strict)
    df = expr_cat(df)
    u = expr_cat(unique) if unique is not None else df

    audit = load_optional_csv(AUDIT_CSV)

    # Resolve workflow-scope source + column
    scope_df, scope_col = None, None
    for src, col in [(audit, "workflow_scope"),
                     (load_optional_csv(STAGE2_CSV), "workflow_scope_stage2")]:
        if src is not None and col in src.columns and src[col].notna().any():
            scope_df, scope_col = src, col
            break

    verification_report(df, unique, input_dir, out_dir, audit, scope_df, scope_col)

    fmt, dpi = args.format, args.dpi
    print("\nGenerating graphs...")
    plot_decision_percentage_stacked_bar(u, out_dir, fmt, dpi)
    plot_remediation_rate_heatmap(u, out_dir, fmt, dpi)
    plot_bailout_code_by_expression_heatmap(df, out_dir, fmt, dpi)
    plot_bailout_pareto_chart(df, audit, out_dir, fmt, dpi)
    plot_expression_radar_profile(u, df, out_dir, fmt, dpi)
    plot_3d_decision_count_bar(u, out_dir, fmt, dpi)
    plot_3d_complexity_patch_latency_scatter(df, out_dir, fmt, dpi)
    plot_bubble_expression_performance(u, out_dir, fmt, dpi)
    plot_latency_by_decision_boxplot(df, out_dir, fmt, dpi)
    plot_numeric_correlation_heatmap(df, out_dir, fmt, dpi)
    plot_boolean_feature_matrix_heatmap(df, out_dir, fmt, dpi)
    plot_expression_dataset_share_treemap_style(u, out_dir, fmt, dpi)
    plot_decision_sankey_style_flow(u, out_dir, fmt, dpi)
    plot_cicd_scope_distribution_if_available(scope_df, scope_col, out_dir, fmt, dpi)
    plot_remediation_by_cicd_scope_if_available(scope_df, scope_col, out_dir, fmt, dpi)

    pngs = sorted(out_dir.glob(f"*.{fmt}"))
    csvs = sorted(out_dir.glob("*_data.csv"))
    print(f"\nDone. {len(pngs)} figures, {len(csvs)} data CSVs -> {out_dir}")


if __name__ == "__main__":
    main()
