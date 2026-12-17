// Query name: Filing
// Raw synthetic filings, merged with the CRO register, with prior-year figures
// (self-merge on company + year - 1) and the row-level ratios the DAX measures use.
let
    Source   = Csv.Document(File.Contents(ProjectFolder & "\data\raw\filings.csv"),
                   [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    BlankToNull = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, {"filed_date"}),
    Typed    = Table.TransformColumnTypes(BlankToNull, {
                   {"company_num", Int64.Type}, {"tax_year", Int64.Type}, {"turnover", type number},
                   {"vat_declared", type number}, {"ct_paid", type number},
                   {"due_date", type date}, {"filed_date", type date}}, "en-IE"),

    // 1. Merge the CRO register onto the filings (inner join drops filings for unknown companies)
    MergedCompany   = Table.NestedJoin(Typed, {"company_num"}, Company, {"company_num"}, "co", JoinKind.Inner),
    ExpandedCompany = Table.ExpandTableColumn(MergedCompany, "co", {"company_name", "sector_code", "county"}),

    // 2. Prior-year turnover and CT: shift a copy of the table forward one year and merge it back
    PriorYear    = Table.TransformColumns(
                       Table.SelectColumns(Typed, {"company_num", "tax_year", "turnover", "ct_paid"}),
                       {{"tax_year", each _ + 1, Int64.Type}}),
    PriorRenamed = Table.RenameColumns(PriorYear, {{"turnover", "prev_turnover"}, {"ct_paid", "prev_ct_paid"}}),
    MergedPrior  = Table.NestedJoin(ExpandedCompany, {"company_num", "tax_year"},
                       PriorRenamed, {"company_num", "tax_year"}, "prev", JoinKind.LeftOuter),
    ExpandedPrior = Table.ExpandTableColumn(MergedPrior, "prev", {"prev_turnover", "prev_ct_paid"}),

    // 3. Row-level indicators (same definitions as sql/risk_indicators.sql)
    AddVatRatio = Table.AddColumn(ExpandedPrior, "vat_ratio",
                      each if [turnover] > 0 then [vat_declared] / [turnover] else null, type number),
    AddYoYTurnover = Table.AddColumn(AddVatRatio, "yoy_turnover_change",
                      each if [prev_turnover] <> null and [prev_turnover] > 0
                           then [turnover] / [prev_turnover] - 1 else null, type number),
    AddYoYCT = Table.AddColumn(AddYoYTurnover, "yoy_ct_change",
                      each if [prev_ct_paid] <> null and [prev_ct_paid] >= 5000
                           then [ct_paid] / [prev_ct_paid] - 1 else null, type number),
    AddDaysLate = Table.AddColumn(AddYoYCT, "days_late",
                      each Duration.Days((if [filed_date] = null then AsOfDate else [filed_date]) - [due_date]),
                      Int64.Type),
    AddNotFiled = Table.AddColumn(AddDaysLate, "not_filed", each if [filed_date] = null then 1 else 0, Int64.Type),
    AddStatus   = Table.AddColumn(AddNotFiled, "filing_status",
                      each if [filed_date] = null then "Not filed"
                           else if [days_late] > 60 then "Seriously late"
                           else if [days_late] > 0 then "Late" else "On time", type text),
    Sorted = Table.Sort(AddStatus, {{"company_num", Order.Ascending}, {"tax_year", Order.Ascending}})
in
    Sorted
