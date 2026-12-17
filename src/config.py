"""Shared settings for the pipeline.

The sector parameters below are ILLUSTRATIVE. They are chosen to look plausible
(for example, health services are mostly VAT-exempt, so net VAT is a tiny share
of turnover), not taken from Revenue or CSO statistics. If you want to anchor
them to published figures, replace the numbers with values derived from the
Revenue / CSO sector tax receipt tables and keep a note of the source.
"""
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "tax_risk.db"
OUTPUT_DIR = ROOT / "output"
POWERBI_DIR = OUTPUT_DIR / "powerbi"
SQL_DIR = ROOT / "sql"

TAX_YEARS = list(range(2019, 2025))          # accounting years ending 31 Dec
AS_OF_DATE = date(2026, 11, 25)              # "today" for late / unfiled returns
CT_RATE = 0.125
SEED = 42

# NACE Rev.2 divisions -> sector code used throughout the project.
NACE_DIVISION_TO_SECTOR = {
    **{d: "MANU" for d in range(10, 34)},
    **{d: "CONS" for d in range(41, 44)},
    46: "WHOL",
    47: "RETL",
    **{d: "TRAN" for d in range(49, 54)},
    55: "HOSP", 56: "HOSP",
    **{d: "ICT" for d in range(58, 64)},
    68: "PROP",
    **{d: "PROF" for d in range(69, 76)},
    **{d: "HLTH" for d in range(86, 89)},
}

# vat_ratio  = typical net VAT declared / turnover
# vat_sd     = spread of that ratio between companies (log scale)
# margin     = typical taxable profit / turnover
# growth     = typical annual nominal growth
# shocks     = sector-wide level multipliers for particular years (COVID etc.)
# weight     = share of companies in the sample
SECTORS = {
    "CONS": dict(name="Construction",               nace="F",   weight=0.13, vat_ratio=0.052, vat_sd=0.14, margin=0.07, growth=0.06, shocks={2020: 0.80, 2021: 0.92}),
    "RETL": dict(name="Retail trade",               nace="G47", weight=0.14, vat_ratio=0.061, vat_sd=0.12, margin=0.04, growth=0.03, shocks={2020: 0.88}),
    "WHOL": dict(name="Wholesale trade",            nace="G46", weight=0.10, vat_ratio=0.024, vat_sd=0.13, margin=0.03, growth=0.04, shocks={2020: 0.93}),
    "HOSP": dict(name="Accommodation & food",       nace="I",   weight=0.11, vat_ratio=0.046, vat_sd=0.13, margin=0.06, growth=0.04, shocks={2020: 0.52, 2021: 0.70}),
    "ICT":  dict(name="Information & communication", nace="J",  weight=0.09, vat_ratio=0.071, vat_sd=0.15, margin=0.14, growth=0.09, shocks={2020: 1.04}),
    "PROF": dict(name="Professional services",      nace="M",   weight=0.14, vat_ratio=0.098, vat_sd=0.11, margin=0.16, growth=0.05, shocks={2020: 0.95}),
    "MANU": dict(name="Manufacturing",              nace="C",   weight=0.10, vat_ratio=0.028, vat_sd=0.15, margin=0.09, growth=0.04, shocks={2020: 0.91}),
    "TRAN": dict(name="Transport & storage",        nace="H",   weight=0.07, vat_ratio=0.039, vat_sd=0.13, margin=0.06, growth=0.04, shocks={2020: 0.85, 2021: 0.95}),
    "PROP": dict(name="Real estate",                nace="L",   weight=0.06, vat_ratio=0.034, vat_sd=0.18, margin=0.22, growth=0.05, shocks={}),
    "HLTH": dict(name="Health & social work",       nace="Q",   weight=0.06, vat_ratio=0.006, vat_sd=0.20, margin=0.10, growth=0.05, shocks={2020: 0.96}),
}

COUNTIES = {
    "Dublin": 0.33, "Cork": 0.12, "Galway": 0.06, "Limerick": 0.05, "Kildare": 0.05,
    "Meath": 0.04, "Wicklow": 0.03, "Wexford": 0.03, "Waterford": 0.03, "Tipperary": 0.03,
    "Kerry": 0.03, "Clare": 0.025, "Louth": 0.025, "Donegal": 0.025, "Mayo": 0.02,
    "Kilkenny": 0.02, "Westmeath": 0.015, "Sligo": 0.01, "Offaly": 0.01, "Laois": 0.01,
    "Cavan": 0.01, "Roscommon": 0.005, "Carlow": 0.005, "Monaghan": 0.005,
    "Longford": 0.005, "Leitrim": 0.005,
}

ANOMALY_SHARE = 0.05
ANOMALY_TYPES = ["under_declared_vat", "late_filing", "turnover_drop", "fabricated_invoices"]
INVOICES_PER_COMPANY = 200
