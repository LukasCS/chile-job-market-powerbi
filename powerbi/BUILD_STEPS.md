# Building the .pbix in Power BI Desktop

Power BI Desktop is free and runs on Windows. Nothing here needs a Power BI account or a paid plan: the
report is built and saved locally, and nothing is published to the Power BI service (publishing to the web
needs a paid plan). These steps have not been carried out yet; the laptop session does them.

Tested version: not tested yet. Write the Power BI Desktop version (Help > About) into the README when done.

## 1. Get the data files

```
python -m jobmarket.clean        # writes data/model/*.csv
python -m jobmarket.reference    # writes powerbi/expected_values.csv
```

## 2. Folder parameter

Home > Transform data > Manage parameters > New parameter:
- Name `ModelFolder`, type Text, current value the full path of `data\model`,
  for example `D:\repos\chile-job-market-powerbi\data\model` (no backslash at the end).

## 3. Load the eight tables

For each file in `powerbi/power_query/` (FactPosting, DimCompany, DimCountry, DimWorkMode, DimSeniority,
DimSkill, BridgePostingSkill, SecurityUserCountry):
Home > New source > Blank query, rename the query to the file name without `.m`, Advanced editor, paste the
file, Done. Check that the column types in the preview match the `Typed` step. Close & Apply.

Expected row counts after loading: see the table in `MODEL.md` (596 postings, 4,693 bridge rows).

## 4. Calendar

Modeling > New table, paste `powerbi/calendar.dax`. Table tools > Mark as date table > column `Date`.
Sort `Month Name` by `Year Month Sort`.

## 5. Relationships

Model view. Delete any relationship Power BI made by itself, then create the seven in `MODEL.md` exactly
(all single direction, all many to one). SecurityUserCountry gets none. Hide the columns listed in `MODEL.md`
and set the two sort-by columns.

## 6. Measures

Home > Enter data > a one-column table named `_Measures`, load it. Then for each measure in
`powerbi/measures.dax`: select `_Measures`, New measure, paste the measure (name line and expression), set the
format string written at the top of the file. Hide the placeholder column of `_Measures`.

## 7. Row-level security

Modeling > Manage roles. Create the three roles in `powerbi/rls_roles.dax` with the filter expressions on the
tables named there (switch the filter editor to DAX).

## 8. Report page (same layout as the browser copy in site/)

| Visual | Fields |
|---|---|
| 6 cards | Postings, Companies Hiring, Salary Disclosure %, Median Salary USD (with Salary P25 USD and Salary P75 USD as the reference label), Postings Published Last 30 Days, Median Posting Age Days |
| Slicers | DimCountry[Region], DimWorkMode[WorkMode], DimSeniority[Seniority] |
| Bar chart "Skills asked for most" | Y axis DimSkill[Skill]; X axis Postings Requiring Skill; tooltips Skill Share %, Skill Rank, Median Salary With Skill; visual filter Top N 15 by Postings Requiring Skill |
| Clustered bar "Salary by level" | Y axis DimSeniority[Seniority]; X axis Median Salary USD; tooltips Salary P25 USD, Salary P75 USD, Postings With Salary |
| Line and clustered column "Open postings by publish month" | X axis DimDate[Month Name]; columns Postings; line Postings Cumulative |
| 100 % stacked bar "Work mode by region" | Y axis DimCountry[Region]; X axis Postings; legend DimWorkMode[WorkMode] |
| Table "Skill salary premium" | DimSkill[Skill], Salaried Postings With Skill, Median Salary With Skill, Salary Premium vs All %; visual filter Salaried Postings With Skill is 10 or more |
| Card "Viewing as" | Signed In As, Countries In View |

## 9. Check the numbers

For each context in `powerbi/expected_values.csv`:
- "No role": no role ticked. Compare the cards, the top 10 skills, the level bars and the month columns.
- "Role: ...": Modeling > View as > tick the role. For Country Manager also tick "Other user" and type the
  address in the context name (for example `analyst.andes@example.com`).
- "..., slicer ...": set the slicer as written.

Every value should match to the shown decimals (percentages are fractions in the file: 0.362416 = 36.2 %).
Write what matched, and any difference, into the README under "Power BI Desktop run".

## 10. Screenshots and the file

- Save as `powerbi/ChileJobMarket.pbix`.
- File > Export > Export to PDF is free and local: save `powerbi/ChileJobMarket.pdf`.
- Take 1280x800 screenshots of the report page (no role, Chile Only, and Country Manager as
  analyst.andes@example.com) into `site/pbix/` as `pbix-1.png`, `pbix-2.png`, `pbix-3.png`, and list them in
  `site/pbix/manifest.json` (`"shots": ["pbix-1.png", "pbix-2.png", "pbix-3.png"]`). The browser page then shows
  them in its "Power BI Desktop screenshots" section.
