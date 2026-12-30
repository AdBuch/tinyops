// 2026.50.2: Weiche (Experiment, eigener Tab). Aus dem Design «Die Weiche»: Aufgaben in fester Reihenfolge links, in der Mitte
// genau eine Entscheidung und die Aufstellung der Aufgabe (Ticket und Branch, Testumgebung, Rollen), unten alle Agenten mit
// Token-Stand zum Ziehen. Orange heisst «du bist dran», Blau «ein Agent arbeitet»; sonst bleibt es still.
// Die Weiche zeigt nur, was Fokus schon weiss, und benutzt dieselben Knöpfe (data-fgo, data-uni, data-nbr …). Neu ist nur die
// Besetzung der Rollen je Aufgabe (/api/crew). Gestartet wird weiter über den Auftragsdialog, mit allen Sperren.
let WSEL = LS.get('weiche.sel', null), WPICK = null, CREW = null, WUNI = false;
// 2026.50.3: Entwickler, Reviewer und Tester mit bis zu zwei Ersatz-Agenten (der erste ist der Haupt-Agent)
const W_ROLES = [['coordinate', 'Koordinator', 3, 'Richtet die Aufgabe ein: Branch-Karte, Universum anlegen und starten. Ändert keinen Code; danach startet der Ablauf Planen oder Entwickeln.'],
  ['plan', 'Planer', 3, 'Liest nur und plant. Mehrere planen unabhängig; Streitpunkte entscheidest du.'],
  ['develop', 'Entwickler', 3, 'Schreibt Code und Unit-Tests. Hakt ein Kriterium ab, sobald ein Test es grün zeigt.'],
  ['review', 'Reviewer', 3, 'Liest den Diff gegen Ticket und Kriterien. Ändert nichts; Befunde mit Datei und Zeile.'],
  ['test', 'Tester', 3, 'Prüft jedes Kriterium im laufenden Universum gegen und widerspricht, wo es nicht stimmt.']];
const W_MIME = 'application/x-tinyops-weiche';
const wYou = e => e.d.next.owner === 'me' && e.d.next.kind !== 'done' && e.d.next.kind !== 'wait';
const wAgentBusy = e => e.d.next.owner === 'agent';
const W_TOP = 3;
const wPlanned = e => !e.d.hd && (state.flow.phases[e.d.phase] || {}).id === 'plan';
const wRank = e => wPlanned(e) ? 2 : wYou(e) ? 0 : 1;
function wSplit(main) {
  const ranked = main.map((e, i) => [wRank(e), i, e]).sort((a, b) => a[0] - b[0] || a[1] - b[1]).map(x => x[2]);
  return { top: ranked.slice(0, W_TOP), more: ranked.slice(W_TOP) };
}
// 2026.51.2: «Details» öffnet in der Weiche in der Mitte; die Übersicht der Aufgabe rutscht nach rechts. Klick auf die Übersicht
// (nicht auf einen Knopf) oder Escape schliesst die Details, dann rutscht sie zurück. Schmale Fenster behalten das Panel wie bisher.
let W_FXHOME = null;
function wFxDock() {
  const v = $('viewWeiche'), p = $('fx'), slot = $('wFx'); if (!v || !p || !slot) return;
  const dock = view === 'weiche' && !!FXID && !matchMedia('(max-width: 960px)').matches;
  v.classList.toggle('wfx', dock);
  if (dock && p.parentNode !== slot) { W_FXHOME = W_FXHOME || { parent: p.parentNode, next: p.nextSibling }; slot.appendChild(p); }
  if (!dock && view !== 'weiche' && W_FXHOME && p.parentNode === slot) W_FXHOME.parent.insertBefore(p, W_FXHOME.next);
}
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
  if (e.t === 'review') { const st = wRvSteps(e, true); return `<span class="wstrip" aria-hidden="true">${st.map(x => `<i class="${x.state === 'past' ? 'past' : x.state === 'now' ? (x.who === 'du' ? 'you' : 'ag') : ''}" title="${esc(x.label)}"></i>`).join('')}</span>`; }
  const ph = state.flow.phases, cls = wYou(e) ? 'you' : wAgentBusy(e) ? 'ag' : 'now';
  return `<span class="wstrip" aria-hidden="true">${ph.map((p, i) => `<i class="${i < e.d.phase ? 'past' : i === e.d.phase ? cls : ''}" title="${esc(p.label)}"></i>`).join('')}</span>`;
}
function wRow(e, on) {
  const you = wYou(e);
  // 2026.51.7 (Feinschliff): die Zeile wurde oft lange angesehen, ohne Klick; der Hinweis sagt, was ein Klick tut und wo die Aufgabe steht
  const tip = `${eKey(e)}: ${eTitle(e)}${on ? ' (offen)' : ' – Klick öffnet sie in der Mitte'}${you ? ' · du bist dran' : ''}`;
  return `<button type="button" class="wrow${on ? ' on' : ''}${you ? ' you' : ''}" data-wsel="${esc(e.id)}" aria-current="${on}" title="${esc(tip)}">
    <span class="wr1"><span class="fkey">${esc(eKey(e))}</span>${you ? '<span class="wdu">du</span>' : ''}</span>
    <span class="wtitle">${esc(eTitle(e))}</span>${wStrip(e)}</button>`;
}
function wCrew(e) { return ((CREW || {})[e.id]) || {}; }
function wRuns(e) { return AG().runs.filter(r => r.ticket === e.id); }
// 2026.53.11: ein Lauf, der einem anderen Agenten nur geantwortet hat, ist kein Schritt; ändert er Code oder Befunde, schon (talk.steps)
function wIsStep(r) {
  if (r.mr) return false;
  if (!r.talk || r.active || (r.findings || []).length) return true;
  const p = wBefore(r), sha = x => ((x || {}).tree || {}).sha || '', dirty = x => ((x || {}).result || {}).dirty || 0, ph = r.phase || 'develop';
  if (ph === 'plan') return !!r.summary && r.summary !== (p || {}).summary && (r.says || []).some(m => m.end);
  if (ph === 'review') return ((p || {}).findings || []).length > 0 && (r.says || []).some(m => m.end);      // einem Einwand zugestimmt: Befunde zurückgezogen
  if (ph === 'test' && (r.criteria || []).some(c => c.state && c.state !== (wMarks(p).find(x => x.n === c.n) || {}).state)) return true;
  const files = x => JSON.stringify(((x || {}).result || {}).files || []);
  if (ph === 'coordinate' && files(r) !== files(p)) return true;
  return ['develop', 'test', 'coordinate'].includes(ph) && sha(r) !== sha(p) || ['develop', 'coordinate'].includes(ph) && dirty(r) !== dirty(p);
}
// Der Lauf, dessen Ergebnis vor einer Antwort galt: Antworten ohne Änderung zählen nicht
function wBefore(r) { const p = AG().runs.find(x => String(x.id) === String(r.resume_of)); return p && p.talk && !wIsStep(p) ? wBefore(p) : p; }
// Kriterien nach einem Lauf: in einer Antwort meldet der Tester nur, was sich ändert, der Rest gilt weiter
function wMarks(r) {
  const own = (r || {}).criteria || []; if (!r || !r.talk || r.phase !== 'test') return own;
  const set = own.filter(c => c.state); return set.concat(wMarks(wBefore(r)).filter(c => !set.some(x => x.n === c.n)));
}
// -- Mitte oben: die eine Entscheidung (oder ausdrücklich: nichts für dich). IntelliJ, Universum und Ausprobieren stehen hier
// bewusst nicht: sie gehören zur Testumgebung in der Aufstellung (Funktionskarte: ein Platz je Funktion).
function wDecision(e) {
  if (e.t === 'review' && rvMr(e)) return wRvDecision(e);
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
// 2026.53.9: Platz einer Rolle und Testumgebung einzeln, damit jede Ansicht (stages.js) nur das zeigt, was dort zählt
function wSlot(e, id) {
  const [, lab, most, what] = W_ROLES.find(x => x[0] === id), crew = wCrew(e), runs = wRuns(e), names = Object.fromEntries(AG().agents.map(a => [a.id, a.name]));
  const who = crew[id] || [], sub = id !== 'plan' && !(id === 'review' && crew.review_mode === 'all');      // 2026.53.5: alle prüfen, kein Ersatz
  const chips = who.map((aid, i) => { const r = runs.find(x => x.agent === aid && x.phase === id);
    const nm = r ? `<button type="button" class="wnm" data-arun="${r.id}" title="Lauf ${r.id} öffnen">${esc(names[aid] || aid)}</button>`
      : `<button type="button" class="wnm" data-wgo="${esc(id)}" title="Auftrag für ${esc(lab)} öffnen (wie «Starten»)">${esc(names[aid] || aid)}</button>`;
    return `<span class="wwho${sub && i ? ' alt' : ''}">${sub && i ? '<i>Ersatz</i>' : ''}${nm}${r ? ` <small class="${r.active ? 'run' : ''}" data-arun="${r.id}" title="Lauf ${r.id} öffnen">${esc(r.status)}</small>` : ''}<button type="button" class="quiet-btn" data-wrm="${esc(id + ':' + aid)}" aria-label="${esc(names[aid] || aid)} als ${esc(lab)} entfernen">${ic('x')}</button></span>`; }).join('');
  const go = who.length ? `<button type="button" class="wgo" data-wgo="${esc(id)}" title="Auftragsdialog für ${esc(lab)} öffnen">${ic('play')} Starten</button>` : '';
  return `<div class="wslot${WPICK ? ' pick' : ''}" data-wrole="${esc(id)}" ${WPICK ? 'role="button" tabindex="0"' : ''}><div class="wsh"><b>${esc(lab)}</b><small>${!sub ? who.length + ' von ' + most : who.length > 1 ? '+ ' + (who.length - 1) + ' Ersatz' : ''}</small></div>
      <div class="small quiet">${esc(what)}</div>${chips}${id === 'review' ? wMode(crew) : ''}${who.length < most ? `<div class="small quiet wdrop">${WPICK ? 'Klick: hier besetzen' : who.length ? (id === 'review' ? 'weiteren Reviewer hierher ziehen' : id === 'plan' ? 'weiteren Planer hierher ziehen' : 'Ersatz hierher ziehen') : 'Agent hierher ziehen'}</div>` : ''}${go}</div>`;
}
const wUniOf = e => e.c.key && UNI && (UNI.items || []).find(x => x.key === e.c.key);
function wEnv(e) {
  const c = e.c, key = c.key || '', u = wUniOf(e), mr = c.items.find(x => x.iid && x.ide);
  const src = mr ? { kind: 'mr', host: mr.host || 'gitlab', project_id: mr.project_id, iid: mr.iid, key } : { kind: 'key', key };
  return u ? uniCard(u, true) : key ? `Noch keine. <button type="button" ${c.items.some(x => x.branch) ? 'class="primary"' : ''} data-uni="${esc(JSON.stringify(src))}">${ic('planet')} Universum anlegen</button>
      <span class="quiet">Worktree, IntelliJ mit Run-Configs, Umsysteme, eigene Ports.</span>` : '<span class="quiet">Braucht zuerst ein Ticket.</span>';
}
function wSetup(e) {
  if (e.t !== 'card' || e.c.idea_id) return '';
  const c = e.c, key = c.key || '', brs = c.items.filter(x => x.branch);
  const nbBtn = key ? `<button type="button" class="quiet-btn" data-nbr="${esc(JSON.stringify({ key, src: nbSrc(e) }))}">${ic('plus')} Branch in weiterem Repo</button>` : '';
  const s1 = key && brs.length ? `<code>${esc(key)}</code> · ${brs.map(x => `<code title="${esc(x.project || '')}" data-copy="${esc(x.branch)}">${esc(short(x.branch, 34))}</code>`).join(' ')}${nbBtn}`
    : key ? (e.d.next.id === 'branch' ? 'Branch fehlt: oben anlegen.' : `Branch fehlt. <button type="button" data-nbr="${esc(JSON.stringify({ key, src: nbSrc(e) }))}">${ic('branch')} Branch anlegen</button>`)
      : `Ticket fehlt. ${e.d.next.id === 'ticket' ? goBtn(e, 'primary') : '<span class="quiet">Im Board oder in den Details zuordnen.</span>'}`;
  const crew = wCrew(e), ready = key && brs.length, env = !!wUniOf(e);
  return `<section class="wsetup wauf" aria-label="Aufstellung"><h3>Aufstellung <small>erst die Umgebung, dann die Agenten</small></h3>
    ${wStep(1, ready, 'Ticket und Branch', s1)}${wStep(2, env, 'Testumgebung', wEnv(e))}
    ${wStep(3, Object.keys(crew).length > 0, 'Rollen', AG().agents.length ? 'Agenten unten auf eine Rolle ziehen (oder anklicken, dann die Rolle).' : 'Noch kein Agent eingerichtet: Einstellungen → Coding-Agenten.')}
    <div class="wslots">${W_ROLES.map(([id]) => wSlot(e, id)).join('')}</div>${!env && Object.keys(crew).length ? '<div class="small warn-t">Ohne Testumgebung testen Agenten und du nicht gegen dasselbe. Besser zuerst das Universum.</div>' : ''}</section>`;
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
  const sig = AG().runs.map(r => r.id + r.status + (r.gate || '')).join(',');           // 2026.51.3: Ablauf neu holen, wenn sich Läufe ändern
  if (sig !== WAB_SIG) { WAB_SIG = sig; wAbLoad(); }
  if (!WUNI && typeof uniLoad === 'function') { WUNI = true; uniLoad().then(() => renderWeiche()); }
  if (!state.flow) { $('wMain').innerHTML = '<div class="quiet">lädt …</div>'; return; }
  const es = wEntries(), ideas = es.filter(e => e.t === 'card' && e.c.idea_id);
  // 2026.50.4 (Wunsch vom 11.12.): fertige Aufgaben nicht mehr in der Liste, nur noch unter «Archiv»
  const done = es.filter(e => !(e.t === 'card' && e.c.idea_id) && e.d.next.kind === 'done'), main = es.filter(e => !(e.t === 'card' && e.c.idea_id) && e.d.next.kind !== 'done');
  // 2026.51.2 (Wunsch vom 16.12.): links höchstens drei Aufgaben. Zuerst, wo du dran bist, dann was läuft; was noch in Planung ist,
  // kommt erst, wenn sonst weniger als drei da sind. Der Rest liegt unter «Weitere». Innerhalb einer Stufe bleibt die feste Reihenfolge.
  // 2026.53.9: Reviews für Kollegen stehen für sich und immer sichtbar, statt unter «Weitere» zu verschwinden
  const rvs = main.filter(e => e.t === 'review'), rvRest = rvs.slice(W_TOP), { top, more } = wSplit(main.filter(e => e.t !== 'review'));
  let cur = es.find(e => e.id === WSEL) || top[0] || rvs[0];
  WSEL = cur ? cur.id : null;
  const you = main.filter(wYou).length, run = AG().runs.filter(r => r.active).length;
  $('wHead').innerHTML = `<b class="${you ? 'you-t' : ''}">${you ? you + ' warten auf dich' : 'Nichts wartet auf dich'}</b><span class="quiet">${run ? run + (run === 1 ? ' Agent arbeitet' : ' Agenten arbeiten') : 'kein Agent arbeitet'}</span><span class="quiet small">Experiment · Fokus bleibt, wie er ist</span>`;
  $('wList').innerHTML = `<div class="wadd"><input id="wAddIn" type="text" maxlength="200" autocomplete="off" placeholder="Ticket-Key oder Idee …" aria-label="Neue Aufgabe oder Idee"><button type="button" id="wAddBtn">${ic('plus')}</button></div>
    ${rvs.length ? '<div class="wgrp">Deine Aufgaben</div>' : ''}<div class="wlist">${top.map(e => wRow(e, cur && e.id === cur.id)).join('') || '<div class="quiet small">Keine Aufgaben.</div>'}</div>
    ${rvs.length ? `<div class="wgrp">Reviews für Kollegen <small>${rvs.length}</small></div><div class="wlist">${rvs.slice(0, W_TOP).map(e => wRow(e, cur && e.id === cur.id)).join('')}</div>${rvRest.length ? `<details class="wideas" ${rvRest.some(e => cur && e.id === cur.id) ? 'open' : ''}><summary>Weitere Reviews <small>${rvRest.length}</small></summary>${rvRest.map(e => wRow(e, cur && e.id === cur.id)).join('')}</details>` : ''}` : ''}
    ${more.length ? `<details class="wideas" id="wMore" ${more.some(e => cur && e.id === cur.id) ? 'open' : ''}><summary>Weitere <small>${more.length}${more.some(wPlanned) ? ', davon ' + more.filter(wPlanned).length + ' in Planung' : ''}</small></summary>${more.map(e => wRow(e, cur && e.id === cur.id)).join('')}</details>` : ''}
    ${ideas.length ? `<details class="wideas"><summary>Ideen und Geplantes <small>${ideas.length}</small></summary>${ideas.map(e => wRow(e, cur && e.id === cur.id)).join('')}</details>` : ''}
    ${done.length ? `<details class="wideas" id="wArch" ${done.some(e => cur && e.id === cur.id) ? 'open' : ''}><summary>Archiv <small>${done.length} fertig</small></summary>${done.map(e => wRow(e, cur && e.id === cur.id)).join('')}</details>` : ''}
    <details class="wideas" id="wClosed" ${WCL.open ? 'open' : ''}><summary>Abgeschlossenes aufräumen${WCL.d ? ` <small>${WCL.d.items.length + WCL.d.universes.length}</small>` : ''}</summary>${wClosedHtml(null)}</details>`;
  const keep = ['wMsg', 'wAnsIn', 'wAll', 'wGoal'].filter(id => $(id)).map(id => ({ id, v: $(id).value, f: document.activeElement === $(id) }));     // Eingaben überstehen das Neuzeichnen
  $('wMain').innerHTML = cur ? `<div class="wcol${stOwn(cur) ? ' wst-' + stView(cur) : ''}"><div class="whead"><span class="fkey">${esc(eKey(cur))}</span>${srcTags(cur)}<h1>${esc(eTitle(cur))}</h1></div>${cur.t === 'review' ? wRvTrack(cur) : stOwn(cur) ? stNav(cur) : trackHtml(cur.d, true)}${(stOwn(cur) && (stDecision(cur) || xDecision(cur))) || wDecision(cur)}${wDone(cur)}${wKind(cur)}${cur.t === 'review' ? wReview(cur) : stBody(cur)}</div>${wChat(cur)}`
    : '<div class="wdec calm"><h2>Noch keine Aufgabe.</h2><p>Links oben einen Ticket-Key eintragen.</p></div>';
  $('wDock').innerHTML = wDock();
  keep.forEach(k => { const x = $(k.id); if (x) { x.value = k.v; if (k.f) x.focus(); } });
  // 2026.50.4 Feinschliff: im Gespräch wurde fast immer ganz nach unten gescrollt; das Neueste steht unten, also dorthin,
  // sobald eine andere Aufgabe gewählt ist oder eine Nachricht dazukommt (sonst bleibt deine Position)
  const ml = document.querySelector('#wMain ol.wmsgs'), mk = ml ? WSEL + ':' + ml.children.length : '';
  if (ml && mk !== W_MSGK) ml.scrollTop = ml.scrollHeight;
  W_MSGK = mk;
}
let W_MSGK = '';
async function wCrewSave(task, roles) {
  try { CREW = (await post('/api/crew', { task, roles })).crew || {}; } catch (e) { toast(e.message); }
  renderWeiche();
}
function wAssign(role, aid) {
  const e = WSEL && fEntry(WSEL);
  if (!e || !(e.t === 'card' || (e.t === 'review' && role === 'review'))) { toast(e && e.t === 'review' ? 'Bei einem Review gibt es nur den Reviewer.' : 'Rollen gibt es für Aufgaben mit Ticket oder Branch.'); return; }
  const r = W_ROLES.find(x => x[0] === role), cur = Object.assign({}, wCrew(e)), list = (cur[role] || []).filter(x => x !== aid);
  cur[role] = list.concat(aid).slice(0, r[2]);
  if (role === 'review' && list.length === 1 && cur.review.length === 2) cur.review_mode = 'all';      // 2026.53.5: der zweite Reviewer prüft mit; umstellbar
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
  const s = t.closest('[data-wsel]'); if (s) { if (s.dataset.wsel !== WSEL) stForget(s.dataset.wsel); WSEL = s.dataset.wsel; LS.set('weiche.sel', WSEL); WPICK = null; if (FXID && FXID !== WSEL) openFx(WSEL); renderWeiche(); return; }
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
  const e = fEntry(WSEL); if (!e) return;
  if (e.t === 'review') return wReviewStart(e);
  if (e.t !== 'card') return;
  const ids = wCrew(e)[role] || [], aid = wPickAgent(ids);
  if (!aid) { toast('Alle Agenten dieser Rolle sind beschäftigt oder ohne Tokens. Ersatz hinzufügen oder warten.'); return; }
  if (aid !== ids[0]) toast('Ersatz springt ein: ' + ((AG().agents.find(a => a.id === aid) || {}).name || aid));
  const o = { ticket: e.c.id, agent: aid, phase: role };
  if (role === 'develop') {            // 2026.51.3: der freigegebene Plan geht mit (vorher fing der Entwickler hier ohne Plan an)
    const plans = wRuns(e).filter(r => r.phase === 'plan' && r.status === 'fertig').sort((a, b) => b.id - a.id), ok = plans.find(r => r.gate === 'ok');
    if (ok) { o.parent = ok.id; o.pid = ok.project_id; }
    else if (plans.length && !confirm(`Der Plan aus Lauf ${plans[0].id} ist noch nicht freigegeben. Ohne Plan entwickeln?\n\nAbbrechen und oben unter «Ablauf» «Plan freigeben» klicken, damit er mitgeht.`)) return;
  }
  if (role === 'review' || role === 'test') {
    const dev = wRuns(e).filter(r => r.phase === 'develop' && r.status === 'fertig').sort((a, b) => b.id - a.id)[0];
    if (!dev && role === 'review' && typeof rvMr === 'function' && rvMr(e)) return wReviewStart(e);      // eigener MR ohne Agenten-Lauf: Co-Review
    if (!dev) { toast(role === 'review' ? 'Review braucht zuerst einen fertigen Entwickeln-Lauf oder einen MR.' : 'Test braucht zuerst einen fertigen Entwickeln-Lauf.'); return; }
    if (role === 'review' && wCrew(e).review_mode === 'all') {      // 2026.53.5: alle auf denselben Lauf, ohne Dialog je Agent
      post('/api/agents/reviewers', { run: dev.id, key: e.c.key || '', title: e.c.title || '', url: e.c.url || '' })
        .then(async r => { toast(`${r.ids.length} Reviewer prüfen Lauf ${dev.id}: ${r.ids.map(x => 'Lauf ' + x).join(', ')}`); await load(); }).catch(err => toast(err.message));
      return;
    }
    o.parent = dev.id; o.pid = dev.project_id;
  }
  agentRow(e.c.id, e.c.key || '', e.c.title, e.c.url, e.c.items); openAgentDlg(o);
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
  const clash = rows.filter(i => i.clash).length, chg = d.changes;
  // 2026.50.4: Commits je Kriterium aus allen Entwickeln-Läufen der Aufgabe, Hinweise darunter
  const cm = i => !chg || !chg.commits || !i.commits ? '' : `<small class="wcm">${i.commits.length ? i.commits.map(x => `<code title="${esc(x.subject)}">${esc(x.sha)}</code>`).join(' ') : '<span class="you-t">noch kein Commit</span>'}</small>`;
  return `<section class="wcrit"><h3>Kriterien <small>Entwickler · Tester · du</small></h3>
    <div class="wct"><div class="wch"><span>Kriterium</span><span>Entw.</span><span>Tester</span><span>Du</span></div>
    ${rows.map(i => `<div class="wcr${i.clash ? ' clash' : ''}" data-wtc="${esc(i.id)}"><div><b>${esc(i.text)}</b>${i.dev_note || i.test_note ? `<small>${mdInl([i.dev_note && 'Entwickler: ' + i.dev_note, i.test_note && 'Tester: ' + i.test_note].filter(Boolean).join(' · '))}</small>` : ''}${i.clash ? '<small class="you-t">Widerspruch: Entwickler sagt erfüllt, der Tester bestätigt es nicht.</small>' : ''}${cm(i)}</div>
      ${wMark(i.dev, i.dev_note, 'Entwickler')}${wMark(i.test, i.test_note, 'Tester')}
      <span class="wme"><button type="button" class="${i.state === 'ok' ? 'on' : ''}" data-wtcset="ok" aria-label="Abnehmen" title="Abnehmen">${ic('check')}</button><button type="button" class="${i.state === 'fail' ? 'on bad' : ''}" data-wtcset="fail" aria-label="Geht nicht" title="Geht nicht">${ic('x')}</button></span></div>`).join('')}</div>
    ${chg && chg.hints.length ? `<ul class="whint small">${chg.hints.map(h => `<li>${esc(h)}</li>`).join('')}</ul>` : ''}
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
// -- Ablauf (2026.51.3, Wunsch vom 16.12.): fertige Läufe gehen an die nächste Rolle, mit dem, was sie brauchen. Ohne dich geht es nicht
// weiter bei der Plan-Freigabe, bei Rückfragen, Fehlern, nach den erlaubten Runden und bei der Abnahme. Ausgeschaltet zeigt die Kette
// dieselben Übergaben als Knöpfe.
let WAB = {}, WAB_SIG = '';
function wAbLoad() { api('GET', '/api/ablauf').then(r => { WAB = r.ablauf || {}; WTALK = r.talks || {}; if (view === 'weiche') renderWeiche(); }).catch(() => {}); }
const W_PH = { coordinate: 'Koordinieren', plan: 'Plan', develop: 'Entwickeln', review: 'Review', test: 'Test' };
const wFind = r => (r.findings || []).filter(f => f.severity === 'hoch' || f.severity === 'mittel').length;
const wOpenAk = r => wMarks(r).filter(c => c.state === 'open' || c.state === 'unclear').length;
function wHand(r, prev) {
  // was dieser Lauf vom vorigen bekommen hat
  const a = String(r.ask || '');
  if (r.phase === 'develop' && prev && prev.phase === 'plan') return r.parent && +r.parent === prev.id ? 'mit freigegebenem Plan' : 'ohne Plan';
  if (r.phase === 'develop' && a.startsWith('Zurück ans Entwickeln')) return 'mit Befund aus ' + (/Test/.test(a.slice(0, 60)) ? 'Test' : 'Review');
  if (r.phase === 'review' && a.startsWith('Der Entwickler hat nachgebessert')) return 'prüft erneut';
  if ((r.phase === 'review' || r.phase === 'test') && r.parent) return 'Bericht, Commits, Kriterien aus Lauf ' + r.parent;
  if (a.startsWith('[tinyops] ')) return 'Nachricht über tinyops';
  return '';
}
function wOut(r) {
  if (r.active) return r.question ? 'fragt dich' : 'arbeitet';
  if (r.status !== 'fertig') return r.status;
  if (r.phase === 'plan') return r.gate === 'ok' ? 'freigegeben' : 'wartet auf Freigabe';
  if (r.phase === 'review') { const n = wFind(r); return n ? n + (n === 1 ? ' Befund' : ' Befunde') : 'keine Befunde'; }
  if (r.phase === 'test') { const n = wOpenAk(r); return n ? n + ' nicht bestätigt' : 'alles bestätigt'; }
  return 'fertig';
}
function wAblauf(e, slim) {
  if (e.t !== 'card' || e.c.idea_id) return '';
  const rs = wRuns(e).filter(wIsStep).sort((a, b) => a.id - b.id), st = WAB[e.id] || {}, on = !!st.on, nx = st.next;      // Reviews eines MR gehören nicht in die Kette
  const crew = wCrew(e), last = rs[rs.length - 1], devs = rs.filter(r => r.phase === 'develop' && r.status === 'fertig');
  const chain = rs.slice(-8).map((r, i, arr) => { const h = wHand(r, i ? arr[i - 1] : rs[rs.indexOf(r) - 1]);
    const same = i && r.phase === 'review' && arr[i - 1].phase === 'review';      // Reviewer derselben Runde stehen nebeneinander, nicht hintereinander
    return `${i ? `<li class="warr" aria-hidden="true">${same ? '+' : `${h ? `<small>${esc(h)}</small>` : ''}→`}</li>` : ''}<li class="wstepr ph-${esc(r.phase)}${r.active ? ' run' : ''}"><b>${esc(W_PH[r.phase] || r.phase)}</b>
      <small>${esc(r.agent_name)} · <button type="button" class="quiet-btn" data-arun="${r.id}">Lauf ${r.id}</button></small><span>${esc(wOut(r))}</span></li>`; }).join('');
  // Übergaben von Hand (auch bei eingeschaltetem Ablauf: die Freigabe ist immer deine)
  const btn = [];
  if (last && !last.active) {
    const plan = [...rs].reverse().find(r => r.phase === 'plan' && r.status === 'fertig');
    if (last.phase === 'plan' && last.status === 'fertig' && !rs.some(r => r.phase === 'plan' && r.gate === 'ok')) btn.push(`<button type="button" class="primary" data-wgate="${plan.id}">${ic('check')} Plan freigeben</button>`);
    const lastDev = devs[devs.length - 1], rev = last.phase === 'review' ? [...new Map(rs.filter(r => r.phase === 'review' && lastDev && r.id > lastDev.id).map(r => [r.agent, r])).values()] : [];
    if (!on && rev.length && !rev.some(r => r.active) && rev.some(r => r.status === 'fertig' && wFind(r))) { const ok = rev.filter(r => r.status === 'fertig');
      btn.push(`<button type="button" data-wback="${ok.map(r => r.id).join(',')}">${ok.length > 1 ? `Befunde von ${ok.length} Reviewern gemeinsam an den Entwickler` : 'Befunde an den Entwickler'}</button>`); }
    if (!on && last.phase === 'test' && last.status === 'fertig' && wOpenAk(last)) btn.push(`<button type="button" data-wback="${last.id}">Nicht Bestätigtes an den Entwickler</button>`);
    if (!on && last.phase === 'develop' && last.status === 'fertig' && String(last.ask || '').startsWith('Zurück ans Entwickeln') && rs.some(r => r.phase === 'review')) btn.push(crew.review_mode === 'all' ? '<button type="button" data-wgo="review">Alle Reviewer prüfen erneut</button>' : `<button type="button" data-wagain="${last.id}">Reviewer prüft erneut</button>`);
  }
  if (on && st.stop) btn.push(`<button type="button" class="primary" data-wab="retry">Weiter</button>`);
  if (stDecision(e)) btn.splice(0, btn.length, ...btn.filter(b => !/data-w(gate|back)=/.test(b)));      // 2026.53.9: Freigeben und Zurückgeben stehen oben bei «Du bist dran»
  const path = ['coordinate', 'plan', 'develop', 'review', 'test'].filter(k => (crew[k] || []).length).map(k => k === 'review' && crew.review_mode === 'all' ? `Review (${crew.review.length} gleichzeitig)` : W_PH[k]).join(' → ') || 'noch keine Rollen besetzt';
  const next = on ? (nx ? `<div class="wabnext ${nx.who === 'du' || nx.do === 'gate' || nx.do === 'stop' ? 'you' : ''}"><b>${nx.do === 'stop' ? 'Angehalten' : nx.who === 'agent' ? 'Läuft' : nx.who === 'du' || nx.do === 'gate' ? 'Du' : 'Als Nächstes'}:</b> ${esc(st.stop || nx.why)}</div>` : '')
    : `<div class="small quiet">Aus: Übergaben machst du mit den Knöpfen. Ein reicht tinyops fertige Läufe selbst weiter: ${esc(path)}, Befunde zurück ans Entwickeln, dann erneut prüfen.</div>`;
  const log = on && (st.log || []).length ? `<details class="wablog"><summary>Verlauf <small>${st.log.length}</small></summary><ol>${st.log.slice(-8).reverse().map(l => `<li><small>${esc(new Date(l.ts * 1000).toLocaleString('de-CH', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }))}</small> ${esc(l.text)}</li>`).join('')}</ol></details>` : '';
  return `<section class="wablauf${slim ? ' slim' : ''}" aria-label="Ablauf"><h3>Ablauf <small>${on ? 'an · reicht weiter' : 'aus'}</small>
      <span class="wabctl"><label class="small" ${slim ? 'hidden' : ''}>Runden zurück <select id="wAbRounds" aria-label="Höchstens so oft zurück ans Entwickeln">${[0, 1, 2, 3].map(n => `<option ${n === (st.rounds ?? 2) ? 'selected' : ''}>${n}</option>`).join('')}</select></label>
      <button type="button" class="${on ? '' : 'primary'}" data-wab="${on ? 'off' : 'on'}" ${!on && !Object.keys(crew).length ? 'disabled title="Zuerst Rollen besetzen"' : ''}>${on ? 'Ausschalten' : 'Einschalten'}</button></span></h3>
    ${slim ? '' : rs.length ? `<ol class="wchain">${chain}</ol>` : `<div class="small quiet">Noch kein Lauf. Starte den ersten Schritt oben bei der Rolle (Planer oder Entwickler)${on ? '; danach reicht der Ablauf weiter' : ''}.</div>`}
    ${next}${btn.length ? `<div class="wbtns">${btn.join('')}</div>` : ''}${log}</section>`;
}
async function wAbSet(body) {
  const e = fEntry(WSEL); if (!e) return;
  const c = e.c || {};
  try { WAB = (await post('/api/ablauf', Object.assign({ task: e.id, key: c.key || '', title: c.title || '', url: c.url || '' }, body))).ablauf || {}; await load(); }
  catch (err) { toast(err.message); }
  renderWeiche();
}
async function wHandAct(path, body, msg) {
  try { const x = await post(path, body); toast(typeof msg === 'function' ? msg(x) : msg); await load(); wAbLoad(); } catch (err) { toast(err.message); }
}
document.addEventListener('click', ev => {
  const t = ev.target; if (!t.closest || !t.closest('#viewWeiche')) return;
  const ab = t.closest('[data-wab]');
  if (ab) { const k = ab.dataset.wab; wAbSet(k === 'retry' ? { retry: true, reset: true } : { on: k === 'on', rounds: +($('wAbRounds') || {}).value || 0 }); return; }
  const g = t.closest('[data-wgate]'); if (g) { const plan = (AG().runs.find(r => r.id === +g.dataset.wgate) || {}).phase === 'plan';
    wHandAct('/api/agents/gate', { run: +g.dataset.wgate, gate: 'ok', note: plan ? 'in der Weiche freigegeben' : ST_SELF }, plan ? 'Plan freigegeben' : 'Selbst getestet: weiter zu den Kollegen'); return; }
  const bk = t.closest('[data-wback]'); if (bk) { const ids = bk.dataset.wback.split(',').map(Number); wHandAct('/api/agents/back', ids.length > 1 ? { runs: ids } : { run: ids[0] }, x => 'Zurück an den Entwickler: Lauf ' + x.id); return; }
  const ag = t.closest('[data-wagain]');
  if (ag) { post('/api/agents/again', { run: +ag.dataset.wagain }).then(async x => { if (x.fallback) { toast(x.why + ' Neues Review über den Dialog.'); wGo('review'); } else { toast('Reviewer prüft erneut: Lauf ' + x.id); await load(); } }).catch(err => toast(err.message)); }
});
document.addEventListener('change', ev => {
  const t = ev.target; if (!t.closest || !t.closest('#viewWeiche')) return;
  if (t.id === 'wAbRounds' && (WAB[WSEL] || {}).on) wAbSet({ rounds: +t.value });
  const e = fEntry(WSEL), m = e && e.t === 'review' && rvMr(e);
  const rv = m ? { kind: 'review', project_id: m.project_id, iid: m.iid, key: '', title: m.title || '' } : null;
  if (t.name === 'wRvApi' && rv) wAbSet(Object.assign(rv, { api: t.value === 'on' ? true : t.value === 'off' ? false : null }));       // 2026.51.4
  if (t.id === 'wRvAb' && rv) wAbSet(Object.assign(rv, { on: t.checked }));
  if (t.dataset && t.dataset.wman) { const [run, i] = t.dataset.wman.split(':').map(Number); post('/api/agents/manual', { run, i, done: t.checked }).then(() => load()).catch(err => toast(err.message)); }
});
// 2026.51.4: Testen mit einem Klick. Universum aus dem MR mit der zuletzt benutzten Vorlage und Auswahl (nur das Repo des MR geladen),
// IntelliJ öffnet. Fehlt etwas (keine Vorlage, Name belegt), öffnet der Dialog mit allem vorbereitet.
async function wRvTest(e, btn) {
  const m = rvMr(e); if (!m) return;
  const src = { kind: 'mr', host: m.host || 'gitlab', project_id: m.project_id, iid: m.iid, key: '' }, u = wRvUni(m);
  if (u) { try { const r = await post('/api/universes/open', { name: u.name }); toast(r.launched ? 'IntelliJ öffnet ' + u.name : (r.hint || 'Pfad kopiert')); } catch (err) { toast(err.message); } return; }
  if (btn) btn.disabled = true;
  try {
    const P = await api('GET', '/api/universes/prepare?' + new URLSearchParams({ key: '', src: JSON.stringify(src), variant: LS.get('uniVar', ''), template: LS.get('uniTpl', '') }));
    if (!P.template) throw new Error('Noch keine Vorlage für Universen eingerichtet.');
    const v = P.variant, repos = {};
    P.repos.forEach(r => { repos[r.name] = r.pick; });
    const r = await post('/api/universes/create', { name: uniSlug('mr-' + m.iid), key: '', template: P.template.path, variant: v ? v.id : '',
      configs: (v && v.configs) || LS.get('uniCfg:' + P.template.name, []), profiles: (v && v.profiles) || [], compose: (v && v.compose) || [], repos, source: src, open: true });
    toast(`Universum ${r.name} steht${r.launched ? ', IntelliJ öffnet' : ''}.`); await uniLoad(); renderWeiche();
  } catch (err) { toast(err.message + ' Der Dialog öffnet mit allem vorbereitet.'); openUniDlg(src); }
  finally { if (btn) btn.disabled = false; }
}
document.addEventListener('click', ev => { const b = ev.target.closest && ev.target.closest('#viewWeiche [data-wrvtest]'); if (b) wRvTest(fEntry(b.dataset.wrvtest), b); });
// -- Gespräch (2026.51.2, Wunsch vom 16.12.): je Agent ein eigener Reiter, nichts vermischt. Dazu die «Runde»: was Agenten einander
// über tinyops schreiben (tinyops-say) und deine Nachrichten an alle. Zugestellt wird auf deinen Klick, in die Sitzung des Empfängers.
const WCHAT = {};
const W_ROLE = { coordinate: 'Koordinator', plan: 'Planer', develop: 'Entwickler', review: 'Reviewer', test: 'Tester', all: 'alle' };
function wChatData(e) {
  const rs = wRuns(e).slice().sort((a, b) => a.id - b.id), by = Object.fromEntries(rs.map(r => [r.id, r])), seen = new Set(), msgs = [];
  rs.forEach(r => (r.thread || []).forEach(m => { const k = m.run + '|' + m.who + '|' + (m.say ?? '') + '|' + m.text; if (!seen.has(k)) { seen.add(k); msgs.push(m); } }));
  msgs.sort((x, y) => x.run - y.run);                    // stabil: innerhalb eines Laufs bleibt die Reihenfolge des Gesprächs
  const ags = [];
  rs.forEach(r => { let g = ags.find(x => x.id === r.agent); if (!g) ags.push(g = { id: r.agent, name: r.agent_name || r.agent, roles: [], runs: [] }); g.runs.push(r); if (!g.roles.includes(r.phase)) g.roles.push(r.phase); });
  ags.forEach(g => { g.head = g.runs[g.runs.length - 1]; g.busy = g.runs.some(r => r.active); g.q = g.runs.find(r => r.question); });
  const said = msgs.filter(m => m.to);
  const runde = msgs.filter(m => m.to || m.all || (m.who === 'relay' && !said.some(x => x.run === m.from_run && x.text === m.text)));
  const ts = WTALK[e.id];
  return { rs, by, msgs, ags, runde: ts ? runde.filter(m => !m.to && !m.nr) : runde, talks: ts || [], open: ts ? ts.filter(t => wTalkDue(e, t)).length : said.filter(m => !(m.sent || []).length).length };
}
const wMsgKey = m => `${m.run}|${m.who}|${m.say ?? ''}|${String(m.text).length}|${String(m.text).slice(0, 40)}`;
// 2026.53.11: Gespräche der Agenten. Jedes hat eine Nummer, eine Art und einen Stand (talk.py); die Runde zeigt sie als Ganzes.
let WTALK = {};
const W_TS = { offen: 'wartet aufs Zustellen', unterwegs: 'wird gerade beantwortet', antwort: 'Antwort wartet aufs Zustellen', 'geklärt': 'geklärt', einig: 'einig', wartet: 'geht mit der nächsten Übergabe mit', zugestellt: 'zugestellt', du: 'du entscheidest', zu: 'geschlossen' };
const wTalkDue = (e, t) => t.state === 'du' || (['offen', 'antwort'].includes(t.state) && t.can && !(WAB[e.id] || {}).on);
const wTalkDone = t => ['geklärt', 'einig', 'zugestellt', 'zu'].includes(t.state);
function wTalk(e, t) {
  const on = !!(WAB[e.id] || {}).on, live = !wTalkDone(t) && t.state !== 'unterwegs', ask = t.kind !== 'hinweis';
  const items = t.items.map((m, i) => `<li class="ph-${esc(m.role)}"><div class="wmh"><b>${esc(m.name)}</b><small>${m.end ? 'einverstanden · ' : i ? 'Antwort · ' : ''}${esc(W_ROLE[m.role] || m.role)}, <button type="button" class="linkish" data-arun="${m.run}">Lauf ${m.run}</button></small></div><div class="wmt">${mdBox(m.text, 'tk' + m.id)}</div></li>`).join('');
  const send = live && t.can ? (on && ask ? '<small class="quiet">tinyops stellt es zu, sobald der Empfänger frei ist.</small>' : `<button type="button" class="${ask ? 'primary' : ''}" data-wtalk="send" data-id="${t.id}">${ic('chat')} ${t.state === 'antwort' ? 'Antwort zurückbringen' : 'Jetzt zustellen'}</button>`) : '';
  const own = live && ask ? `<input data-wtin="${t.id}" maxlength="2000" placeholder="${t.state === 'du' ? 'Was gilt?' : 'Oder selbst antworten …'}" aria-label="Deine Entscheidung zu Nr. ${t.id}"><button type="button" class="${t.state === 'du' ? 'primary' : ''}" data-wtalk="decide" data-id="${t.id}">Entscheiden</button>` : '';
  return `<li class="wtk k-${t.kind} s-${t.state === 'du' ? 'du' : wTalkDone(t) ? 'ok' : 'open'}" id="tk${t.id.replace('.', '-')}"><div class="wtkh"><span class="chip">${esc(t.label)}</span><b>${esc(W_ROLE[t.from] || t.from)} → ${esc(W_ROLE[t.to] || t.to)}</b><small>Nr. ${t.id} · ${esc(W_TS[t.state] || t.state)}</small></div>
    <ol>${items}${t.du ? `<li class="me"><div class="wmh"><b>Du</b><small>entschieden</small></div><div class="wmt">${mdBox(t.du, 'tkd' + t.id)}</div></li>` : ''}</ol>${t.why ? `<p class="small">${esc(t.why)}</p>` : ''}
    ${live ? `<div class="wtka">${send}${own}<button type="button" class="quiet-btn" data-wtalk="close" data-id="${t.id}">Schliessen</button></div>` : ''}</li>`;
}
function wTalks(e, ts) {
  const open = ts.filter(t => !wTalkDone(t)), done = ts.filter(wTalkDone);
  return `${open.length ? `<ol class="wtks">${open.map(t => wTalk(e, t)).join('')}</ol>` : ''}${done.length ? `<details class="wtkd"${open.length ? '' : ' open'}><summary>Geklärt und zugestellt <small>${done.length}</small></summary><ol class="wtks">${done.slice(-20).map(t => wTalk(e, t)).join('')}</ol></details>` : ''}`;
}
async function wTalkAct(btn) {
  const id = btn.dataset.id, does = btn.dataset.wtalk, i = document.querySelector(`[data-wtin="${id}"]`), text = i ? i.value.trim() : '';
  if (does === 'decide' && !text) { i.focus(); return; }
  btn.disabled = true;
  try { const x = await post('/api/agents/talk', { ticket: WSEL, thread: id, do: does, text }); if (i) i.value = ''; toast(does === 'close' ? 'Geschlossen' : (does === 'decide' ? 'Entscheid geht an den Absender' : 'Zugestellt') + ': Lauf ' + x.run); await load(); wAbLoad(); }
  catch (err) { toast(err.message); btn.disabled = false; }
}
function wLine(m, by, inRunde) {
  const r = by[m.run] || {}, me = m.who === 'du';
  if (m.who === 'relay') return `<li class="relay"><div class="wmh"><b>${esc(m.from)}</b><small>${esc(W_ROLE[m.from_role] || '')} → ${esc(r.agent_name || '')} · ${m.kind ? `${esc(m.kind)} Nr. ${esc(m.nr)}, ` : 'über tinyops, '}Lauf ${m.run}</small></div><div class="wmt">${mdBox(m.text, wMsgKey(m))}</div></li>`;
  if (m.to) {
    const sent = (m.sent || []).length, nr = `${m.run}.${m.say}`, th = (WTALK[r.ticket] || []).find(t => t.items.some(x => x.id === nr));
    if (th) return `<li class="ag say ph-${esc(r.phase || 'develop')}"><div class="wmh"><b>${esc(r.agent_name || 'Agent')}</b><small>${m.re ? `Antwort zu Nr. ${esc(m.re)}` : `${esc(th.label)} an ${esc(W_ROLE[m.to] || m.to)}`} · Lauf ${m.run}</small></div><div class="wmt">${mdBox(m.text, wMsgKey(m))}</div>
      <div class="wsay"><button type="button" class="linkish" data-wtab="runde">${esc(W_TS[th.state])}, in der Runde ansehen</button></div></li>`;
    return `<li class="ag say ph-${esc(r.phase || 'develop')}"><div class="wmh"><b>${esc(r.agent_name || 'Agent')}</b><small>an ${esc(W_ROLE[m.to] || m.to)} · Lauf ${m.run}</small></div><div class="wmt">${mdBox(m.text, wMsgKey(m))}</div>
      <div class="wsay">${sent ? `<small class="quiet">${ic('check')} zugestellt (Lauf ${m.sent.join(', ')})</small>` : `<button type="button" class="primary" data-wsay="${m.run}:${m.say}">${ic('chat')} an ${esc(W_ROLE[m.to] || m.to)} zustellen</button>`}</div></li>`;
  }
  if (me) return `<li class="me${m.all ? ' all' : ''}"><div class="wmh"><b>Du</b><small>${m.all ? 'an alle · ' : ''}Lauf ${m.run}${inRunde ? ' · ' + esc(r.agent_name || '') : ''}</small></div><div class="wmt">${mdBox(m.text, wMsgKey(m))}</div></li>`;
  return `<li class="ag ph-${esc(r.phase || 'develop')}${m.busy ? ' busy' : ''}"><div class="wmh"><b>${esc(r.agent_name || 'Agent')}</b><small>${esc(r.phase_label || '')} · Lauf ${m.run}</small></div><div class="wmt">${mdBox(m.text, wMsgKey(m))}</div></li>`;
}
function wChat(e) {
  if (e.t !== 'card') return '';
  const d = wChatData(e);
  if (!d.rs.length) return '';
  const qa = d.ags.find(g => g.q), ids = d.ags.map(g => g.id).concat('runde');
  let tab = WCHAT[e.id];
  if (!ids.includes(tab)) tab = qa ? qa.id : d.open ? 'runde' : (d.ags.find(g => stOwn(e) && g.roles.includes(stView(e))) || d.ags.find(g => g.busy) || d.ags[d.ags.length - 1]).id;
  WCHAT[e.id] = tab;
  const tabs = d.ags.map(g => `<button type="button" role="tab" class="wtab${tab === g.id ? ' on' : ''}" aria-selected="${tab === g.id}" data-wtab="${esc(g.id)}">
      <b>${esc(g.name)}</b><small>${esc(g.roles.map(x => W_ROLE[x] || x).join(', '))}</small>${g.q ? '<i class="wdot you" title="fragt dich">?</i>' : g.busy ? '<i class="wdot ag" title="arbeitet"></i>' : ''}</button>`).join('')
    + `<button type="button" role="tab" class="wtab rund${tab === 'runde' ? ' on' : ''}" aria-selected="${tab === 'runde'}" data-wtab="runde"><b>Runde</b><small>Agenten untereinander</small>${d.open ? `<i class="wdot you" title="wartet aufs Zustellen">${d.open}</i>` : ''}</button>`;
  let body;
  if (tab === 'runde') {
    const can = d.ags.filter(g => !g.busy).length;
    const used = ((WAB[e.id] || {}).on && d.talks.length) ? `<p class="small quiet">tinyops stellt im Ablauf selbst zu, höchstens sechs Nachrichten je Runde.</p>` : '';
    body = `${used}${wTalks(e, d.talks)}<ol class="wmsgs">${d.runde.slice(-40).map(m => wLine(m, d.by, true)).join('') || (d.talks.length ? '' : `<li class="wempty quiet small">Noch nichts. Agenten schreiben einander mit <code>tinyops-say</code>: Frage, Einwand oder Hinweis. Im Ablauf stellt tinyops zu, sonst du. Oder schreib hier allen.</li>`)}</ol>
      <div class="wcomp"><input id="wAll" maxlength="4000" placeholder="An alle Agenten dieser Aufgabe …" aria-label="Nachricht an alle"><button type="button" class="primary" id="wAllSend" ${can ? '' : 'disabled title="Alle arbeiten gerade"'}>An ${can} senden</button></div>`;
  } else {
    const g = d.ags.find(x => x.id === tab), q = g.q, h = g.head;
    const mine = d.msgs.filter(m => (d.by[m.run] || {}).agent === g.id);
    const ask = q ? `<div class="wq"><b>${esc(g.name)} fragt:</b> <div class="mdv mdn">${mdHtml(q.question.question)}</div><div class="wbtns">${(q.question.options || []).map(o => `<button type="button" data-wans="${q.id}" data-v="${esc(o)}">${esc(o)}</button>`).join('')}
      <input id="wAnsIn" maxlength="2000" placeholder="Eigene Antwort …" aria-label="Antwort"><button type="button" class="primary" data-wans="${q.id}">Antworten</button></div></div>` : '';
    const last = [...mine].reverse().find(m => m.who === 'agent' && !m.to && !m.busy);
    const others = Object.keys(W_ROLE).filter(k => k !== 'all' && d.ags.some(x => x.id !== g.id && x.roles.includes(k)));
    const fwd = last && !g.busy && others.length ? `<div class="wfwd small"><span class="quiet">Letzte Antwort weitergeben an</span>${others.map(k => `<button type="button" class="quiet-btn" data-wfwd="${h.id}:${k}">${esc(W_ROLE[k])}</button>`).join('')}</div>` : '';
    const comp = g.busy ? `<div class="small quiet wcomp">${esc(g.name)} arbeitet (Lauf ${h.id}). Schreiben geht, sobald der Lauf fertig ist.</div>`
      : h.status === 'zugewiesen' ? '' : `<div class="wcomp"><input id="wMsg" data-run="${h.id}" maxlength="4000" placeholder="An ${esc(g.name)}: Frage oder Auftrag, geht in dieselbe Sitzung …" aria-label="Nachricht an ${esc(g.name)}"><button type="button" class="primary" id="wSend">Senden</button></div>`;
    body = `${ask}<ol class="wmsgs">${mine.slice(-40).map(m => wLine(m, d.by, false)).join('')}</ol>${fwd}${comp}`;
  }
  return `<section class="wchat"><h3>Gespräch <small>je Agent ein Reiter · ${d.rs.length} ${d.rs.length === 1 ? 'Lauf' : 'Läufe'}</small></h3><div class="wtabs" role="tablist" aria-label="Gespräche">${tabs}</div>${body}</section>`;
}
async function wAnswer(rid, text) {
  const r = AG().runs.find(x => x.id === rid); if (!r || !r.question || !text) return;
  try { await post('/api/agents/answer', { run: rid, qid: r.question.id, text }); toast('Antwort geschickt. Der Agent arbeitet weiter.'); await load(); } catch (err) { toast(err.message); }
}
async function wSend() {
  const i = $('wMsg'); if (!i) return;
  const text = (i.value || '').trim(), rid = +i.dataset.run; if (!text) { i.focus(); return; }
  try { const x = await post('/api/agents/continue', { run: rid, text }); i.value = ''; toast(x.session ? 'Gesendet: gleiche Sitzung, Lauf ' + x.id : 'Neue Sitzung, Lauf ' + x.id); await load(); }
  catch (err) { toast(err.message); }
}
function wRelayMsg(x) {
  const n = x.done.length, sk = x.skipped.length;
  return `Zugestellt an ${n} ${n === 1 ? 'Agent' : 'Agenten'} (Lauf ${x.done.map(d => d.new_run).join(', ')})${sk ? '; nicht an ' + x.skipped.map(s => s.agent + ' (' + s.why + ')').join(', ') : ''}.`;
}
async function wRelay(body, btn) {
  if (btn) btn.disabled = true;
  try { const x = await post('/api/agents/relay', body); toast(wRelayMsg(x)); if ($('wAll') && body.ticket) $('wAll').value = ''; await load(); }
  catch (err) { toast(err.message); if (btn) btn.disabled = false; }
}
document.addEventListener('click', ev => {
  const t = ev.target; if (!t.closest || !t.closest('#viewWeiche')) return;
  const tk = t.closest('[data-wtalk]'); if (tk) { wTalkAct(tk); return; }
  const tb = t.closest('[data-wtab]'); if (tb) { WCHAT[WSEL] = tb.dataset.wtab; W_MSGK = ''; renderWeiche(); return; }
  const sy = t.closest('[data-wsay]'); if (sy) { const [run, say] = sy.dataset.wsay.split(':').map(Number); wRelay({ run, say }, sy); return; }
  const fw = t.closest('[data-wfwd]');
  if (fw) {
    const [run, to] = fw.dataset.wfwd.split(':'), e = fEntry(WSEL), d = e && wChatData(e);
    const m = d && [...d.msgs].reverse().find(x => x.who === 'agent' && !x.to && !x.busy && (d.by[x.run] || {}).agent === (d.by[+run] || {}).agent);
    if (m) wRelay({ run: +run, to, text: m.text }, fw);
    return;
  }
  if (t.closest('#wAllSend')) { const v = ($('wAll').value || '').trim(); if (!v) { $('wAll').focus(); return; } wRelay({ ticket: WSEL, text: v }, t.closest('#wAllSend')); return; }
  const tc = t.closest('[data-wtcset]'); if (tc) { wTcSet(tc.closest('[data-wtc]').dataset.wtc, tc.dataset.wtcset); return; }
  if (t.closest('[data-wtcback]')) { wTcBack(); return; }
  const an = t.closest('[data-wans]'); if (an) { wAnswer(+an.dataset.wans, an.dataset.v || ($('wAnsIn') ? $('wAnsIn').value.trim() : '')); return; }
  if (t.closest('#wSend')) wSend();
});
document.addEventListener('keydown', ev => {
  if (ev.target.dataset && ev.target.dataset.wtin && ev.key === 'Enter') { ev.preventDefault(); const b = document.querySelector(`[data-wtalk="decide"][data-id="${ev.target.dataset.wtin}"]`); if (b) b.click(); }
  if (ev.target.id === 'wMsg' && ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); wSend(); }
  if (ev.target.id === 'wAll' && ev.key === 'Enter' && !ev.shiftKey) { ev.preventDefault(); $('wAllSend').click(); }
});

// -- 2026.50.2: reine Review-Jobs (MR eines Kollegen, Co-Review deines MR ohne Agenten-Lauf). Aufstellung: der MR, optional eine
// Testumgebung aus genau diesem Stand, der Reviewer (mit Ersatz). Gestartet wird über /api/review/start wie im Detail-Panel;
// die Befunde bearbeitest du dort und legst sie als deine Entwürfe in GitLab an (E14).
// -- Review eines fremden MR (2026.51.4, Wunsch vom 16.12.): eigene Schritte statt der Ticket-Schritte, oben je Schritt was jetzt zu
// tun ist, Vorprüfung im Ablauf von selbst, ohne Repository nur über die API, Testen mit einem Klick (Universum aus dem MR).
const WRV = {};                                       // Stand je MR aus /api/review/state (Entwürfe), einmal je Lauf-Stand geholt
// Review vom 18.12.: Aktionen im Review-Kasten (Entwürfe anlegen, Befunde ändern) ändern den Stand, ohne dass sich Lauf oder Status
// ändern. Der Kasten reicht seinen frischen Stand hierher weiter; nach «Als Entwürfe anlegen» wird der Stand neu geholt.
function wRvPut(k, d) {
  if (!d || d.error) return;
  const old = (WRV[k] || {}).d; WRV[k] = Object.assign(WRV[k] || {}, { d, busy: false });
  if (view === 'weiche' && (!old || old.drafts !== d.drafts)) renderWeiche();
}
function wRvForget(k) { delete WRV[k]; if (view === 'weiche') renderWeiche(); }
function wRvRuns(e) { const m = rvMr(e); return m ? AG().runs.filter(r => r.mr && r.mr.iid === m.iid && r.mr.project_id === m.project_id).sort((a, b) => b.id - a.id) : []; }
function wRvUni(m) { return UNI && (UNI.items || []).find(x => x.source === 'mr' && Object.values(x.repos || {}).some(l => String(l).startsWith('MR !' + m.iid + ' '))); }
function wRvState(e, cached) {
  const m = rvMr(e); if (!m) return null;
  const k = m.project_id + ':' + m.iid, rs = wRvRuns(e), sig = rs.map(r => r.id + r.status).join(',');
  const c = WRV[k];
  if (!cached && (!c || (c.sig !== sig && !c.busy))) {
    WRV[k] = Object.assign(c || {}, { sig, busy: true });
    post('/api/review/state', { host: 'gitlab', project_id: m.project_id, iid: m.iid }).then(d => { WRV[k] = { sig, d }; if (view === 'weiche') renderWeiche(); })
      .catch(() => { WRV[k] = { sig, d: null }; });
  }
  return (WRV[k] || {}).d || null;
}
function wRvSteps(e, cached) {
  const m = rvMr(e) || {}, r = e.r || {}, rs = wRvRuns(e), cur = rs.find(x => x.mr.sha && m.sha && x.mr.sha.startsWith(m.sha.slice(0, 8))) || null;
  const st = wRvState(e, cached), drafts = st ? st.drafts : 0;
  // 2026.53.5: alle Reviewer dieses Stands (je Agent der jüngste Lauf); vorgeprüft ist er, wenn alle fertig sind
  const who = wCrew(e).review || [];
  const all = cur ? [...new Map(rs.filter(x => x.mr.sha === cur.mr.sha).reverse().map(x => [x.agent, x])).values()]
    .filter(x => x === cur || x.active || x.status === 'fertig' || who.includes(x.agent)) : [], n = all.reduce((s, x) => s + (x.findings || []).length, 0);
  const man = all.flatMap(x => (x.manual || []).filter(y => y.kind === 'test').map(y => ({ ...y, run: x.id })));
  const failed = all.filter(x => !x.active && x.status !== 'fertig');      // einer gescheitert: die Vorprüfung ist nicht fertig (Review vom 29.12.)
  const pre = all.length > 0 && all.every(x => x.status === 'fertig');
  const done = {
    pre,
    sift: pre && (drafts > 0 || !n || all.some(x => x.mr && Array.isArray(x.mr.edited))),
    test: !man.length || man.every(x => x.done),
    decide: !!r.waiting,
  };
  const L = [['look', 'Ansehen'], ['pre', 'Vorprüfung'], ['sift', 'Befunde sichten'], ['test', 'Von Hand testen'], ['decide', 'Entscheiden'], ['author', 'Beim Autor']];
  done.look = true;
  done.author = false;
  const rows = L.filter(([id]) => id !== 'test' || man.length);
  // jetzt: beim Autor, wenn er dran ist; sonst der erste Schritt, der nicht erledigt ist
  const now = r.waiting ? 'author' : (rows.find(([id]) => !done[id]) || ['author'])[0];
  const at = rows.findIndex(([id]) => id === now);
  return rows.map(([id, label], i) => ({ id, label, cur, drafts, man, all, n, failed,
    state: id === now ? 'now' : i < at && done[id] ? 'past' : i < at && !r.waiting ? 'past' : done[id] && id !== 'author' ? 'past' : 'next',
    who: id === 'pre' && all.some(x => x.active) ? 'agent' : id === 'author' ? 'other' : 'du' }));
}
function wRvTrack(e) {
  const st = wRvSteps(e), now = st.find(x => x.state === 'now') || st[st.length - 1];
  return `<ol class="trk big wrvtrack k-${now.who === 'du' ? 'do' : 'wait'}" aria-label="Review: ${esc(now.label)}">${st.map(x => `<li class="${x.state === 'past' ? 'past' : x.state === 'now' ? 'now' : 'todo'}" title="${esc(x.label)}"><i></i><span>${esc(x.label)}</span></li>`).join('')}</ol>`;
}
function wRvDecision(e) {
  const m = rvMr(e), steps = wRvSteps(e), now = steps.find(x => x.state === 'now') || steps[steps.length - 1], cur = now.cur;
  const crew = wCrew(e), who = crew.review || [], ab = WAB[e.id] || {}, uni = wRvUni(m), det = `<button type="button" data-fopen="${esc(e.id)}">${ic('list')} Details</button>`;
  const box = (lab, h, p, btns, calm) => `<section class="wdec${calm ? ' calm' : ''}"><div class="wlab">${esc(lab)}</div><h2>${esc(h)}</h2><p>${p}</p><div class="wbtns">${btns}${det}</div></section>`;
  const gl = m.url ? `<a class="btn" href="${esc(m.url)}" target="_blank" rel="noopener">${ic('ext')} MR in GitLab</a>` : '';
  if (now.id === 'author') return box('Wartet', 'Liegt beim Autor', esc((e.r || {}).status || 'Dein Review ist abgegeben.') + '. Schiebt er nach, kommt es zurück' + (ab.on ? ' und der Reviewer prüft den neuen Stand vor.' : '.'), gl, true);
  const live = now.all.filter(x => x.active);
  if (now.id === 'pre' && live.length && now.all.length > 1) return box('Agenten arbeiten', `${now.all.length - live.length} von ${now.all.length} Reviewern fertig`, `${esc(live.map(x => x.agent_name).join(', '))} ${live.length > 1 ? 'lesen' : 'liest'} noch. Alle prüfen denselben Stand; die Befunde siehst du danach zusammen.`, gl, true);
  if (now.id === 'pre' && cur && cur.active) return box('Ein Agent arbeitet', 'Der Reviewer prüft vor', `${esc(cur.agent_name)} liest den MR (Lauf ${cur.id}${cur.mr && cur.mr.api ? ', ohne Repository über die API' : ''}). Inzwischen kannst du den Diff selbst ansehen.`, gl, true);
  if (now.id === 'pre' && now.failed.length && now.all.length > 1) return box('Du bist dran', `${now.failed.map(x => x.agent_name).join(', ')} wurde nicht fertig`,
    `${now.failed.map(x => `<button type="button" class="linkish" data-arun="${x.id}">Lauf ${x.id}</button> endete mit «${esc(x.status)}»`).join(', ')}. Starte ihn neu, oder nimm ihn unten aus der Rolle, dann zählen nur die anderen.`,
    `<button type="button" class="primary big" data-wgo="review">${ic('play')} Neu starten</button>${gl}`);
  if (now.id === 'look' || now.id === 'pre') {
    const stale = wRvRuns(e).length && !cur;
    const p = (stale ? 'Der Autor hat nachgeschoben: die letzte Vorprüfung gilt einem älteren Stand. ' : '') + (who.length
      ? `Ein Agent liest den Diff gegen Ticket und Kriterien und hält Befunde mit Datei und Zeile fest. ${ab.on ? 'Der Ablauf startet sie von selbst.' : 'Ein Klick startet sie; mit «Ablauf» unten passiert das bei jedem neuen Stand von selbst.'}`
      : 'Zuerst unten einen Agenten auf «Reviewer» ziehen. Er liest nur, ändert nichts; wer am MR mitgebaut hat, ist keine zweite Meinung.');
    return box('Du bist dran', stale ? 'Neuen Stand vorprüfen' : 'Vorprüfung starten', esc(p), who.length ? `<button type="button" class="primary big" data-wgo="review">${ic('play')} ${who.length > 1 && crew.review_mode === 'all' ? who.length + ' Vorprüfungen' : 'Vorprüfung'} starten</button>${gl}` : gl);
  }
  if (now.id === 'sift') return box('Du bist dran', `${now.n} Befunde${now.all.length > 1 ? ` von ${now.all.length} Reviewern` : ''} sichten`, 'Streich, was nicht stimmt, schärf den Rest und leg ihn als deine Entwürfe am MR an. Abschicken machst du in GitLab.',
    `<button type="button" class="primary big" data-rvfx="${esc(e.id)}">${ic('list')} Befunde sichten</button>${gl}`);
  if (now.id === 'test') return box('Du bist dran', 'Von Hand testen', `Der Reviewer schlägt ${now.man.length} Schritte vor. ${uni ? 'Das Universum steht.' : 'Ein Klick legt das Universum aus dem MR an (nur dieses Repo geladen) und öffnet IntelliJ.'}`,
    uni ? uniIdeBtns(uni, 'primary big') : `<button type="button" class="primary big" data-wrvtest="${esc(e.id)}">${ic('planet')} Zum Testen vorbereiten</button>`);
  return box('Du bist dran', 'In GitLab entscheiden', `Freigeben oder Änderungen anfordern${now.drafts ? `, deine ${now.drafts} Entwürfe gehen dabei mit` : ''}. Danach liegt der MR beim Autor.`, m.url ? `<a class="btn primary big" href="${esc(m.url)}" target="_blank" rel="noopener">${ic('ext')} In GitLab entscheiden</a>` : '');
}
function wReview(e) {
  const m = typeof rvMr === 'function' ? rvMr(e) : null;
  if (!m) return `<section class="wsetup"><h3>Review</h3><div class="small quiet">Für diese Quelle gibt es noch kein Review mit Agent (nur GitLab-MRs).</div></section>`;
  const crew = wCrew(e), who = crew.review || [], names = Object.fromEntries(AG().agents.map(a => [a.id, a.name]));
  const runs = wRvRuns(e), r = e.r || {}, u = wRvUni(m), ab = WAB[e.id] || {};
  const allRv = crew.review_mode === 'all';
  const chips = who.map((aid, i) => `<span class="wwho${i && !allRv ? ' alt' : ''}">${i && !allRv ? '<i>Ersatz</i>' : ''}${esc(names[aid] || aid)}<button type="button" class="quiet-btn" data-wrm="${esc('review:' + aid)}" aria-label="entfernen">${ic('x')}</button></span>`).join('');
  const meta = [r.author ? 'von ' + esc(r.author) : '', r.age_days != null ? `wartet seit ${r.age_days} ${r.age_days === 1 ? 'Tag' : 'Tagen'}` : '', r.pipeline && r.pipeline !== 'none' ? 'Pipeline ' + esc(r.pipeline) : '', m.sha ? `Stand <code data-copy="${esc(m.sha)}">${esc(m.sha.slice(0, 8))}</code>` : ''].filter(Boolean).join(' · ');
  const api = ab.api === true ? 'on' : ab.api === false ? 'off' : 'auto';
  const last = runs[0], step = wRvSteps(e, true)[0];
  // Schritte aller Reviewer dieses Stands (wie im Schritt «Von Hand testen»), jeder mit seinem Lauf; ohne aktuellen Lauf die des letzten
  const man = step && step.all.length ? step.man : last ? (last.manual || []).filter(x => x.kind === 'test').map(x => ({ ...x, run: last.id })) : [];
  const testBody = (u ? uniCard(u, true) : `<button type="button" class="primary" data-wrvtest="${esc(e.id)}">${ic('planet')} Zum Testen vorbereiten</button><span class="quiet">Ein Klick: Universum aus dem MR (nur dieses Repo, sonst Release), IntelliJ öffnet. Mehr einstellen: <button type="button" class="linkish" data-uni="${esc(JSON.stringify({ kind: 'mr', host: m.host || 'gitlab', project_id: m.project_id, iid: m.iid, key: '' }))}">Dialog</button></span>`)
    + (man.length ? `<ul class="wman">${man.map(x => `<li><label><input type="checkbox" data-wman="${x.run}:${x.i}" ${x.done ? 'checked' : ''}> ${mdInl(x.step)}</label>${x.expect ? `<small>erwartet: ${mdInl(x.expect)}</small>` : ''}</li>`).join('')}</ul>` : '');
  return `<section class="wsetup" aria-label="Review"><h3>Review <small>nur lesen, Befunde werden deine Entwürfe in GitLab</small></h3>
    ${wStep(1, true, 'Der MR', `<code>!${esc(m.iid)}</code> ${esc(m.title || '')}${meta ? ' · ' + meta : ''}${m.url ? ` · <a href="${esc(m.url)}" target="_blank" rel="noopener">in GitLab</a>` : ''}`)}
    ${wStep(2, who.length > 0, 'Vorprüfung durch einen Agenten', 'Agent unten auf «Reviewer» ziehen; wer am MR mitgebaut hat, ist keine zweite Meinung.')}
    <div class="wslots one"><div class="wslot${WPICK ? ' pick' : ''}" data-wrole="review" ${WPICK ? 'role="button" tabindex="0"' : ''}><div class="wsh"><b>Reviewer</b><small>${allRv ? who.length + ' von 3' : who.length > 1 ? '+ ' + (who.length - 1) + ' Ersatz' : ''}</small></div>
      ${chips}${wMode(crew)}${who.length < 3 ? `<div class="small quiet wdrop">${WPICK ? 'Klick: hier besetzen' : who.length ? 'weiteren Reviewer hierher ziehen' : 'Agent hierher ziehen'}</div>` : ''}
      <label class="small quiet">Ziel (optional, geht wörtlich an den Reviewer)<input id="wGoal" maxlength="2000" placeholder="Worauf soll er achten?"></label>
      <div class="wrvopt small"><span class="quiet">Stand holen</span>${[['auto', 'automatisch'], ['off', 'ganzes Repository'], ['on', 'nur die Änderungen (API)']].map(([k, l]) => `<label><input type="radio" name="wRvApi" value="${k}" ${api === k ? 'checked' : ''}> ${l}</label>`).join('')}</div>
      <div class="wrvopt small"><label><input type="checkbox" id="wRvAb" ${ab.on ? 'checked' : ''} ${who.length ? '' : 'disabled'}> Ablauf: bei jedem neuen Stand von selbst vorprüfen</label>${ab.on && ab.next ? `<span class="quiet">${esc(ab.stop || ab.next.why)}</span>${ab.stop ? '<button type="button" class="quiet-btn" data-wab="retry">Weiter</button>' : ''}` : ''}</div>
      ${last ? `<div class="small">Letzte Vorprüfung: Lauf ${last.id}, ${esc(last.status)}${last.mr && last.mr.api ? ' (über die API)' : ''}${(last.findings || []).length ? ` · ${last.findings.length} Befunde` : ''} · <button type="button" class="linkish" data-rvfx="${esc(e.id)}">Befunde ansehen</button></div>` : ''}</div></div>
    ${wStep(3, !!u, 'Von Hand testen (wenn du es laufen sehen willst)', testBody + teReview(e))}
  </section>`;
}
async function wReviewStart(e) {
  const m = rvMr(e), crew = wCrew(e), aid = wPickAgent(crew.review || []);
  const step = wRvSteps(e, true)[0], bad = step && step.all.length > 1 ? step.failed.map(x => x.agent) : [];
  const want = bad.length ? crew.review.filter(id => bad.includes(id)) : crew.review || [];      // nach einem Fehler nur die gescheiterten neu
  const team = crew.review_mode === 'all' ? want.filter(id => wPickAgent([id])) : [];
  if (!m) return;
  if (!aid || (crew.review_mode === 'all' && !team.length)) { toast((wCrew(e).review || []).length ? 'Alle Reviewer sind beschäftigt oder ohne Tokens. Ersatz hinzufügen oder warten.' : 'Erst einen Reviewer besetzen.'); return; }
  const goal = $('wGoal') ? $('wGoal').value.trim() : '';
  try {
    const ab = WAB[e.id] || {}, api = ab.api === true ? true : ab.api === false ? false : null;
    const r = await post('/api/review/start', { host: 'gitlab', project_id: m.project_id, iid: m.iid, ...(crew.review_mode === 'all' ? { agents: team } : { agent: aid }), ticket: e.t === 'card' ? (e.c.key || '') : '', goal, api });
    const out = (r.failed || []).map(f => `${f.agent}: ${f.why}`).concat(crew.review_mode === 'all' ? want.filter(id => !team.includes(id)).map(id => `${(AG().agents.find(a => a.id === id) || { name: id }).name}: beschäftigt oder ohne Tokens`) : []).join(' · ');
    toast(`${r.agent} ${(r.runs || []).length > 1 ? 'prüfen' : 'prüft'} !${m.iid} (${(r.runs || [r]).map(x => 'Lauf ' + x.id).join(', ')}${r.api ? ', ohne Repository über die API' : ''}). ${out ? 'Nicht gestartet: ' + out : 'Die Befunde erscheinen hier und im Detail-Panel.'}`); await load();
  } catch (err) { toast(err.message); }
}

// -- 2026.50.2: Ticket abgeschlossen → Worktrees lokal und auf den Agenten-Rechnern und seine Universen weg. Eingelesen wird erst,
// wenn du es aufklappst oder eine fertige Aufgabe ansiehst (je Agenten-Rechner ein SSH-Aufruf); entfernt nur auf deinen Klick, nur Sauberes.
const WCL = { d: null, t: 0, busy: false, open: false, err: '' };
function wClosedLoad(force) {
  if (WCL.busy || (!force && WCL.d && Date.now() - WCL.t < 60000)) return;
  WCL.busy = true;
  api('GET', '/api/worktrees/closed').then(d => { WCL.d = d; WCL.err = ''; }).catch(e => { WCL.err = e.message; })
    .finally(() => { WCL.busy = false; WCL.t = Date.now(); if (view === 'weiche') renderWeiche(); });
}
function wClosedHtml(key) {
  if (!WCL.d) { if (key || WCL.open) wClosedLoad(); return `<div class="small quiet wcl">${WCL.err ? esc(WCL.err) : 'Lese Worktrees hier und auf den Agenten-Rechnern …'}</div>`; }
  const d = WCL.d, U = d.universes.filter(u => !key || u.key === key), I = d.items.filter(i => !key || i.ticket === key), K = d.kept.filter(i => !key || i.ticket === key);
  if (!U.length && !I.length && !K.length) return `<div class="small quiet wcl">${key ? 'Nichts mehr übrig: keine Worktrees und kein Universum zu diesem Ticket.' : 'Von abgeschlossenen Tickets liegt nichts mehr herum.'}</div>`;
  return `<div class="wcl small"><ul>${U.map(u => `<li>${ic('planet')} Universum <b>${esc(u.name)}</b>${key ? '' : ' · ' + esc(u.key)} <span class="quiet">mit Umsystemen und eigenen Worktrees</span></li>`).join('')}
    ${I.map(i => `<li>${ic('branch')} <code>${esc(i.branch || i.path)}</code> <span class="quiet">${esc(i.where)}${key ? '' : ' · ' + esc(i.ticket)}</span></li>`).join('')}
    ${K.map(i => `<li class="quiet">${ic('x')} <code>${esc(i.branch || i.path)}</code> bleibt: ${esc(i.why)}</li>`).join('')}</ul>
    ${U.length || I.length ? `<button type="button" class="primary" data-wclean="${esc(key || '')}">${ic('check')} ${U.length + I.length} aufräumen</button>` : ''}
    ${(d.errors || []).map(x => `<div class="warn-t">${esc(x.where)}: ${esc(x.error)}</div>`).join('')}</div>`;
}
function wDone(e) {
  if (e.d.next.kind !== 'done' || e.t !== 'card') return '';
  return `<section class="wsetup"><h3>Aufräumen <small>das Ticket ist abgeschlossen</small></h3>${wClosedHtml(e.id)}</section>`;
}
document.addEventListener('toggle', ev => { if (ev.target.id === 'wClosed') { WCL.open = ev.target.open; if (WCL.open) wClosedLoad(true); } }, true);
document.addEventListener('click', async ev => {
  const b = ev.target.closest && ev.target.closest('#viewWeiche [data-wclean]'); if (!b) return;
  const key = b.dataset.wclean;
  if (!confirm(key ? `Alles zu ${key} aufräumen?\n\nUniversen stoppen (mit ihren Daten), saubere Worktrees hier und auf den Agenten-Rechnern entfernen. Geänderte bleiben, Branches bleiben.` : 'Alles von abgeschlossenen Tickets aufräumen?\n\nGeänderte Worktrees bleiben, Branches bleiben.')) return;
  b.disabled = true;
  try { const r = await post('/api/worktrees/closed', key ? { keys: [key] } : {}); toast(r.message); WCL.d = null; wClosedLoad(true); uniLoad(); }
  catch (err) { toast(err.message); b.disabled = false; }
});
// 2026.51.6 (Feinschliff, Bericht 2026-51: 10 tote Klicks auf Code in der Weiche): Code (Branch, Pfad, Kennung) kopiert sich beim Klick;
// gekürzt angezeigter Code trägt den vollen Wert in data-copy (Review vom 19.12.)
document.addEventListener('click', ev => {
  const t = ev.target; if (!t.closest || t.closest('a, button, input, textarea, select, label, summary')) return;
  const cp = t.closest('#viewWeiche code'); if (!cp) return;
  const v = cp.dataset.copy || cp.textContent.trim(); if (v) copyText(v, 'Kopiert');
});
