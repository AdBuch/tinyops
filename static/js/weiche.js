// 2026.50.2: Weiche (Experiment, eigener Tab). Aus dem Design «Die Weiche»: Aufgaben in fester Reihenfolge links, in der Mitte
// genau eine Entscheidung und die Aufstellung der Aufgabe (Ticket und Branch, Testumgebung, Rollen), unten alle Agenten mit
// Token-Stand zum Ziehen. Orange heisst «du bist dran», Blau «ein Agent arbeitet»; sonst bleibt es still.
// Die Weiche zeigt nur, was Fokus schon weiss, und benutzt dieselben Knöpfe (data-fgo, data-uni, data-nbr …). Neu ist nur die
// Besetzung der Rollen je Aufgabe (/api/crew). Gestartet wird weiter über den Auftragsdialog, mit allen Sperren.
let WSEL = LS.get('weiche.sel', null), WPICK = null, CREW = null, WUNI = false;
const W_ROLES = [['plan', 'Planer', 3, 'Liest nur und plant. Mehrere planen unabhängig; Streitpunkte entscheidest du.'],
  ['develop', 'Entwickler', 1, 'Schreibt Code und Unit-Tests, behebt Sonar-Befunde und alles, was zurückkommt.'],
  ['review', 'Reviewer', 1, 'Liest den Diff gegen Ticket und Kriterien. Ändert nichts; Befunde mit Datei und Zeile.'],
  ['test', 'Tester', 1, 'Fährt das System in der Testumgebung: Systemtests, fehlende Tests, deine Prüfliste.']];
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
  const s1 = key && brs.length ? `<code>${esc(key)}</code> · ${brs.map(x => `<code>${esc(short(x.branch, 34))}</code>`).join(' ')}`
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
    const chips = who.map(aid => { const r = runs.find(x => x.agent === aid && x.phase === id);
      return `<span class="wwho">${esc(names[aid] || aid)}${r ? ` <small class="${r.active ? 'run' : ''}" data-arun="${r.id}" title="Lauf ${r.id} öffnen">${esc(r.status)}</small>` : ''}<button type="button" class="quiet-btn" data-wrm="${esc(id + ':' + aid)}" aria-label="${esc(names[aid] || aid)} als ${esc(lab)} entfernen">${ic('x')}</button></span>`; }).join('');
    const go = who.length ? `<button type="button" class="wgo" data-wgo="${esc(id)}" title="Auftragsdialog für ${esc(lab)} öffnen">${ic('play')} Starten</button>` : '';
    return `<div class="wslot${WPICK ? ' pick' : ''}" data-wrole="${esc(id)}" ${WPICK ? 'role="button" tabindex="0"' : ''}><div class="wsh"><b>${esc(lab)}</b><small>${who.length} von ${most}</small></div>
      <div class="small quiet">${esc(what)}</div>${chips}${who.length ? '' : `<div class="small quiet wdrop">${WPICK ? 'Klick: hier besetzen' : 'Agent hierher ziehen'}</div>`}${go}</div>`;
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
  $('wMain').innerHTML = cur ? `<div class="whead"><span class="fkey">${esc(eKey(cur))}</span>${srcTags(cur)}<h1>${esc(eTitle(cur))}</h1></div>${trackHtml(cur.d, true)}${wDecision(cur)}${wSetup(cur)}`
    : '<div class="wdec calm"><h2>Noch keine Aufgabe.</h2><p>Links oben einen Ticket-Key eintragen.</p></div>';
  $('wDock').innerHTML = wDock();
}
async function wCrewSave(task, roles) {
  try { CREW = (await post('/api/crew', { task, roles })).crew || {}; } catch (e) { toast(e.message); }
  renderWeiche();
}
function wAssign(role, aid) {
  const e = WSEL && fEntry(WSEL); if (!e || e.t !== 'card') { toast('Rollen gibt es für Aufgaben mit Ticket oder Branch.'); return; }
  const r = W_ROLES.find(x => x[0] === role), cur = Object.assign({}, wCrew(e)), list = (cur[role] || []).filter(x => x !== aid);
  cur[role] = r[2] === 1 ? [aid] : list.concat(aid).slice(-r[2]);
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
  if (go) { const e = fEntry(WSEL), aid = (wCrew(e)[go.dataset.wgo] || [])[0]; if (!e || !aid) return;
    agentRow(e.c.id, e.c.key || '', e.c.title, e.c.url, e.c.items); openAgentDlg({ ticket: e.c.id, agent: aid, phase: go.dataset.wgo }); return; }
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
