// Power Query (M) for the table FactPosting. Paste into Advanced Editor of a blank query named FactPosting.
// ModelFolder is a text parameter holding the full path of data\model (see BUILD_STEPS.md, step 2).
let
    Source = Csv.Document(
        File.Contents(ModelFolder & "\FactPosting.csv"),
        [Delimiter = ",", Columns = 14, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // empty cells (posting without a salary) become null before the types are set
    Blanks = Table.TransformColumns(Promoted, {}, each if _ = "" then null else _),
    Typed = Table.TransformColumnTypes(Blanks, {
        {"PostingKey", Int64.Type},
        {"SourceId", type text},
        {"Title", type text},
        {"CompanyKey", Int64.Type},
        {"CountryCode", type text},
        {"WorkModeRaw", type text},
        {"Seniority", type text},
        {"PublishedDate", type date},
        {"SalaryMinUSD", type number},
        {"SalaryMaxUSD", type number},
        {"SalaryMidUSD", type number},
        {"HasSalary", type logical},
        {"SkillCount", Int64.Type},
        {"Url", type text}
    }, "en-US")
in
    Typed
