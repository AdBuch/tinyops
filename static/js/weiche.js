// 2026.50.2: Weiche (Experiment, eigener Tab). Aus dem Design «Die Weiche»: Aufgaben in fester Reihenfolge links, in der Mitte
// genau eine Entscheidung und die Aufstellung der Aufgabe (Ticket und Branch, Testumgebung, Rollen), unten alle Agenten mit
// Token-Stand zum Ziehen. Orange heisst «du bist dran», Blau «ein Agent arbeitet»; sonst bleibt es still.
// Die Weiche zeigt nur, was Fokus schon weiss, und benutzt dieselben Knöpfe (data-fgo, data-uni, data-nbr …). Neu ist nur die
// Besetzung der Rollen je Aufgabe (/api/crew). Gestartet wird weiter über den Auftragsdialog, mit allen Sperren.
let WSEL = LS.get('weiche.sel', null), WPICK = null, CREW = null, WUNI = false;
// 2026.50.3: Entwickler, Reviewer und Tester mit bis zu zwei Ersatz-Agenten (der erste ist der Haupt-Agent)
const W_ROLES = [['plan', 'Planer', 3, 'Liest nur und plant. Mehrere planen unabhängig; Streitpunkte entscheidest du.'],
  ['develop', 'Entwickler', 3, 'Schreibt Code und Unit-Tests. Hakt ein Kriterium ab, sobald ein Test es grün zeigt.'],
  ['review', 'Reviewer', 3, 'Liest den Diff gegen Ticket und Kriterien. Ändert nichts; Befunde mit Datei und Zeile.'],
  ['test', 'Tester', 3, 'Prüft jedes Kriterium im laufenden Universum gegen und widerspricht, wo es nicht stimmt.']];
const W_MIME = 'application/x-tinyops-weiche';
const wYou = e => e.d.next.owner === 'me' && e.d.next.kind !== 'done' && e.d.next.kind !== 'wait';
const wAgentBusy = e => e.d.next.owner === 'agent';
// Feste Reihenfolge: einmal gesehen, behält eine Aufgabe ihren Platz; neue kommen unten dazu (Regel «Nichts springt»)
function wEntries() {
  const all = focusEntries().filter(e => !e.side), ids = all.map(e => e.id);
  let order = LS.get('weiche.order', []).filter(id => ids.includes(id));
  ids.forEach(id => { if (!order.includes(id)) order.push(id); });
  LS.set('weiche.order', order);
  return order.map(id => all.find(e => e.id === id));
}
function wStrip(e) {
  if (e.d.hd) return '';
  const ph = state.flow.phases, cls = wYou(e) ? 'you' : wAgentBusy(e) ? 'ag' : 'now';
  return `<span class="wstrip" aria-hidden="true">${ph.map((p, i) => `<i class="${i < e.d.phase ? 'past' : i === e.d.phase ? cls : ''}" title="${esc(p.label)}"></i>`).join('')}</span>`;
}
function wRow(e, on) {
  const you = wYou(e);
  return `<button type="button" class="wrow${on ? ' on' : ''}${you ? ' you' : ''}" data-wsel="${esc(e.id)}" aria-current="${on}">
    <span class="wr1"><span class="fkey">${esc(eKey(e))}</span>${you ? '<span class="wdu">du</span>' : ''}</span>
    <span class="wtitle">${esc(eTitle(e))}</span>${wStrip(e)}</button>`;
}
function wCrew(e) { return ((CREW || {})[e.id]) || {}; }
function wRuns(e) { return AG().runs.filter(r => r.ticket === e.id); }
// -- Mitte oben: die eine Entscheidung (oder ausdrücklich: nichts für dich). IntelliJ, Universum und Ausprobieren stehen hier
// bewusst nicht: sie gehören zur Testumgebung in der Aufstellung (Funktionskarte: ein Platz je Funktion).
function wDecision(e) {
  const n = e.d.next;
  if (n.kind === 'done') return `<section class="wdec calm"><h2>Fertig.</h2><p>Hier ist nichts mehr zu tun.</p></section>`;
  if (!wYou(e)) {
    const who = { agent: 'Ein Agent arbeitet', ci: 'Die CI läuft', others: 'Andere sind dran' }[n.owner] || 'Wartet';
    return `<section class="wdec calm"><div class="wlab">${esc(who)}</div><h2>Nichts für dich.</h2><p>${esc(n.label)}${n.why ? ' · ' + esc(n.why) : ''}</p>
      <div class="wbtns">${goBtn(e, 'ghost')}<button type="button" data-fopen="${esc(e.id)}">${ic('list')} Details</button></div></section>`;
  }
  // Branch fehlt: derselbe Knopf wie in der Aufstellung (anlegen statt Befehl kopieren), damit es nur einen Weg gibt
  const nb = n.id === 'branch' && e.t === 'card' && e.c.key;
  const main = nb ? `<button type="button" class="primary big" data-nbr="${esc(JSON.stringify({ key: e.c.key, src: nbSrc(e) }))}">${ic('branch')} Branch anlegen</button>` : goBtn(e, 'primary big');
  return `<section class="wdec"><div class="wlab">Du bist dran</div><h2>${esc(n.label)}</h2>${n.why ? `<p>${esc(n.why)}</p>` : ''}
    <div class="wbtns">${main}${doneBtn(e)}${e.t === 'review' && typeof rvBtn === 'function' ? rvBtn(e) : ''}<button type="button" data-fopen="${esc(e.id)}">${ic('list')} Details</button></div></section>`;
}
// -- Aufstellung: Ticket und Branch, Testumgebung, Rollen. Reihenfolge wie gewünscht: erst die Umgebung, dann die Agenten.
function wStep(n, ok, title, body) {
  return `<div class="wstep${ok ? ' ok' : ''}"><span class="wnum">${ok ? ic('check') : n}</span><div><b>${esc(title)}</b><div class="small">${body}</div></div></div>`;
}
function wSetup(e) {
  if (e.t !== 'card' || e.c.idea_id) return '';
  const c = e.c, key = c.key || '', brs = c.items.filter(x => x.branch);
  const nbBtn = key ? `<button type="button" class="quiet-btn" data-nbr="${esc(JSON.stringify({ key, src: nbSrc(e) }))}">${ic('plus')} Branch in weiterem Repo</button>` : '';
  const s1 = key && brs.length ? `<code>${esc(key)}</code> · ${brs.map(x => `<code title="${esc(x.project || '')}">${esc(short(x.branch, 34))}</code>`).join(' ')}${nbBtn}${wTrees(e)}`
    : key ? (e.d.next.id === 'branch' ? 'Branch fehlt: oben anlegen.' : `Branch fehlt. <button type="button" data-nbr="${esc(JSON.stringify({ key, src: nbSrc(e) }))}">${ic('branch')} Branch anlegen</button>`)
      : `Ticket fehlt. ${e.d.next.id === 'ticket' ? goBtn(e, 'primary') : '<span class="quiet">Im Board oder in den Details zuordnen.</span>'}`;
  const u = key && UNI && (UNI.items || []).find(x => x.key === key);
  const mr = c.items.find(x => x.iid && x.ide);
  const src = mr ? { kind: 'mr', host: mr.host || 'gitlab', project_id: mr.project_id, iid: mr.iid, key } : { kind: 'key', key };
  const s2 = u ? uniCard(u, true) : key ? `Noch keine. <button type="button" ${brs.length ? 'class="primary"' : ''} data-uni="${esc(JSON.stringify(src))}">${ic('planet')} Universum anlegen</button>
      <span class="quiet">Worktree, IntelliJ mit Run-Configs, Umsysteme, eigene Ports. Kubernetes kommt mit Universen II.</span>` : '<span class="quiet">Braucht zuerst ein Ticket.</span>';
  const crew = wCrew(e), runs = wRuns(e), names = Object.fromEntries(AG().agents.map(a => [a.id, a.name]));
  const slots = W_ROLES.map(([id, lab, most, what]) => {
    const who = crew[id] || [];
    const chips = who.map((aid, i) => { const r = runs.find(x => x.agent === aid && x.phase === id);
      return `<span class="wwho${id !== 'plan' && i ? ' alt' : ''}">${id !== 'plan' && i ? '<i>Ersatz</i>' : ''}${esc(names[aid] || aid)}${r ? ` <small class="${r.active ? 'run' : ''}" data-arun="${r.id}" title="Lauf ${r.id} öffnen">${esc(r.status)}</small>` : ''}<button type="button" class="quiet-btn" data-wrm="${esc(id + ':' + aid)}" aria-label="${esc(names[aid] || aid)} als ${esc(lab)} entfernen">${ic('x')}</button></span>`; }).join('');
    const go = who.length ? `<button type="button" class="wgo" data-wgo="${esc(id)}" title="Auftragsdialog für ${esc(lab)} öffnen">${ic('play')} Starten</button>` : '';
    return `<div class="wslot${WPICK ? ' pick' : ''}" data-wrole="${esc(id)}" ${WPICK ? 'role="button" tabindex="0"' : ''}><div class="wsh"><b>${esc(lab)}</b><small>${id === 'plan' ? who.length + ' von ' + most : who.length > 1 ? '+ ' + (who.length - 1) + ' Ersatz' : ''}</small></div>
      <div class="small quiet">${esc(what)}</div>${chips}${who.length < most ? `<div class="small quiet wdrop">${WPICK ? 'Klick: hier besetzen' : who.length ? (id === 'plan' ? 'weiteren Planer hierher ziehen' : 'Ersatz hierher ziehen') : 'Agent hierher ziehen'}</div>` : ''}${go}</div>`;
  }).join('');
  const ready = key && brs.length, env = !!u;
  return `<section class="wsetup" aria-label="Aufstellung"><h3>Aufstellung <small>erst die Umgebung, dann die Agenten</small></h3>
    ${wStep(1, ready, 'Ticket und Branch', s1)}${wStep(2, env, 'Testumgebung', s2)}
    ${wStep(3, Object.keys(crew).length > 0, 'Rollen', AG().agents.length ? 'Agenten unten auf eine Rolle ziehen (oder anklicken, dann die Rolle).' : 'Noch kein Agent eingerichtet: Einstellungen → Coding-Agenten.')}
    <div class="wslots">${slots}</div>${!env && Object.keys(crew).length ? '<div class="small warn-t">Ohne Testumgebung testen Agenten und du nicht gegen dasselbe. Besser zuerst das Universum.</div>' : ''}</section>`;
}
// -- Unten: alle Agenten mit Stand und Token-Stand im knappsten Fenster
function wDock() {
  const ag = AG().agents;
  if (!ag.length) return '';
  const busy = {}; AG().runs.filter(r => r.active).forEach(r => { busy[r.agent] = r; });
  return `<span class="wdh">Agenten</span>` + ag.map(a => {
    const q = typeof agQuota === 'function' ? agQuota(a) : null, r = busy[a.id];
    const pct = q && q.pct != null ? Math.max(0, Math.min(100, q.pct)) : null;
    const tok = !a.cloud ? 'lokal, ohne Kontingent' : q ? q.text : 'Kontingent unbekannt';
    return `<button type="button" class="wag${WPICK === a.id ? ' on' : ''}${r ? ' busy' : ''}" draggable="true" data-wag="${esc(a.id)}" title="${esc(a.label || '')}${a.where ? ' · ' + esc(a.where) : ''}. Ziehen auf eine Rolle, oder anklicken und dann die Rolle.">
      <span class="wan"><b>${esc(a.name)}</b><small>${a.cloud ? 'Cloud' : 'lokal'}</small></span>
      <span class="wbar" aria-hidden="true"><i class="${pct === null ? 'na' : q.cls}" style="width:${pct === null ? 100 : pct}%"></i></span>
      <span class="wtok">${esc(r ? 'arbeitet: ' + r.ticket : tok)}</span></button>`;
  }).join('');
}
function renderWeiche() {
  if (!state || view !== 'weiche') return;
  if (CREW === null) { CREW = {}; api('GET', '/api/crew').then(r => { CREW = r.crew || {}; renderWeiche(); }).catch(() => {}); }
  if (!WUNI && typeof uniLoad === 'function') { WUNI = true; uniLoad().then(() => renderWeiche()); }
  if (!state.flow) { $('wMain').innerHTML = '<div class="quiet">lädt …</div>'; return; }
  const es = wEntries(), main = es.filter(e => !(e.t === 'card' && e.c.idea_id)), ideas = es.filter(e => e.t === 'card' && e.c.idea_id);
  let cur = es.find(e => e.id === WSEL) || main.find(wYou) || main[0];
  WSEL = cur ? cur.id : null;
  const you = main.filter(wYou).length, run = AG().runs.filter(r => r.active).length;
  $('wHead').innerHTML = `<b class="${you ? 'you-t' : ''}">${you ? you + ' warten auf dich' : 'Nichts wartet auf dich'}</b><span class="quiet">${run ? run + (run === 1 ? ' Agent arbeitet' : ' Agenten arbeiten') : 'kein Agent arbeitet'}</span><span class="quiet small">Experiment · Fokus bleibt, wie er ist</span>`;
  $('wList').innerHTML = `<div class="wadd"><input id="wAddIn" type="text" maxlength="200" autocomplete="off" placeholder="Ticket-Key oder Idee …" aria-label="Neue Aufgabe oder Idee"><button type="button" id="wAddBtn">${ic('plus')}</button></div>
    <div class="wlist">${main.map(e => wRow(e, cur && e.id === cur.id)).join('') || '<div class="quiet small">Keine Aufgaben.</div>'}</div>
    ${ideas.length ? `<details class="wideas"><summary>Ideen und Geplantes <small>${ideas.length}</small></summary>${ideas.map(e => wRow(e, cur && e.id === cur.id)).join('')}</details>` : ''}`;
  const keep = ['wMsg', 'wAnsIn', 'wTo'].filter(id => $(id)).map(id => ({ id, v: $(id).value, f: document.activeElement === $(id) }));     // Eingaben überstehen das Neuzeichnen
  $('wMain').innerHTML = cur ? `<div class="whead"><span class="fkey">${esc(eKey(cur))}</span>${srcTags(cur)}<h1>${esc(eTitle(cur))}</h1></div>${trackHtml(cur.d, true)}${wDecision(cur)}${wSetup(cur)}${wCriteria(cur)}${wChat(cur)}`
    : '<div class="wdec calm"><h2>Noch keine Aufgabe.</h2><p>Links oben einen Ticket-Key eintragen.</p></div>';
  $('wDock').innerHTML = wDock();
  keep.forEach(k => { const x = $(k.id); if (x) { x.value = k.v; if (k.f) x.focus(); } });
}
async function wCrewSave(task, roles) {
  try { CREW = (await post('/api/crew', { task, roles })).crew || {}; } catch (e) { toast(e.message); }
  renderWeiche();
}
function wAssign(role, aid) {
  const e = WSEL && fEntry(WSEL); if (!e || e.t !== 'card') { toast('Rollen gibt es für Aufgaben mit Ticket oder Branch.'); return; }
  const r = W_ROLES.find(x => x[0] === role), cur = Object.assign({}, wCrew(e)), list = (cur[role] || []).filter(x => x !== aid);
  cur[role] = list.concat(aid).slice(0, r[2]);
  WPICK = null; wCrewSave(e.id, cur);
}
async function wAdd() {
  const i = $('wAddIn'), v = i.value.trim(); if (!v) return;
  const isKey = /^[A-Za-z][A-Za-z0-9_]{1,19}-\d{1,9}$/.test(v);
  i.value = '';
  if (isKey) WSEL = v.toUpperCase();
  await act(() => post('/api/board/add', { title: v, stage: isKey ? 'planned' : 'idea', pool_id: null }), isKey ? `${v.toUpperCase()} eingeplant` : 'Im Ideenpool');
}
document.addEventListener('click', ev => {
  const t = ev.target; if (!t.closest || !t.closest('#viewWeiche')) return;
  const s = t.closest('[data-wsel]'); if (s) { WSEL = s.dataset.wsel; LS.set('weiche.sel', WSEL); WPICK = null; renderWeiche(); return; }
  const a = t.closest('[data-wag]'); if (a) { WPICK = WPICK === a.dataset.wag ? null : a.dataset.wag; renderWeiche(); return; }
  const rm = t.closest('[data-wrm]');
  if (rm) { const [role, aid] = rm.dataset.wrm.split(':'), e = fEntry(WSEL); if (!e) return; const cur = Object.assign({}, wCrew(e)); cur[role] = (cur[role] || []).filter(x => x !== aid); wCrewSave(e.id, cur); return; }
  const go = t.closest('[data-wgo]');
  if (go) { wGo(go.dataset.wgo); return; }
  if (t.closest('#wAddBtn')) { wAdd(); return; }
  const sl = WPICK && t.closest('[data-wrole]'); if (sl && !t.closest('button')) wAssign(sl.dataset.wrole, WPICK);
});
document.addEventListener('keydown', ev => {
  if (ev.target.id === 'wAddIn' && ev.key === 'Enter') { ev.preventDefault(); wAdd(); return; }
  if (WPICK && ev.key === 'Enter' && ev.target.matches && ev.target.matches('[data-wrole]')) { ev.preventDefault(); wAssign(ev.target.dataset.wrole, WPICK); }
  if (WPICK && ev.key === 'Escape' && view === 'weiche') { WPICK = null; renderWeiche(); }
});
document.addEventListener('dragstart', ev => {
  const a = ev.target.closest && ev.target.closest('#viewWeiche [data-wag]'); if (!a) return;
  ev.dataTransfer.setData(W_MIME, a.dataset.wag); ev.dataTransfer.effectAllowed = 'copy'; a.classList.add('dragging');
});
document.addEventListener('dragover', ev => {
  const s = ev.target.closest && ev.target.closest('#viewWeiche [data-wrole]');
  if (!s || !ev.dataTransfer || !ev.dataTransfer.types.includes(W_MIME)) return;
  ev.preventDefault(); ev.dataTransfer.dropEffect = 'copy';
  document.querySelectorAll('#viewWeiche .dropok').forEach(x => { if (x !== s) x.classList.remove('dropok'); }); s.classList.add('dropok');
});
document.addEventListener('drop', ev => {
  const s = ev.target.closest && ev.target.closest('#viewWeiche [data-wrole]');
  if (!s || !ev.dataTransfer.types.includes(W_MIME)) return;
  ev.preventDefault(); s.classList.remove('dropok'); wAssign(s.dataset.wrole, ev.dataTransfer.getData(W_MIME));
});

// -- 2026.50.3: Starten mit Ersatz. Der erste besetzte Agent, der frei ist und Tokens hat; sonst der nächste. Review und Test
// prüfen den letzten fertigen Entwickeln-Lauf (derselbe Stand für beide).
function wPickAgent(ids) {
  const ag = AG().agents, busy = new Set(AG().runs.filter(r => r.active).map(r => r.agent));
  const ok = id => { const a = ag.find(x => x.id === id); if (!a) return false; const q = typeof agQuota === 'function' ? agQuota(a) : null; return !busy.has(id) && !(q && q.pct === 0); };
  return ids.find(ok) || null;
}
function wGo(role) {
  const e = fEntry(WSEL); if (!e || e.t !== 'card') return;
  const ids = wCrew(e)[role] || [], aid = wPickAgent(ids);
  if (!aid) { toast('Alle Agenten dieser Rolle sind beschäftigt oder ohne Tokens. Ersatz hinzufügen oder warten.'); return; }
  if (aid !== ids[0]) toast('Ersatz springt ein: ' + ((AG().agents.find(a => a.id === aid) || {}).name || aid));
  const o = { ticket: e.c.id, agent: aid, phase: role };
  if (role === 'review' || role === 'test') {
    const dev = wRuns(e).filter(r => r.phase === 'develop' && r.status === 'fertig').sort((a, b) => b.id - a.id)[0];
    if (!dev) { toast(role === 'review' ? 'Review braucht zuerst einen fertigen Entwickeln-Lauf.' : 'Test braucht zuerst einen fertigen Entwickeln-Lauf.'); return; }
    o.parent = dev.id; o.pid = dev.project_id;
  }
  agentRow(e.c.id, e.c.key || '', e.c.title, e.c.url, e.c.items); openAgentDlg(o);
}
// -- Branches und Worktrees der Agenten an dieser Aufgabe: wo sie liegen, wie weit sie sind, übernehmen im Lauf («Übernehmen in …»)
function wTrees(e) {
  const rs = wRuns(e).filter(r => r.out_branch || r.mode === 'worktree').sort((a, b) => b.id - a.id).slice(0, 6);
  if (!rs.length) return '';
  return `<ul class="wtrees">${rs.map(r => `<li><code class="ag">${esc(r.out_branch || r.branch || '?')}</code><span>${esc(r.agent_name)} · ${esc(r.phase_label || '')} · ${esc(r.where || '')}${r.mode === 'worktree' ? ' · eigener Worktree' : r.mode ? ' · ' + esc(r.mode) : ''}</span>
    <span class="quiet">${esc(r.taken ? 'übernommen' : r.status)}</span><button type="button" class="quiet-btn" data-arun="${r.id}" title="Lauf ${r.id}: Änderungen, «Übernehmen in …»">Lauf ${r.id}</button></li>`).join('')}</ul>`;
}
// -- Kriterien mit drei Haken: Entwickler (Test grün), Tester (im laufenden System), du (Abnahme). Daten aus der Prüfliste je Ticket.
const WTC = {};
function wTcLoad(key, force) {
  const c = WTC[key];
  if (!force && c && (c.busy || Date.now() - c.t < 20000)) return;
  WTC[key] = Object.assign(c || {}, { busy: true, t: Date.now() });
  post('/api/test/list', { key }).then(d => { WTC[key] = { d, t: Date.now() }; if (view === 'weiche') renderWeiche(); })
    .catch(err => { WTC[key] = { err: err.message, t: Date.now() }; });
}
const W_MARK = { ok: ['✓', 'y', 'erfüllt'], open: ['✗', 'n', 'offen'], unclear: ['?', 'q', 'unklar'], '': ['·', '', 'nicht gemeldet'] };
function wMark(st, note, who) {
  if (st === null || st === undefined) return `<span class="wck" title="${esc(who)}: noch kein Lauf">–</span>`;
  const [g, c, l] = W_MARK[st] || W_MARK[''];
  return `<span class="wck ${c}" title="${esc(who)}: ${esc(l)}${note ? ' · ' + esc(note) : ''}">${g}</span>`;
}
function wCriteria(e) {
  if (e.t !== 'card' || !e.c.key || e.c.idea_id) return '';
  wTcLoad(e.c.key);
  const c = WTC[e.c.key] || {}, d = c.d;
  if (c.err) return `<section class="wcrit"><h3>Kriterien</h3><div class="small quiet">${esc(c.err)}</div></section>`;
  if (!d) return '<section class="wcrit"><h3>Kriterien</h3><div class="small quiet">lädt …</div></section>';
  const rows = d.items.filter(i => i.source === 'Kriterium');
  if (!rows.length) return '';
  const clash = rows.filter(i => i.clash).length;
  return `<section class="wcrit"><h3>Kriterien <small>Entwickler · Tester · du</small></h3>
    <div class="wct"><div class="wch"><span>Kriterium</span><span>Entw.</span><span>Tester</span><span>Du</span></div>
    ${rows.map(i => `<div class="wcr${i.clash ? ' clash' : ''}" data-wtc="${esc(i.id)}"><div><b>${esc(i.text)}</b>${i.dev_note || i.test_note ? `<small>${esc([i.dev_note && 'Entwickler: ' + i.dev_note, i.test_note && 'Tester: ' + i.test_note].filter(Boolean).join(' · '))}</small>` : ''}${i.clash ? '<small class="you-t">Widerspruch: Entwickler sagt erfüllt, der Tester bestätigt es nicht.</small>' : ''}</div>
      ${wMark(i.dev, i.dev_note, 'Entwickler')}${wMark(i.test, i.test_note, 'Tester')}
      <span class="wme"><button type="button" class="${i.state === 'ok' ? 'on' : ''}" data-wtcset="ok" aria-label="Abnehmen" title="Abnehmen">${ic('check')}</button><button type="button" class="${i.state === 'fail' ? 'on bad' : ''}" data-wtcset="fail" aria-label="Geht nicht" title="Geht nicht">${ic('x')}</button></span></div>`).join('')}</div>
    ${clash && d.dev_run ? `<div class="wbtns"><button type="button" data-wtcback="1">↺ ${clash} Widerspruch${clash > 1 ? 'e' : ''} zurück an ${esc(d.dev_agent)}</button></div>` : ''}</section>`;
}
async function wTcSet(id, state) {
  const e = fEntry(WSEL); if (!e || !e.c.key) return;
  let note;
  if (state === 'fail') { note = prompt('Was ging nicht? Ein Satz reicht, er geht so an den Entwickler.'); if (!note) return; }
  try { WTC[e.c.key] = { d: await post('/api/test/check', { key: e.c.key, id, state: (WTC[e.c.key].d.items.find(i => i.id === id) || {}).state === state ? '' : state, note }), t: Date.now() }; }
  catch (err) { toast(err.message); }
  renderWeiche();
}
async function wTcBack() {
  const e = fEntry(WSEL), d = e && (WTC[e.c.key] || {}).d; if (!d || !d.dev_run) return;
  const rows = d.items.filter(i => i.clash).map(i => `- ${i.text}: Tester meldet ${i.test === 'open' ? 'offen' : i.test || 'nichts'}${i.test_note ? ' («' + i.test_note + '»)' : ''}`);
  try { const x = await post('/api/agents/back', { run: d.dev_run, note: 'Der Tester bestätigt diese Kriterien nicht:\n' + rows.join('\n') }); toast(`Zurück an ${d.dev_agent}: Lauf ${x.id}`); await load(); }
  catch (err) { toast(err.message); }
}
// -- Gespräch: alle Läufe der Aufgabe in einem Verlauf, je Sprecher mit Rolle. Offene Frage oben mit Antwort; Nachricht in die Sitzung.
function wChat(e) {
  if (e.t !== 'card') return '';
  const rs = wRuns(e).slice().sort((a, b) => a.id - b.id);
  if (!rs.length) return '';
  const by = Object.fromEntries(rs.map(r => [r.id, r])), seen = new Set(), msgs = [];
  rs.forEach(r => (r.thread || []).forEach(m => { const k = m.run + '|' + m.who + '|' + m.text; if (!seen.has(k)) { seen.add(k); msgs.push(m); } }));
  const q = rs.find(r => r.question);
  const line = m => { const r = by[m.run] || {}, me = m.who === 'du';
    return `<li class="${me ? 'me' : 'ag ph-' + esc(r.phase || 'develop')}${m.busy ? ' busy' : ''}"><div class="wmh"><b>${me ? 'Du' : esc(r.agent_name || 'Agent')}</b><small>${esc(r.phase_label || '')} · Lauf ${m.run}</small></div><div class="wmt">${esc(m.text)}</div></li>`; };
  const ask = q ? `<div class="wq"><b>${esc(q.agent_name)} fragt:</b> ${esc(q.question.question)}<div class="wbtns">${(q.question.options || []).map(o => `<button type="button" data-wans="${q.id}" data-v="${esc(o)}">${esc(o)}</button>`).join('')}
    <input id="wAnsIn" maxlength="2000" placeholder="Eigene Antwort …" aria-label="Antwort"><button type="button" class="primary" data-wans="${q.id}">Antworten</button></div></div>` : '';
  const done = rs.filter(r => !r.active && r.status !== 'zugewiesen'), last = {};
  done.forEach(r => { last[r.agent] = r; });
  const tg = Object.values(last).sort((a, b) => b.id - a.id);
  const comp = tg.length ? `<div class="wcomp"><label class="small quiet" for="wTo">an</label><select id="wTo">${tg.map(r => `<option value="${r.id}">${esc(r.agent_name)} · ${esc(r.phase_label || '')}</option>`).join('')}</select>
    <input id="wMsg" maxlength="4000" placeholder="Frage oder Auftrag, geht in dieselbe Sitzung …" aria-label="Nachricht"><button type="button" class="primary" id="wSend">Senden</button></div>` : '';
  return `<section class="wchat"><h3>Gespräch <small>${rs.length} Läufe</small></h3>${ask}<ol class="wmsgs">${msgs.slice(-40).map(line).join('')}</ol>${comp}</section>`;
}
async function wAnswer(rid, text) {
  const r = AG().runs.find(x => x.id === rid); if (!r || !r.question || !text) return;
  try { await post('/api/agents/answer', { run: rid, qid: r.question.id, text }); toast('Antwort geschickt. Der Agent arbeitet weiter.'); await load(); } catch (err) { toast(err.message); }
}
async function wSend() {
  const text = ($('wMsg').value || '').trim(), rid = +$('wTo').value; if (!text) { $('wMsg').focus(); return; }
  try { const x = await post('/api/agents/continue', { run: rid, text }); $('wMsg').value = ''; toast(x.session ? 'Gesendet: gleiche Sitzung, Lauf ' + x.id : 'Neue Sitzung, Lauf ' + x.id); await load(); }
  catch (err) { toast(err.message); }
}
document.addEventListener('click', ev => {
  const t = ev.target; if (!t.closest || !t.closest('#viewWeiche')) return;
  const tc = t.closest('[data-wtcset]'); if (tc) { wTcSet(tc.closest('[data-wtc]').dataset.wtc, tc.dataset.wtcset); return; }
  if (t.closest('[data-wtcback]')) { wTcBack(); return; }
  const an = t.closest('[data-wans]'); if (an) { wAnswer(+an.dataset.wans, an.dataset.v || ($('wAnsIn') ? $('wAnsIn').value.trim() : '')); return; }
  if (t.closest('#wSend')) wSend();
});
document.addEventListener('keydown', ev => { if (ev.target.id === 'wMsg' && ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); wSend(); } });
