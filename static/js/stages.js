// 2026.53.9: Eine eigene Aufgabe in vier Ansichten: Planen, Entwickeln, Review, Testen (Wunsch vom 30.12.). Danach folgen die Kollegen:
// Ihr Review beginnt erst, wenn du selbst getestet hast (Wunsch vom 30.12., 21:27). Die Leiste zeigt je Ansicht, wer
// dran ist und wie es steht; Entwickeln und Review hängen als Kreislauf mit der Runde zusammen. Darunter steht nur, was in dieser Ansicht
// zählt. Alles kommt aus denselben Läufen und Bausteinen wie bisher (weiche.js), hier wird nur eingeteilt.
const ST_VIEWS = [['plan', 'Planen', 'Umgebung und Rollen festlegen, dann den Plan lesen und freigeben.'],
  ['develop', 'Entwickeln', 'Nur der Entwickler schreibt Code. Was fertig und committet ist, geht ins Review.'],
  ['review', 'Review', 'Die Reviewer lesen nur. Befunde gehen an den Entwickler zurück, bis nichts Wichtiges mehr offen ist.'],
  ['test', 'Testen', 'Jedes Kriterium im laufenden System prüfen: erst der Tester, dann du.'],
  ['peers', 'Kollegen', 'Erst nach deinem eigenen Test: MR freigeben, Kollegen prüfen lassen, ihre Punkte an den Entwickler zurück.']];
const STV = {};                                   // gewählte Ansicht je Aufgabe, solange sie offen ist: «Nichts springt»
const stOwn = e => !!e && e.t === 'card' && !e.c.idea_id;
const stForget = id => { delete STV[id]; delete WCHAT[id]; };
const stRuns = (e, ph) => wRuns(e).filter(r => wIsStep(r) && (!ph || (r.phase || 'develop') === ph)).sort((a, b) => a.id - b.id);
const stLast = (e, ph) => { const l = stRuns(e, ph); return l[l.length - 1]; };
const stSetup = e => stLast(e, 'coordinate');       // 2026.53.12: der Koordinator richtet ein, das gehört zu «Planen»
// Gespräche mit Planer oder Koordinator nach dem Entwickeln werfen die Aufgabe nicht zurück (wie ablauf.EARLY)
const stEarly = r => ['coordinate', 'plan'].includes(r.phase), stAside = r => r.talk || String(r.ask || '').startsWith('[tinyops] Antwort auf deine Frage');
function stSteps(e) { const l = stRuns(e).slice(); while (l.length > 1 && !l[l.length - 1].active && stEarly(l[l.length - 1]) && stAside(l[l.length - 1]) && l.slice(0, -1).some(r => !stEarly(r))) l.pop(); return l; }
const stDev = e => stRuns(e, 'develop').filter(r => r.status === 'fertig').pop();
// Läufe einer Rolle zum jetzigen Stand: je Agent der jüngste, bei Review und Test nur nach dem letzten fertigen Entwickeln
function stRound(e, ph) {
  const dev = ph === 'review' || ph === 'test' ? stDev(e) : null;
  return [...new Map(stRuns(e, ph).filter(r => !dev || r.id > dev.id).map(r => [r.agent, r])).values()];
}
// Dein eigener Test ist gemacht: den letzten Test-Lauf abgenommen, oder ohne Tester den Entwickeln-Lauf mit diesem Vermerk. Die
// gewöhnliche Freigabe eines Entwickeln-Laufs heisst nur «Code gelesen, weiter ins Review» und zählt hier nicht. Kommt danach noch ein
// Review oder Test mit offenen Punkten, gilt die Abnahme nicht mehr.
// Der eingeschaltete Ablauf ist durch und wartet auf dich: «done», nach dem Vermerken «wait» mit dir als Nächstem
const stAbDone = e => { const n = (WAB[e.id] || {}).next || {}; return n.who === 'du' && (n.do === 'done' || n.do === 'wait'); };
const ST_SELF = 'selbst getestet, weiter zu den Kollegen';
function stTested(e) {
  const dev = stDev(e); if (!dev || stRuns(e, 'develop').some(r => r.id > dev.id)) return false;
  const tests = stRound(e, 'test'), ok = [...tests.filter(r => r.gate === 'ok'), ...(dev.gate === 'ok' && dev.gate_note === ST_SELF ? [dev] : [])].pop();
  return !!ok && ![...stRound(e, 'review'), ...tests].some(r => r.id > ok.id && (r.status !== 'fertig' || wFind(r) || (r.phase === 'test' && wOpenAk(r))));
}
// Wo die Aufgabe steht: der laufende Lauf, sonst was als Nächstes kommt; ohne Läufe die Station aus Jira und GitLab
function stNow(e) {
  const all = stSteps(e), live = all.filter(r => r.active).pop(), last = all[all.length - 1];
  if (!live && stTested(e)) return 'peers';
  if (live) return live.phase === 'coordinate' ? 'plan' : live.phase || 'develop';
  if (last) {
    if (last.phase === 'coordinate') { const c = wCrew(e); return last.status === 'fertig' && !(c.plan || []).length && (c.develop || []).length ? 'develop' : 'plan'; }
    if (last.status !== 'fertig') return last.phase;
    if (last.phase === 'plan') return stRuns(e, 'plan').some(r => r.gate === 'ok') ? 'develop' : 'plan';
    if (last.phase === 'develop') { const c = wCrew(e); return (c.develop || []).length && !(c.review || []).length ? 'test' : 'review'; }      // besetzt, aber ohne Reviewer: gleich testen
    if (last.phase === 'review') return stRound(e, 'review').some(r => r.status !== 'fertig' || wFind(r)) ? 'review' : 'test';
    return 'test';
  }
  const id = (state.flow.phases[e.d.phase] || {}).id;
  return { plan: 'plan', branch: 'plan', code: 'develop', mr: 'test', check: 'peers', test: 'test' }[id] || 'peers';
}
function stView(e) { return STV[e.id] || (STV[e.id] = stNow(e)); }
function stState(e, ph) {
  if (ph === 'peers') return xPeers(e);
  const rs = stRound(e, ph), last = stLast(e, ph), names = Object.fromEntries(AG().agents.map(a => [a.id, a.name]));
  const crew = (wCrew(e)[ph] || []).map(a => names[a] || a), who = l => [...new Set(l)].join(', ');
  const co = ph === 'plan' && stSetup(e);
  if (co && co.question) return { cls: 'you', who: co.agent_name, text: 'fragt dich' };
  if (co && co.active) return { cls: 'ag', who: co.agent_name, text: 'richtet ein' };
  if (co && !last) return { cls: co.status === 'fertig' ? 'ok' : 'you', who: co.agent_name, text: co.status === 'fertig' ? 'eingerichtet' : co.status };
  if (!last) return { cls: '', who: who(crew.slice(0, ph === 'plan' || wCrew(e).review_mode === 'all' ? 3 : 1)), text: crew.length ? 'bereit' : 'noch niemand' };
  if (!rs.length) return { cls: 'old', who: last.agent_name, text: 'neuer Stand, noch nicht geprüft' };
  const ask = rs.find(r => r.question), run = rs.filter(r => r.active), bad = rs.find(r => !r.active && r.status !== 'fertig'), w = who(rs.map(r => r.agent_name));
  if (ask) return { cls: 'you', who: ask.agent_name, text: 'fragt dich' };
  if (run.length) return { cls: 'ag', who: who(run.map(r => r.agent_name)), text: run.length > 1 ? 'arbeiten' : 'arbeitet' };
  if (bad) return { cls: 'you', who: bad.agent_name, text: bad.status };
  if (ph === 'plan') return rs.some(r => r.gate === 'ok') ? { cls: 'ok', who: w, text: 'freigegeben' } : { cls: 'you', who: w, text: 'wartet auf deine Freigabe' };
  if (ph === 'develop') return { cls: 'ok', who: w, text: 'fertig' };
  const n = rs.reduce((s, r) => s + (ph === 'review' ? wFind(r) : wOpenAk(r)), 0);
  if (!n) return { cls: 'ok', who: w, text: ph === 'review' ? 'keine Befunde' : 'alles bestätigt' };
  return { cls: 'back', who: w, text: ph === 'review' ? n + (n === 1 ? ' Befund' : ' Befunde') : n + ' nicht bestätigt' };
}
const stTurns = e => stRuns(e, 'develop').length;
function stNav(e) {
  const cur = stView(e), now = stNow(e), turns = stTurns(e);
  const link = i => i === 1 ? `<span class="stlink loop" title="Entwickeln und Review im Wechsel, bis nichts Wichtiges mehr offen ist"><b aria-hidden="true">⇄</b>${turns ? `<small>Runde ${turns}</small>` : ''}</span>` : '<span class="stlink" aria-hidden="true"><b>→</b></span>';
  return `<nav class="stnav" aria-label="Ansichten dieser Aufgabe">${ST_VIEWS.map(([id, lab], i) => { const s = stState(e, id);
    return `<button type="button" class="stt ph-${id} ${s.cls}${id === cur ? ' on' : ''}" data-stv="${id}" aria-current="${id === cur ? 'page' : 'false'}"><span class="sth"><b>${lab}</b>${id === now ? '<i>jetzt</i>' : ''}</span>
      <span class="stx">${s.cls === 'ag' ? '<span class="agspin"></span> ' : ''}${esc(s.text)}</span><small>${esc(s.who) || '&nbsp;'}</small>${id === 'review' ? xNav(e) : ''}</button>${i < 4 ? link(i) : ''}`; }).join('')}</nav>`;
}
// Der Lauf, den du beim eigenen Test abnimmst: der Tester, ohne ihn der Entwickler. Alle seine Prüfpunkte gehören dazu.
const stOwnRun = e => stRound(e, 'test').filter(r => r.status === 'fertig').pop() || stDev(e);
const stLeft = r => (r.manual || []).filter(x => !x.done).length;
const stGate = (r, l, big) => `<button type="button" class="primary ${big || ''}" data-wgate="${r.id}">${ic('check')} ${l}</button>`;
// Wartet ein Lauf auf dich, geht das vor dem, was Jira und GitLab sagen: Plan freigeben, Frage beantworten, Befunde weitergeben
function stDecision(e) {
  const all = stRuns(e); if (!all.length) return '';
  const now = stNow(e), s = stState(e, now), on = !!(WAB[e.id] || {}).on, rs = stRound(e, now), ask = all.find(r => r.question), bad = rs.find(r => !r.active && r.status !== 'fertig') || [all[all.length - 1]].find(r => r.phase === 'coordinate' && !r.active && r.status !== 'fertig');
  const go = (id, l) => stView(e) === id ? '' : `<button type="button" class="primary big" data-stv="${id}">${l}</button>`;
  const box = (h, p, b) => `<section class="wdec"><div class="wlab">Du bist dran</div><h2>${h}</h2><p>${p}</p><div class="wbtns">${b}<button type="button" data-fopen="${esc(e.id)}">${ic('list')} Details</button></div></section>`;
  if (ask) return box(`${esc(ask.agent_name)} fragt dich`, mdInl(short(ask.question.question, 240)), `<button type="button" class="primary big" data-wtab="${esc(ask.agent)}">${ic('chat')} Antworten</button>`);
  const tk = (WTALK[e.id] || []).find(t => t.state === 'du');
  if (tk && !all.some(r => r.active)) return box('Die Agenten brauchen deinen Entscheid', `${esc(tk.label)} ${esc(W_ROLE[tk.from] || '')} → ${esc(W_ROLE[tk.to] || '')}: ${mdInl(short(tk.items[0].text, 240))}`, `<button type="button" class="primary big" data-wtab="runde">${ic('chat')} Lesen und entscheiden</button>`);
  if (rs.some(r => r.active)) return '';
  const found = on ? [] : rs.filter(r => r.status === 'fertig'), hot = found.some(r => (now === 'review' ? wFind(r) : now === 'test' ? wOpenAk(r) : 0));
  const back = !hot ? '' : now === 'review' ? `<button type="button" class="primary big" data-wback="${found.map(r => r.id).join(',')}">${found.length > 1 ? `Befunde von ${found.length} Reviewern gemeinsam an den Entwickler` : 'Befunde an den Entwickler'}</button>`
    : `<button type="button" class="primary big" data-wback="${found.filter(wOpenAk).pop().id}">Nicht Bestätigtes an den Entwickler</button>`;
  if (bad) return box(`${esc(bad.agent_name)} wurde nicht fertig`, `Lauf ${bad.id}: ${esc(bad.status)}${bad.note ? ' · ' + mdInl(bad.note) : ''}`, `<button type="button" class="primary big" data-arun="${bad.id}">Lauf ansehen</button>${back.replace('primary big', '')}`);
  if (now === 'plan' && s.cls === 'you') return box(rs.length > 1 ? 'Pläne lesen und einen freigeben' : 'Plan lesen und freigeben', 'Danach entwickelt der Entwickler genau mit diesem Plan.', go('plan', 'Zum Plan') || (rs.length === 1 ? stGate(rs[0], 'Plan freigeben', 'big') : ''));
  if (hot) { const n = parseInt(s.text, 10);
    return box(now === 'review' ? `${esc(s.text)} aus dem Review` : `${n} ${n === 1 ? 'Kriterium' : 'Kriterien'} vom Tester nicht bestätigt`, 'Lesen und an den Entwickler zurückgeben, oder selbst entscheiden.', go(now, now === 'review' ? 'Zu den Befunden' : 'Zum Testen') || back); }
  // Agenten sind durch: jetzt testest du selbst, erst danach geht es zu den Kollegen
  const steps = stSteps(e), last = steps[steps.length - 1], doneBy = stOwnRun(e), left = doneBy ? stLeft(doneBy) : 0;
  if (now === 'test' && doneBy && last.status === 'fertig' && (!on || stAbDone(e))) return box('Selbst testen', (stRound(e, 'test').length ? 'Der Tester ist durch. Probier es aus, dann geht es zu den Kollegen.' : 'Probier es aus. Danach geht es zu den Kollegen.') + (left ? ` Unten ${left === 1 ? 'ist noch ein Punkt' : `sind noch ${left} Punkte`} abzuhaken.` : ''),
    go('test', 'Zum Testen') || stGate(doneBy, 'Selbst getestet, weiter zu den Kollegen', 'big'));
  if (now === 'peers') { const m = xMrs(e).find(x => x.draft) || xMrs(e).find(x => !(x.reviewers || []).length && !(x.approved_by || []).length);
    if (!xMrs(e).length || !m || xOpen(e)) return '';
    const open = `<a class="btn primary big" href="${esc(m.url)}" target="_blank" rel="noopener noreferrer">MR ${esc(xNo(m))} öffnen</a>`;
    return m.draft ? box('MR für die Kollegen freigeben', `Du hast getestet. MR ${esc(xNo(m))} ist noch Draft: «Mark as ready» und Reviewer eintragen.`, open) : box('Reviewer eintragen', `MR ${esc(xNo(m))} hat noch keinen Reviewer.`, open); }
  // Jira und GitLab würden hier schon die Kollegen holen; dran ist aber noch die Runde der Agenten
  if (['ready', 'reviewer', 'review'].includes(e.d.next.id)) return `<section class="wdec calm"><h2>${now === 'develop' ? 'Als Nächstes: Entwickeln' : now === 'review' ? 'Als Nächstes: Review der Agenten' : 'Als Nächstes: Testen'}</h2><p>Die Kollegen kommen nach deinem eigenen Test.</p><div class="wbtns">${go(now, 'Hingehen').replace('primary big', '')}<button type="button" data-fopen="${esc(e.id)}">${ic('list')} Details</button></div></section>`;
  return '';
}
const stHint = e => (ST_VIEWS.find(x => x[0] === stView(e)) || [])[2];
// Ergebnis eines Laufs: Zahlen, Bericht als Markdown, offene Fragen des Agenten
function stReport(r, title) {
  const b = r.review_brief, body = r.active ? '<div class="small quiet">Der Bericht steht hier, sobald der Lauf fertig ist. Zwischenstand im Gespräch.</div>' : r.summary ? mdBox(r.summary, 'rep' + r.id, 2200) : '<div class="small quiet">Kein Bericht in diesem Lauf.</div>';
  const facts = b ? `<div class="bfacts small">${b.branch ? `<code data-copy="${esc(b.branch)}">${esc(short(b.branch, 40))}</code>` : ''}<span>${esc(b.stat || 'keine Änderungen')}</span>${b.ak ? `<span>${b.ak_ok}/${b.ak} Kriterien gemeldet</span>` : ''}<span class="${b.checks && b.checks_ok === b.checks ? '' : 'warn-t'}">${b.checks ? `${b.checks_ok}/${b.checks} Belege grün` : 'keine Belege'}</span></div>` : '';
  return `<article class="strep ph-${esc(r.phase)}"><div class="strh"><b>${esc(title || r.agent_name)}</b><small>${title ? esc(r.agent_name) + ' · ' : ''}<button type="button" class="linkish" data-arun="${r.id}">Lauf ${r.id}</button></small><span class="chip ${r.active ? '' : r.status === 'fertig' ? '' : 'warn'}">${esc(wOut(r))}</span></div>${facts}${body}</article>`;
}
const stNone = t => `<div class="wdec calm"><p>${t}</p></div>`;
function stPlan(e) {
  const rs = stRound(e, 'plan'), free = rs.some(r => r.gate === 'ok');
  const reps = rs.length ? `<section class="strs" aria-label="Pläne"><h3>${rs.length > 1 ? 'Pläne' : 'Plan'} <small>${free ? 'freigegeben, geht an den Entwickler' : 'lesen, dann freigeben'}</small></h3><div class="stgrid">${rs.map(r => `<div>${stReport(r)}${
    r.status === 'fertig' && !free && rs.length > 1 ? `<div class="wbtns">${stGate(r, 'Diesen Plan freigeben')}</div>` : ''}</div>`).join('')}</div></section>` : '';
  const co = stSetup(e), set = co ? `<section class="strs" aria-label="Einrichtung"><h3>Einrichtung <small>vom Koordinator: Branches und Umgebung, ohne Code</small></h3>${stReport(co)}</section>` : '';
  return reps + set + wSetup(e) + wAblauf(e, true);
}
function stDevelop(e) {
  const r = stLast(e, 'develop');
  return `${r ? `<section class="strs"><h3>Was gemacht wurde <small>Bericht des Entwicklers, seine Angaben</small></h3>${stReport(r)}</section>` : ''}${wAblauf(e)}<div class="wslots one">${wSlot(e, 'develop')}</div>${wCriteria(e)}`;
}
function stFinding(f) {
  return `<li><div class="rvh"><span class="chip ${SEV_CHIP[f.severity] || ''}">${esc(f.severity)}</span>${f.path ? `<code data-copy="${esc(f.path + rvAt(f))}">${esc(f.path)}${esc(rvAt(f))}</code>` : ''}</div><div class="mdv mdn">${mdHtml(f.text)}</div></li>`;
}
function stReview(e) {
  const rs = stRound(e, 'review'), last = stLast(e, 'review');
  const reps = rs.map(r => `<div>${stReport(r)}${(r.findings || []).length ? `<ul class="rvf stf">${r.findings.map(stFinding).join('')}</ul>` : r.status === 'fertig' ? '<div class="small quiet">Keine Befunde mit Datei und Zeile.</div>' : ''}</div>`).join('');
  return `${rs.length ? `<section class="strs"><h3>Review der Agenten <small>Befunde zu diesem Stand</small></h3><div class="stgrid">${reps}</div></section>`
    : last ? stNone(`Der Entwickler hat seit dem letzten Review weitergearbeitet. Die früheren Befunde stehen in <button type="button" class="linkish" data-arun="${last.id}">Lauf ${last.id}</button>.`) : stNone(stDev(e) ? 'Bereit fürs Review: Reviewer starten.' : 'Das Review braucht zuerst einen fertigen Entwickeln-Lauf.')}${xSonar(e)}${wAblauf(e)}<div class="wslots one">${wSlot(e, 'review')}</div>`;
}
function stTest(e) {
  const rs = stRound(e, 'test'), dev = stDev(e), own = stOwnRun(e);
  const man = [dev, ...rs].filter(Boolean).flatMap(r => (r.manual || []).filter(x => x.kind === 'test' || r === own).map(x => ({ ...x, run: r.id })));
  return `<section class="wsetup" aria-label="Testumgebung"><h3>Testumgebung <small>der Stand, den du ausprobierst</small></h3>${wStep(1, !!wUniOf(e), 'Universum', wEnv(e))}${teOwn(e)}</section>
    <div class="wslots one">${wSlot(e, 'test')}</div>${wCriteria(e)}
    ${man.length ? `<section class="wsetup" aria-label="Von Hand"><h3>Von Hand ausprobieren <small>${man.filter(x => x.done).length} von ${man.length}</small></h3><ul class="wman">${man.map(x => `<li><label><input type="checkbox" data-wman="${x.run}:${x.i}" ${x.done ? 'checked' : ''}> <span>${mdInl(x.step)}</span></label>${x.expect ? `<small>erwartet: ${mdInl(x.expect)}</small>` : ''}</li>`).join('')}</ul></section>` : ''}
    ${rs.length ? `<section class="strs"><h3>Bericht des Testers</h3>${rs.map(r => stReport(r)).join('')}</section>` : ''}${wAblauf(e, true)}`;
}
function stPeers(e) {
  const early = stRuns(e).length && !stTested(e);
  return `${early ? stNone('Kollegen kommen nach deinem eigenen Test. Bis dahin bleibt der MR am besten ein Draft; Kommentare, die schon da sind, stehen trotzdem hier.') : ''}${xReviews(e)}`;
}
function stBody(e) {
  if (!stOwn(e)) return wSetup(e) + wAblauf(e) + wCriteria(e);
  return xBranches(e) + { plan: stPlan, develop: stDevelop, review: stReview, test: stTest, peers: stPeers }[stView(e)](e);
}
document.addEventListener('click', ev => {
  const b = ev.target.closest && ev.target.closest('#viewWeiche [data-stv]'); if (!b) return;
  const e = fEntry(WSEL); if (!e) return;
  STV[e.id] = b.dataset.stv;
  const g = wChatData(e).ags.filter(x => x.roles.includes(b.dataset.stv)).pop(); if (g) { WCHAT[e.id] = g.id; W_MSGK = ''; }      // das Gespräch geht mit
  renderWeiche();
  const n = document.querySelector(`#viewWeiche [data-stv="${b.dataset.stv}"]`); if (n) n.focus({ preventScroll: true });
});
