// The DAX measures of powerbi/measures.dax, written a third time in plain JavaScript for the browser copy.
// Same rules as jobmarket/reference.py: row-level security role first, then slicers; BLANK is null.
// tests/measures.test.mjs checks every value in powerbi/expected_values.csv against this file.

export const SNAPSHOT = '2026-12-11';
const DAY = 86400000;
const snapshotMs = Date.parse(SNAPSHOT + 'T00:00:00Z');
const last30StartMs = snapshotMs - 29 * DAY;

function table(data, name) {
  const t = data.tables[name];
  return t.rows.map((r) => Object.fromEntries(t.columns.map((c, i) => [c, r[i]])));
}

export function loadModel(data) {
  const country = Object.fromEntries(table(data, 'DimCountry').map((r) => [r.CountryCode, r]));
  const mode = Object.fromEntries(table(data, 'DimWorkMode').map((r) => [r.WorkModeRaw, r.WorkMode]));
  const skill = Object.fromEntries(table(data, 'DimSkill').map((r) => [r.SkillKey, r.Skill]));
  const company = Object.fromEntries(table(data, 'DimCompany').map((r) => [r.CompanyKey, r.Company]));
  const skillsOf = new Map();
  for (const b of table(data, 'BridgePostingSkill')) {
    if (!skillsOf.has(b.PostingKey)) skillsOf.set(b.PostingKey, []);
    skillsOf.get(b.PostingKey).push(skill[b.SkillKey]);
  }
  const postings = table(data, 'FactPosting').map((f) => ({
    key: f.PostingKey,
    title: f.Title,
    company: f.CompanyKey,
    companyName: company[f.CompanyKey],
    country: f.CountryCode,
    countryName: country[f.CountryCode].Country,
    region: country[f.CountryCode].Region,
    mode: mode[f.WorkModeRaw],
    seniority: f.Seniority,
    published: f.PublishedDate,
    publishedMs: Date.parse(f.PublishedDate + 'T00:00:00Z'),
    salary: f.SalaryMidUSD === '' ? null : Number(f.SalaryMidUSD),
    skills: skillsOf.get(f.PostingKey) || [],
    url: f.Url,
  }));
  const users = {};
  for (const r of table(data, 'SecurityUserCountry')) {
    (users[r.UserEmail] ||= new Set()).add(r.CountryCode);
  }
  return { postings, users };
}

export const ROLES = {
  'Chile Only': () => (p) => p.country === 'CL',
  'Remote Roles Only': () => (p) => p.mode === 'Remote',
  'Country Manager': (user, users) => {
    const allowed = users[user] || new Set();
    return (p) => allowed.has(p.country);
  },
};

export function median(values) {
  const v = [...values].sort((a, b) => a - b);
  if (!v.length) return null;
  const n = v.length;
  return n % 2 ? v[(n - 1) / 2] : (v[n / 2 - 1] + v[n / 2]) / 2;
}

export function percentileInc(values, p) {
  const v = [...values].sort((a, b) => a - b);
  if (!v.length) return null;
  const pos = p * (v.length - 1);
  const lo = Math.floor(pos);
  const hi = Math.min(lo + 1, v.length - 1);
  return v[lo] + (v[hi] - v[lo]) * (pos - lo);
}

const cnt = (n) => (n ? n : null);
const divide = (a, b) => (a === null || a === undefined || !b ? null : a / b);
const lowerCompare = (a, b) => (a.toLowerCase() < b.toLowerCase() ? -1 : a.toLowerCase() > b.toLowerCase() ? 1 : 0);

export const LEVELS = ['junior', 'semi senior', 'senior', 'lead'];

export function measures(model, { role = null, user = null, slicers = {} } = {}) {
  const roleKeep = role ? ROLES[role](user, model.users) : () => true;
  const visible = model.postings.filter(roleKeep);
  const ctx = visible.filter((p) => Object.entries(slicers).every(([f, v]) => v === undefined || v === null || p[f] === v));
  const salaries = ctx.filter((p) => p.salary !== null).map((p) => p.salary);
  const out = {};
  out['Postings'] = cnt(ctx.length);
  out['Companies Hiring'] = cnt(new Set(ctx.map((p) => p.company)).size);
  out['Postings With Salary'] = cnt(salaries.length);
  out['Salary Disclosure %'] = divide(salaries.length, cnt(ctx.length));
  out['Median Salary USD'] = median(salaries);
  out['Salary P25 USD'] = percentileInc(salaries, 0.25);
  out['Salary P75 USD'] = percentileInc(salaries, 0.75);
  out['Postings % of All'] = divide(cnt(ctx.length), cnt(visible.length));
  out['Remote Share %'] = divide(ctx.filter((p) => p.mode === 'Remote').length, cnt(ctx.length));
  out['Postings Published Last 30 Days'] = cnt(ctx.filter((p) => p.publishedMs >= last30StartMs && p.publishedMs <= snapshotMs).length);
  out['Median Posting Age Days'] = median(ctx.map((p) => Math.round((snapshotMs - p.publishedMs) / DAY)));

  const counts = new Map();
  for (const p of ctx) for (const s of p.skills) counts.set(s, (counts.get(s) || 0) + 1);
  if (counts.size) {
    const best = Math.max(...counts.values());
    out['Top Skill'] = [...counts].filter(([, c]) => c === best).map(([s]) => s).sort(lowerCompare)[0];
  } else {
    out['Top Skill'] = null;
  }
  const distinct = [...new Set(counts.values())].sort((a, b) => b - a);
  const rank = new Map(distinct.map((c, i) => [c, i + 1]));
  const overall = out['Median Salary USD'];
  const skills = {};
  for (const [s, c] of counts) {
    const withSkill = ctx.filter((p) => p.salary !== null && p.skills.includes(s)).map((p) => p.salary);
    const m = median(withSkill);
    skills[s] = {
      'Postings Requiring Skill': c,
      'Skill Share %': divide(c, ctx.length),
      'Skill Rank': rank.get(c),
      'Salaried Postings With Skill': withSkill.length,
      'Median Salary With Skill': m,
      'Salary Premium vs All %': m === null || overall === null ? null : divide(m - overall, overall),
    };
  }
  out.skills = skills;

  const seniority = {};
  for (const level of LEVELS) {
    const vals = ctx.filter((p) => p.seniority === level && p.salary !== null).map((p) => p.salary);
    seniority[level] = {
      'Postings': cnt(ctx.filter((p) => p.seniority === level).length),
      'Median Salary USD': median(vals),
      'Salary P25 USD': percentileInc(vals, 0.25),
      'Salary P75 USD': percentileInc(vals, 0.75),
    };
  }
  out.seniority = seniority;

  const months = new Map();
  for (const p of ctx) months.set(p.published.slice(0, 7), (months.get(p.published.slice(0, 7)) || 0) + 1);
  let running = 0;
  out.months = {};
  for (const k of [...months.keys()].sort()) {
    running += months.get(k);
    out.months[k] = { 'Postings': months.get(k), 'Postings Cumulative': running };
  }

  const modes = {};
  for (const p of ctx) {
    modes[p.region] ||= { Remote: 0, Hybrid: 0, 'On-site': 0 };
    modes[p.region][p.mode] += 1;
  }
  out.modeByRegion = modes;
  out.rows = ctx;
  return out;
}

export function topSkills(out, n) {
  return Object.entries(out.skills)
    .sort((a, b) => b[1]['Postings Requiring Skill'] - a[1]['Postings Requiring Skill'] || lowerCompare(a[0], b[0]))
    .slice(0, n);
}
