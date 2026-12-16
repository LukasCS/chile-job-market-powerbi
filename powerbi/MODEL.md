# Data model

A star schema with one fact table, five dimensions, one bridge table for the many-to-many skills, a calendar
made in DAX, and one security table for dynamic row-level security. All files are in `data/model/`, written by
`python -m jobmarket.clean` from the raw snapshot in `data/raw/`.

| Table | Rows | Key | What one row is |
|---|---:|---|---|
| FactPosting | 596 | PostingKey | one job posting open on Get on Board on 2026-12-11 |
| DimCompany | 151 | CompanyKey | one company |
| DimCountry | 13 | CountryCode | one country (ISO 3166 two-letter code) with a region |
| DimWorkMode | 4 | WorkModeRaw | one of the board's remote values, grouped into Remote / Hybrid / On-site |
| DimSeniority | 5 | Seniority | junior, semi senior, senior, lead, not given |
| DimSkill | 981 | SkillKey | one skill tag from the board |
| BridgePostingSkill | 4,693 | (PostingKey, SkillKey) | one skill asked for by one posting |
| SecurityUserCountry | 7 | (UserEmail, CountryCode) | one invented user allowed to see one country |
| DimDate | 2025-01-01 to 2026-12-31 | Date | one day (calculated table, `calendar.dax`) |

Row counts come from `python -m jobmarket.clean` (run on 2026-12-16).

## Relationships

| From (many side) | To (one side) | Cardinality | Cross filter direction | Active |
|---|---|---|---|---|
| FactPosting[CompanyKey] | DimCompany[CompanyKey] | many to one | single | yes |
| FactPosting[CountryCode] | DimCountry[CountryCode] | many to one | single | yes |
| FactPosting[WorkModeRaw] | DimWorkMode[WorkModeRaw] | many to one | single | yes |
| FactPosting[Seniority] | DimSeniority[Seniority] | many to one | single | yes |
| FactPosting[PublishedDate] | DimDate[Date] | many to one | single | yes |
| BridgePostingSkill[PostingKey] | FactPosting[PostingKey] | many to one | single (FactPosting filters the bridge) | yes |
| BridgePostingSkill[SkillKey] | DimSkill[SkillKey] | many to one | single | yes |

SecurityUserCountry has **no** relationship. The dynamic role reads it with `CALCULATETABLE` instead, so it
never filters anything by accident.

Every relationship is single direction on purpose. The skill measures turn the bridge to both directions with
`CROSSFILTER` only inside the measure (see `measures.dax`). A model-wide both-direction relationship would let a
skill slicer filter every visual and would make the security filters travel in ways that are hard to follow.

## Columns to hide and sort

- Hide: every key column on the fact and bridge tables, `FactPosting[WorkModeRaw]`, the whole of
  `BridgePostingSkill` and `SecurityUserCountry`.
- Sort by column: `DimWorkMode[WorkMode]` by `WorkModeSort`; `DimSeniority[Seniority]` by `SenioritySort`.
- Mark `DimDate` as a date table (column `Date`).
- Data category: `FactPosting[Url]` as Web URL.

## Where the data comes from

`data/raw/getonbrd-2026-12-11.jsonl`: 596 postings read from the public Get on Board API on 2026-12-11. It is
the snapshot that the projects latam-job-report and JobAtlas use, copied unchanged (SHA-256 in
`data/raw/SHA256SUMS`; `clean.py` refuses to run if the file changed). It has titles, companies, country,
remote type, level, salary (216 postings, in US dollars a month) and the board's skill tags. It has no posting
texts and no personal data. The country is the one the board lists for the posting.

Because it lists the postings that were **open** on one day, the publish month shows how old the open postings
are, not how many were posted each month over time.
