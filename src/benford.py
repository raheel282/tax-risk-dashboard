"""Benford's Law first-digit test.

In naturally occurring financial data (invoices, expense lines, transaction
amounts that span several orders of magnitude) the leading digit d appears with
probability log10(1 + 1/d): about 30% of amounts start with 1, under 5% with 9.
People inventing numbers spread the leading digits far more evenly and favour
amounts just under approval limits, so a ledger that departs strongly from
Benford is worth a closer look. It is a screening test, not proof of anything:
small samples, price lists, fixed fees and capped amounts can all fail it honestly.

Two statistics per company:
    chi-square (8 d.f.) and its p-value: how surprising the deviation is given the sample size
    MAD (mean absolute deviation): how big the deviation is, regardless of sample size.
        Nigrini's MAD cut-offs (0.006 / 0.012 / 0.015 for first digits) assume
        thousands of records; with ~200 invoices per company honest ledgers
        routinely sit around 0.015-0.02, so we classify on the p-value and report MAD.
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd
from scipy.stats import chi2

BENFORD = np.log10(1 + 1 / np.arange(1, 10))
STRONG_P = 0.001
WEAK_P = 0.05


def benford_stats(observed_counts: np.ndarray) -> tuple[int, float, float, float]:
    n = int(observed_counts.sum())
    expected = BENFORD * n
    chi_sq = float(((observed_counts - expected) ** 2 / expected).sum())
    p = float(chi2.sf(chi_sq, df=8))
    mad = float(np.abs(observed_counts / n - BENFORD).mean())
    return n, chi_sq, p, mad


def conformity(p: float) -> str:
    if p < STRONG_P:
        return "Strong deviation"
    if p < WEAK_P:
        return "Weak deviation"
    return "Conforms"


def run(conn: sqlite3.Connection) -> pd.DataFrame:
    digits = pd.read_sql("SELECT company_num, digit, observed_count FROM v_benford_digits", conn)
    wide = digits.pivot(index="company_num", columns="digit", values="observed_count").fillna(0)
    rows = []
    for company_num, counts in wide.iterrows():
        n, chi_sq, p, mad = benford_stats(counts.to_numpy())
        rows.append((int(company_num), n, chi_sq, p, mad, conformity(p)))
    result = pd.DataFrame(rows, columns=["company_num", "n_invoices", "chi_square", "p_value", "mad", "conformity"])
    conn.execute("DELETE FROM benford_result")
    conn.executemany("INSERT INTO benford_result VALUES (?, ?, ?, ?, ?, ?)", result.itertuples(index=False))
    conn.commit()
    return result
