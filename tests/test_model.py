"""Checks the star schema that Power BI loads: keys unique, every relationship resolves, counts match the raw file."""
import csv
import json
import pathlib
import re

from jobmarket import clean, reference

ROOT = pathlib.Path(__file__).resolve().parent.parent


def rows(name):
    with open(ROOT / "data" / "model" / f"{name}.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def setup_module():
    clean.main()


def test_counts_match_the_raw_snapshot():
    raw = clean.read_raw()
    assert len(raw) == 596
    assert len(rows("FactPosting")) == 596
    assert sum(1 for r in raw if r.get("salary")) == sum(1 for r in rows("FactPosting") if r["HasSalary"] == "TRUE")


def test_keys_are_unique():
    for table, key in [("FactPosting", "PostingKey"), ("DimCompany", "CompanyKey"), ("DimCountry", "CountryCode"),
                       ("DimWorkMode", "WorkModeRaw"), ("DimSeniority", "Seniority"), ("DimSkill", "SkillKey")]:
        values = [r[key] for r in rows(table)]
        assert len(values) == len(set(values)), table
        # Power BI compares text case-insensitively, so keys must also be unique ignoring case
        assert len({v.lower() for v in values}) == len(values), table
    pairs = [(r["PostingKey"], r["SkillKey"]) for r in rows("BridgePostingSkill")]
    assert len(pairs) == len(set(pairs))


def test_every_relationship_resolves():
    fact = rows("FactPosting")
    for column, table, key in [("CompanyKey", "DimCompany", "CompanyKey"), ("CountryCode", "DimCountry", "CountryCode"),
                               ("WorkModeRaw", "DimWorkMode", "WorkModeRaw"), ("Seniority", "DimSeniority", "Seniority")]:
        keys = {r[key] for r in rows(table)}
        assert {f[column] for f in fact} <= keys, column
    skills = {r["SkillKey"] for r in rows("DimSkill")}
    postings = {r["PostingKey"] for r in fact}
    for b in rows("BridgePostingSkill"):
        assert b["SkillKey"] in skills and b["PostingKey"] in postings
    assert {r["CountryCode"] for r in rows("SecurityUserCountry")} <= {r["CountryCode"] for r in rows("DimCountry")}


def test_dates_fit_the_calendar_table():
    calendar = (ROOT / "powerbi" / "calendar.dax").read_text()
    start, end = re.findall(r"DATE \( (\d+), (\d+), (\d+) \)", calendar)
    lo, hi = "%04d-%02d-%02d" % tuple(map(int, start)), "%04d-%02d-%02d" % tuple(map(int, end))
    dates = [r["PublishedDate"] for r in rows("FactPosting")]
    assert all(lo <= d <= hi for d in dates)
    assert max(dates) <= clean.SNAPSHOT_DATE


def test_salary_midpoint():
    for r in rows("FactPosting"):
        if r["HasSalary"] == "TRUE":
            lo, hi, mid = (float(r[c]) if r[c] else None for c in ("SalaryMinUSD", "SalaryMaxUSD", "SalaryMidUSD"))
            vals = [v for v in (lo, hi) if v]
            assert mid == sum(vals) / len(vals)
        else:
            assert r["SalaryMidUSD"] == ""


def test_no_personal_data_in_security_table():
    for r in rows("SecurityUserCountry"):
        assert r["UserEmail"].endswith("@example.com")


def test_every_measure_in_the_dax_file_has_a_reference():
    dax = (ROOT / "powerbi" / "measures.dax").read_text()
    names = re.findall(r"^(?!VAR )([A-Z][A-Za-z0-9 %]+?) =\s*$", dax, flags=re.M)
    assert len(names) == 22
    expected = {row.split(",")[1] for row in (ROOT / "powerbi" / "expected_values.csv").read_text().splitlines()[1:]}
    not_checked = {"Postings Rolling 3 Months", "Salaried Postings With Skill", "Signed In As", "Countries In View"}
    for name in names:
        assert name in expected or name in not_checked, name


def test_reference_values():
    postings, users, skills = reference.load()
    out = reference.measures(postings, users, skills)
    assert out["Postings"] == 596
    assert out["Postings With Salary"] == 216
    assert out["Median Salary USD"] == 2500
    chile = reference.measures(postings, users, skills, role="Chile Only")
    assert chile["Postings"] == 480
    nobody = reference.measures(postings, users, skills, role="Country Manager", user="nobody@example.com")
    assert nobody["Postings"] is None


def test_site_data_matches_model():
    data = json.loads((ROOT / "site" / "data.json").read_text())
    assert len(data["tables"]["FactPosting"]["rows"]) == 596
    assert data["snapshotDate"] == "2026-12-11"
