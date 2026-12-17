"""Step 4: export the tables Power BI and the Excel template read.

Power BI reads the raw register and filings from data/raw (Power Query does the
merge and the row-level calculations), plus these SQL / Python outputs:

    output/powerbi/company_risk_scores.csv   one row per company: indicators, scores, reasons
    output/powerbi/benford_digits.csv        observed vs expected first-digit shares per company
    output/powerbi/sector_year_stats.csv     SQL sector medians (used to check the DAX measures)

    python src/export_powerbi.py
"""
from __future__ import annotations

import sqlite3

import pandas as pd

from config import DB_PATH, POWERBI_DIR

RISK_SQL = """
SELECT r.company_num, r.company_name, r.sector_code, r.sector_name, r.county,
       m.priority_rank, m.combined_risk_score, m.combined_risk_band,
       m.rule_risk_score, m.rule_risk_band, ROUND(m.model_risk_probability, 4) AS model_risk_probability,
       m.risk_reasons,
       r.latest_turnover, r.latest_vat_ratio, r.latest_sector_median_vat_ratio,
       r.vat_dev_latest, r.vat_dev_last2, r.vat_ratio_shift_vs_own_history,
       r.worst_turnover_vs_sector, r.worst_turnover_year, r.worst_ct_vs_sector,
       r.late_or_unfiled_count, r.seriously_late_count, r.not_filed_count, r.max_days_late,
       r.n_invoices, r.benford_chi_square, r.benford_p_value, r.benford_mad, r.benford_conformity,
       m.pts_vat, m.pts_turnover, m.pts_ct, m.pts_late, m.pts_benford
FROM v_company_risk_indicators r
JOIN model_score m USING (company_num)
ORDER BY m.priority_rank
"""


def main():
    POWERBI_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    outputs = {
        "company_risk_scores.csv": RISK_SQL,
        "benford_digits.csv": "SELECT * FROM v_benford_digits ORDER BY company_num, digit",
        "sector_year_stats.csv": "SELECT * FROM v_sector_year_stats ORDER BY sector_code, tax_year",
        "filing_vs_sector.csv": "SELECT * FROM v_filing_vs_sector ORDER BY company_num, tax_year",
    }
    for name, sql in outputs.items():
        df = pd.read_sql(sql, conn)
        df.to_csv(POWERBI_DIR / name, index=False)
        print(f"  {name:<26}{len(df):>7,} rows")
    conn.close()


if __name__ == "__main__":
    main()
