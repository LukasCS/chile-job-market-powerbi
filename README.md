# Chile Job Market dashboard (Power BI)

A Power BI report on 596 real tech job postings that were open on [Get on Board](https://www.getonbrd.com) on
11 December 2026: a star schema loaded by Power Query, 22 DAX measures (many-to-many skills through a bridge
table, ranking, percentiles, time intelligence) and row-level security with one dynamic role and two static
ones. The same dashboard is rebuilt in plain JavaScript as a static page, so it can be seen with only a browser.

**See it:** https://lukascs.github.io/chile-job-market-powerbi/ (the browser copy; not published yet, it goes live
with the first push to `main`)

![The dashboard with no role: six cards, the skills asked for most and the salary by level](shots/dashboard-1.png)

## Which parts are Power BI, and which are the browser copy

| Part | Power BI (in `powerbi/`) | Browser copy (in `site/`) |
|---|---|---|
| Data model | 8 tables loaded by Power Query (`power_query/*.m`), a DAX calendar (`calendar.dax`), 7 single-direction relationships (`MODEL.md`) | the same tables as `data.json` |
| Measures | 22 DAX measures (`measures.dax`) | `measures.js`, the same rules in JavaScript |
| Row-level security | 3 roles (`rls_roles.dax`) | the "View as" list |
| Report | built in Power BI Desktop with `BUILD_STEPS.md`, saved as .pbix, exported to PDF | SVG charts drawn by `app.js` |

**Power BI Desktop has not been run yet.** It is a Windows program and this project was written on Linux. The
DAX is written but not executed. What was checked instead: every measure is written a second time in Python
(`jobmarket/reference.py`), which wrote the value each measure should show in Power BI for 10 filter contexts
(`powerbi/expected_values.csv`, 762 values), and the browser copy gives the same 762 values. Step 9 of
`BUILD_STEPS.md` compares Power BI Desktop with that file. Publishing to the Power BI service is not used: it
needs a paid plan.

## Why this proves Power BI with advanced DAX and row-level security

- **Star schema, not one flat table.** One fact table, five dimensions, a bridge table for the many-to-many
  between postings and skills, a calendar marked as date table, all relationships single direction.
- **DAX beyond sums.** `CALCULATE` with `KEEPFILTERS` and `ALL` (and why `ALL` never removes row-level
  security), `CROSSFILTER` to send a skill filter through the bridge only inside a measure, `RANKX` with dense
  ranking over `ALLSELECTED`, `TOPN` with a tie-break, `PERCENTILEX.INC`, `MEDIANX`, `DATESBETWEEN`,
  `DATESINPERIOD`, a running total, BLANK handling with `DIVIDE` and `+ 0`.
- **Row-level security.** A dynamic "Country Manager" role filters by `USERPRINCIPALNAME()` through a security
  table (with its own filter so users cannot read each other's rows), plus "Chile Only" and "Remote Roles
  Only". Each role's expected numbers are in `expected_values.csv`, so a test in Desktop's "View as" is a
  comparison, not a guess.

## The data

`data/raw/getonbrd-2026-12-11.jsonl`: 596 postings read from the documented public Get on Board API on
2026-12-11. It is the snapshot used by [latam-job-report](https://github.com/LukasCS/latam-job-report) and
[JobAtlas](https://github.com/LukasCS/jobatlas), copied unchanged (SHA-256 in `data/raw/SHA256SUMS`;
`clean.py` stops if the file changed). These are real postings. The board could not be reached from the
workspace where this project was written, so the snapshot was not read again there.

It holds titles, companies, country, remote type, level, salary (216 postings publish one, in US dollars a
month) and the board's skill tags; no posting texts and no personal data. The three users in the security table
(`analyst.chile@example.com` and so on) are invented.

It lists the postings open on one day, so the "publish month" chart shows how old the open postings are, not how
many were posted each month. Salary numbers cover only the 36 % of postings that publish one.

## Run it

```bash
pip install -r requirements.txt && python -m playwright install chromium
python tools/see_it_run.py        # rebuilds the model, all tests, the page in Chromium; exit code 0 = works
python -m http.server -d site     # the browser copy on http://localhost:8000
```

Building the .pbix: follow `powerbi/BUILD_STEPS.md` in Power BI Desktop (free, Windows).

## What was run, and the numbers

All on 2026-12-16, Linux, Python 3.13.18, Node 22.23.5; the browser checks in the
`mcr.microsoft.com/playwright/python:v1.66.0-noble` image (Python 3.12.3, Playwright 1.66.0, its Chromium).

`python tools/see_it_run.py`:

```
ok   clean.py rebuilds the model from the raw snapshot  (FactPosting            596 rows)
ok   reference.py writes the same expected values as committed  (wrote 762 expected values to powerbi/expected_values.csv)
ok   Python tests  (9 passed in 0.15s)
ok   browser measures equal the Python reference (Node)  (762 of 762 expected values equal)
ok   site/app.js parses
ok   page loads the data model  (0.10 s, 596 postings in view)
ok   page equals expected values: No role  (Postings card 596)
ok   page equals expected values: Role: Chile Only  (Postings card 480)
ok   page equals expected values: Role: Country Manager, user analyst.andes@example.com  (Postings card 24)
ok   page equals expected values: Role: Chile Only, slicer Seniority = junior  (Postings card 42)
ok   page equals expected values: Role: Country Manager, user nobody@example.com  (Postings card (blank))
ok   clicking a skill bar shows its salary  (Python: rank 1, 69 salaried postings, median $2,650, premium 6.0% over all salaried postings in view.)
ok   skills chart draws the top 15  (15 bars)
ok   premium table lists skills with 10 or more salaried postings  (31 rows)
ok   page says it is the browser copy and where the Power BI parts are
ok   no script errors on the page

16 of 16 checks passed
```

`python tools/prove.py` re-measures these (all from the data, no timing):

| Number | Value |
|---|---:|
| Postings / companies / skill tags / posting-skill rows | 596 / 151 / 981 / 4,693 |
| Postings with a salary | 216 |
| Median salary, all salaried postings (USD a month) | 2,500 (middle half 2,000 to 3,750) |
| Median salary junior / semi senior / senior / lead | 1,350 / 2,150 / 3,350 / 4,450 |
| Postings seen by role Chile Only / Country Manager as analyst.andes@example.com | 480 / 24 |
| Expected values in `expected_values.csv` that the browser copy matches | 762 of 762 |

## Tested versions

Python 3.13.18 (and 3.12.3 in the browser image), Node 22.23.5, Playwright 1.66.0 with its Chromium,
pytest 9.1.1. Power BI Desktop: not run yet.

## Not run yet

- **Power BI Desktop**: the .pbix, the DAX in Power BI, the roles in "View as", the PDF export and the
  Power BI screenshots. All of `BUILD_STEPS.md` is for the laptop. The page shows the Power BI screenshots once
  they are listed in `site/pbix/manifest.json`.
- `Postings Rolling 3 Months`, `Salaried Postings With Skill` (only as a table column), `Signed In As` and
  `Countries In View` have no row in `expected_values.csv`.
- Object-level security (hiding the salary column): needs an external tool; not done.
- Fresh data from the board: getonbrd.com was blocked from the build workspace.
- The GitHub Actions workflow: nothing was pushed. Action commit SHAs were not checked against GitHub from the
  build workspace; check them before the first push.

## Layout

```
data/raw/            the snapshot and its SHA-256
data/model/          the 8 CSV tables (python -m jobmarket.clean)
jobmarket/           clean.py (star schema), reference.py (every measure in Python, expected values)
powerbi/             MODEL.md, power_query/*.m, calendar.dax, measures.dax, rls_roles.dax, BUILD_STEPS.md,
                     expected_values.csv
site/                the browser copy (index.html, app.js, measures.js, data.json, pbix/manifest.json)
tests/               Python model tests, Node test of the browser measures
tools/               see_it_run.py, prove.py, shots.py
shots/               screenshots of the real page, 1280x800
```
