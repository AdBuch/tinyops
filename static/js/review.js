// 0.42 (E14): Review eines MR mit Agent. ▶ startet den Reviewer auf genau dem Commit des MR; seine Befunde (Datei, Zeile)
// werden auf Klick deine Entwürfe in GitLab, die nur du siehst und selbst abschickst. Ohne Review-Token: Kopieren.
// 0.42.1: ▶ öffnet erst einen kurzen Start: Agent wählen, Ticket und Ziel des MR mitgeben, dann «Review starten».
// 0.44.1: Befunde lassen sich vor dem Anlegen bearbeiten (Ort, Schwere, Text, löschen, hinzufügen). Meldet ein Agent sie nicht über
// tinyops-finding, liest tinyops sie aus Bericht oder letzter Antwort und sagt das dazu.
// 0.45.1: auch für deine eigenen MRs (Co-Review, auch als Draft): im Detail-Panel deiner Aufgabe; mit mehreren MRs wählst du einen.
let RV = { k: null, d: null, t: 0, off: {}, form: null, edit: null };
const RV_PICK = {};                                   // Aufgabe → gewählter MR ("projekt:iid"), wenn sie mehrere hat
function rvMrs(e) {
  if (!e) return [];
  if (e.t === 'review') return (e.r.host || 'gitlab') === 'gitlab' ? [e.r] : [];
  if (e.t !== 'card') return [];
  return (e.c.items || []).filter(x => x.iid && (x.host || 'gitlab') === 'gitlab' && x.project_id != null && x.state !== 'merged');
}
function rvMr(e) { const l = rvMrs(e), p = RV_PICK[e && e.id]; return l.find(x => `${x.project_id}:${x.iid}` === p) || l[0] || null; }
// 2026.53.2: Womit der Agent prüft. «changes»: tinyops holt Diff und geänderte Dateien über die API, der Agent kennt den Rest des Codes nicht,
// kein Klon nötig. «repo»: eigener Worktree im ganzen Repository, kann bauen und testen.
function rvScope(v) {
  const a = ((RV.form || {}).o || { agents: [] }).agents.find(x => x.api && v.agents.includes(x.id)), can = ((RV.form || {}).o || {}).can_changes !== false;
  return (a && a.api) || ((RV.form || {}).o || {}).known === false ? 'changes' : !can ? 'repo' : v.scope || LS.get('rvScope', 'changes');
}
function rvScopeHtml(v) {
  const o = RV.form.o, a = o.agents.find(x => x.api && v.agents.includes(x.id)) || {}, cur = rvScope(v);
  const opt = (k, l, d, off) => `<label class="${cur === k ? 'on' : ''}"><input type="radio" name="rvScope" value="${k}" ${cur === k ? 'checked' : ''} ${off ? 'disabled' : ''}><span><b>${l}</b><small>${off || d}</small></span></label>`;
  return `<fieldset class="rvscope"><legend>Womit prüfen</legend>${opt('changes', 'Nur die Änderungen', 'Diff und geänderte Dateien über die API. Der Agent kennt den Rest des Codes nicht. Kein Klon nötig.', o.can_changes === false ? 'Braucht den GitLab-Zugang.' : '')}
    ${opt('repo', 'Ganzes Repository', 'Eigener Worktree beim Agenten. Er sieht Zusammenhänge und kann bauen und testen.', o.known === false ? 'Das Projekt ist in tinyops nicht eingerichtet (Einstellungen → Projekte).' : a.api ? `${((AG().agents || []).find(x => x.id === a.id) || { name: a.id }).name} arbeitet nicht in einem eigenen Worktree.` : '')}</fieldset>`;
}
// 2026.53.4: Projekt nicht eingerichtet: lokale Agenten gehen, Cloud-Agenten erst mit deinem Haken für genau dieses Review (Entscheid vom 01.12.)
const rvMay = (a, v) => a.ok || (!!a.release && !!v.cloud_ok);
function rvReleaseHtml(v) {
  const o = RV.form.o; if (o.known !== false) return '';
  const cloud = o.agents.filter(a => a.release), local = o.agents.some(a => a.ok);
  return `<div class="small rvinfo rvout">Dieses Projekt ist in tinyops nicht eingerichtet und gilt deshalb als restricted. ${local ? 'Lokale Agenten können es prüfen.' : 'Du hast keinen lokalen Agenten, der es prüfen könnte.'}
    ${!cloud.length ? '' : state.remote ? 'Für Cloud-Agenten freigeben geht nur am Rechner.' : `<label class="ok"><input type="checkbox" id="rvCloudOk" ${v.cloud_ok ? 'checked' : ''}> Dieses eine Review für Cloud-Agenten freigeben. Diff, geänderte Dateien, Beschreibung und Ticket gehen dann an deren Anbieter.</label>`}</div>`;
}
const RV_LAST = 'tinyops.rvAgent';
function rvLastAgent() { try { return (localStorage.getItem(RV_LAST) || '').split(',').filter(Boolean); } catch (e) { return []; } }     // 2026.53.5: mehrere
function rvOk(e) { return !!rvMr(e) && !!(state.agents && state.agents.enabled); }
function rvRef(r) { return { host: 'gitlab', project_id: r.project_id, iid: r.iid }; }
function rvBtn(e, cls) {
  if (!rvOk(e)) return '';
  const m = rvMr(e), own = e.t === 'card';
  return `<button class="${cls || 'fgo ghost'}" data-rvfx="${esc(e.id)}" title="${own ? 'Zweite Meinung zu deinem MR !' + esc(m.iid) + ': ' : ''}Agent wählen, Ticket und Ziel mitgeben, Review auf ${esc((m.sha || '').slice(0, 8))} starten">${ic('play')}<span>${own ? 'Co-Review' : 'Review mit Agent'}</span></button>`;
}
function rvHtml(e) {
  const m = rvMr(e), all = rvMrs(e), own = e.t === 'card';
  const k = `${m.project_id}:${m.iid}`;
  if (RV.k !== k) RV = { k, d: null, t: 0, off: {}, form: RV.pending === k ? { loading: true } : null, edit: null };
  if (RV.form && RV.form.loading && !RV.form.req) { RV.form.req = 1; setTimeout(() => rvOpenForm(m), 0); }
  const busy = RV.d && (RV.d.runs || []).some(r => r.active);
  if (!RV.d || Date.now() - RV.t > (busy ? 8000 : 30000)) setTimeout(() => rvLoad(m), 0);
  const pick = all.length > 1 ? `<div class="rvpick small">MR: ${all.map(x => `<button class="chip ${x === m ? 'on' : ''}" data-rvpick="${esc(e.id)}|${x.project_id}:${x.iid}" title="${esc(x.title || '')}">!${esc(x.iid)}${x.draft ? ' · Draft' : ''}</button>`).join('')}</div>` : '';
  const head = own ? `Co-Review mit Agent <small>Zweite Meinung zu deinem MR !${esc(m.iid)}${m.draft ? ' (Draft)' : ''}, von einem anderen Agenten; Entwürfe in GitLab siehst nur du</small>`
    : 'Review mit Agent <small>Befunde werden Entwürfe in GitLab; abschicken machst du dort</small>';
  return `<div class="rvsec"><h3>${head}</h3>${pick}<div id="rvBox">${RV.d ? rvInner(RV.d) : '<div class="small quiet">lädt …</div>'}</div></div>`;
}
async function rvLoad(r) {
  const k = `${r.project_id}:${r.iid}`;
  RV.t = Date.now();
  let same = false;
  try { const d = await post('/api/review/state', rvRef(r)); if (RV.k === k) { same = JSON.stringify(RV.d) === JSON.stringify(d); RV.d = d; } if (typeof wRvPut === 'function') wRvPut(k, d); }
  catch (err) { if (RV.k === k) RV.d = { error: err.message }; }
  const box = $('rvBox'); if (same && box && box.querySelector('.tctop')) return;      // nichts Neues: aufgeklappte Berichte bleiben offen
  rvDraw();
}
function rvDraw() {
  const el = $('rvBox'); if (!el || !RV.d) return;
  if (RV.edit && el.contains(document.activeElement) && document.activeElement.matches('input,textarea,select')) return;   // nicht beim Tippen neu zeichnen
  el.innerHTML = rvInner(RV.d);
}
async function rvOpenForm(r, ticket) {
  const k = `${r.project_id}:${r.iid}`, keep = RV.form && RV.form.v;
  RV.pending = null; RV.form = { loading: true, req: 1, v: keep };
  rvDraw();
  try {
    const o = await post('/api/review/options', ticket === undefined ? rvRef(r) : { ...rvRef(r), ticket });
    if (RV.k !== k) return;
    const ok = o.agents.filter(a => a.ok), last = rvLastAgent();
    const pre = RV.prefill || {}; RV.prefill = null;      // 0.43: aus einem Sprachbefehl
    const want = pre.agent ? [pre.agent] : last, sel = ok.filter(a => want.includes(a.id)).map(a => a.id);
    const v = keep || { agents: sel.length ? sel : ok.slice(0, 1).map(a => a.id), ticket: pre.ticket ?? (o.ticket ? o.ticket.key : ''), goal: pre.goal || '' };
    if (ticket !== undefined) v.ticket = ticket;
    RV.form = { o, v };
  } catch (err) { RV.form = { error: err.message, v: keep }; }
  rvDraw();
  const g = $('rvGoal'); if (g && !g.value) g.focus();
}
function rvFormHtml() {
  const f = RV.form;
  if (f.loading) return '<div class="rvform"><div class="small quiet">Agenten und Ticket werden gelesen …</div></div>';
  if (f.error) return `<div class="rvform"><div class="banner bad">${esc(f.error)}</div><button data-rvcancel="1">Abbrechen</button></div>`;
  const o = f.o, v = f.v;
  const tk = o.ticket, tkInfo = !v.ticket ? 'Kein Ticket: der Reviewer leitet das Ziel aus Beschreibung, Titel und Commits ab.'
    : !tk ? '' : tk.error ? `<span class="bad">${esc(tk.error)}</span>`
    : `${esc(tk.title || '')}${tk.status ? ' · ' + esc(tk.status) : ''} · ${tk.criteria ? tk.criteria + ' Akzeptanzkriterien, je eines wird geprüft' : 'keine Akzeptanzkriterien'}${tk.desc ? ' · Beschreibung geht mit' : ''}`;
  const keys = o.keys.length > 1 ? `<span class="small">Im MR erkannt: ${o.keys.map(k => `<button class="linkish" data-rvkey="${esc(k)}">${esc(k)}</button>`).join(' ')}</span>` : '';
  return `<div class="rvform">
    ${rvAgentsHtml(v)}${rvReleaseHtml(v)}${rvScopeHtml(v)}${rvScope(v) === 'repo' ? v.agents.map(a => rvRepoHtml(a, v.agents.length > 1)).join('') : ''}
    ${o.mine ? '' : `<div class="small rvinfo">Review-Art: <b>${esc(LEVEL_L[o.level] || 'nicht gesetzt')}</b> <span class="quiet">nach ${esc(o.author || 'dem Autor')}; ändern im Reiter «Reviews»</span></div>`}
    <label class="rvrow"><span>Ticket</span><input id="rvTicket" value="${esc(v.ticket || '')}" placeholder="z. B. DLP-123, leer für keins" autocomplete="off" spellcheck="false"></label>
    <div class="small quiet rvinfo">${tkInfo} ${keys}</div>
    <label class="rvrow top"><span>Ziel</span><textarea id="rvGoal" rows="3" maxlength="2000" placeholder="Worum geht es im MR, worauf soll der Reviewer achten? Geht wörtlich an ihn (optional)">${esc(v.goal || '')}</textarea></label>
    <div class="small quiet rvinfo">${o.mr_desc ? 'Die Beschreibung des MR geht mit (' + o.mr_desc + ' Zeichen).' : 'Der MR hat keine Beschreibung.'}${o.target ? ' Verglichen wird mit <code>' + esc(o.target) + '</code>.' : ''}</div>
    <div class="tcfoot"><button class="primary" data-rvrun="1" ${v.agents.length && rvRepoReady(v) ? '' : 'disabled'}>${ic('play')} ${v.agents.length > 1 ? v.agents.length + ' Reviews starten' : 'Review starten'}</button><button data-rvcancel="1">Abbrechen</button></div></div>`;
}
// 0.46: Liegt das Projekt beim gewählten Agenten? Sonst «Jetzt klonen» wie beim Zuweisen (Bericht: 8× «Arbeitsverzeichnis gibt es nicht»).
function rvRepoLoad(agent, fresh) {
  const f = RV.form, pid = +String(RV.k).split(':')[0];
  f.repo = f.repo || {}; f.repo[agent] = f.repo[agent] || null;
  post('/api/agents/access', { agent, project_id: pid, fresh: !!fresh }).then(r => { if (RV.form === f) { f.repo[agent] = r.repo || {}; rvDraw(); } })
    .catch(e => { if (RV.form === f) { f.repo[agent] = { error: e.message }; rvDraw(); } });
}
function rvRepoHtml(agent, many) {
  const f = RV.form, name = many ? ((AG().agents || []).find(a => a.id === agent) || { name: agent }).name : '';
  const rp = (f.repo || {})[agent];
  if (rp === undefined) { rvRepoLoad(agent); return '<div class="small quiet rvinfo">Sehe nach, ob das Projekt beim Agenten liegt …</div>'; }
  if (rp === null) return '<div class="small quiet rvinfo">Sehe nach, ob das Projekt beim Agenten liegt …</div>';
  const cl = rp.clone || {};
  if (rp.error) return `<div class="small quiet rvinfo">Ob das Projekt beim Agenten liegt, liess sich nicht prüfen: ${esc(rp.error)}</div>`;
  if (cl.state === 'läuft') { setTimeout(() => { if (RV.form === f && f.v.agents.includes(agent)) rvRepoLoad(agent, true); }, 5000);
    return '<div class="banner warn small rvinfo">Das Projekt wird beim Agenten geklont … Bei grossen Repos dauert das einige Minuten.</div>'; }
  if (rp.state === 'missing') return `<div class="banner warn small rvinfo"><b>Das Projekt liegt bei ${name ? esc(name) : 'diesem Agenten'} noch nicht.</b>${cl.state === 'fehler' ? ` Klonen fehlgeschlagen: ${esc(cl.msg)}` : ''}
    <div class="row" style="margin-top:6px"><button class="primary" data-rvclone="${esc(agent)}">Jetzt klonen</button><span>nach <code>${esc(rp.path || '')}</code>, mit den Git-Zugangsdaten des Agenten-Rechners.</span></div></div>`;
  if (rp.state === 'dir') return '<div class="banner bad small rvinfo">Am Zielpfad liegt ein Ordner, aber kein Git-Repository. tinyops überschreibt nichts.</div>';
  return '';
}
function rvRepoReady(v) { if (rvScope(v) === 'changes') return true; return v.agents.every(a => { const rp = ((RV.form || {}).repo || {})[a]; return !rp || !!rp.error || (rp.state !== 'missing' && rp.state !== 'dir' && (rp.clone || {}).state !== 'läuft'); }); }
const SEV_CHIP = { hoch: 'warn', mittel: '', klein: 'tk' };
function rvInner(d) {
  if (d.error) return `<div class="banner bad">${esc(d.error)}</div>`;
  if (RV.form) return rvFormHtml();
  const run = (d.runs || [])[0];
  const start = d.can_start ? `<button class="${run ? '' : 'primary'}" data-rvgo="1" title="Neuer Lauf des Reviewers auf ${esc(d.sha)}">${ic('play')} ${run ? 'Neu prüfen' : 'Review starten'}</button>` : '<span class="small quiet">Noch kein Agent eingerichtet (Einstellungen → Coding-Agenten).</span>';
  const drafts = d.drafts ? `<a class="ibtn" href="${esc(d.url)}" target="_blank" rel="noopener" title="In GitLab: oben «Review abschicken» (Submit review)">${ic('ext')} ${d.drafts} Entwurf${d.drafts === 1 ? '' : 'e'} von tinyops in GitLab</a>` : '';
  const team = rvRound(d); if (team) return rvTeamHtml(d, team, start, drafts);
  if (!run) return `<div class="tctop">${start}${drafts}</div><div class="small quiet">Der Reviewer prüft genau den Stand ${esc(d.sha)}, ändert nichts und schreibt Befunde mit Datei und Zeile. Er braucht dafür kein geklontes Repository.</div>`;
  if (run.active || run.status === 'zugewiesen') return `<div class="tctop"><span class="chip"><span class="agspin"></span> ${esc(run.agent)} prüft ${esc(run.sha)}</span><button class="linkish" data-arun="${run.id}">Lauf ${run.id} öffnen</button>${drafts}</div>`;
  const head = `<div class="tctop">${start}<button class="linkish" data-arun="${run.id}">Lauf ${run.id}</button><span class="small quiet">${esc(run.agent)}${run.only_changes ? ', nur die Änderungen,' : ''} auf ${esc(run.sha)}${run.sha && d.sha && run.sha !== d.sha ? ` · MR jetzt auf ${esc(d.sha)}` : ''}</span><span class="sp"></span>${drafts}</div>`;
  if (RV.edit && RV.edit.run === run.id) return head + rvEditHtml();
  const f = run.findings || [];
  const n = f.filter((x, i) => !rvOff(run, i)).length;
  const src = run.edited ? `<div class="rvsrc small"><span>Von dir bearbeitet.</span><button class="linkish" data-rvreset="${run.id}">Liste von ${esc(run.agent)} wiederherstellen</button></div>`
    : f.some(x => x.from === 'bericht') ? `<div class="rvsrc small"><span>${esc(run.agent)} hat die Befunde nicht über <code>tinyops-finding</code> gemeldet; tinyops hat sie aus dem Bericht gelesen. Prüf Ort und Text vor dem Anlegen.</span></div>` : '';
  const list = f.length ? `<ul class="rvf">${f.map((x, i) => `<li><div class="rvh"><label><input type="checkbox" data-rvsel="${i}" ${rvOff(run, i) ? '' : 'checked'} aria-label="In GitLab übernehmen"><span class="chip ${SEV_CHIP[x.severity] || ''}">${esc(x.severity)}</span></label><code data-copy="${esc(x.path + rvAt(x, '-'))}" title="Klick kopiert">${esc(short(x.path, 52))}${esc(rvAt(x))}</code>${rvPlaced(x)}</div><p>${mdInl(x.text)}</p></li>`).join('')}</ul>`
    : `<div class="tcfoot"><span class="small quiet">${run.status === 'fertig' ? 'Keine Befunde mit Ort erkannt. Der Bericht steht unten und im Lauf.' : esc(run.agent) + ': ' + esc(run.status)}</span><button data-rvedit="${run.id}">${ic('chat')} Befund hinzufügen</button>${src}</div>`;
  const act = f.length ? `<div class="tcfoot">${d.token ? `<button class="primary" data-rvdraft="${run.id}" ${n ? '' : 'disabled'} title="Ersetzt die Entwürfe, die tinyops an diesem MR angelegt hat; deine eigenen bleiben">${ic('chat')} ${n} als Entwürfe in GitLab</button>` : '<span class="small quiet">Für Entwürfe in GitLab: Review-Token unter Einstellungen → GitLab.</span>'}<button data-rvcopy="${run.id}">${ic('copy')} Kopieren</button><button data-rvedit="${run.id}" title="Ort, Schwere und Text ändern, Befunde löschen oder hinzufügen">Bearbeiten</button></div>` : '';
  const sum = run.summary ? `<details class="small"><summary>Bericht von ${esc(run.agent)}</summary><div class="mdv mdn">${mdHtml(run.summary)}</div></details>` : '';
  return `${head}${f.length ? src : ''}${list}${act}${sum}${teRuns([run])}`;
}
function rvEditHtml() {
  const L = RV.edit.list;
  const sev = (x, i) => `<select data-rvei="${i}" data-rvef="severity" aria-label="Schwere">${['hoch', 'mittel', 'klein'].map(s => `<option ${s === x.severity ? 'selected' : ''}>${s}</option>`).join('')}</select>`;
  const rows = L.map((x, i) => `<li><div class="rvh">${sev(x, i)}<input class="rvpath" data-rvei="${i}" data-rvef="path" value="${esc(x.path || '')}" placeholder="pfad/zur/Datei.java" aria-label="Datei" autocomplete="off" spellcheck="false"><input class="rvline" type="number" min="0" data-rvei="${i}" data-rvef="line" value="${x.line || ''}" placeholder="Zeile" aria-label="Zeile"><input class="rvline" type="number" min="0" data-rvei="${i}" data-rvef="end" value="${x.end || ''}" placeholder="bis" aria-label="bis Zeile (Bereich)" title="Leer für eine Zeile"><select data-rvei="${i}" data-rvef="side" aria-label="Fassung" title="Neue Fassung, oder alte für eine entfernte Zeile"><option value="new">neu</option><option value="old" ${x.side === 'old' ? 'selected' : ''}>alt</option></select><button class="ibtn" data-rvdel="${i}" title="Befund entfernen" aria-label="Befund entfernen">${ic('x')}</button></div><textarea rows="2" data-rvei="${i}" data-rvef="text" placeholder="Was, warum, ein Vorschlag" aria-label="Befund">${esc(x.text || '')}</textarea></li>`).join('');
  return `<ul class="rvf rvedit">${rows || '<li class="small quiet">Keine Befunde. «Befund hinzufügen» legt einen an.</li>'}</ul>
    <div class="tcfoot"><button data-rvadd="1">Befund hinzufügen</button><span class="sp"></span><span class="small quiet">Zeile (und «bis» für einen Bereich) in der neuen Fassung; «alt» für eine entfernte Zeile; leer für «ohne Zeile».</span><button class="primary" data-rvsave="1">Speichern</button><button data-rvundo="1">Abbrechen</button></div>`;
}
// 2026.51.5: Ort eines Befunds mit Bereich und Fassung (`:42–48`, `:alt:17`); sep '-' für die kopierbare Form, die ```findings liest
function rvAt(x, sep) { return x.line ? ':' + (x.side === 'old' ? 'alt:' : '') + x.line + (x.end ? (sep || '–') + x.end : '') : ''; }
const RV_HOW = { zeile: ['an der Zeile', ''], bereich: ['als Bereich', ''], alt: ['alte Fassung', ''], allgemein: ['allgemein', 'warn'] };
// Wo der Befund beim letzten Anlegen in GitLab gelandet ist; passt die Zeile nicht zum Diff, steht der Grund dabei
function rvPlaced(x) {
  const p = x.placed; if (!p || !RV_HOW[p.how]) return '';
  const [label, cls] = RV_HOW[p.how];
  return ` <span class="chip ${cls}" title="${esc(p.why ? 'Beim letzten Anlegen: ' + p.why : 'Beim letzten Anlegen in GitLab')}">${esc(label)}${p.why && p.how === 'allgemein' ? ': ' + esc(p.why) : ''}</span>`;
}
// 2026.53.1: Was du als «daneben» bewertet hast, geht nur nach GitLab, wenn du es selbst anhakst
function rvOff(run, i) { const k = RV.off[run.id + ':' + i]; return k === undefined ? (run.findings[i] || {}).rated === -1 || rvDup(run, i) : k; }
function rvOnly(run) { return (run.findings || []).map((x, i) => i).filter(i => !rvOff(run, i)); }
document.addEventListener('click', async ev => {
  const t = ev.target;
  const fx = t.closest && t.closest('[data-rvfx]');
  if (fx) {                                    // ▶ aus Liste, Hero oder Detail: Details auf, Start-Formular im Abschnitt «Review mit Agent»
    ev.stopPropagation(); ev.preventDefault();
    const e = fEntry(fx.dataset.rvfx); const m = rvMr(e); if (!m) return;
    const k = `${m.project_id}:${m.iid}`;
    if (FXID === e.id && RV.k === k) rvOpenForm(m); else { RV.pending = k; openFx(e.id); }
    setTimeout(() => { const s = document.querySelector('#fx .rvsec'); if (s) s.scrollIntoView({ block: 'start', behavior: 'smooth' }); }, 250);
    return;
  }
  const cl = t.closest && t.closest('[data-rvclone]');
  if (cl && RV.form && RV.form.v) {
    const f = RV.form, agent = cl.dataset.rvclone, pid = +String(RV.k).split(':')[0];
    try { const r = await post('/api/agents/clone', { agent, project_id: pid }); f.repo[agent] = r.repo || {}; rvDraw(); toast('Klonen gestartet'); } catch (e) { toast(e.message); }
    return;
  }
  const pk = t.closest && t.closest('[data-rvpick]');
  if (pk) { const [id, mk] = pk.dataset.rvpick.split('|'); RV_PICK[id] = mk; if (FXID === id) openFx(id); return; }
  if (!t.closest || !t.closest('#rvBox') || !RV.d) return;
  const e = FXID && fEntry(FXID);
  if (t.closest('[data-rvgo]') && e) { rvOpenForm(rvMr(e)); return; }
  if (t.closest('[data-rvcancel]')) { RV.form = null; rvDraw(); return; }
  const kb = t.closest('[data-rvkey]');
  if (kb && e) { rvOpenForm(rvMr(e), kb.dataset.rvkey); return; }
  const go = t.closest('[data-rvrun]');
  if (go && e && RV.form && RV.form.v) {
    const v = RV.form.v; go.disabled = true;
    try {
      const r = await post('/api/review/start', { ...rvRef(rvMr(e)), agents: v.agents, ticket: v.ticket || '', goal: v.goal || '', api: rvScope(v) === 'changes', ...(RV.form.o.known === false && v.cloud_ok ? { cloud_ok: true } : {}) });
      try { localStorage.setItem(RV_LAST, v.agents.join(',')); } catch (x) { /* nur Komfort */ }
      const n = (r.runs || []).length, bad = (r.failed || []).map(f => `${f.agent}: ${f.why}`).join(' · ');
      toast(`${r.agent} ${n > 1 ? 'prüfen' : 'prüft'}${r.api ? ' nur die Änderungen' : ''} (${n > 1 ? 'Läufe ' + r.runs.map(x => x.id).join(', ') : 'Lauf ' + r.id}). ${bad ? 'Nicht gestartet: ' + bad : 'Die Befunde erscheinen hier.'}`); RV.form = null; RV.t = 0; DF.t = 0; await load();
    } catch (err) { toast(err.message); go.disabled = false; }
    return;
  }
  const byRun = id => (RV.d.runs || []).find(r => r.id === +id), eb = t.closest('[data-rvedit]'), team = rvRound(RV.d);
  const run = eb ? byRun(eb.dataset.rvedit) : t.dataset && t.dataset.rvof ? byRun(t.dataset.rvof) : (RV.d.runs || [])[0];
  if (run && eb) {
    RV.edit = { run: run.id, list: (run.findings || []).map(x => ({ ...x })) };
    if (!RV.edit.list.length) RV.edit.list.push({ path: '', line: 0, severity: 'mittel', text: '', from: 'du' });
    $('rvBox').innerHTML = rvInner(RV.d); const p = document.querySelector('#rvBox .rvpath'); if (p && !p.value) p.focus(); return;
  }
  if (RV.edit && t.closest('[data-rvadd]')) {
    RV.edit.list.push({ path: '', line: 0, severity: 'mittel', text: '', from: 'du' }); $('rvBox').innerHTML = rvInner(RV.d);
    const ps = document.querySelectorAll('#rvBox .rvpath'); if (ps.length) ps[ps.length - 1].focus(); return;
  }
  const del = t.closest('[data-rvdel]');
  if (RV.edit && del) { RV.edit.list.splice(+del.dataset.rvdel, 1); $('rvBox').innerHTML = rvInner(RV.d); return; }
  if (RV.edit && t.closest('[data-rvundo]')) { RV.edit = null; $('rvBox').innerHTML = rvInner(RV.d); return; }
  const sv = t.closest('[data-rvsave]');
  if (RV.edit && sv && e) {
    const L = RV.edit.list.filter(x => (x.path || '').trim() || (x.text || '').trim());
    const bad = L.findIndex(x => !(x.path || '').trim() || (x.text || '').trim().length < 3);
    if (bad >= 0) { toast(`Befund ${bad + 1}: Datei und Text (mindestens 3 Zeichen) gehören dazu.`); return; }
    sv.disabled = true;
    try {
      const r = await post('/api/review/findings', { run: RV.edit.run, findings: L.map(x => ({ ...x, line: parseInt(x.line, 10) || 0, end: parseInt(x.end, 10) || 0, side: x.side === 'old' ? 'old' : 'new' })) });
      if (r.count < L.length) toast(`${L.length - r.count} Befund(e) verworfen: Pfad ungültig (kein ../, keine Leerzeichen).`); else toast(`${r.count} Befunde gespeichert.`);
      RV.edit = null; RV.off = {}; await rvLoad(rvMr(e));
    } catch (err) { toast(err.message); sv.disabled = false; }
    return;
  }
  const rs = t.closest('[data-rvreset]');
  if (rs && e) {
    try { await post('/api/review/findings', { run: +rs.dataset.rvreset, reset: true }); RV.off = {}; toast('Liste des Agenten wiederhergestellt.'); await rvLoad(rvMr(e)); }
    catch (err) { toast(err.message); }
    return;
  }
  const sel = t.closest('[data-rvsel]');
  if (sel && run) { RV.off[run.id + ':' + sel.dataset.rvsel] = !sel.checked; $('rvBox').innerHTML = rvInner(RV.d); return; }
  const cp = t.closest('[data-rvcopy]');
  if (cp && run) { try { const r = await post('/api/review/copy', team ? { picks: rvPicks(team) } : { run: run.id, only: rvOnly(run) }); await copyText(r.text, 'Befunde'); } catch (err) { toast(err.message); } return; }
  const dr = t.closest('[data-rvdraft]');
  if (dr && run) {
    dr.disabled = true;
    try {
      const r = await post('/api/review/drafts', team ? { picks: rvPicks(team) } : { run: run.id, only: rvOnly(run) });
      toast(`${r.created} Entwürfe in GitLab (${r.positioned} an der Zeile${r.general ? `, ${r.general} allgemein: ${Object.entries(r.why || {}).map(([k, n]) => `${n}× ${k}`).join(', ')}` : ''}${r.replaced ? `, ${r.replaced} alte ersetzt` : ''}). Abschicken in GitLab.`);
      RV.t = 0; if (typeof wRvForget === 'function' && RV.k) wRvForget(RV.k);   // die Weiche holt die Zahl der Entwürfe neu
      const e = FXID && fEntry(FXID); if (e && rvMr(e)) await rvLoad(rvMr(e));
    } catch (err) { toast(err.message); dr.disabled = false; }
  }
}, true);
// Eingaben im Start-Formular überleben das Neuzeichnen (Abgleich alle paar Sekunden)
document.addEventListener('input', ev => {
  const ei = ev.target && ev.target.dataset && ev.target.dataset.rvei;
  if (ei !== undefined && RV.edit && RV.edit.list[+ei]) { RV.edit.list[+ei][ev.target.dataset.rvef] = ev.target.value; return; }
  const id = ev.target && ev.target.id; if (!RV.form || !RV.form.v) return;
  if (id === 'rvGoal') RV.form.v.goal = ev.target.value;
  else if (id === 'rvTicket') RV.form.v.ticket = ev.target.value.trim().toUpperCase();
});
document.addEventListener('change', ev => {
  if (ev.target && ev.target.id === 'rvCloudOk' && RV.form && RV.form.v) {
    const v = RV.form.v, l = RV.form.o.agents; v.cloud_ok = ev.target.checked;
    v.agents = v.agents.filter(id => rvMay(l.find(a => a.id === id) || {}, v));
    if (!v.agents.length) v.agents = l.filter(a => rvMay(a, v)).slice(0, 1).map(a => a.id);
    rvDraw(); const c = $('rvCloudOk'); if (c) c.focus(); return;
  }
  if (ev.target && ev.target.name === 'rvScope' && RV.form && RV.form.v) { RV.form.v.scope = ev.target.value; LS.set('rvScope', ev.target.value); rvDraw(); }
});
document.addEventListener('change', ev => {          // anderes Ticket eingetragen: Titel und Kriterien neu lesen
  if (!ev.target || ev.target.id !== 'rvTicket' || !RV.form || !RV.form.o) return;
  const e = FXID && fEntry(FXID); if (e) rvOpenForm(rvMr(e), ev.target.value.trim().toUpperCase());
});
