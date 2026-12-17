"""Step 1: build the company register and generate SYNTHETIC tax filings.

Outputs (data/raw/):
    cro_companies.csv     company register in CRO-like columns
    sector_reference.csv  sector lookup (illustrative parameters)
    filings.csv           one corporation-tax / VAT summary row per company per year
    purchase_invoices.csv sample of purchase invoices behind each company's VAT input claims
    anomaly_truth.csv     the problems we planted (used ONLY to evaluate the model)

Every financial figure produced here is synthetic. Company records are synthetic too,
unless you pass --cro-csv with a download from the CRO open data portal, in which case
real company names/sectors/registration dates are used as context and the filings
attached to them are still invented.

Usage:
    python src/generate_data.py                      # fully synthetic, 1,000 companies
    python src/generate_data.py --n 2000
    python src/generate_data.py --cro-csv path/to/cro_companies_download.csv
"""
from __future__ import annotations

import argparse
from datetime import date, timedelta

import numpy as np
import pandas as pd

from config import (ANOMALY_SHARE, ANOMALY_TYPES, AS_OF_DATE, COUNTIES, CT_RATE,
                    INVOICES_PER_COMPANY, NACE_DIVISION_TO_SECTOR, RAW_DIR, SECTORS,
                    SEED, TAX_YEARS)

# ---------------------------------------------------------------------------
# Company register
# ---------------------------------------------------------------------------
NAME_STEMS = [
    "Ardmore", "Glenbrook", "Corrib", "Liffey", "Slaney", "Boyne", "Ballyhale", "Carraig",
    "Inishfree", "Moyvalley", "Knockmore", "Rathcool", "Dunmore", "Castlepark", "Seaview",
    "Oakfield", "Bramblehill", "Silverstrand", "Greenane", "Kilbrack", "Ashgrove", "Hazelwood",
    "Fernhill", "Riverside", "Atlantic", "Midland", "Harbour", "Northgate", "Westlink",
    "Clonmore", "Drumlin", "Beacon", "Lismore", "Tullow", "Abbeyview", "Millstream",
    "Cairn", "Brackenridge", "Larchfield", "Stonebridge", "Marlfield", "Copperbeech",
]
SECTOR_WORDS = {
    "CONS": ["Construction", "Builders", "Civil Engineering", "Developments", "Groundworks"],
    "RETL": ["Retail", "Stores", "Outlets", "Pharmacy", "Home & Garden"],
    "WHOL": ["Distribution", "Wholesale", "Trading", "Supplies", "Imports"],
    "HOSP": ["Hospitality", "Hotels", "Catering", "Restaurants", "Inns"],
    "ICT":  ["Software", "Digital", "Data Systems", "Technologies", "Networks"],
    "PROF": ["Consulting", "Accountants", "Engineering Services", "Advisory", "Design"],
    "MANU": ["Manufacturing", "Foods", "Engineering", "Plastics", "Fabrication"],
    "TRAN": ["Logistics", "Haulage", "Freight", "Transport", "Couriers"],
    "PROP": ["Property", "Estates", "Investments", "Lettings", "Holdings"],
    "HLTH": ["Healthcare", "Medical", "Care Services", "Clinics", "Dental"],
}
NACE_EXAMPLE = {"CONS": "4120", "RETL": "4719", "WHOL": "4690", "HOSP": "5610", "ICT": "6201",
                "PROF": "6920", "MANU": "2511", "TRAN": "4941", "PROP": "6820", "HLTH": "8621"}


def synthetic_register(n: int, rng: np.random.Generator) -> pd.DataFrame:
    codes = list(SECTORS)
    weights = np.array([SECTORS[c]["weight"] for c in codes])
    sector = rng.choice(codes, size=n, p=weights / weights.sum())

    counties = list(COUNTIES)
    cw = np.array(list(COUNTIES.values()))
    county = rng.choice(counties, size=n, p=cw / cw.sum())

    start, end = date(1990, 1, 1).toordinal(), date(2018, 6, 30).toordinal()
    reg = [date.fromordinal(int(o)) for o in rng.integers(start, end, size=n)]

    names, used = [], set()
    for s in sector:
        for attempt in range(50):
            nm = f"{rng.choice(NAME_STEMS)} {rng.choice(SECTOR_WORDS[s])} {rng.choice(['Limited', 'Limited', 'Limited', 'DAC'])}"
            if attempt == 49:                       # name space crowded: number it
                nm = f"{rng.choice(NAME_STEMS)} {rng.choice(SECTOR_WORDS[s])} ({len(used)}) Limited"
            if nm not in used:
                break
        used.add(nm)
        names.append(nm)

    nums = rng.choice(np.arange(100000, 760000), size=n, replace=False)
    return pd.DataFrame({
        "company_num": nums,
        "company_name": names,
        "company_status": "Normal",
        "company_reg_date": reg,
        "company_type": "LTD - Private Company Limited by Shares",
        "nace_v2_code": [NACE_EXAMPLE[s] for s in sector],
        "sector_code": sector,
        "county": county,
        "data_source": "synthetic",
    }).sort_values("company_num").reset_index(drop=True)


def register_from_cro(path: str, n: int, rng: np.random.Generator) -> pd.DataFrame:
    """Sample companies from a CRO open-data CSV. Column names vary between CRO
    extracts, so we look for the first column matching each candidate name."""
    raw = pd.read_csv(path, dtype=str, low_memory=False)
    cols = {c.lower().strip(): c for c in raw.columns}

    def pick(*cands):
        for c in cands:
            if c in cols:
                return cols[c]
        raise SystemExit(f"Could not find any of {cands} in {path}. Columns: {list(raw.columns)}")

    df = pd.DataFrame({
        "company_num": raw[pick("company_num", "company_number", "companynum")],
        "company_name": raw[pick("company_name", "companyname", "name")],
        "company_status": raw[pick("company_status_desc", "company_status", "status")],
        "company_reg_date": raw[pick("company_reg_date", "registration_date", "comp_reg_date")],
        "company_type": raw[pick("comp_type_desc", "company_type_desc", "company_type")],
        "nace_v2_code": raw[pick("nace_v2_code", "nace_code", "nace")],
        "county": raw[pick("company_address_4", "county", "address_county")] if any(
            c in cols for c in ("company_address_4", "county", "address_county")) else "Unknown",
    })
    df["company_reg_date"] = pd.to_datetime(df["company_reg_date"], errors="coerce", dayfirst=True).dt.date
    division = pd.to_numeric(df["nace_v2_code"].str.replace(r"\D", "", regex=True).str[:2], errors="coerce")
    df["sector_code"] = division.map(NACE_DIVISION_TO_SECTOR)
    df = df[df["company_status"].str.contains("normal", case=False, na=False)
            & df["sector_code"].notna()
            & (pd.to_datetime(df["company_reg_date"]) < "2018-07-01")]
    if len(df) < n:
        raise SystemExit(f"Only {len(df)} usable CRO rows after filtering; asked for {n}.")
    df = df.sample(n=n, random_state=int(rng.integers(1e9)))
    df["company_num"] = pd.to_numeric(df["company_num"], errors="coerce").astype("Int64")
    df["data_source"] = "CRO open data (register only)"
    return df.sort_values("company_num").reset_index(drop=True)


# ---------------------------------------------------------------------------
# Filings
# ---------------------------------------------------------------------------
def ct_due_date(year: int) -> date:
    # CT1 for a 31 Dec year end is due on the 23rd of the ninth month after year end.
    return date(year + 1, 9, 23)


def genuine_invoices(n: int, scale: float, rng: np.random.Generator) -> np.ndarray:
    """Purchase invoices from a mix of supplier types (utilities, stock, services,
    capital items). A mixture of log-normals spanning several orders of magnitude
    is what makes real ledgers follow Benford's Law closely."""
    medians = np.array([0.15, 1.0, 6.0, 40.0]) * scale
    probs = np.array([0.30, 0.35, 0.25, 0.10])
    k = rng.choice(4, size=n, p=probs)
    return np.round(np.exp(rng.normal(np.log(medians[k]), 1.2)), 2).clip(min=1)


def fabricated_invoices(n: int, scale: float, rng: np.random.Generator) -> np.ndarray:
    """Made-up amounts: people choose leading digits roughly uniformly, like round
    numbers, and tend to stay just under approval thresholds."""
    out = np.empty(n)
    style = rng.choice(3, size=n, p=[0.45, 0.35, 0.20])
    mag = 10.0 ** rng.integers(2, 5, size=n)                       # 100s .. 10,000s
    lead = rng.integers(1, 10, size=n)                              # uniform 1-9
    out[style == 0] = (lead * mag + rng.integers(0, 100, size=n) * mag / 100)[style == 0]
    thresholds = rng.choice([1000, 5000, 10000, 25000], size=n)
    out[style == 1] = (thresholds * rng.uniform(0.90, 0.995, size=n))[style == 1]
    out[style == 2] = genuine_invoices(n, scale, rng)[style == 2]   # some real ones mixed in
    return np.round(out, 2)


def generate(companies: pd.DataFrame, rng: np.random.Generator):
    n = len(companies)
    n_anom = int(round(ANOMALY_SHARE * n))
    anom_idx = rng.choice(n, size=n_anom, replace=False)
    # Spread the four problem types evenly; ~20% of flagged companies get a second one.
    assigned: dict[int, list[str]] = {}
    for j, i in enumerate(anom_idx):
        types = [ANOMALY_TYPES[j % len(ANOMALY_TYPES)]]
        if rng.random() < 0.20:
            types.append(rng.choice([t for t in ANOMALY_TYPES if t != types[0]]))
        assigned[int(i)] = types

    filings, invoices, truth = [], [], []
    inv_id = 1
    for i, c in companies.iterrows():
        s = SECTORS[c.sector_code]
        types = assigned.get(i, [])

        base = float(np.clip(np.exp(rng.normal(np.log(1_200_000), 1.25)), 40_000, 250_000_000))
        g = rng.normal(s["growth"], 0.03)
        own_vat_ratio = s["vat_ratio"] * np.exp(rng.normal(0, s["vat_sd"]))
        own_margin = s["margin"] * np.exp(rng.normal(0, 0.35))
        p_late = rng.beta(1.2, 14)                    # most companies are rarely late

        level, turnover = 1.0, {}
        for y in TAX_YEARS:
            if y > TAX_YEARS[0]:
                level *= 1 + g + rng.normal(0, 0.07)
                if rng.random() < 0.012:            # genuine one-off shock (lost contract etc.)
                    level *= rng.uniform(0.5, 0.75)
            turnover[y] = base * level * s["shocks"].get(y, 1.0)

        # --- planted problems ---------------------------------------------
        vat_factor = {y: 1.0 for y in TAX_YEARS}
        late_years: dict[int, int | None] = {}
        if "under_declared_vat" in types:
            start = int(rng.choice([2022, 2023]))
            f = rng.uniform(0.45, 0.75)
            for y in TAX_YEARS:
                if y >= start:
                    vat_factor[y] = f * rng.uniform(0.95, 1.05)
            truth.append((c.company_num, "under_declared_vat", start,
                          f"Net VAT declared at about {f:.0%} of the true figure from {start}"))
        if "turnover_drop" in types:
            start = int(rng.choice([2022, 2023, 2024]))
            f = rng.uniform(0.30, 0.55)
            for y in TAX_YEARS:
                if y >= start:
                    turnover[y] *= f
            truth.append((c.company_num, "turnover_drop", start,
                          f"Declared turnover cut to about {f:.0%} from {start} with no sector-wide cause"))
        if "late_filing" in types:
            k = int(rng.integers(3, 6))
            for y in rng.choice(TAX_YEARS, size=k, replace=False):
                late_years[int(y)] = None if (y == TAX_YEARS[-1] and rng.random() < 0.5) else int(rng.integers(25, 220))
            truth.append((c.company_num, "late_filing", min(late_years),
                          f"{k} of {len(TAX_YEARS)} returns filed late or not filed"))
        if "fabricated_invoices" in types:
            truth.append((c.company_num, "fabricated_invoices", None,
                          "Purchase invoices behind VAT input claims look invented"))

        for y in TAX_YEARS:
            t = turnover[y]
            vat = t * own_vat_ratio * np.exp(rng.normal(0, 0.05)) * vat_factor[y]
            profit = t * own_margin * np.exp(rng.normal(0, 0.25))
            if rng.random() < 0.08:                   # loss-making year
                profit = -abs(profit) * 0.5
            ct = max(profit, 0) * CT_RATE

            due = ct_due_date(y)
            if y in late_years:
                filed = None if late_years[y] is None else due + timedelta(days=late_years[y])
            elif rng.random() < p_late:
                filed = due + timedelta(days=int(rng.exponential(12)) + 1)
            else:
                filed = due - timedelta(days=int(rng.integers(0, 75)))
            if filed is not None and filed > AS_OF_DATE:
                filed = None

            filings.append((c.company_num, y, round(t, 2), round(vat, 2), round(ct, 2), due, filed))

        # --- invoice sample for the Benford test ----------------------------
        scale = base / 1500
        amounts = (fabricated_invoices if "fabricated_invoices" in types else genuine_invoices)(
            INVOICES_PER_COMPANY, scale, rng)
        years = rng.choice(TAX_YEARS, size=INVOICES_PER_COMPANY)
        for a, y in zip(amounts, years):
            invoices.append((inv_id, c.company_num, int(y), float(a)))
            inv_id += 1

    filings = pd.DataFrame(filings, columns=["company_num", "tax_year", "turnover", "vat_declared",
                                             "ct_paid", "due_date", "filed_date"])
    invoices = pd.DataFrame(invoices, columns=["invoice_id", "company_num", "tax_year", "net_amount"])
    truth = pd.DataFrame(truth, columns=["company_num", "anomaly_type", "from_year", "description"])
    truth["from_year"] = truth["from_year"].astype("Int64")
    return filings, invoices, truth


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=1000, help="number of companies")
    ap.add_argument("--cro-csv", help="optional CRO open-data companies CSV to use as the register")
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args()

    rng = np.random.default_rng(args.seed)
    companies = register_from_cro(args.cro_csv, args.n, rng) if args.cro_csv else synthetic_register(args.n, rng)
    filings, invoices, truth = generate(companies, rng)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    sectors = pd.DataFrame([{"sector_code": k, "sector_name": v["name"], "nace_section": v["nace"],
                             "typical_vat_ratio": v["vat_ratio"], "typical_margin": v["margin"]}
                            for k, v in SECTORS.items()])
    sectors.to_csv(RAW_DIR / "sector_reference.csv", index=False)
    companies.to_csv(RAW_DIR / "cro_companies.csv", index=False)
    filings.to_csv(RAW_DIR / "filings.csv", index=False)
    invoices.to_csv(RAW_DIR / "purchase_invoices.csv", index=False)
    truth.to_csv(RAW_DIR / "anomaly_truth.csv", index=False)

    print(f"companies: {len(companies):,}  filings: {len(filings):,}  invoices: {len(invoices):,}")
    print(f"companies with planted problems: {truth.company_num.nunique()} "
          f"({truth.company_num.nunique() / len(companies):.1%})")
    print(truth.anomaly_type.value_counts().to_string())


if __name__ == "__main__":
    main()
