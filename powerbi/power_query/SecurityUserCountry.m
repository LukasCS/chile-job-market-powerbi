// Power Query (M) for the table SecurityUserCountry. Paste into Advanced Editor of a blank query named SecurityUserCountry.
// ModelFolder is a text parameter holding the full path of data\model (see BUILD_STEPS.md, step 2).
let
    Source = Csv.Document(
        File.Contents(ModelFolder & "\SecurityUserCountry.csv"),
        [Delimiter = ",", Columns = 2, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // empty cells (posting without a salary) become null before the types are set
    Blanks = Table.TransformColumns(Promoted, {}, each if _ = "" then null else _),
    Typed = Table.TransformColumnTypes(Blanks, {
        {"UserEmail", type text},
        {"CountryCode", type text}
    }, "en-US")
in
    Typed
