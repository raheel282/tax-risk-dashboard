// Query name: Company
// The CRO-style company register (synthetic by default; real CRO open data if you
// regenerated with --cro-csv). Cleans names, keeps live companies, adds age and sector name.
let
    Source   = Csv.Document(File.Contents(ProjectFolder & "\data\raw\cro_companies.csv"),
                   [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {
                   {"company_num", Int64.Type}, {"company_name", type text}, {"company_status", type text},
                   {"company_reg_date", type date}, {"company_type", type text}, {"nace_v2_code", type text},
                   {"sector_code", type text}, {"county", type text}, {"data_source", type text}}, "en-IE"),
    Cleaned  = Table.TransformColumns(Typed, {
                   {"company_name", each Text.Clean(Text.Trim(_)), type text},
                   {"county", each Text.Proper(Text.Trim(_)), type text}}),
    LiveOnly = Table.SelectRows(Cleaned, each [company_status] = "Normal"),
    AddAge   = Table.AddColumn(LiveOnly, "company_age_years",
                   each Number.Round(Duration.Days(AsOfDate - [company_reg_date]) / 365.25, 1), type number),
    AddAgeBand = Table.AddColumn(AddAge, "age_band",
                   each if [company_age_years] < 10 then "Under 10 yrs"
                        else if [company_age_years] < 20 then "10-20 yrs" else "20+ yrs", type text),
    MergedSector = Table.NestedJoin(AddAgeBand, {"sector_code"}, Sector, {"sector_code"}, "s", JoinKind.LeftOuter),
    Expanded = Table.ExpandTableColumn(MergedSector, "s", {"sector_name"}),
    Label    = Table.AddColumn(Expanded, "company_label",
                   each Text.From([company_num]) & " - " & [company_name], type text)
in
    Label
