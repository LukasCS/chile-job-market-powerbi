"""Turns the raw Get on Board snapshot into the star schema that Power BI and the browser page both read.

Output (data/model/):
  FactPosting.csv          one row per posting
  DimCompany.csv           one row per company
  DimCountry.csv           one row per country code, with a region
  DimWorkMode.csv          the board's remote values grouped into Remote / Hybrid / On-site
  DimSeniority.csv         levels with a sort order
  DimSkill.csv             one row per skill tag
  BridgePostingSkill.csv   posting to skill (many to many)
  SecurityUserCountry.csv  invented user names for the dynamic row-level security role
and site/data.json (the same tables, compact, for the browser copy).

Run: python -m jobmarket.clean
"""
import csv
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "getonbrd-2026-12-11.jsonl"
RAW_SHA256 = "29abdfb9f37ba4e3124e1b01cdf209899b8d47cee6c5b83b3bcfb6322c5d0303"
MODEL = ROOT / "data" / "model"
SITE_DATA = ROOT / "site" / "data.json"
SNAPSHOT_DATE = "2026-12-11"

COUNTRY_NAMES = {
    "argentina": "AR", "canada": "CA", "chile": "CL", "colombia": "CO", "costa rica": "CR", "ecuador": "EC",
    "el salvador": "SV", "guatemala": "GT", "mexico": "MX", "peru": "PE", "united kingdom": "GB",
    "united states": "US", "uruguay": "UY",
}
COUNTRY_LABEL = {
    "AR": "Argentina", "CA": "Canada", "CL": "Chile", "CO": "Colombia", "CR": "Costa Rica", "EC": "Ecuador",
    "SV": "El Salvador", "GT": "Guatemala", "MX": "Mexico", "PE": "Peru", "GB": "United Kingdom",
    "US": "United States", "UY": "Uruguay", "??": "Not given",
}
REGION = {"CL": "Chile", "US": "North America", "CA": "North America", "GB": "Europe", "??": "Not given"}
WORK_MODE = {"remote": "Remote", "fully remote": "Remote", "hybrid": "Hybrid", "onsite": "On-site"}
WORK_MODE_ORDER = {"Remote": 1, "Hybrid": 2, "On-site": 3, "Not given": 9}
SENIORITY_ORDER = {"junior": 1, "semi senior": 2, "senior": 3, "lead": 4, "not given": 9}

# Invented users for the dynamic row-level security role. Not real people; example.com is reserved for examples.
SECURITY_USERS = [
    ("analyst.chile@example.com", "CL"),
    ("analyst.andes@example.com", "PE"),
    ("analyst.andes@example.com", "CO"),
    ("analyst.andes@example.com", "EC"),
    ("analyst.north@example.com", "US"),
    ("analyst.north@example.com", "CA"),
    ("analyst.north@example.com", "MX"),
]


def country_code(value):
    if not value:
        return "??"
    v = value.strip()
    if len(v) == 2:
        return v.upper()
    return COUNTRY_NAMES.get(v.lower(), "??")


def region(code):
    return REGION.get(code, "Rest of Latin America")


def salary_mid(salary):
    if not salary or salary.get("currency") != "USD" or salary.get("period") != "month":
        return None, None, None
    lo, hi = salary.get("min"), salary.get("max")
    values = [v for v in (lo, hi) if v]
    if not values:
        return None, None, None
    return lo, hi, sum(values) / len(values)


def read_raw(path=RAW):
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != RAW_SHA256:
        raise SystemExit(f"raw snapshot changed: sha256 {digest}, expected {RAW_SHA256}")
    return [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]


def build(rows):
    companies = sorted({(r.get("company") or "").strip() or "Not given" for r in rows})
    company_key = {name: i + 1 for i, name in enumerate(companies)}
    skills = sorted({t.strip() for r in rows for t in r["tags"] if t.strip()}, key=lambda s: (s.lower(), s))
    skill_key = {name: i + 1 for i, name in enumerate(skills)}

    facts, bridge = [], []
    seen_ids = set()
    for n, r in enumerate(rows, start=1):
        if r["source_id"] in seen_ids:
            raise SystemExit(f"duplicate posting {r['source_id']}")
        seen_ids.add(r["source_id"])
        lo, hi, mid = salary_mid(r.get("salary"))
        tags = []
        for t in r["tags"]:
            t = t.strip()
            if t and t not in tags:
                tags.append(t)
        facts.append({
            "PostingKey": n,
            "SourceId": r["source_id"],
            "Title": r["title"].strip(),
            "CompanyKey": company_key[(r.get("company") or "").strip() or "Not given"],
            "CountryCode": country_code(r.get("country")),
            "WorkModeRaw": (r.get("remote") or "not given").lower(),
            "Seniority": (r.get("seniority") or "not given").lower(),
            "PublishedDate": (r.get("published_at") or "")[:10],
            "SalaryMinUSD": lo if lo is not None else "",
            "SalaryMaxUSD": hi if hi is not None else "",
            "SalaryMidUSD": mid if mid is not None else "",
            "HasSalary": "TRUE" if mid is not None else "FALSE",
            "SkillCount": len(tags),
            "Url": r["url"],
        })
        for t in tags:
            bridge.append({"PostingKey": n, "SkillKey": skill_key[t]})

    codes = sorted({f["CountryCode"] for f in facts} | {c for _, c in SECURITY_USERS})
    tables = {
        "FactPosting": facts,
        "DimCompany": [{"CompanyKey": k, "Company": name} for name, k in company_key.items()],
        "DimCountry": [{"CountryCode": c, "Country": COUNTRY_LABEL[c], "Region": region(c)} for c in codes],
        "DimWorkMode": [
            {"WorkModeRaw": raw, "WorkMode": WORK_MODE.get(raw, "Not given"),
             "WorkModeSort": WORK_MODE_ORDER[WORK_MODE.get(raw, "Not given")]}
            for raw in sorted({f["WorkModeRaw"] for f in facts})
        ],
        "DimSeniority": [
            {"Seniority": s, "SenioritySort": SENIORITY_ORDER[s]}
            for s in sorted({f["Seniority"] for f in facts}, key=lambda s: SENIORITY_ORDER[s])
        ],
        "DimSkill": [{"SkillKey": k, "Skill": name} for name, k in skill_key.items()],
        "BridgePostingSkill": bridge,
        "SecurityUserCountry": [{"UserEmail": u, "CountryCode": c} for u, c in SECURITY_USERS],
    }
    return tables


def write_model(tables, out=MODEL):
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with open(out / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


def site_payload(tables):
    """Column-oriented copy of the model for the browser (smaller than row objects)."""
    payload = {"snapshotDate": SNAPSHOT_DATE, "source": "Get on Board public API, read 2026-12-11", "tables": {}}
    for name, rows in tables.items():
        cols = list(rows[0].keys())
        payload["tables"][name] = {"columns": cols, "rows": [[r[c] for c in cols] for r in rows]}
    return payload


def main():
    rows = read_raw()
    tables = build(rows)
    write_model(tables)
    SITE_DATA.parent.mkdir(parents=True, exist_ok=True)
    SITE_DATA.write_text(json.dumps(site_payload(tables), separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    for name, t in tables.items():
        print(f"{name:20s} {len(t):5d} rows")


if __name__ == "__main__":
    main()
