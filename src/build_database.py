"""Step 2: load the raw CSVs into SQLite, create the risk-indicator views and
run the Benford test.

    python src/build_database.py
"""
from __future__ import annotations

import sqlite3

import pandas as pd

import benford
from config import AS_OF_DATE, DB_PATH, RAW_DIR, SQL_DIR


def clean_companies(df: pd.DataFrame) -> pd.DataFrame:
    df = df.drop_duplicates("company_num").dropna(subset=["company_num", "sector_code"])
    df["company_name"] = df["company_name"].str.strip().str.replace(r"\s+", " ", regex=True)
    df["company_reg_date"] = pd.to_datetime(df["company_reg_date"]).dt.strftime("%Y-%m-%d")
    return df


def clean_filings(df: pd.DataFrame, valid_companies: set) -> pd.DataFrame:
    df = df[df["company_num"].isin(valid_companies)].drop_duplicates(["company_num", "tax_year"])
    for col in ("turnover", "vat_declared", "ct_paid"):
        df[col] = pd.to_numeric(df[col], errors="coerce").clip(lower=0)
    df = df.dropna(subset=["turnover", "vat_declared", "ct_paid"])
    for col in ("due_date", "filed_date"):
        df[col] = pd.to_datetime(df[col]).dt.strftime("%Y-%m-%d")
    return df


def main():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    conn.executescript((SQL_DIR / "schema.sql").read_text())
    conn.execute("INSERT INTO run_parameter VALUES ('as_of_date', ?)", (AS_OF_DATE.isoformat(),))

    sectors = pd.read_csv(RAW_DIR / "sector_reference.csv")
    companies = clean_companies(pd.read_csv(RAW_DIR / "cro_companies.csv"))
    filings = clean_filings(pd.read_csv(RAW_DIR / "filings.csv"), set(companies.company_num))
    invoices = pd.read_csv(RAW_DIR / "purchase_invoices.csv")
    truth = pd.read_csv(RAW_DIR / "anomaly_truth.csv")

    sectors.to_sql("sector", conn, if_exists="append", index=False)
    companies.to_sql("company", conn, if_exists="append", index=False)
    filings.to_sql("filing", conn, if_exists="append", index=False)
    invoices.to_sql("purchase_invoice", conn, if_exists="append", index=False)
    truth.to_sql("anomaly_truth", conn, if_exists="append", index=False)
    conn.commit()

    conn.executescript((SQL_DIR / "risk_indicators.sql").read_text())
    result = benford.run(conn)

    print(f"database: {DB_PATH}")
    for t in ("company", "filing", "purchase_invoice", "anomaly_truth", "benford_result"):
        print(f"  {t:<18}{conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>8,}")
    print("Benford:", result.conformity.value_counts().to_dict())
    bands = conn.execute("SELECT rule_risk_band, COUNT(*) FROM v_company_risk_indicators GROUP BY 1").fetchall()
    print("Rule-based risk bands:", dict(bands))
    conn.close()


if __name__ == "__main__":
    main()
