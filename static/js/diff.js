// 2026.53.1: Diff eines MR oder PR in tinyops, ohne Klon: Dateien links, Zeilen mit alter und neuer Nummer rechts, untereinander oder nebeneinander.
// An der Zeile stehen die Befunde der Vorprüfung (zum Bewerten) und die offenen Kommentare. Nichts davon schreibt nach GitLab.
const DF = { id: null, d: null, st: null, tp: null, err: '', no: 0 };
const dfRef = r => ({ host: r.host || 'gitlab', project_id: r.project_id, iid: r.iid });
const dfEntry = () => focusEntries().find(e => e.id === DF.id) || DF.e;
const dfSplit = () => LS.get('diff.split', false) && !matchMedia('(max-width: 960px)').matches;
// 2026.53.5: alle fertigen Reviewer der Runde; ohne Runde der jüngste fertige Lauf wie bisher
// (läuft eine Runde, zählt nur sie: Befunde eines älteren Stands stehen sonst an falschen Zeilen, Review vom 29.12.)
const dfRuns = () => { const t = rvRound(DF.st); return t ? t.filter(r => r.status === 'fertig') : dfRun() ? [dfRun()] : []; };
const dfRun = () => ((DF.st || {}).runs || []).find(r => r.status === 'fertig') || null;
function dfKeep(box) {
  if (!box.querySelector('.df')) dfDraw();
  else { const h = box.querySelector('.dfhead'); if (h && !h.contains(document.activeElement)) h.outerHTML = dfHead(); }
  const live = ((DF.st || {}).runs || [])[0];
  // auch ohne bekannten Lauf nachsehen: ein eben gestartetes Review oder ein neuer Kommentar erscheint sonst nie (Review vom 28.12.)
  if (DF.d && DF.st && Date.now() - DF.t > (((DF.st || {}).runs || []).some(r => r.active) ? 8000 : 60000)) dfNotes(DF.no);
  return true;
}
async function dfOpen(id) {
  const e = fEntry(id); if (!e || e.t !== 'review') return;
  Object.assign(DF, { id, e, d: null, st: null, tp: null, err: '', no: DF.no + 1 });
  const no = DF.no;
  if (view !== 'reviews') setView('reviews'); else dfDraw();
  scrollTo(0, 0);
  try { const d = await post('/api/review/diff', dfRef(e.r)); if (DF.no !== no) return; DF.d = d; }
  catch (err) { if (DF.no !== no) return; DF.err = err.message; }
  dfDraw(); dfNotes(no);
}
async function dfNotes(no) {      // Vorprüfung und offene Kommentare; fehlt eines, sagt der Kopf es
  const r = dfEntry().r; DF.t = Date.now();
  const [st, tp] = await Promise.all([r.host === 'github' ? { runs: [] } : post('/api/review/state', dfRef(r)).catch(e => ({ runs: [], error: e.message })),
    post('/api/review/topics', dfRef(r)).catch(e => ({ topics: [], error: e.message }))]);
  if (DF.no !== no) return;
  const same = JSON.stringify([DF.st, DF.tp]) === JSON.stringify([st, tp]);
  DF.st = st; DF.tp = tp; if (!same) dfDraw();
}
function dfClose() { DF.id = null; DF.no++; renderReviews(); scrollTo(0, 0); }

function dfHead() {
  const e = dfEntry(), r = e.r, d = DF.d;
  const ide = d && d.repo ? `<button type="button" data-ide="${esc(JSON.stringify(dfRef(r)))}" title="Genau dieser Stand in IntelliJ">${ic('ide')}<span>In IntelliJ öffnen</span></button>
      <button type="button" data-uni="${esc(JSON.stringify(Object.assign({ kind: 'mr', key: (r.keys || [])[0] || '' }, dfRef(r))))}" title="Dieser Stand mit seinen Anwendungen und Umsystemen">${ic('planet')}<span>Universum</span></button>
      <button type="button" data-mrtry="${esc(JSON.stringify(dfRef(r)))}">${ic('flask')}<span>Ausprobieren</span></button>`
    : d ? `<span class="small">Zum Testen fehlt das Repository auf diesem Rechner. Den Diff siehst du auch so.</span>${d.clone ? `<button type="button" data-dfclone="1" title="${esc(d.clone)}">${ic('copy')}<span>Klon-Befehl kopieren</span></button>` : ''}` : '';
  const app = d && d.review_app ? `<a class="ibtn" href="${esc(d.review_app)}" target="_blank" rel="noopener">${ic('globe')} Review-App</a>` : '';
  return `<div class="dfhead"><div class="dfnav"><button type="button" class="quiet-btn" data-dfback="1">← Alle Reviews</button><span class="sp"></span>
      ${levelSel(r)}${rvBtn(e, 'ghost')}<button type="button" data-fopen="${esc(e.id)}">${ic('chat')}<span>Befunde nach GitLab …</span></button>${goBtn(e, 'ghost')}</div>
    <h1>${esc(eTitle(e))}</h1><div class="dfmeta">${srcTags(e)}<span>${esc(r.project)} ${esc(mrNo(r))}</span><span>von ${esc(r.author || '?')}</span>${d ? `<span>Stand <code>${esc(d.sha.slice(0, 8))}</code></span>` : ''}</div>
    ${ide || app ? `<div class="dftest"><b>Praktisch testen</b>${app}${ide}</div>` : ''}</div>`;
}
function dfGrade() {
  const run = dfRun(), live = ((DF.st || {}).runs || [])[0], er = [DF.st && DF.st.error, DF.tp && DF.tp.error].filter(Boolean);
  const bad = er.length ? `<p class="rvpw bad">${ic('alert')} Nicht alles gelesen: ${esc(er.join(' · '))}</p>` : '';
  if (!DF.st) return '<p class="small quiet">Vorprüfung und Kommentare werden gelesen …</p>';
  const team = rvRound(DF.st), ready = dfRuns(), busy = team ? team.filter(r => r.active) : live && live.active ? [live] : [];
  if (team && ready.length) {
    const ro = DF.st.round, old = DF.d && !DF.d.sha.startsWith(ro.sha.slice(0, 8));
    return bad + `<section class="dfgrade g-${esc(ro.grade || 'open')}" aria-label="Einstufung"><div><small>${ready.length} von ${team.length} Reviewern fertig</small><strong>${esc(ro.label || 'ohne Urteil')}</strong></div>
      <div class="dfwhy">${team.map(r => `<span><b>${esc(r.agent)}</b> ${r.active ? 'prüft gerade' : r.status === 'fertig' ? `${esc((r.grade || {}).label || '')}, ${r.findings.length} ${r.findings.length === 1 ? 'Befund' : 'Befunde'}` : esc(r.status)}</span>`).join('')}
        <span class="quiet">${ro.agree ? 'Einig.' : 'Nicht einig: das strengste Urteil steht oben.'}</span>${old ? '<span class="warn-t">Geprüft wurde ein älterer Stand; Zeilen können verschoben sein.</span>' : ''}</div>
      ${ready.filter(r => r.summary).map(r => `<details><summary>Bericht von ${esc(r.agent)}</summary><div class="mdv mdn">${mdHtml(r.summary)}</div></details>`).join('')}</section>`;
  }
  if (team && !busy.length) return bad + `<p class="small">Keiner der ${team.length} Reviewer wurde fertig: ${team.map(r => `${esc(r.agent)} ${esc(r.status)}`).join(', ')}.</p>`;
  if (team) return bad + `<p class="small"><span class="agspin"></span> ${busy.map(r => esc(r.agent)).join(', ')} ${busy.length > 1 ? 'prüfen' : 'prüft'} gerade. Die Befunde erscheinen hier an der Zeile.</p>`;
  if (live && live.active) return bad + `<p class="small"><span class="agspin"></span> ${esc(live.agent)} prüft gerade. Die Befunde erscheinen hier an der Zeile.</p>`;
  if (!run || !run.grade) return bad + (dfEntry().r.host === 'github' ? '' : '<p class="small quiet">Noch keine Vorprüfung. «Review mit Agent» startet sie.</p>');
  const g = run.grade, q = run.quality || {}, n = (q.up || 0) + (q.down || 0), old = run.sha && DF.d && !DF.d.sha.startsWith(run.sha.slice(0, 8));
  const cnt = ['hoch', 'mittel', 'klein'].filter(s => g.count[s]).map(s => `${g.count[s]} ${s}`).join(', ') || 'keine Befunde';
  return bad + `<section class="dfgrade g-${esc(g.grade)}" aria-label="Einstufung"><div><small>Vorprüfung von ${esc(run.agent)}${run.only_changes ? ', nur die Änderungen' : ''}</small><strong>${esc(g.label)}</strong></div>
    <div class="dfwhy"><span>${esc(cnt)}. ${esc(g.why)}${g.said !== g.label && g.said !== 'ohne Urteil' ? `; der Agent sagte «${esc(g.said)}»` : ''}.</span>
      ${old ? '<span class="warn-t">Geprüft wurde ein älterer Stand; Zeilen können verschoben sein.</span>' : ''}
      <span class="quiet">${n ? `Bisher waren ${q.up} von ${n} bewerteten Befunden dieses Agenten nützlich.` : 'Bewerte die Befunde unten: tinyops zeigt dann, wie oft dieser Agent richtig liegt.'}</span></div>
    ${run.summary ? `<details><summary>Bericht lesen</summary><div class="mdv mdn">${mdHtml(run.summary)}</div></details>` : ''}</section>`;
}
function dfNote(x) {
  if (x.topic) { const t = x.topic;
    return `<div class="dfn topic"><div class="dfnh"><b>${esc(t.author || '?')}</b><span class="quiet">offener Kommentar${t.outdated ? ', älterer Stand' : ''}${x.loose ? `, Zeile ${esc(t.line || '?')}` : ''}</span></div><p>${esc(t.body)}</p>${(t.replies || []).map(y => `<p class="re"><b>${esc(y.author)}</b> ${esc(y.body)}</p>`).join('')}</div>`; }
  const f = x.f, b = (v, l) => `<button type="button" class="dfr" data-dfrate="${v}" data-dfi="${x.i}" data-dfrun="${x.run.id}" aria-pressed="${f.rated === v}">${l}</button>`;
  return `<div class="dfn s-${esc(f.severity)}"><div class="dfnh"><span class="chip ${f.severity === 'hoch' ? 'sq-bad' : f.severity === 'mittel' ? 'warn' : ''}">${esc(f.severity)}</span>${x.loose ? `<code>${esc(short(f.path, 60) + rvAt(f))}</code>` : ''}${dfRuns().length > 1 ? `<span class="rvby">${esc(x.run.agent)}</span>` : ''}<span class="sp"></span>${b(1, 'Nützlich')}${b(-1, 'Daneben')}</div><p>${mdInl(f.text)}</p></div>`;
}
// Befunde und Kommentare auf Dateien und Zeilen verteilen. Was keine sichtbare Zeile trifft, steht über der Datei oder ganz oben, nie nirgends
function dfPlace() {
  const all = [], files = (DF.d || {}).files || [], at = files.map(() => ({ lines: {}, top: [] })), top = [];
  dfRuns().forEach(run => (run.findings || []).forEach((f, i) => all.push({ run, f, i, path: f.path, line: f.end || f.line, old: f.side === 'old' })));
  ((DF.tp || {}).topics || []).forEach(t => all.push({ topic: t, path: t.file, line: t.line, old: t.side === 'alt' }));
  all.forEach(x => {
    const n = files.findIndex(f => f.path === x.path || (x.old && f.old === x.path));
    if (n < 0) { x.loose = true; top.push(x); return; }
    const hit = x.line && !(x.topic && x.topic.outdated) && files[n].hunks.some(h => h.lines.some(l => (x.old ? l[1] : l[2]) === x.line));
    if (hit) { const k = (x.old ? 'o' : 'n') + x.line; (at[n].lines[k] = at[n].lines[k] || []).push(x); } else { x.loose = true; at[n].top.push(x); }
  });
  return { at, top };
}
const dfCell = (no, l, side) => l ? `<td class="n">${no || ''}</td><td class="t ${l[0] === '+' ? 'a' : l[0] === '-' ? 'd' : ''}"><i>${l[0] === ' ' ? '' : l[0] === '-' ? '−' : esc(l[0])}</i>${esc(l[3]) || ' '}</td>` : `<td class="n"></td><td class="t e"></td>`;
function dfBody(i, at) {
  const f = DF.d.files[i], split = dfSplit(), cols = split ? 4 : 3, out = [];
  const notes = l => [].concat(l && l[1] && at.lines['o' + l[1]] && l[0] !== '+' ? at.lines['o' + l[1]] : [], l && l[2] && at.lines['n' + l[2]] ? at.lines['n' + l[2]] : []);
  const nrow = ls => { const x = [...new Set(ls.flatMap(notes))]; return x.length ? `<tr class="nt"><td colspan="${cols}">${x.map(dfNote).join('')}</td></tr>` : ''; };
  f.hunks.forEach(h => {
    out.push(`<tr class="h"><td colspan="${cols}">Zeile ${h.new || h.old}${h.head ? ` <span>${esc(h.head)}</span>` : ''}</td></tr>`);
    if (!split) { h.lines.forEach(l => out.push(`<tr class="${l[0] === '+' ? 'a' : l[0] === '-' ? 'd' : l[0] === '\\' ? 'x' : ''}"><td class="n">${l[1] || ''}</td><td class="n">${l[2] || ''}</td><td class="t"><i>${l[0] === ' ' || l[0] === '\\' ? '' : l[0] === '-' ? '−' : '+'}</i>${esc(l[3]) || ' '}</td></tr>${nrow([l])}`)); return; }
    let L = [], R = [];
    const flush = () => { for (let k = 0; k < Math.max(L.length, R.length); k++) out.push(`<tr>${dfCell(L[k] && L[k][1], L[k])}${dfCell(R[k] && R[k][2], R[k])}</tr>${nrow([L[k], R[k]].filter(Boolean))}`); L = []; R = []; };
    h.lines.forEach(l => { if (l[0] === '-') { if (R.length) flush(); L.push(l); } else if (l[0] === '+') R.push(l); else if (l[0] === ' ') { flush(); out.push(`<tr>${dfCell(l[1], l)}${dfCell(l[2], l)}</tr>${nrow([l])}`); } });
    flush();
  });
  return `${at.top.map(dfNote).join('')}${f.note ? `<p class="small quiet dfnone">${esc(f.note)}</p>` : ''}${out.length ? `<div class="dfscroll"><table class="dft${split ? ' split' : ''}">${split ? '<colgroup><col class="cn"><col><col class="cn"><col></colgroup>' : ''}<tbody>${out.join('')}</tbody></table></div>` : ''}`;
}
// Tests in Worten: was die Testfälle im Diff absichern, mit der Beschreibung des Reviewers, wenn es eine gibt
function dfTests() {
  const fs = DF.d.files.map((f, i) => [f, i]).filter(([f]) => f.group === 'test'), run = dfRuns().find(r => r.tests), said = run && run.tests;
  if (!fs.length && !said) return '<p class="small quiet dfnot">Dieser MR ändert keine Tests.</p>';
  const all = fs.flatMap(([f]) => f.tests || []), n = s => all.filter(t => t.state === s).length;
  const sum = ['neu', 'geändert', 'entfernt'].filter(n).map(s => `${n(s)} ${s}`).join(', ');
  const li = t => `<li class="ts-${t.state === 'neu' ? 'n' : t.state === 'entfernt' ? 'x' : 'c'}"><span class="chip">${esc(t.state)}</span><div><b>${esc(t.name)}</b>${t.expect.length ? `<details><summary>${t.expect.length === 1 ? 'Eine Erwartung' : t.expect.length + ' Erwartungen'}</summary>${t.expect.map(x => `<code>${esc(x)}</code>`).join('')}</details>` : ''}</div></li>`;
  const file = ([f, i]) => { const by = new Map(); (f.tests || []).forEach(t => { if (!by.has(t.suite)) by.set(t.suite, []); by.get(t.suite).push(t); });      // Map: eine Suite darf «toString» heissen
    return `<div class="dftf"><button type="button" class="linkish" data-dfgo="${i}">${esc(f.path.split('/').pop())}</button>${[...by].map(([s, ts]) => `${s ? `<h4>${esc(s)}</h4>` : ''}<ul>${ts.map(li).join('')}</ul>`).join('') || '<p class="small quiet">Keine Testfälle erkannt (Hilfsdateien, Testdaten oder unbekanntes Format).</p>'}${f.tests_more ? `<p class="small quiet">${f.tests_more} weitere im Diff.</p>` : ''}</div>`; };
  return `<details class="dftests" data-dfts="1" ${LS.get('diff.tests', true) ? 'open' : ''}><summary><b>Tests in Worten</b> <span class="quiet">${esc(sum || 'keine Testfälle erkannt')}</span></summary>
    ${said ? `<div class="mdv mdn dfsaid"><small>Beschreibung von ${esc(run.agent)}</small>${mdHtml(said)}</div>` : ''}${fs.map(file).join('')}<p class="small quiet">Aus dem Diff gelesen, nicht ausgeführt.</p></details>`;
}
function dfDraw() {
  const box = $('viewReviews'); if (!box || !DF.id) return;
  const d = DF.d, open = {}; box.querySelectorAll('details[data-dff]').forEach(x => { open[x.dataset.dff] = x.open; });
  const y = scrollY;
  if (!d) { box.innerHTML = `<div class="df">${dfHead()}${DF.err ? `<p class="rvpw bad" role="alert">${ic('alert')} ${esc(DF.err)}</p>` : '<p class="quiet" role="status">Änderungen werden geholt …</p>'}</div>`; return; }
  const p = dfPlace(), cnt = i => p.at[i].top.length + Object.values(p.at[i].lines).flat().length;
  const num = f => `<span class="dfpm"><b class="a">+${f.add}</b> <b class="d">−${f.del}</b></span>`;
  const isOpen = (f, i) => open[i] !== undefined ? open[i] : cnt(i) > 0 || (f.group !== 'deps' && f.add + f.del <= 400);      // Lockfiles und Generiertes bleiben zu
  const ord = id => d.files.map((f, i) => [f, i]).filter(([f]) => f.group === id);
  DF.p = p;
  box.innerHTML = `<div class="df">${dfHead()}${teRuns(dfRuns())}${dfGrade()}${p.top.map(dfNote).join('')}${dfTests()}
    <div class="dfbar"><b>${d.files.length} ${d.files.length === 1 ? 'Datei' : 'Dateien'}</b>${num(d)}<span class="sp"></span><span class="seg" role="group" aria-label="Darstellung"><button type="button" data-dfsplit="0" class="${dfSplit() ? '' : 'on'}">Untereinander</button><button type="button" data-dfsplit="1" class="${dfSplit() ? 'on' : ''}">Nebeneinander</button></span></div>
    ${d.more ? `<p class="rvpw">${d.more} weitere Dateien stehen nur im MR.</p>` : ''}
    <div class="dfcols"><nav class="dffiles" aria-label="Dateien">${(d.groups || []).map(g => `<h4>${esc(g.label)} <span>${g.files}</span></h4>${ord(g.id).map(([f, i]) => `<button type="button" data-dfgo="${i}" title="${esc(f.path)}"><span>${esc(f.path.split('/').pop())}</span>${cnt(i) ? `<em title="Befunde und Kommentare">${cnt(i)}</em>` : ''}${num(f)}</button>`).join('')}`).join('')}</nav>
    <div class="dfmain">${(d.groups || []).map(g => `<h3 class="dfg">${esc(g.label)}</h3>${ord(g.id).map(([f, i]) => `<details class="dff" data-dff="${i}" ${isOpen(f, i) ? 'open' : ''}><summary><code>${esc(f.path)}</code>${f.status !== 'geändert' ? `<span class="chip">${esc(f.status)}${f.old ? ' von ' + esc(f.old) : ''}</span>` : ''}<span class="sp"></span>${num(f)}</summary><div class="dfb">${isOpen(f, i) ? dfBody(i, p.at[i]) : ''}</div></details>`).join('')}`).join('')}</div></div></div>`;
  scrollTo(0, y);
}
document.addEventListener('toggle', ev => { const x = ev.target; if (x.dataset && x.dataset.dfts) { LS.set('diff.tests', x.open); return; } if (!x.dataset || x.dataset.dff === undefined || !x.open) return; const b = x.querySelector('.dfb'); if (b && !b.firstChild) b.innerHTML = dfBody(+x.dataset.dff, DF.p.at[+x.dataset.dff]); }, true);
document.addEventListener('click', async ev => {
  const t = ev.target; if (!t.closest) return;
  const o = t.closest('[data-dfopen]'); if (o) { dfOpen(o.dataset.dfopen); return; }
  if (!DF.id) return;
  if (t.closest('[data-dfback]')) { dfClose(); return; }
  if (t.closest('[data-dfclone]')) { copyText(DF.d.clone, 'Klon-Befehl'); return; }
  const sp = t.closest('[data-dfsplit]'); if (sp) { LS.set('diff.split', sp.dataset.dfsplit === '1'); dfDraw(); return; }
  const go = t.closest('[data-dfgo]'); if (go) { const x = document.querySelector(`[data-dff="${go.dataset.dfgo}"]`); x.open = true; x.scrollIntoView({ block: 'start' }); return; }
  const r = t.closest('[data-dfrate]'); if (!r) return;
  const run = dfRuns().find(x => x.id === +r.dataset.dfrun), f = run && run.findings[+r.dataset.dfi]; if (!f) return;
  const v = f.rated === +r.dataset.dfrate ? 0 : +r.dataset.dfrate;
  r.disabled = true;
  try { await post('/api/review/rate', { run: run.id, at: f.path + rvAt(f, '-'), text: f.text, value: v }); if (RV.d) RV.t = 0; await dfNotes(DF.no); }
  catch (err) { toast(err.message); r.disabled = false; }
});
document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && DF.id && view === 'reviews' && !FXID && !document.querySelector('dialog[open]') && !ev.target.matches('input, textarea, select')) dfClose(); });
