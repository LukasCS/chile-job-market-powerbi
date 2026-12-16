// Browser copy of the Power BI report: reads data.json, applies the "View as" role and the slicers,
// computes the measures with measures.js and draws the visuals as SVG. No library, no server.
import { loadModel, measures, topSkills, LEVELS } from './measures.js';

const $ = (id) => document.getElementById(id);
const NS = 'http://www.w3.org/2000/svg';
const fmtInt = (v) => (v === null || v === undefined ? '(blank)' : Math.round(v).toLocaleString('en-US'));
const fmtUsd = (v) => (v === null || v === undefined ? '(blank)' : '$' + Math.round(v).toLocaleString('en-US'));
const fmtPct = (v) => (v === null || v === undefined ? '(blank)' : (v * 100).toFixed(1) + '%');
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

function svg(w, h) {
  const el = document.createElementNS(NS, 'svg');
  el.setAttribute('viewBox', `0 0 ${w} ${h}`);
  el.setAttribute('width', '100%');
  el.setAttribute('role', 'img');
  return el;
}
function add(parent, tag, attrs = {}, text) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (text !== undefined) el.textContent = text;
  parent.appendChild(el);
  return el;
}
function empty(host) {
  host.innerHTML = '<p class="empty">(blank): no postings in view</p>';
}

let model;
let selectedSkill = null;

function state() {
  const [role, user] = ($('role').value || '|').split('|');
  const slicers = {};
  if ($('region').value) slicers.region = $('region').value;
  if ($('mode').value) slicers.mode = $('mode').value;
  if ($('seniority').value) slicers.seniority = $('seniority').value;
  return { role: role || null, user: user || null, slicers };
}

function cards(out) {
  const items = [
    ['Postings', fmtInt(out['Postings']), `${fmtPct(out['Postings % of All'])} of all in view`],
    ['Companies hiring', fmtInt(out['Companies Hiring']), `Top skill: ${out['Top Skill'] ?? '(blank)'}`],
    ['Salary published', fmtPct(out['Salary Disclosure %']), `${fmtInt(out['Postings With Salary'])} postings`],
    ['Median salary (USD a month)', fmtUsd(out['Median Salary USD']), `middle half ${fmtUsd(out['Salary P25 USD'])} to ${fmtUsd(out['Salary P75 USD'])}`],
    ['Published in last 30 days', fmtInt(out['Postings Published Last 30 Days']), `remote share ${fmtPct(out['Remote Share %'])}`],
    ['Median posting age', out['Median Posting Age Days'] === null ? '(blank)' : `${out['Median Posting Age Days']} days`, 'on 11 Dec 2026'],
  ];
  $('cards').innerHTML = items.map(([l, v, x]) =>
    `<div class="card" data-measure="${esc(l)}"><div class="l">${esc(l)}</div><div class="v">${esc(v)}</div><div class="x">${esc(x)}</div></div>`).join('');
}

function skillsChart(out) {
  const host = $('skills');
  const top = topSkills(out, 15);
  if (!top.length) return empty(host);
  const W = 560, rowH = 20, left = 130, H = top.length * rowH + 24;
  const max = top[0][1]['Postings Requiring Skill'];
  const s = svg(W, H);
  top.forEach(([name, v], i) => {
    const y = 4 + i * rowH;
    const w = ((W - left - 90) * v['Postings Requiring Skill']) / max;
    add(s, 'text', { x: left - 6, y: y + 13, 'text-anchor': 'end' }, name);
    const r = add(s, 'rect', { x: left, y, width: Math.max(w, 1), height: rowH - 5, class: 'bar' + (name === selectedSkill ? ' sel' : ''), 'data-skill': name });
    add(r, 'title', {}, `${name}: ${v['Postings Requiring Skill']} postings, rank ${v['Skill Rank']}`);
    r.addEventListener('click', () => { selectedSkill = selectedSkill === name ? null : name; render(); });
    add(s, 'text', { x: left + w + 5, y: y + 13 }, `${v['Postings Requiring Skill']} · ${fmtPct(v['Skill Share %'])}`);
  });
  host.replaceChildren(s);
  const pick = selectedSkill && out.skills[selectedSkill];
  const p = document.createElement('p');
  p.className = 'note';
  p.id = 'skill-detail';
  p.textContent = pick
    ? `${selectedSkill}: rank ${pick['Skill Rank']}, ${pick['Salaried Postings With Skill']} salaried postings, median ${fmtUsd(pick['Median Salary With Skill'])}, premium ${fmtPct(pick['Salary Premium vs All %'])} over all salaried postings in view.`
    : 'Click a bar for the skill\'s salary.';
  host.appendChild(p);
}

function levelsChart(out) {
  const host = $('levels');
  const rows = LEVELS.map((l) => [l, out.seniority[l]]).filter(([, v]) => v['Postings']);
  if (!rows.length) return empty(host);
  const W = 560, rowH = 46, left = 90, right = 30, H = rows.length * rowH + 30;
  const max = Math.max(...rows.map(([, v]) => v['Salary P75 USD'] ?? 0), 1000);
  const x = (v) => left + ((W - left - right) * v) / (Math.ceil(max / 1000) * 1000);
  const s = svg(W, H);
  const g = add(s, 'g', { class: 'grid' });
  for (let t = 0; t <= Math.ceil(max / 1000) * 1000; t += 1000) {
    add(g, 'line', { x1: x(t), x2: x(t), y1: 0, y2: H - 24 });
    add(s, 'text', { x: x(t), y: H - 10, 'text-anchor': 'middle', class: 'muted' }, `$${t / 1000}k`);
  }
  rows.forEach(([level, v], i) => {
    const y = 10 + i * rowH;
    add(s, 'text', { x: left - 8, y: y + 12, 'text-anchor': 'end' }, level);
    add(s, 'text', { x: left - 8, y: y + 26, 'text-anchor': 'end', class: 'muted' }, `${fmtInt(v['Postings'])} postings`);
    if (v['Median Salary USD'] === null) {
      add(s, 'text', { x: left + 4, y: y + 16, class: 'muted' }, 'no published salary');
      return;
    }
    add(s, 'line', { x1: x(v['Salary P25 USD']), x2: x(v['Salary P75 USD']) + 0.01, y1: y + 12, y2: y + 12, class: 'range' });
    add(s, 'rect', { x: x(v['Median Salary USD']) - 2, y: y + 2, width: 4, height: 20, class: 'bar' });
    add(s, 'text', { x: x(v['Salary P75 USD']) + 6, y: y + 16 }, fmtUsd(v['Median Salary USD']));
  });
  host.replaceChildren(s);
}

function monthsChart(out) {
  const host = $('months');
  const keys = Object.keys(out.months);
  if (!keys.length) return empty(host);
  const W = 560, H = 210, left = 36, right = 40, bottom = 36, top = 10;
  const maxBar = Math.max(...keys.map((k) => out.months[k]['Postings']));
  const maxCum = out.months[keys[keys.length - 1]]['Postings Cumulative'];
  const bw = (W - left - right) / keys.length;
  const y = (v) => top + (H - top - bottom) * (1 - v / maxBar);
  const yc = (v) => top + (H - top - bottom) * (1 - v / maxCum);
  const s = svg(W, H);
  keys.forEach((k, i) => {
    const v = out.months[k]['Postings'];
    const r = add(s, 'rect', { x: left + i * bw + 2, y: y(v), width: bw - 4, height: H - bottom - y(v), class: 'bar' });
    add(r, 'title', {}, `${k}: ${v} postings, ${out.months[k]['Postings Cumulative']} cumulative`);
    if (bw > 44 || (keys.length - 1 - i) % 2 === 0) add(s, 'text', { x: left + i * bw + bw / 2, y: H - bottom + 12, 'text-anchor': 'middle', class: 'muted' }, k.slice(2).replace('-', '/'));
  });
  const pts = keys.map((k, i) => `${left + i * bw + bw / 2},${yc(out.months[k]['Postings Cumulative'])}`).join(' ');
  add(s, 'polyline', { points: pts, class: 'cum' });
  add(s, 'text', { x: left - 4, y: top + 8, 'text-anchor': 'end', class: 'muted' }, String(maxBar));
  add(s, 'text', { x: W - right + 4, y: top + 8, class: 'muted' }, String(maxCum));
  add(s, 'text', { x: left, y: H - 6, class: 'muted' }, 'bars: postings published that month (left scale) · red line: cumulative (right scale)');
  host.replaceChildren(s);
}

function modesChart(out) {
  const host = $('modes');
  const regions = Object.entries(out.modeByRegion).sort((a, b) => sum(b[1]) - sum(a[1]));
  if (!regions.length) return empty(host);
  const W = 560, rowH = 30, left = 150, H = regions.length * rowH + 30;
  const colors = { Remote: 'var(--remote)', Hybrid: 'var(--hybrid)', 'On-site': 'var(--onsite)' };
  const s = svg(W, H);
  regions.forEach(([region, m], i) => {
    const y = 4 + i * rowH, total = sum(m);
    add(s, 'text', { x: left - 6, y: y + 15, 'text-anchor': 'end' }, `${region} (${total})`);
    let x = left;
    for (const k of ['Remote', 'Hybrid', 'On-site']) {
      const w = ((W - left - 10) * m[k]) / total;
      if (!w) continue;
      const r = add(s, 'rect', { x, y, width: w, height: rowH - 8, style: `fill:${colors[k]}` });
      add(r, 'title', {}, `${region}, ${k}: ${m[k]} postings`);
      if (w > 34) add(s, 'text', { x: x + w / 2, y: y + 15, 'text-anchor': 'middle', style: 'fill:#fff' }, `${Math.round((100 * m[k]) / total)}%`);
      x += w;
    }
  });
  host.replaceChildren(s);
  const legend = document.createElement('div');
  legend.className = 'legend';
  legend.innerHTML = Object.entries(colors).map(([k, c]) => `<span><i style="background:${c}"></i>${k}</span>`).join('');
  host.appendChild(legend);
}
const sum = (m) => m.Remote + m.Hybrid + m['On-site'];

function premiumTable(out) {
  const rows = Object.entries(out.skills)
    .filter(([, v]) => v['Salaried Postings With Skill'] >= 10)
    .sort((a, b) => b[1]['Salary Premium vs All %'] - a[1]['Salary Premium vs All %'] || a[0].localeCompare(b[0]));
  if (!rows.length) return empty($('premium'));
  $('premium').innerHTML = `<table><thead><tr><th>Skill</th><th class="n">Salaried postings</th><th class="n">Median salary with skill</th><th class="n">Premium vs all in view</th></tr></thead><tbody>${
    rows.map(([s, v]) => {
      const p = v['Salary Premium vs All %'];
      return `<tr><td>${esc(s)}</td><td class="n">${v['Salaried Postings With Skill']}</td><td class="n">${fmtUsd(v['Median Salary With Skill'])}</td><td class="n ${p > 0 ? 'pos' : p < 0 ? 'neg' : ''}">${p > 0 ? '+' : ''}${fmtPct(p)}</td></tr>`;
    }).join('')}</tbody></table>`;
}

function render() {
  const st = state();
  const out = measures(model, st);
  const countries = [...new Set(out.rows.map((p) => p.countryName))].sort();
  $('viewing').textContent = st.role
    ? `Viewing as role "${st.role}"${st.user ? ` signed in as ${st.user}` : ''}. Countries in view: ${countries.join(', ') || '(blank)'}.`
    : `No role. Countries in view: ${countries.join(', ')}.`;
  cards(out);
  skillsChart(out);
  levelsChart(out);
  monthsChart(out);
  modesChart(out);
  premiumTable(out);
  document.body.dataset.postings = out['Postings'] ?? '';
  window.__dashboard = { state: st, out: Object.fromEntries(Object.entries(out).filter(([k]) => k !== 'rows')) };
}

function fillSelect(id, values) {
  for (const v of values) {
    const o = document.createElement('option');
    o.value = v;
    o.textContent = v;
    $(id).appendChild(o);
  }
}

async function pbixShots() {
  // site/pbix/manifest.json lists the Power BI Desktop screenshots once they exist (BUILD_STEPS.md, step 10).
  const res = await fetch('pbix/manifest.json');
  if (!res.ok) return;
  const { shots = [] } = await res.json();
  if (shots.length) {
    $('pbix-shots').innerHTML = shots.map((s) => `<img src="pbix/${esc(s)}" alt="Power BI Desktop screenshot of the report">`).join('');
  }
}

async function main() {
  const data = await (await fetch('data.json')).json();
  model = loadModel(data);
  fillSelect('region', [...new Set(model.postings.map((p) => p.region))].sort());
  fillSelect('mode', ['Remote', 'Hybrid', 'On-site']);
  fillSelect('seniority', LEVELS);
  for (const id of ['role', 'region', 'mode', 'seniority']) $(id).addEventListener('change', render);
  $('reset').addEventListener('click', () => { for (const id of ['role', 'region', 'mode', 'seniority']) $(id).value = ''; selectedSkill = null; render(); });
  render();
  document.body.dataset.ready = 'yes';
  pbixShots();
}

main().catch((e) => { document.body.dataset.ready = 'error'; document.body.insertAdjacentHTML('afterbegin', `<p class="which">Could not load the data: ${esc(e.message)}</p>`); });
