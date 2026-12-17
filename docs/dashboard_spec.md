# Power BI build guide

Power BI Desktop runs on Windows only. On a Mac, use a Windows VM (Parallels or UTM) or a Windows PC,
and copy the whole project folder across after running `python run_pipeline.py`.

## 1. Load the data (Power Query)

1. **Home > Transform data** to open Power Query.
2. **Manage Parameters > New** and create the two parameters described in `powerquery/00_Parameters.pq`:
   - `ProjectFolder` (Text) is the full path of the project folder, with no trailing slash.
   - `AsOfDate` (Date) is `25/11/2026`.
3. For each file below, choose **New Source > Blank Query > Advanced Editor**, paste the file and rename the query.
   Create them in this order, because later queries reference earlier ones:

| Query | File | What it does |
|---|---|---|
| Sector | `Sector.pq` | Sector lookup table |
| Company | `Company.pq` | CRO-style register: keeps live companies, adds age, age band, sector name and a label |
| Filing | `Filing.pq` | Raw filings **merged with the CRO register**, prior-year self-merge, VAT ratio, YoY change, days late, status |
| RiskScore | `RiskScore.pq` | SQL indicators and model scores, one row per company |
| BenfordDigits | `BenfordDigits.pq` | Observed vs expected first-digit shares |

4. **Close & Apply**.

## 2. Model

Set the relationships in **Model view**:

| From | To | Cardinality | Cross-filter |
|---|---|---|---|
| Sector[sector_code] | Company[sector_code] | 1 : * | Single |
| Company[company_num] | Filing[company_num] | 1 : * | Single |
| Company[company_num] | RiskScore[company_num] | 1 : 1 | Both (so a band slicer filters filings) |
| Company[company_num] | BenfordDigits[company_num] | 1 : * | Single |

Then:

- Create an empty measures table: **Enter Data**, name it `_Measures`, and add everything in `dax/measures.dax`.
- Set `RiskScore[combined_risk_band]` to **Sort by column** `band_sort`.
- Mark `Filing[tax_year]` as *Don't summarize*.

## 3. Pages

### Page 1: Sector overview

| Visual | Fields |
|---|---|
| 4 cards | `Companies`, `High Risk Companies`, `% Companies High Risk`, `Turnover at High Risk` |
| Slicers | `Filing[tax_year]`, `Sector[sector_name]`, `Company[county]` |
| Clustered bar: companies by band per sector | Axis `Sector[sector_name]`, Legend `RiskScore[combined_risk_band]`, Value: count of `RiskScore[company_num]` |
| Line chart: sector median VAT ratio over time | Axis `Filing[tax_year]`, Legend `Filing[sector_code]`, Value `Sector Median VAT Ratio` |
| Line chart: median YoY turnover change | Axis `Filing[tax_year]`, Legend `Filing[sector_code]`, Value `Sector Median YoY Turnover Change`. The 2020 hospitality dip shows why each company is compared with its own sector. |
| Column chart: late filing | Axis `Filing[tax_year]`, Values `Late Filings`, `Returns Not Filed`, plus `On-time Filing Rate` as a line on the secondary axis |
| Benford (portfolio) | Axis `BenfordDigits[digit]`, Columns `Benford Observed Share`, Line `Benford Expected Share` |

### Page 2: Ranked case queue

| Visual | Fields |
|---|---|
| Slicers | `RiskScore[combined_risk_band]`, `Sector[sector_name]`, `Company[county]`, a between-slider on `RiskScore[combined_risk_score]` |
| Table, sorted by `priority_rank` | `priority_rank`, `Company[company_num]`, `Company[company_name]`, `Sector[sector_name]`, `combined_risk_score` (data bars), `combined_risk_band` (background colour from the `Band Colour` measure), `rule_risk_score`, `model_risk_probability`, `risk_reasons` |
| Stacked bar: why companies are flagged | Axis `Company[company_name]` (Top N = 20 by `combined_risk_score`), Values `pts_vat`, `pts_turnover`, `pts_ct`, `pts_late`, `pts_benford` |
| Scatter | X `vat_dev_last2`, Y `worst_turnover_vs_sector`, Size `combined_risk_score`, Legend `combined_risk_band` |

Add a **drill-through**: on Page 3, put `Company[company_num]` in the *Drill through* well. Right-clicking any company on Page 2 then opens its detail page.

### Page 3: Company drill-down

| Visual | Fields |
|---|---|
| Title (card) | `Selected Company Title` |
| Cards | `Combined Risk Score`, `Combined Risk Band`, `Rule Risk Score`, `Model Risk Probability` |
| Multi-row card | `Late Filings`, `Seriously Late Filings`, `Returns Not Filed`, `Benford Chi-square` |
| Text (card) | `Risk Reasons` |
| Combo chart | Axis `Filing[tax_year]`, Column `Total Turnover`, Lines `VAT Ratio` and `Sector Median VAT Ratio` |
| Line chart | Axis `Filing[tax_year]`, Values `YoY Turnover Change`, `Sector Median YoY Turnover Change` |
| Clustered column: Benford | Axis `BenfordDigits[digit]`, Columns `Benford Observed Share`, Line `Benford Expected Share` |
| Table: filing history | `tax_year`, `turnover`, `vat_declared`, `vat_ratio`, `ct_paid`, `due_date`, `filed_date`, `days_late`, `filing_status` (conditional colour on status) |
| QA card (hide before publishing) | `Score Check vs SQL` should show 0 |

## 4. Checking the DAX against SQL

The DAX measures recompute the indicators from the filings, while `RiskScore` holds the SQL/Python values.
Put `Company[company_num]`, `Rule Risk Score` and `RiskScore[rule_risk_score]` in a table, and add
`Score Check vs SQL`. Every row should be 0 (±0.1 for rounding). If one isn't, compare
`Sector Median VAT Ratio` with `output/powerbi/sector_year_stats.csv` for that sector and year.
