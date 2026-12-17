// Query name: RiskScore
// One row per company from the SQL indicators + Python model (output/powerbi/company_risk_scores.csv).
let
    Source   = Csv.Document(File.Contents(ProjectFolder & "\output\powerbi\company_risk_scores.csv"),
                   [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // company attributes come from Company; keep only the scoring columns here
    Dropped  = Table.RemoveColumns(Promoted, {"company_name", "sector_code", "sector_name", "county"}),
    TextCols = {"combined_risk_band", "rule_risk_band", "risk_reasons", "benford_conformity"},
    IntCols  = {"company_num", "priority_rank", "worst_turnover_year", "late_or_unfiled_count",
                "seriously_late_count", "not_filed_count", "max_days_late", "n_invoices"},
    NumCols  = List.Difference(Table.ColumnNames(Dropped), TextCols & IntCols),
    Typed    = Table.TransformColumnTypes(Dropped,
                   List.Transform(IntCols, each {_, Int64.Type}) &
                   List.Transform(NumCols, each {_, type number}) &
                   List.Transform(TextCols, each {_, type text}), "en-US"),
    BandOrder = Table.AddColumn(Typed, "band_sort",
                   each if [combined_risk_band] = "High" then 1 else if [combined_risk_band] = "Medium" then 2 else 3,
                   Int64.Type)
in
    BandOrder
