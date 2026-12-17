// Query name: BenfordDigits
// Observed vs expected first-digit shares of each company's purchase invoices (from v_benford_digits).
let
    Source   = Csv.Document(File.Contents(ProjectFolder & "\output\powerbi\benford_digits.csv"),
                   [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {
                   {"company_num", Int64.Type}, {"digit", Int64.Type}, {"observed_count", Int64.Type},
                   {"observed_share", type number}, {"expected_share", type number}}, "en-US")
in
    Typed
