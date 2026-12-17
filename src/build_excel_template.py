"""Step 5: build the Excel caseworker template.

    python src/build_excel_template.py   ->  excel/Caseworker_Risk_Template.xlsx

Sheets
    Case Summary  pick a company number; everything else fills in by formula
    Case Queue    every company ranked by combined risk score (Excel table "Queue")
    Filings       filing history with sector comparisons (table "Filings")
    Sector Stats  sector medians per year from SQL (table "SectorStats")
    Export Log    the macro appends a row here each time it exports a summary
    About         synthetic-data notice and how to add the macro

The export macro lives in excel/ExportRiskSummary.bas (module modExportSummary).
xlsxwriter cannot create VBA from source, so the committed .xlsm was made by
importing that file in Excel and saving as .xlsm; repeat that after rebuilding.
Formulas use INDEX/MATCH and SUMIFS so the workbook works in Excel 2016 and later.
"""
from __future__ import annotations

import pandas as pd

from config import AS_OF_DATE, POWERBI_DIR, ROOT, TAX_YEARS

OUT = ROOT / "excel" / "Caseworker_Risk_Template.xlsx"

QUEUE_COLS = ["company_num", "company_name", "sector_code", "sector_name", "county", "priority_rank",
              "combined_risk_score", "combined_risk_band", "rule_risk_score", "model_risk_probability",
              "risk_reasons", "vat_dev_last2", "worst_turnover_vs_sector", "worst_turnover_year",
              "worst_ct_vs_sector", "late_or_unfiled_count", "not_filed_count", "max_days_late",
              "benford_chi_square", "benford_p_value", "benford_conformity",
              "pts_vat", "pts_turnover", "pts_ct", "pts_late", "pts_benford"]
FILING_COLS = ["company_num", "sector_code", "tax_year", "turnover", "vat_declared", "ct_paid", "due_date",
               "filed_date", "days_late", "not_filed", "vat_ratio", "median_vat_ratio",
               "vat_pct_dev_from_sector", "yoy_turnover_change", "turnover_change_vs_sector"]
STATS_COLS = ["sector_code", "tax_year", "n_companies", "median_vat_ratio", "median_yoy_turnover_change",
              "median_yoy_ct_change", "total_turnover", "total_vat", "total_ct"]


def add_table(wb, name, sheet_name, df, formats):
    ws = wb.add_worksheet(sheet_name)
    df = df.astype(object).where(df.notna(), None)
    ws.add_table(0, 0, len(df), len(df.columns) - 1, {
        "name": name, "style": "Table Style Medium 2",
        "columns": [{"header": c, "format": formats.get(c)} for c in df.columns],
        "data": df.values.tolist(),
    })
    for i, c in enumerate(df.columns):
        ws.set_column(i, i, max(11, min(len(c) + 2, 45)), formats.get(c))
    ws.freeze_panes(1, 1)
    return ws


def main():
    queue = pd.read_csv(POWERBI_DIR / "company_risk_scores.csv")[QUEUE_COLS]
    filings = pd.read_csv(POWERBI_DIR / "filing_vs_sector.csv", parse_dates=["due_date", "filed_date"])[FILING_COLS]
    stats = pd.read_csv(POWERBI_DIR / "sector_year_stats.csv")[STATS_COLS]
    n = len(queue)

    import xlsxwriter
    import xlsxwriter.utility
    wb = xlsxwriter.Workbook(OUT, {"nan_inf_to_errors": True})
    navy, grey = "#1F3A5F", "#F2F4F7"
    f = {
        "title": wb.add_format({"bold": True, "font_size": 18, "font_color": navy}),
        "warn": wb.add_format({"italic": True, "font_color": "#C0392B"}),
        "h": wb.add_format({"bold": True, "font_color": "white", "bg_color": navy, "border": 1, "text_wrap": True,
                            "valign": "vcenter"}),
        "section": wb.add_format({"bold": True, "font_size": 12, "font_color": navy, "bottom": 2,
                                  "bottom_color": navy}),
        "label": wb.add_format({"bold": True, "bg_color": grey, "border": 1}),
        "input": wb.add_format({"bg_color": "#FFF2CC", "border": 2, "bold": True, "font_size": 13,
                                "num_format": "0", "align": "left"}),
        "val": wb.add_format({"border": 1}),
        "wrap": wb.add_format({"border": 1, "text_wrap": True, "valign": "top"}),
        "eur": wb.add_format({"border": 1, "num_format": "€#,##0"}),
        "pct": wb.add_format({"border": 1, "num_format": "0.0%"}),
        "pctpm": wb.add_format({"border": 1, "num_format": "+0.0%;-0.0%;0.0%"}),
        "ratio": wb.add_format({"border": 1, "num_format": "0.00%"}),
        "date": wb.add_format({"border": 1, "num_format": "dd-mmm-yyyy"}),
        "int": wb.add_format({"border": 1, "num_format": "0"}),
        "one": wb.add_format({"border": 1, "num_format": "0.0"}),
        "bold1": wb.add_format({"border": 1, "num_format": "0.0", "bold": True}),
        "hint": wb.add_format({"italic": True, "font_color": "#7F8C8D"}),
        "note": wb.add_format({"border": 1, "bg_color": "#FFF2CC", "text_wrap": True, "valign": "top"}),
        "noteinput": wb.add_format({"border": 1, "bg_color": "#FFF2CC"}),
    }
    red = wb.add_format({"bg_color": "#F5B7B1", "font_color": "#922B21", "bold": True})
    amber = wb.add_format({"bg_color": "#FAD7A0", "font_color": "#7E5109", "bold": True})
    green = wb.add_format({"bg_color": "#D5F5E3", "font_color": "#1E8449"})

    # ------------------------------------------------------------------ Case Summary
    ws = wb.add_worksheet("Case Summary")
    ws.hide_gridlines(2)
    ws.set_column("A:A", 2)
    ws.set_column("B:B", 44)
    ws.set_column("C:M", 14)
    ws.set_column("D:D", 20)
    ws.write("B1", "Company Risk Summary", f["title"])
    ws.write("B2", "SYNTHETIC DATA - generated for a portfolio project; not real taxpayer information.", f["warn"])

    ws.write("B4", "Company number", f["label"])
    ws.write_number("C4", int(queue.company_num.iloc[0]), f["input"])
    ws.write("D4", "Pick from the list or type a number from the Case Queue sheet", f["hint"])
    wb.define_name("CompanyNum", "='Case Summary'!$C$4")
    wb.define_name("CompanyList", f"='Case Queue'!$A$2:$A${n + 1}")
    wb.define_name("AsOfDate", "=About!$C$4")
    ws.data_validation("C4", {"validate": "list", "source": "=CompanyList",
                              "error_title": "Unknown company", "error_message": "Choose a company number from the Case Queue."})

    def q(col):  # look a column up in the Queue table for the selected company
        return f'IFERROR(INDEX(Queue[{col}],MATCH(CompanyNum,Queue[company_num],0)),"")'

    ws.write("B5", "Sector code (helper)", f["hint"])
    ws.write_formula("C5", "=" + q("sector_code"), f["hint"])
    ws.write("B6", "Overview", f["section"])
    profile = [
        ("Company name", q("company_name"), f["val"]),
        ("Sector", q("sector_name"), f["val"]),
        ("County", q("county"), f["val"]),
        ("Priority rank", f'IFERROR({q("priority_rank")}&" of "&ROWS(Queue[company_num]),"")', f["val"]),
        ("Combined risk score (0-100)", q("combined_risk_score"), f["bold1"]),
        ("Risk band", q("combined_risk_band"), f["val"]),
        ("Rule-based score (0-100)", q("rule_risk_score"), f["one"]),
        ("Model probability", q("model_risk_probability"), f["pct"]),
        ("Why flagged", q("risk_reasons"), f["wrap"]),
    ]
    for i, (label, formula, fmt) in enumerate(profile):
        r = 7 + i
        ws.write(r - 1, 1, label, f["label"])
        if label == "Why flagged":
            ws.merge_range(r - 1, 2, r - 1, 5, "", fmt)
            ws.set_row(r - 1, 48)
        ws.write_formula(r - 1, 2, "=" + formula, fmt)
    ws.conditional_format("C12", {"type": "cell", "criteria": "==", "value": '"High"', "format": red})
    ws.conditional_format("C12", {"type": "cell", "criteria": "==", "value": '"Medium"', "format": amber})
    ws.conditional_format("C12", {"type": "cell", "criteria": "==", "value": '"Low"', "format": green})

    ws.write("B17", "Risk indicators", f["section"])
    for j, h in enumerate(["Indicator", "Company", "Benchmark / detail", "Points", "Max points"]):
        ws.write(17, 1 + j, h, f["h"])
    ind = [
        ("VAT / turnover vs sector median (avg last 2 yrs)", q("vat_dev_last2"), f["pctpm"],
         '"0% = sector median"', "pts_vat", 25),
        ("Worst YoY turnover change vs sector", q("worst_turnover_vs_sector"), f["pctpm"],
         f'IFERROR("in "&{q("worst_turnover_year")},"")', "pts_turnover", 20),
        ("Worst YoY CT paid change vs sector", q("worst_ct_vs_sector"), f["pctpm"], '""', "pts_ct", 10),
        ("Late or unfiled returns", q("late_or_unfiled_count"), f["int"],
         f'"of {len(TAX_YEARS)}; "&{q("not_filed_count")}&" not filed"', "pts_late", 20),
        ("Benford chi-square (invoice first digits)", q("benford_chi_square"), f["one"],
         q("benford_conformity"), "pts_benford", 25),
    ]
    for i, (label, formula, fmt, detail, pts, mx) in enumerate(ind):
        r = 18 + i
        ws.write(r, 1, label, f["label"])
        ws.write_formula(r, 2, "=" + formula, fmt)
        ws.write_formula(r, 3, "=" + detail, f["val"])
        ws.write_formula(r, 4, "=" + q(pts), f["one"])
        ws.write_number(r, 5, mx, f["int"])
    ws.write("B24", "Rule-based total", f["label"])
    ws.write_formula("E24", "=SUM(E19:E23)", f["bold1"])
    ws.write_number("F24", 100, f["int"])
    ws.conditional_format("E19:E23", {"type": "data_bar", "bar_color": "#E74C3C", "min_type": "num", "min_value": 0,
                                      "max_type": "num", "max_value": 25})
    ws.conditional_format("C19:C20", {"type": "cell", "criteria": "<", "value": -0.3, "format": red})

    ws.write("B26", "Filing history", f["section"])
    hdr = ["Tax year", "Turnover", "VAT declared", "VAT ratio", "Sector median VAT ratio", "VAT vs sector",
           "CT paid", "Turnover YoY", "Due date", "Filed date", "Days late", "Status"]
    for j, h in enumerate(hdr):
        ws.write(26, 1 + j, h, f["h"])
    ws.set_row(26, 30)
    first = 27
    for i, y in enumerate(TAX_YEARS):
        r = first + i
        R = r + 1  # Excel row number

        def s(col):
            return f"SUMIFS(Filings[{col}],Filings[company_num],CompanyNum,Filings[tax_year],$B{R})"
        ws.write_number(r, 1, y, f["int"])
        ws.write_formula(r, 2, "=" + s("turnover"), f["eur"])
        ws.write_formula(r, 3, "=" + s("vat_declared"), f["eur"])
        ws.write_formula(r, 4, f'=IF(C{R}>0,D{R}/C{R},"")', f["ratio"])
        ws.write_formula(r, 5, f"=SUMIFS(SectorStats[median_vat_ratio],SectorStats[sector_code],$C$5,"
                               f"SectorStats[tax_year],$B{R})", f["ratio"])
        ws.write_formula(r, 6, f'=IF(AND(ISNUMBER(E{R}),F{R}>0),E{R}/F{R}-1,"")', f["pctpm"])
        ws.write_formula(r, 7, "=" + s("ct_paid"), f["eur"])
        ws.write_formula(r, 8, '=""' if i == 0 else f'=IF(C{R - 1}>0,C{R}/C{R - 1}-1,"")', f["pctpm"])
        ws.write_formula(r, 9, "=" + s("due_date"), f["date"])
        ws.write_formula(r, 10, f'=IF({s("filed_date")}=0,"",{s("filed_date")})', f["date"])
        ws.write_formula(r, 11, f'=IF(J{R}=0,"",IF(K{R}="",AsOfDate,K{R})-J{R})', f["int"])
        ws.write_formula(r, 12, f'=IF(J{R}=0,"",IF(K{R}="","Not filed",IF(L{R}>60,"Seriously late",'
                                f'IF(L{R}>0,"Late","On time"))))', f["val"])
    last_r = first + len(TAX_YEARS)  # Excel row of last year
    ws.conditional_format(f"M{first + 1}:M{last_r}", {"type": "text", "criteria": "containing", "value": "late", "format": amber})
    ws.conditional_format(f"M{first + 1}:M{last_r}", {"type": "text", "criteria": "containing", "value": "Not filed", "format": red})
    ws.conditional_format(f"G{first + 1}:G{last_r}", {"type": "cell", "criteria": "<", "value": -0.3, "format": red})
    ws.conditional_format(f"I{first + 1}:I{last_r}", {"type": "cell", "criteria": "<", "value": -0.3, "format": red})

    notes_r = last_r + 2
    ws.write(notes_r - 1, 1, "Caseworker assessment", f["section"])
    ws.write(notes_r, 1, "Recommended action", f["label"])
    ws.write_blank(notes_r, 2, None, f["noteinput"])
    ws.data_validation(notes_r, 2, notes_r, 2, {"validate": "list", "source": [
        "No action", "Desk review", "Request information", "Refer for audit"]})
    ws.write(notes_r, 3, "<- choose", f["hint"])
    ws.write(notes_r + 1, 1, "Assigned to", f["label"])
    ws.write_blank(notes_r + 1, 2, None, f["noteinput"])
    ws.write(notes_r + 2, 1, "Review date", f["label"])
    ws.write_blank(notes_r + 2, 2, None, wb.add_format({"border": 1, "bg_color": "#FFF2CC", "num_format": "dd-mmm-yyyy"}))
    ws.write(notes_r + 3, 1, "Notes", f["label"])
    ws.merge_range(notes_r + 3, 2, notes_r + 6, 9, "", f["note"])

    chart = wb.add_chart({"type": "column"})
    chart.add_series({"name": "Turnover", "categories": f"='Case Summary'!$B${first + 1}:$B${last_r}",
                      "values": f"='Case Summary'!$C${first + 1}:$C${last_r}", "fill": {"color": "#9DB4D3"}})
    line = wb.add_chart({"type": "line"})
    line.add_series({"name": "VAT ratio", "categories": f"='Case Summary'!$B${first + 1}:$B${last_r}",
                     "values": f"='Case Summary'!$E${first + 1}:$E${last_r}", "y2_axis": True,
                     "line": {"color": "#C0392B", "width": 2.5}, "marker": {"type": "circle"}})
    line.add_series({"name": "Sector median VAT ratio", "categories": f"='Case Summary'!$B${first + 1}:$B${last_r}",
                     "values": f"='Case Summary'!$F${first + 1}:$F${last_r}", "y2_axis": True,
                     "line": {"color": "#555555", "width": 1.5, "dash_type": "dash"}})
    chart.combine(line)
    chart.set_title({"name": "Turnover and VAT ratio vs sector", "name_font": {"size": 11}})
    chart.set_y_axis({"num_format": "€#,##0,\"k\"", "major_gridlines": {"visible": True, "line": {"color": "#E5E7EB"}}})
    line.set_y2_axis({"num_format": "0.0%"})
    chart.set_legend({"position": "bottom"})
    chart.set_size({"width": 620, "height": 300})
    ws.insert_chart("H5", chart)

    ws.set_landscape()
    ws.fit_to_pages(1, 1)
    ws.print_area(f"A1:M{notes_r + 7}")
    ws.activate()

    # ------------------------------------------------------------------ data sheets
    nf = {
        "pct": wb.add_format({"num_format": "+0.0%;-0.0%"}), "ratio": wb.add_format({"num_format": "0.00%"}),
        "eur": wb.add_format({"num_format": "€#,##0"}), "one": wb.add_format({"num_format": "0.0"}),
        "date": wb.add_format({"num_format": "dd-mmm-yyyy"}), "prob": wb.add_format({"num_format": "0.0%"}),
        "sci": wb.add_format({"num_format": "0.0E+00"}),
    }
    qws = add_table(wb, "Queue", "Case Queue", queue, {
        "combined_risk_score": nf["one"], "rule_risk_score": nf["one"], "model_risk_probability": nf["prob"],
        "vat_dev_last2": nf["pct"], "worst_turnover_vs_sector": nf["pct"], "worst_ct_vs_sector": nf["pct"],
        "benford_chi_square": nf["one"], "benford_p_value": nf["sci"],
        **{c: nf["one"] for c in QUEUE_COLS if c.startswith("pts_")}})
    qws.set_column("B:B", 38)
    qws.set_column("K:K", 70)
    band_col = QUEUE_COLS.index("combined_risk_band")
    rng = xlsxwriter.utility.xl_range(1, band_col, n, band_col)
    qws.conditional_format(rng, {"type": "cell", "criteria": "==", "value": '"High"', "format": red})
    qws.conditional_format(rng, {"type": "cell", "criteria": "==", "value": '"Medium"', "format": amber})
    score_col = QUEUE_COLS.index("combined_risk_score")
    qws.conditional_format(xlsxwriter.utility.xl_range(1, score_col, n, score_col),
                           {"type": "data_bar", "bar_color": "#E74C3C", "min_type": "num", "min_value": 0,
                            "max_type": "num", "max_value": 100})

    add_table(wb, "Filings", "Filings", filings, {
        "turnover": nf["eur"], "vat_declared": nf["eur"], "ct_paid": nf["eur"], "due_date": nf["date"],
        "filed_date": nf["date"], "vat_ratio": nf["ratio"], "median_vat_ratio": nf["ratio"],
        "vat_pct_dev_from_sector": nf["pct"], "yoy_turnover_change": nf["pct"], "turnover_change_vs_sector": nf["pct"]})
    add_table(wb, "SectorStats", "Sector Stats", stats, {
        "median_vat_ratio": nf["ratio"], "median_yoy_turnover_change": nf["pct"], "median_yoy_ct_change": nf["pct"],
        "total_turnover": nf["eur"], "total_vat": nf["eur"], "total_ct": nf["eur"]})

    log = wb.add_worksheet("Export Log")
    log.add_table(0, 0, 1, 4, {"name": "ExportLog", "style": "Table Style Light 9", "columns": [
        {"header": h} for h in ["exported_at", "company_num", "company_name", "risk_band", "file"]]})
    log.set_column("A:A", 20, nf["date"])
    log.set_column("B:D", 18)
    log.set_column("E:E", 70)

    # ------------------------------------------------------------------ About
    ab = wb.add_worksheet("About")
    ab.hide_gridlines(2)
    ab.set_column("B:B", 24)
    ab.set_column("C:C", 100)
    ab.write("B1", "About this workbook", f["title"])
    ab.write("B2", "All filings, invoices and scores in this workbook are SYNTHETIC.", f["warn"])
    ab.write("B4", "As-of date", f["label"])
    ab.write_datetime("C4", pd.Timestamp(AS_OF_DATE).to_pydatetime(), wb.add_format({"num_format": "dd-mmm-yyyy", "border": 1}))
    rows = [
        ("Purpose", "Caseworker view of one company's compliance risk indicators, built from the SQL views and model in this project."),
        ("How to use", "On Case Summary, choose a company number in the yellow cell C4. Every other figure fills in by formula."),
        ("Combined score", "0.5 x rule-based score (0-100) + 50 x model probability. High > 35, Medium > 15."),
        ("Rule-based score", "Sliding-scale points: VAT vs sector (25), turnover drop vs sector (20), CT drop vs sector (10), late returns (20), Benford test (25)."),
        ("Add the macro", "Already included in the .xlsm version. For the .xlsx: 1. Developer tab > Visual Basic (Alt+F11, or Tools > Macro > Visual Basic Editor on Mac).  2. File > Import File... > excel/ExportRiskSummary.bas"),
        ("", "3. Save As > Excel Macro-Enabled Workbook (.xlsm).  4. Optional: Insert > Shape on Case Summary, right-click > Assign Macro > ExportRiskSummary."),
        ("What the macro does", "Saves the Case Summary for the selected company as a PDF and as a values-only .xlsx in an 'exports' folder next to the workbook, and logs it on Export Log."),
        ("Refreshing data", "Re-run python run_pipeline.py and rebuild this template, or paste new rows into the Queue / Filings / SectorStats tables."),
    ]
    for i, (k, v) in enumerate(rows):
        ab.write(5 + i, 1, k, f["label"] if k else None)
        ab.write(5 + i, 2, v, wb.add_format({"text_wrap": True, "valign": "top"}))

    wb.close()
    print(f"Excel template -> {OUT}")


if __name__ == "__main__":
    main()
