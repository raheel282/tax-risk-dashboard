# Corporate Tax Compliance Risk Dashboard

A small risk-profiling system. It flags companies whose tax filings look unusual compared with similar
companies in the same sector, and presents the results in a Power BI dashboard and an Excel template
that a caseworker could use. It is a scaled-down version of the risk analysis a revenue authority runs.

> ### ⚠️ The data is synthetic
> Real company tax filings are confidential, so **every turnover, VAT, corporation tax, filing-date and
> invoice figure in this project is invented** by `src/generate_data.py`. By default the company register
> (names, sectors, counties, registration dates) is synthetic too, in the same column layout as the
> CRO open-data extract. Any resemblance to a real company name is coincidence. About 5% of companies have
> problems planted deliberately so the risk indicators have something to find. Sector parameters
> (typical VAT/turnover ratios, margins, COVID shocks) are illustrative and are **not** Revenue or CSO figures.

![Share of purchase invoices by leading digit: honest companies follow Benford's Law, invented invoices do not](docs/images/benford_honest_vs_invented.png)

![Planted problems caught in a 50-company case queue: rule-based 36, random forest 46, combined 47](docs/images/case_queue_top50.png)

> **Status:** the Python, SQL and Excel parts are complete and tested. The Power BI report is being built from
> [docs/dashboard_spec.md](docs/dashboard_spec.md); the Power Query and DAX scripts are written but have not yet been
> run in Power BI, and screenshots will be added here when it is done.

## What it does

```
generate_data.py ──► data/raw/*.csv ──► build_database.py ──► SQLite (tables + risk-indicator views + Benford)
                                                                  │
                    excel/Caseworker_Risk_Template.xlsx ◄── risk_model.py (logistic regression vs random forest)
                    output/powerbi/*.csv ──► Power Query ──► DAX ──► Power BI (3 pages)
```

| Stack | Where | Used for |
|---|---|---|
| Python | `src/` | Generate the data, clean it, run the Benford test, train and validate the risk model |
| SQL | `sql/` | SQLite schema and indicator views: VAT ratio vs sector median, YoY change vs sector, late filings, Benford digit counts, rule-based score |
| Power Query | `powerquery/` | Load the CSVs, **merge the CRO register with the filings**, self-merge for prior-year figures, row-level ratios |
| DAX | `dax/measures.dax` | Sector medians, % deviation from sector, late-filing counts, Benford shares, and the combined risk score recomputed in DAX |
| Power BI | `docs/dashboard_spec.md` | Sector overview, ranked case queue, company drill-down |
| Excel | `excel/` | Caseworker template (INDEX/MATCH, SUMIFS, tables, validation, conditional formats, chart) plus a VBA macro that exports one company's summary |

## Quick start

Requires Python 3.11 or later.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run_pipeline.py                 # about 15 seconds; 1,000 companies
python src/make_readme_charts.py       # optional: redraw the two charts above
```

Options pass through to the generator: `python run_pipeline.py --n 2000` or
`python run_pipeline.py --cro-csv companies.csv` (see below).

Then:
- **Power BI**: follow [docs/dashboard_spec.md](docs/dashboard_spec.md). Power BI Desktop is Windows-only.
- **Excel**: open `excel/Caseworker_Risk_Template.xlsm` and choose **Enable Macros**. Pick a company
  number in the yellow cell, then run **Tools > Macro > Macros > ExportRiskSummary** (Alt+F8 on Windows)
  to save that company's summary as a PDF and a values-only .xlsx in `excel/exports/`.
  This file has been opened and the macro run in Excel for Mac.
- **Results**: `output/model_report.md` and `output/company_risk_scores.csv`.

## Data

| File | Rows | Contents |
|---|---|---|
| `cro_companies.csv` | 1,000 | Register in CRO-style columns (`company_num`, `company_name`, `company_status`, `company_reg_date`, `nace_v2_code`, …) |
| `filings.csv` | 6,000 | One row per company per tax year, 2019–2024: turnover, net VAT declared, CT paid, due date (23 Sept the following year), filed date |
| `purchase_invoices.csv` | 200,000 | 200 purchase invoices per company behind its VAT input claims (for the Benford test) |
| `anomaly_truth.csv` | ~60 | What was planted. Used **only** to evaluate the model, never to build indicators |

The normal behaviour is deliberately noisy, so the indicators have to work for their results:
- Hospitality turnover drops 48% in 2020 and construction drops 20%. A raw YoY rule would flag
  half those sectors; comparing each company with its sector median doesn't.
- Around 1% of company-years have a genuine one-off drop (for example a lost contract). About 8% of
  company-years are loss-making, so CT falls to zero.
- Companies vary in how often they file a few days late.

Planted problems, spread evenly across ~5% of companies, with about 1 in 5 getting two:

| Problem | How it's planted |
|---|---|
| Under-declared VAT | From 2022 or 2023, VAT declared falls to 45–75% of the true figure |
| Sudden turnover drop | From 2022, 2023 or 2024, declared turnover falls to 30–55% with no sector-wide cause |
| Repeated late filing | 3–5 of 6 returns are 25–220 days late, and the latest is sometimes not filed at all |
| Fabricated invoices | Invoice amounts look invented: leading digits roughly uniform and amounts just under €1k/€5k/€10k/€25k |

### Using real CRO data for context

Download the companies file from the CRO open data portal and run
`python run_pipeline.py --cro-csv path/to/file.csv`. The generator keeps companies whose status is
*Normal* and that were registered before mid-2018. It maps NACE divisions to the 10 sectors and
samples `--n` of them. The filings attached to them are still synthetic. Check the column names
in `register_from_cro()` against your download, because CRO extracts have changed format over time.

## Risk indicators

All indicators are defined in `sql/risk_indicators.sql`. Each one scores points on a sliding scale,
so a borderline case gets a few points rather than all or nothing:

| Indicator | Definition | Points |
|---|---|---|
| VAT vs sector | Average over the last 2 years of (company VAT/turnover ÷ sector median − 1). Points start at −15% and are maxed at −45% | 25 |
| Turnover drop | Worst YoY turnover change minus the sector's median change that year. Points start at −20 pp and are maxed at −60 pp | 20 |
| CT drop | Same for CT paid (ignored when last year's CT < €5k). Points start at −60 pp | 10 |
| Late filing | Returns filed late or not at all. 1 = 0 points, 4+ = full points | 20 |
| Benford | Chi-square of invoice first digits vs Benford (8 d.f.). Points start at 20.09 (p = 0.01) and are maxed at 60 | 25 |

SQLite has no `MEDIAN()`, so the sector medians use `ROW_NUMBER()` and `COUNT()` window functions and take
the middle row, or the mean of the middle two.

### Benford's Law

In naturally occurring financial data, the leading digit *d* appears with probability log₁₀(1 + 1/*d*).
About 30% of amounts start with 1 and under 5% start with 9. People inventing numbers spread the digits
more evenly and cluster just under approval limits. Results on this data:

- Honest ledgers: mean χ² ≈ 8 (equal to the degrees of freedom, as theory predicts), and **0.8%** fail at p < 0.01.
- Fabricated ledgers: χ² 150–270, and **all** fail.

Two points worth raising in an interview:
1. **Sample size matters.** Nigrini's MAD thresholds (0.006 / 0.012 / 0.015) assume thousands of records.
   With 200 invoices per company, honest ledgers sit around MAD 0.017. MAD is therefore reported, but
   companies are classified on the chi-square p-value.
2. **It is a screening test, not proof.** Fixed fees, price lists, capped amounts and small samples can fail
   honestly. That is why Benford is one indicator out of five.

## Model

`src/risk_model.py` compares a class-weighted logistic regression with a random forest on 13 features:
the indicators, plus the VAT ratio against the company's own history, company size and age. It uses
stratified 5-fold cross-validation. **Every company is scored by a model that never saw it in training**
(out-of-fold predictions).

| Ranking | ROC AUC | PR AUC | Precision@50 |
|---|---|---|---|
| Logistic regression | 0.995 | 0.945 | 0.88 |
| Random forest | 0.996 | 0.971 | 0.92 |
| Rule-based score alone | 0.988 | 0.797 | 0.72 |
| **Combined (½ rule + ½ model)** | **0.998** | **0.973** | **0.94** |

The case queue ranks on the **combined score**: `0.5 × rule score + 50 × model probability`, on a 0–100 scale.
High is above 35 and Medium is above 15. The rules keep every flag explainable, and each company gets a
plain-English `risk_reasons` string. The model adds what the rules miss, mainly a VAT ratio that has fallen
against the company's own history while staying close to the sector median.

**Caveat:** the labels are the problems planted here, so the model is partly rediscovering the generator's own
rules, and these scores overstate real-world performance. With real data the labels would come from past audit
outcomes. Those carry selection bias, because you only learn the outcome for companies someone chose to audit.

## Project layout

```
run_pipeline.py              run every step
src/config.py                years, as-of date, sector parameters, NACE mapping
src/generate_data.py         register + synthetic filings + planted problems
src/build_database.py        load and clean → SQLite → views → Benford
src/benford.py               chi-square / MAD first-digit test
src/risk_model.py            LR vs RF, cross-validation, scores, reasons, model_report.md
src/export_powerbi.py        CSVs for Power BI
src/make_readme_charts.py    the two README charts (docs/images/)
src/build_excel_template.py  caseworker workbook
sql/schema.sql, sql/risk_indicators.sql
powerquery/*.pq              M scripts (one per query)
dax/measures.dax             all measures, including the DAX version of the risk score
excel/Caseworker_Risk_Template.xlsm   ready-to-use workbook with the export macro (built from the committed data)
excel/Caseworker_Risk_Template.xlsx   same workbook without the macro; rebuilt by every pipeline run
excel/ExportRiskSummary.bas           macro source (module modExportSummary)
docs/dashboard_spec.md       Power BI build guide, page by page
output/                      model_report.md, company_risk_scores.csv, feature_importance.csv, powerbi/
```

### Refreshing the Excel workbook after re-running the pipeline

The pipeline rebuilds only the `.xlsx`, because the VBA can't be added by Python. To make a fresh `.xlsm`,
open the new `.xlsx`, then go to **Tools > Macro > Visual Basic Editor** (Alt+F11 on Windows) > **File > Import File** >
`excel/ExportRiskSummary.bas`, and **Save As > Excel Macro-Enabled Workbook**. On a Mac, Excel asks once for
access to the `excel` and `exports` folders.

## Ideas for extending it

- Replace the illustrative sector parameters with ratios derived from Revenue's published CT and VAT receipts by sector.
- Add second-digit and last-two-digit Benford tests, and a duplicate-invoice check.
- Use a peer group of sector × size band instead of sector alone.
- Use SHAP values in place of forest importances for per-company model explanations.

## Licence

MIT. See [LICENSE](LICENSE).
