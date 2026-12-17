-- Schema for the corporate tax compliance risk database (SQLite).
-- All filing and invoice data is SYNTHETIC.

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS benford_result;
DROP TABLE IF EXISTS anomaly_truth;
DROP TABLE IF EXISTS purchase_invoice;
DROP TABLE IF EXISTS filing;
DROP TABLE IF EXISTS company;
DROP TABLE IF EXISTS sector;
DROP TABLE IF EXISTS run_parameter;

CREATE TABLE run_parameter (
    name  TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE sector (
    sector_code       TEXT PRIMARY KEY,
    sector_name       TEXT NOT NULL,
    nace_section      TEXT NOT NULL,
    typical_vat_ratio REAL,
    typical_margin    REAL
);

CREATE TABLE company (
    company_num      INTEGER PRIMARY KEY,
    company_name     TEXT NOT NULL,
    company_status   TEXT,
    company_reg_date TEXT,              -- ISO yyyy-mm-dd
    company_type     TEXT,
    nace_v2_code     TEXT,
    sector_code      TEXT NOT NULL REFERENCES sector (sector_code),
    county           TEXT,
    data_source      TEXT
);

CREATE TABLE filing (
    company_num  INTEGER NOT NULL REFERENCES company (company_num),
    tax_year     INTEGER NOT NULL,
    turnover     REAL NOT NULL,
    vat_declared REAL NOT NULL,          -- net VAT payable for the year
    ct_paid      REAL NOT NULL,          -- corporation tax paid for the year
    due_date     TEXT NOT NULL,
    filed_date   TEXT,                   -- NULL = return not yet filed
    PRIMARY KEY (company_num, tax_year)
);

CREATE TABLE purchase_invoice (
    invoice_id  INTEGER PRIMARY KEY,
    company_num INTEGER NOT NULL REFERENCES company (company_num),
    tax_year    INTEGER NOT NULL,
    net_amount  REAL NOT NULL
);
CREATE INDEX ix_invoice_company ON purchase_invoice (company_num);

-- Planted problems. Never used to build indicators; only to evaluate the model.
CREATE TABLE anomaly_truth (
    company_num  INTEGER NOT NULL REFERENCES company (company_num),
    anomaly_type TEXT NOT NULL,
    from_year    INTEGER,
    description  TEXT
);

-- Filled by src/benford.py (chi-square p-values are easier in Python).
CREATE TABLE benford_result (
    company_num    INTEGER PRIMARY KEY REFERENCES company (company_num),
    n_invoices     INTEGER,
    chi_square     REAL,
    p_value        REAL,
    mad            REAL,             -- mean absolute deviation from Benford
    conformity     TEXT              -- Conforms / Weak deviation / Strong deviation (from p-value)
);
