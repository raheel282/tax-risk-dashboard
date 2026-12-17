// Query name: Sector
let
    Source   = Csv.Document(File.Contents(ProjectFolder & "\data\raw\sector_reference.csv"),
                   [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {
                   {"sector_code", type text}, {"sector_name", type text}, {"nace_section", type text},
                   {"typical_vat_ratio", type number}, {"typical_margin", type number}}, "en-IE")
in
    Typed
