"""Optional: draw the two charts shown in the README from the pipeline's outputs.

    pip install matplotlib
    python src/make_readme_charts.py   ->  docs/images/*.png
"""
from __future__ import annotations

import sqlite3

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import DB_PATH, OUTPUT_DIR, ROOT

IMG = ROOT / "docs" / "images"
SURFACE, INK, INK2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
BLUE, ORANGE = "#2a78d6", "#eb6834"

plt.rcParams.update({
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.family": "sans-serif", "font.size": 11, "text.color": INK,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False,
})


def benford_chart(conn):
    digits = pd.read_sql("""
        SELECT d.digit, d.observed_count, d.expected_share,
               CASE WHEN EXISTS (SELECT 1 FROM anomaly_truth t WHERE t.company_num = d.company_num
                                 AND t.anomaly_type = 'fabricated_invoices') THEN 'fabricated' ELSE 'honest' END AS grp
        FROM v_benford_digits d""", conn)
    obs = digits.groupby(["grp", "digit"]).observed_count.sum()
    share = obs / obs.groupby(level=0).transform("sum")
    expected = digits.groupby("digit").expected_share.first()
    n_fab = conn.execute("SELECT COUNT(DISTINCT company_num) FROM anomaly_truth "
                         "WHERE anomaly_type='fabricated_invoices'").fetchone()[0]

    fig, ax = plt.subplots(figsize=(8, 4.4), dpi=160)
    x = np.arange(1, 10)
    ax.plot(x, expected.values, color="#c9c7c1", lw=9, solid_capstyle="round", label="Benford's Law (expected)", zorder=2)
    ax.plot(x, share["honest"].values, color=BLUE, lw=2, marker="o", ms=7, mec=SURFACE, mew=2,
            label="Honest companies", zorder=3)
    ax.plot(x, share["fabricated"].values, color=ORANGE, lw=2, marker="o", ms=7, mec=SURFACE, mew=2,
            label=f"Invented invoices ({n_fab} companies)", zorder=3)
    ax.annotate("Honest", (1, share["honest"][1]), xytext=(10, 4), textcoords="offset points", color=INK, fontsize=10)
    ax.annotate("Invented", (9, share["fabricated"][9]), xytext=(-12, 0), textcoords="offset points",
                color=INK, fontsize=10, ha="right", va="center")
    ax.set_xticks(x)
    ax.set_xlabel("Leading digit of invoice amount")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, decimals=0))
    ax.set_ylim(0, 0.34)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper right", fontsize=10)
    ax.set_title("Share of purchase invoices by leading digit", loc="left", fontsize=13, fontweight="bold", pad=12)
    fig.text(0.01, 0.01, "Synthetic data: 200 invoices per company.", fontsize=8.5, color=INK2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(IMG / "benford_honest_vs_invented.png")
    plt.close(fig)


def queue_chart():
    df = pd.read_csv(OUTPUT_DIR / "company_risk_scores.csv")
    y = df.is_anomalous.to_numpy()
    total = int(y.sum())
    k = 50
    rule = df.rule_risk_score.to_numpy()
    prob = df.model_risk_probability.to_numpy()
    rows = [("Rule-based score", rule), ("Random forest", prob), ("Combined (used for the queue)", 0.5 * rule / 100 + 0.5 * prob)]
    caught = [int(y[np.argsort(-s, kind="stable")[:k]].sum()) for _, s in rows]

    fig, ax = plt.subplots(figsize=(8, 2.9), dpi=160)
    labels = [r[0] for r in rows]
    colors = [BLUE] * len(rows)
    bars = ax.barh(labels, caught, color=colors, height=0.55, zorder=3)
    for b, c in zip(bars, caught):
        ax.text(b.get_width() + 0.6, b.get_y() + b.get_height() / 2, f"{c} of {total}", va="center", color=INK, fontsize=10)
    ax.invert_yaxis()
    ax.set_xlim(0, total + 8)
    ax.set_xticks(range(0, total + 1, 10))
    ax.set_xlabel(f"Companies with a planted problem among the top {k} ranked")
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(axis="y", length=0, labelcolor=INK)
    ax.set_title(f"Problems caught in a {k}-company case queue", loc="left", fontsize=13, fontweight="bold", pad=12)
    fig.tight_layout()
    fig.savefig(IMG / "case_queue_top50.png")
    plt.close(fig)


def main():
    IMG.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    benford_chart(conn)
    conn.close()
    queue_chart()
    print(f"charts -> {IMG}")


if __name__ == "__main__":
    main()
