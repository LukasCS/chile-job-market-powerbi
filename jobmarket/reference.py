"""Python reference for every DAX measure in powerbi/measures.dax.

Power BI cannot run in this workspace, so each measure is written a second time here, in plain Python, with
the same filter rules (row-level security first, then slicers). `python -m jobmarket.reference` writes
powerbi/expected_values.csv: the value each card and visual should show in Power BI Desktop for a set of
filter contexts. The browser copy (site/measures.js) is a third copy, and tests/measures.test.mjs checks
that it gives the same numbers as this file.
"""
import csv
import datetime as dt
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL = ROOT / "data" / "model"
EXPECTED = ROOT / "powerbi" / "expected_values.csv"
SNAPSHOT = dt.date(2026, 12, 11)
LAST_30_START = SNAPSHOT - dt.timedelta(days=29)


def read(name):
    with open(MODEL / f"{name}.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load():
    m = {name: read(name) for name in (
        "FactPosting", "DimCompany", "DimCountry", "DimWorkMode", "DimSeniority", "DimSkill",
        "BridgePostingSkill", "SecurityUserCountry")}
    country = {r["CountryCode"]: r for r in m["DimCountry"]}
    mode = {r["WorkModeRaw"]: r["WorkMode"] for r in m["DimWorkMode"]}
    skill = {r["SkillKey"]: r["Skill"] for r in m["DimSkill"]}
    skills_of = {}
    for b in m["BridgePostingSkill"]:
        skills_of.setdefault(b["PostingKey"], []).append(skill[b["SkillKey"]])
    postings = []
    for f in m["FactPosting"]:
        postings.append({
            "key": f["PostingKey"],
            "company": f["CompanyKey"],
            "country": f["CountryCode"],
            "region": country[f["CountryCode"]]["Region"],
            "mode": mode[f["WorkModeRaw"]],
            "seniority": f["Seniority"],
            "published": dt.date.fromisoformat(f["PublishedDate"]),
            "salary": float(f["SalaryMidUSD"]) if f["SalaryMidUSD"] else None,
            "skills": skills_of.get(f["PostingKey"], []),
        })
    users = {}
    for r in m["SecurityUserCountry"]:
        users.setdefault(r["UserEmail"], set()).add(r["CountryCode"])
    return postings, users, [r["Skill"] for r in m["DimSkill"]]


# Row-level security roles, as in powerbi/rls_roles.dax
def role_filter(role, user, users):
    if role is None:
        return lambda p: True
    if role == "Chile Only":
        return lambda p: p["country"] == "CL"
    if role == "Remote Roles Only":
        return lambda p: p["mode"] == "Remote"
    if role == "Country Manager":
        allowed = users.get(user, set())
        return lambda p: p["country"] in allowed
    raise ValueError(role)


def slicer_filter(slicers):
    def keep(p):
        for field, value in (slicers or {}).items():
            if p[field] != value:
                return False
        return True
    return keep


def median(values):
    v = sorted(values)
    if not v:
        return None
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def percentile_inc(values, p):
    """PERCENTILEX.INC / Excel PERCENTILE.INC: linear interpolation at rank p*(n-1)."""
    v = sorted(values)
    if not v:
        return None
    pos = p * (len(v) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(v) - 1)
    return v[lo] + (v[hi] - v[lo]) * (pos - lo)


def cnt(n):
    """COUNTROWS, DISTINCTCOUNT and CALCULATE over them give BLANK, not 0, when no row is left."""
    return n if n else None


def divide(a, b):
    """DAX DIVIDE: blank when the denominator is zero or blank."""
    if a is None or not b:
        return None
    return a / b


def measures(postings, users, all_skills, role=None, user=None, slicers=None):
    visible = [p for p in postings if role_filter(role, user, users)(p)]
    ctx = [p for p in visible if slicer_filter(slicers)(p)]
    salaries = [p["salary"] for p in ctx if p["salary"] is not None]
    out = {}
    out["Postings"] = cnt(len(ctx))
    out["Companies Hiring"] = cnt(len({p["company"] for p in ctx}))
    out["Postings With Salary"] = cnt(len(salaries))
    # the DAX adds + 0 to the numerator, so a context with postings but no salary shows 0 %, not blank
    out["Salary Disclosure %"] = divide(len(salaries), cnt(len(ctx)))
    out["Median Salary USD"] = median(salaries)
    out["Salary P25 USD"] = percentile_inc(salaries, 0.25)
    out["Salary P75 USD"] = percentile_inc(salaries, 0.75)
    out["Postings % of All"] = divide(cnt(len(ctx)), cnt(len(visible)))
    out["Remote Share %"] = divide(sum(1 for p in ctx if p["mode"] == "Remote"), cnt(len(ctx)))
    out["Postings Published Last 30 Days"] = cnt(sum(1 for p in ctx if LAST_30_START <= p["published"] <= SNAPSHOT))
    out["Median Posting Age Days"] = median([(SNAPSHOT - p["published"]).days for p in ctx])

    counts = {}
    for p in ctx:
        for s in p["skills"]:
            counts[s] = counts.get(s, 0) + 1
    if counts:
        best = max(counts.values())
        out["Top Skill"] = min((s for s, c in counts.items() if c == best), key=str.lower)
    else:
        out["Top Skill"] = None

    # Dense rank over every skill in the model, as RANKX(ALLSELECTED(DimSkill[Skill]), ..., DESC, Dense)
    distinct = sorted(set(counts.values()), reverse=True)
    rank = {c: i + 1 for i, c in enumerate(distinct)}
    overall_median = out["Median Salary USD"]
    per_skill = {}
    for s, c in counts.items():
        with_skill = [p["salary"] for p in ctx if s in p["skills"] and p["salary"] is not None]
        m = median(with_skill)
        per_skill[s] = {
            "Postings Requiring Skill": c,
            "Skill Share %": divide(c, len(ctx)),
            "Skill Rank": rank[c],
            "Salaried Postings With Skill": len(with_skill),
            "Median Salary With Skill": m,
            "Salary Premium vs All %": divide(None if m is None or overall_median is None else m - overall_median,
                                              overall_median),
        }
    out["skills"] = per_skill

    per_level = {}
    for level in ("junior", "semi senior", "senior", "lead"):
        vals = [p["salary"] for p in ctx if p["seniority"] == level and p["salary"] is not None]
        per_level[level] = {"Postings": cnt(sum(1 for p in ctx if p["seniority"] == level)),
                            "Median Salary USD": median(vals),
                            "Salary P25 USD": percentile_inc(vals, 0.25),
                            "Salary P75 USD": percentile_inc(vals, 0.75)}
    out["seniority"] = per_level

    months = {}
    for p in ctx:
        k = p["published"].strftime("%Y-%m")
        months[k] = months.get(k, 0) + 1
    running, per_month = 0, {}
    for k in sorted(months):
        running += months[k]
        per_month[k] = {"Postings": months[k], "Postings Cumulative": running}
    out["months"] = per_month
    return out


CONTEXTS = [
    ("No role", None, None, None),
    ("Role: Chile Only", "Chile Only", None, None),
    ("Role: Remote Roles Only", "Remote Roles Only", None, None),
    ("Role: Country Manager, user analyst.chile@example.com", "Country Manager", "analyst.chile@example.com", None),
    ("Role: Country Manager, user analyst.andes@example.com", "Country Manager", "analyst.andes@example.com", None),
    ("Role: Country Manager, user analyst.north@example.com", "Country Manager", "analyst.north@example.com", None),
    ("Role: Country Manager, user nobody@example.com", "Country Manager", "nobody@example.com", None),
    ("No role, slicer Seniority = senior", None, None, {"seniority": "senior"}),
    ("No role, slicer Work mode = Hybrid", None, None, {"mode": "Hybrid"}),
    ("Role: Chile Only, slicer Seniority = junior", "Chile Only", None, {"seniority": "junior"}),
]

CARD_MEASURES = [
    "Postings", "Companies Hiring", "Postings With Salary", "Salary Disclosure %", "Median Salary USD",
    "Salary P25 USD", "Salary P75 USD", "Postings % of All", "Remote Share %", "Postings Published Last 30 Days",
    "Median Posting Age Days", "Top Skill",
]


def fmt(v):
    if v is None:
        return "(blank)"
    if isinstance(v, float):
        return f"{v:.6f}".rstrip("0").rstrip(".")
    return str(v)


def expected_rows():
    postings, users, all_skills = load()
    rows = []
    for label, role, user, slicers in CONTEXTS:
        out = measures(postings, users, all_skills, role, user, slicers)
        for name in CARD_MEASURES:
            rows.append((label, name, "", fmt(out[name])))
        top = sorted(out["skills"].items(), key=lambda kv: (-kv[1]["Postings Requiring Skill"], kv[0].lower()))[:10]
        for s, vals in top:
            for name in ("Postings Requiring Skill", "Skill Share %", "Skill Rank", "Median Salary With Skill",
                         "Salary Premium vs All %"):
                rows.append((label, name, f"Skill = {s}", fmt(vals[name])))
        for level, vals in out["seniority"].items():
            for name, v in vals.items():
                rows.append((label, name, f"Seniority = {level}", fmt(v)))
        if label == "No role":
            for month, vals in out["months"].items():
                for name, v in vals.items():
                    rows.append((label, name, f"Month = {month}", fmt(v)))
    return rows


def main():
    rows = expected_rows()
    EXPECTED.parent.mkdir(parents=True, exist_ok=True)
    with open(EXPECTED, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["Context", "Measure", "Visual row", "Expected value"])
        w.writerows(rows)
    print(f"wrote {len(rows)} expected values to {EXPECTED.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
