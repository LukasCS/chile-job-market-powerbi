// Power Query (M) for the table DimSeniority. Paste into Advanced Editor of a blank query named DimSeniority.
// ModelFolder is a text parameter holding the full path of data\model (see BUILD_STEPS.md, step 2).
let
    Source = Csv.Document(
        File.Contents(ModelFolder & "\DimSeniority.csv"),
        [Delimiter = ",", Columns = 2, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // empty cells (posting without a salary) become null before the types are set
    Blanks = Table.TransformColumns(Promoted, {}, each if _ = "" then null else _),
    Typed = Table.TransformColumnTypes(Blanks, {
        {"Seniority", type text},
        {"SenioritySort", Int64.Type}
    }, "en-US")
in
    Typed
