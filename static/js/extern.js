// 2026.53.9: Was ausserhalb der Agentenläufe zu einer eigenen Aufgabe gehört (Wunsch vom 30.12.): Branches und Worktrees in jeder Ansicht,
// dazu die Sonar-Findings im Review und, nach dem eigenen Test, die Kommentare von Kollegen am MR. Alles wird nur gelesen, beim Öffnen der Aufgabe und danach
// höchstens alle paar Minuten; weiter geht es über die vorhandenen Wege (Dialog «Offene Punkte», «Zurück ans Entwickeln»).
const XT = {}, XS = {}, XALL = new Set(), XPICK = {};      // Kommentare je MR, Sonar je MR oder Branch, aufgeklappte Listen, umgeschaltete Findings
const X_TTL = 5 * 60000;
function xGet(store, key, call) {
  const h = store[key] || (store[key] = { t: 0 });
  if (h.busy || Date.now() - h.t < X_TTL) return h;
  h.busy = true;
  call().then(d => { h.d = d; h.err = ''; }).catch(e => { h.err = e.message; }).finally(() => { h.busy = false; h.t = Date.now(); if (view === 'weiche') renderWeiche(); });
  return h;
}
const xMrs = e => stOwn(e) ? e.c.items.filter(x => x.iid && x.project_id != null) : [];
const xMrT = x => ({ host: x.host || 'gitlab', project_id: x.project_id, iid: x.iid });
const xTopics = x => xGet(XT, `${x.host || 'gitlab'}:${x.project_id}:${x.iid}`, () => post('/api/review/topics', xMrT(x)));
const xOpen = e => xMrs(e).reduce((n, x) => n + (((xTopics(x).d || {}).topics) || []).length, 0);
const xNo = x => (x.host === 'github' ? '#' : '!') + x.iid;
const xBadge = x => SQ[x.sonar] ? `<span class="chip ${SQ[x.sonar][1]}" title="${esc(x.sonar_detail || '')}">Sonar: ${esc(SQ[x.sonar][0].replace('Sonar: ', ''))}</span>` : '';
// Station «Kollegen» in der Leiste
function xPeers(e) {
  const mrs = xMrs(e), n = xOpen(e), who = [...new Set(mrs.flatMap(x => x.reviewers || []))].map(w => '@' + w).join(', ');
  if (n) return { cls: 'back', who, text: n + (n === 1 ? ' offener Punkt' : ' offene Punkte') };
  if (!mrs.length) return { cls: '', who, text: 'noch kein MR' };
  if (mrs.every(x => (x.approved_by || []).length && !x.approvals_left)) return { cls: 'ok', who, text: 'freigegeben' };
  if (stRuns(e).length && !stTested(e)) return { cls: '', who, text: 'nach deinem Test' };
  return mrs.some(x => x.draft) ? { cls: 'you', who, text: 'MR ist noch Draft' } : who ? { cls: '', who, text: 'prüfen' } : { cls: 'you', who, text: 'noch kein Reviewer' };
}
// Kleine Zeile in der Leiste bei «Review»: Sonar
function xNav(e) {
  const red = e.c.items.some(x => x.sonar === 'ERROR'), warn = e.c.items.some(x => x.sonar === 'WARN');
  return `${red || warn ? `<span class="stm ${red ? 'you-t' : ''}">Sonar ${red ? 'rot' : 'Warnung'}</span>` : ''}`;
}
// Offene Kommentare, die jünger sind als der letzte Stand des Entwicklers, warten auf dich (nach allem, worauf ein Agent wartet)
function xDecision(e) {
  if (!stOwn(e) || stRuns(e).some(r => r.active)) return '';
  const dev = stDev(e), at = dev ? (dev.finished || dev.created || 0) * 1000 : 0;
  const mrs = xMrs(e).map(x => [x, ((xTopics(x).d || {}).topics || []).filter(t => !at || Date.parse(t.created) > at)]).filter(m => m[1].length);
  if (!mrs.length) return '';
  const n = mrs.reduce((s, m) => s + m[1].length, 0), who = [...new Set(mrs.flatMap(m => m[1].map(t => t.author)))];
  return `<section class="wdec"><div class="wlab">Du bist dran</div><h2>${n} ${n === 1 ? 'offener Punkt' : 'offene Punkte'} von Kollegen</h2><p>${esc(who.slice(0, 3).map(w => '@' + w).join(', '))} an ${mrs.map(m => 'MR ' + xNo(m[0])).join(', ')}.</p>
    <div class="wbtns">${stView(e) === 'peers' ? xGive(e, mrs[0][0], 'primary big') : '<button type="button" class="primary big" data-stv="peers">Ansehen</button>'}<button type="button" data-fopen="${esc(e.id)}">${ic('list')} Details</button></div></section>`;
}
const xGive = (e, x, cls) => `<button type="button" class="${cls || ''}" data-topics="${esc(JSON.stringify(xMrT(x)))}" data-tcard="${esc(e.c.id)}">${ic('chat')} Auswählen und einem Agenten geben</button>`;
function xPeople(x) {
  const ok = x.approved_by || [], all = [...new Set((x.reviewers || []).concat(ok))];
  if (!all.length) return '<span class="chip warn">kein Reviewer eingetragen</span>';
  return all.map(p => `<span class="chip ${ok.includes(p) ? 'sq-ok' : ''}">${ok.includes(p) ? ic('check') + ' ' : ''}@${esc(p)}${ok.includes(p) ? '' : ' · noch offen'}</span>`).join(' ') + (x.approvals_left ? ` <span class="small quiet">noch ${x.approvals_left} ${x.approvals_left === 1 ? 'Freigabe' : 'Freigaben'} nötig</span>` : '');
}
function xTopic(t) {
  const at = t.file ? t.file + (t.line ? ':' + (t.range || t.line) : '') : '';
  return `<li><div class="rvh"><b>@${esc(t.author)}</b>${at ? `<code data-copy="${esc(at)}">${esc(at)}</code>` : '<span class="quiet">allgemein</span>'}${t.outdated ? '<span class="chip warn" title="Kommentar auf einem älteren Commit">älterer Stand</span>' : ''}<span class="small quiet">${esc((t.created || '').slice(0, 10))}</span>${/^https?:/.test(t.url || '') ? `<a class="small" href="${esc(t.url)}" target="_blank" rel="noopener noreferrer">öffnen</a>` : ''}</div>
    <div class="mdv mdn">${mdHtml(t.body)}</div>${(t.replies || []).map(r => `<div class="xrep"><b class="small">@${esc(r.author)}</b><div class="mdv mdn">${mdHtml(r.body)}</div></div>`).join('')}</li>`;
}
function xReviews(e) {
  const mrs = xMrs(e);
  const body = mrs.map(x => { const h = xTopics(x), ts = (h.d || {}).topics || [];
    const list = !h.d ? `<div class="small quiet">${h.err ? esc(h.err) : 'Lese die Kommentare …'}</div>` : `${h.err ? `<div class="small warn-t">Zuletzt nicht erreichbar: ${esc(h.err)}</div>` : ''}${ts.length ? `<ul class="rvf stf">${ts.map(xTopic).join('')}</ul>` : '<div class="small quiet">Keine offenen Punkte.</div>'}${h.d.note ? `<div class="small quiet">${esc(h.d.note)}</div>` : ''}`;
    return `<div class="xmr"><div class="strh"><b><a href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">${esc(xNo(x))}</a> ${esc(x.title || '')}</b><small>${esc(x.project)}</small><span class="xppl">${xPeople(x)}</span></div>${list}
      <div class="wbtns">${ts.length ? xGive(e, x) : ''}<button type="button" class="quiet-btn" data-xfresh="t:${esc(`${x.host || 'gitlab'}:${x.project_id}:${x.iid}`)}">Neu lesen</button></div></div>`; }).join('');
  const n = xOpen(e);
  return `<section class="strs xrev" aria-label="Review von Kollegen"><h3>Review von Kollegen <small>${mrs.length ? (n ? n + ' offen' : 'am Merge Request') : 'braucht einen Merge Request'}</small></h3>${body || '<div class="small quiet">Noch kein Merge Request. Sobald es ihn gibt, stehen Reviewer, Freigaben und Kommentare hier.</div>'}</section>`;
}
// -- Sonar
const xSk = x => `${x.project_id}:${x.iid || ''}:${x.iid ? '' : x.branch}`;
const xSonarOf = x => xGet(XS, xSk(x), () => api('GET', `/api/sonar/report?project_id=${encodeURIComponent(x.project_id)}&iid=${encodeURIComponent(x.iid ?? '')}&branch=${encodeURIComponent(x.branch || '')}`));
const X_SEV = { BLOCKER: 'sq-bad', CRITICAL: 'sq-bad', HIGH: 'sq-bad', MAJOR: 'warn', MEDIUM: 'warn', HOTSPOT: 'warn' };
// Am MR nennt Sonar nur neuen Code: alles vorgewählt. Am Branch stehen auch Altlasten in unberührten Dateien: nichts vorgewählt
const xPicked = (k, f) => !!k.split(':')[1] !== (XPICK[k] || new Set()).has(xFid(f));
const xFid = f => `${f.rule}|${f.path}|${f.line ?? ''}|${f.text}`;
// Der Entwickler dieses Projekts: eine Aufgabe kann mehrere Repos haben, und «Zurück» setzt Repo, Branch und Sitzung seines Laufs fort
const xDev = (e, pid) => stRuns(e, 'develop').filter(r => r.status === 'fertig' && String(r.project_id) === String(pid)).pop();
function xSonar(e) {
  const xs = e.c.items.filter(x => SQ[x.sonar]);
  if (!xs.length) return '';
  const live = stRuns(e).some(r => r.active);
  return `<section class="strs xsq" aria-label="Sonar"><h3>Sonar <small>nur gelesen</small></h3>${xs.map(x => {
    const dev = xDev(e, x.project_id), has = SQ_HAS[x.sonar], h = has ? xSonarOf(x) : {}, fs = (h.d || {}).findings || [], k = xSk(x), all = XALL.has(k), sel = fs.filter(f => xPicked(k, f));
    const list = !has ? `<div class="small quiet">${esc(x.sonar_detail || 'Noch keine Analyse für diesen Branch.')}</div>` : !h.d ? `<div class="small quiet">${h.err ? esc(h.err) : 'Lese die Findings …'}</div>`
      : fs.length ? `<div class="small quiet">${x.iid ? 'Neu mit diesem MR.' : 'Alle offenen Findings des Branches, auch ältere. Wähle, was zu dieser Aufgabe gehört.'}</div><ul class="xfind">${(all ? fs : fs.slice(0, 8)).map(f => `<li><label><input type="checkbox" data-xpick="${esc(k)}" value="${esc(xFid(f))}" ${xPicked(k, f) ? 'checked' : ''}><span class="chip ${X_SEV[f.severity] || ''}">${esc(f.severity.toLowerCase())}</span><span>${esc(f.text)}<small><code>${esc(f.path)}${f.line ? ':' + f.line : ''}</code> ${esc(f.rule)}</small></span></label></li>`).join('')}</ul>
        ${fs.length > 8 ? `<button type="button" class="linkish" data-xall="${esc(k)}">${all ? 'Weniger zeigen' : `Alle ${fs.length} zeigen`}</button>` : ''}${h.d.truncated ? `<div class="small quiet">Sonar meldet insgesamt ${h.d.total}.</div>` : ''}` : '<div class="small quiet">Keine offenen Findings.</div>';
    return `<div class="xmr"><div class="strh"><b>${x.iid ? 'MR ' + esc(xNo(x)) : `<code>${esc(short(x.branch, 40))}</code>`}</b><small>${esc(x.project)}</small>${xBadge(x)}${trendBadge(x)}${x.sonar_detail && has ? `<span class="small quiet">${esc(x.sonar_detail)}</span>` : ''}</div>${list}
      <div class="wbtns">${fs.length && dev ? `<button type="button" data-xsend="${esc(k)}" ${sel.length && !live ? '' : 'disabled'} title="${live ? 'Es arbeitet gerade ein Agent an dieser Aufgabe' : 'Neue Runde beim Entwickler, in seiner Sitzung'}">${sel.length} ${sel.length === 1 ? 'Finding' : 'Findings'} an den Entwickler</button>` : ''}${has ? `<button type="button" class="quiet-btn" ${sqRepAttrs(x)}>${ic('copy')} Report kopieren</button><button type="button" class="quiet-btn" data-xfresh="s:${esc(k)}">Neu lesen</button>` : ''}${/^https?:/.test(x.sonar_issues_url || x.sonar_url || '') ? `<a class="small" href="${esc(x.sonar_issues_url || x.sonar_url)}" target="_blank" rel="noopener noreferrer">in Sonar öffnen</a>` : ''}</div></div>`; }).join('')}</section>`;
}
// Auftrag aus den gewählten Findings: Datei, Zeile, Meldung, Regel; passt in eine Nachricht (briefing.MAX_NOTE)
function xSonarNote(fs, mr) {
  const out = [(mr ? 'Sonar meldet diese Findings im neuen Code.' : 'Sonar meldet diese offenen Findings auf dem Branch; ausgewählt für diese Aufgabe.') + ' Behebe sie, ohne anderes umzubauen. Hältst du eines für falsch, begründe es im Bericht, statt es zu unterdrücken.', '']; let len = out[0].length, n = 0;
  for (const f of fs) { const l = `- ${f.severity} ${f.path}${f.line ? ':' + f.line : ''}: ${f.text} (${f.rule})`; if (len + l.length > 7500) break; out.push(l); len += l.length + 1; n++; }
  return { text: out.join('\n'), n };
}
// -- Branches und Worktrees: eine Zeile je Branch, dazu jeder Worktree mit Ort und Zustand
function xRows(e) {
  const rows = new Map(), d = BM.d[e.id] || { repos: [], universes: [], errors: [] }, runs = stRuns(e), byRun = new Map(runs.map(r => [String(r.id), r]));
  const key = (p, b) => `${p}|${b}`, get = (k, init) => { if (!rows.has(k)) rows.set(k, { wts: [], warn: [], ...init }); return rows.get(k); };
  const names = Object.fromEntries(e.c.items.map(x => [String(x.project_id), x.project]).concat(d.repos.map(r => [String(r.project_id), r.name])));
  e.c.items.filter(x => x.branch).forEach(x => { get(key(x.project_id, x.branch), { kind: 'feature', pid: String(x.project_id), branch: x.branch }).item = x; });
  d.repos.forEach(r => r.feature.forEach(b => get(key(r.project_id, b), { kind: 'feature', pid: String(r.project_id), branch: b })));
  const runRow = r => { const t = r.tree || {}, b = t.branch || r.out_branch || '';      // ohne eigenen Branch (Planen, Review): je Rolle und Agent der jüngste Lauf
    const row = get(b ? key(r.project_id, b) : `run|${r.phase}|${r.agent}`, { kind: b ? 'agent' : 'read', pid: String(r.project_id ?? ''), branch: b }); if (!row.run || row.run.id <= r.id) row.run = r; return row; };      // setzt der Entwickler auf demselben Branch fort, gilt der jüngste Lauf
  runs.forEach(runRow);
  d.repos.forEach(r => { r.agent_branches.forEach(a => { const row = get(key(r.project_id, a.branch), { kind: 'agent', pid: String(r.project_id), branch: a.branch }); row.agent = a; if (!row.run) row.run = byRun.get(String(a.run)); });
    r.worktrees.forEach(w => { const run = w.run != null && byRun.get(String(w.run)), hit = w.branch && rows.get(key(r.project_id, w.branch));
      const row = hit || (run ? runRow(run) : get(w.branch ? key(r.project_id, w.branch) : 'wt|' + w.where + w.path, { kind: 'other', pid: String(r.project_id ?? ''), branch: w.branch || '' }));
      row.wts.push(w); row.warn.push(...(w.warnings || [])); }); });
  runs.forEach(r => { if (r.tree && r.tree.warn) { const row = runRow(byRun.get(String(r.id))); if (row.run === r) row.warn.push(r.tree.warn); } });
  const order = { feature: 0, agent: 1, other: 2, read: 3 };
  const show = [...rows.values()].filter(r => r.kind !== 'read' || !BM.d[e.id] || r.wts.length || r.warn.length || (r.run || {}).active);      // fertig gelesen und kein Worktree mehr: nichts, was noch herumliegt
  return { d, names, rows: show.sort((a, b) => order[a.kind] - order[b.kind] || !!b.warn.length - !!a.warn.length || ((b.run || {}).id || 0) - ((a.run || {}).id || 0)) };
}
function xWt(w) {
  const tail = String(w.path || '').split('/').slice(-2).join('/');
  return `<span class="xwt" title="${esc(w.path)}"><b>${esc(w.where)}</b> <code data-copy="${esc(w.path)}">${esc(short(tail, 44))}</code>${w.pushed === true ? ' <span class="chip">gepusht</span>' : ''}${(w.warnings || []).map(x => ` <span class="chip warn">${esc(x)}</span>`).join('')}</span>`;
}
function xRow(r, names, many) {
  const x = r.item, u = r.run, t = (u || {}).tree || {}, a = r.agent;
  const what = r.kind === 'feature' ? `<b>${x && x.by_agent ? 'Vom Agenten' : 'Dein Feature-Branch'}</b>${x && x.iid ? `<small><span class="pd ${esc(x.pipeline)}" title="${esc(pipelineLabel[x.pipeline] || '')}"></span> <a href="${esc(x.url)}" target="_blank" rel="noopener noreferrer">MR ${esc(xNo(x))}</a>${x.draft ? ' · Draft' : ''}${x.target_branch ? ' → ' + esc(x.target_branch) : ''}</small>` : '<small>noch kein MR</small>'}`
    : u ? `<b>${esc(u.phase_label || u.phase)}: ${esc(u.agent_name)}</b><small><button type="button" class="linkish" data-arun="${u.id}">Lauf ${u.id}</button> · ${esc(u.status)}${t.access ? ' · ' + esc(t.access) : ''}</small>` : '<b>Sonstiger Worktree</b>';
  const stat = [x ? xBadge(x) : '', x && x.ahead ? `<span class="small">${x.ahead} Commits voraus</span>` : '', t.branch && t.commits ? `<span class="small">${t.commits} ${t.commits === 1 ? 'Commit' : 'Commits'}${t.sha ? ', bis ' + esc(t.sha) : ''}</span>` : '', (u || {}).taken || (a || {}).taken ? '<span class="chip sq-ok">übernommen</span>' : '',
    t.warn ? `<span class="chip warn">${esc(t.warn)}</span>` : ''].filter(Boolean).join(' ');
  const base = !r.branch && (t.from || t.of) ? `<span class="quiet">liest ${t.from ? `<code>${esc(short(t.from, 34))}</code>` : ''}${t.of ? ' aus Lauf ' + esc(t.of) : ''}</span>` : '<span class="quiet">(ohne Branch)</span>';
  return `<tr class="xk-${r.kind}${r.warn.length ? ' warn' : ''}"><td>${r.branch ? `<code class="${r.kind === 'agent' ? 'ag' : ''}" data-copy="${esc(r.branch)}">${esc(short(r.branch, 46))}</code>` : base}${many && names[r.pid] ? `<small>${esc(names[r.pid])}</small>` : ''}</td><td>${what}</td>
    <td>${r.wts.map(xWt).join('') || `<span class="quiet">${t.place ? esc(t.place) + (u.where ? ' · ' + esc(u.where) : '') : '–'}</span>`}</td><td>${stat || '<span class="quiet">–</span>'}${a && (a.proposed || a.created) ? `<div class="small">${bmAgentBranch(a)}</div>` : ''}</td></tr>`;
}
const X_ROWS = 6;
function xBranches(e) {
  if (!stOwn(e)) return '';
  bmAuto(e.id, stRuns(e).map(r => r.id + r.status).join());
  const { d, names, rows } = xRows(e), many = new Set(rows.map(r => r.pid).filter(Boolean)).size > 1, got = !!BM.d[e.id], open = LS.get('weiche.branches', true);
  const warn = rows.filter(r => r.warn.length).length, ag = rows.filter(r => r.kind === 'agent').length, all = XALL.has('br' + e.id), wts = rows.reduce((n, r) => n + r.wts.length, 0), feat = rows.filter(r => r.kind === 'feature');
  const sum = `${feat.length ? feat.slice(0, 2).map(r => `<code>${esc(short(r.branch, 40))}</code>`).join(' ') + (feat.length > 2 ? ' +' + (feat.length - 2) : '') : 'noch kein Feature-Branch'}${ag ? ` · ${ag} vom Agenten` : ''}${got ? ` · ${wts} ${wts === 1 ? 'Worktree' : 'Worktrees'}` : BM.busy[e.id] ? ' · lese Worktrees …' : ''}${warn ? ` · <span class="warn-t">${warn} mit Hinweis</span>` : ''}`;
  const unis = (d.universes || []).map(u => `<span class="small">${ic('planet')} Universum <b>${esc(u.name)}</b> ${u.up ? 'läuft' : 'gestoppt'} · ${Object.keys(u.repos || {}).length} Repos</span>`).join(' ');
  const errs = (BM.err[e.id] ? [{ where: 'Worktrees', error: BM.err[e.id] }] : []).concat(d.errors || []).map(x => `<div class="warn-t small">${esc(x.where)}: ${esc(x.error)}</div>`).join('');
  return `<details class="xbr" data-xbr="1" ${open ? 'open' : ''}><summary><h3>Branches <small>${sum}</small></h3></summary>
    ${rows.length ? `<div class="wwt"><table><thead><tr><th>Branch</th><th>Wofür</th><th>Worktree</th><th>Stand</th></tr></thead><tbody>${(all ? rows : rows.slice(0, X_ROWS)).map(r => xRow(r, names, many)).join('')}</tbody></table></div>` : '<div class="small quiet">Noch keine Branches oder Worktrees zu dieser Aufgabe.</div>'}
    ${rows.length > X_ROWS ? `<button type="button" class="linkish" data-xall="br${esc(e.id)}">${all ? 'Weniger zeigen' : `Alle ${rows.length} zeigen`}</button>` : ''}${errs}${unis}${bmCleanup(d.cleanup)}
    <div class="wbtns"><button type="button" class="quiet-btn" data-bmfresh="${esc(e.id)}" ${BM.busy[e.id] ? 'disabled' : ''}>Gegen git prüfen</button><span class="small quiet">Weiter geht nur, was committet ist. Auf deinen Feature-Branch kommt etwas nur mit «Übernehmen in …» im Lauf.</span></div></details>`;
}
document.addEventListener('toggle', ev => { const d = ev.target; if (d && d.dataset && d.dataset.xbr) LS.set('weiche.branches', d.open); }, true);
document.addEventListener('change', ev => {
  const c = ev.target; if (!c.dataset || !c.dataset.xpick) return;
  const s = XPICK[c.dataset.xpick] || (XPICK[c.dataset.xpick] = new Set()); if (!s.delete(c.value)) s.add(c.value); renderWeiche();
});
document.addEventListener('click', async ev => {
  const t = ev.target; if (!t.closest || !t.closest('#viewWeiche')) return;
  const all = t.closest('[data-xall]'), fr = t.closest('[data-xfresh]'), se = t.closest('[data-xsend]');
  if (all) { const k = all.dataset.xall; if (!XALL.delete(k)) XALL.add(k); renderWeiche(); return; }
  if (fr) {
    const [, w, k] = fr.dataset.xfresh.match(/^(.):(.*)$/s); fr.disabled = true;
    if (w === 't') { const [host, p, i] = k.split(':'), h = XT[k] || (XT[k] = {}); try { h.d = await post('/api/review/topics', { host, project_id: +p, iid: +i, fresh: true }); h.err = ''; } catch (e) { h.err = e.message; } h.t = Date.now(); renderWeiche(); } else { (XS[k] || {}).t = 0; renderWeiche(); }
    return;
  }
  if (se) {
    const e = fEntry(WSEL), k = se.dataset.xsend, dev = e && xDev(e, k.split(':')[0]); if (!dev) return;
    const n = xSonarNote((((XS[k] || {}).d || {}).findings || []).filter(f => xPicked(k, f)), !!k.split(':')[1]); if (!n.n) return;
    se.disabled = true;
    try { const x = await post('/api/agents/back', { run: dev.id, note: n.text }); toast(`${n.n} Findings an ${dev.agent_name}: Lauf ${x.id}`); await load(); } catch (err) { toast(err.message); se.disabled = false; }
  }
});
