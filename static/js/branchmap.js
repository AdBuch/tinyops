// -- Branch-Karte je Aufgabe (2026.51.7, Endspurt A, E27): Repos, Feature- und Agent-Branches, Worktrees mit Ort, Universen, MR,
// gegen git geprüft. 2026.53.9: gelesen wird beim Öffnen der Aufgabe, neu wenn sich ihre Läufe ändern, sonst alle zehn Minuten; gezeigt wird es in extern.js.
const BM = { d: {}, t: {}, busy: {}, err: {}, sig: {} };
function bmLoad(key, fresh) {
  if (!key || BM.busy[key] || (!fresh && BM.t[key] && Date.now() - BM.t[key] < 60000)) return;
  BM.busy[key] = true;
  api('GET', '/api/branchmap?task=' + encodeURIComponent(key) + (fresh ? '&fresh=1' : ''))
    .then(d => { BM.d[key] = d; BM.err[key] = ''; }).catch(e => { BM.err[key] = e.message; })
    .finally(() => { BM.busy[key] = false; BM.t[key] = Date.now(); if (view === 'weiche') renderWeiche(); });
}
function bmAuto(key, sig) {
  if (BM.busy[key] || (BM.t[key] && BM.sig[key] === sig && Date.now() - BM.t[key] < 600000)) return;
  const changed = BM.sig[key] !== undefined && BM.sig[key] !== sig; BM.sig[key] = sig; bmLoad(key, changed);
}
// 2026.51.9: Vorschlag des Agenten (tinyops-branch übernehmen); übernehmen tust du wie bisher beim Lauf, nur lokal, ohne Push
// 2026.52.1: im Lauf mit «tinyops-branch anlegen» angelegt (nur agent/…, ohne Push)
function bmCreated(c) {
  return ` <span class="chip" title="${esc(c.reason || 'ohne Grund')}">im Lauf angelegt bei ${esc(c.sha.slice(0, 8))}${c.from ? ' von ' + esc(c.from) : ''}${c.switched ? ', beim Anlegen darauf gewechselt' : ''}</span>`;
}
function bmAgentBranch(a) {
  if (a.created) return `<code>${esc(a.branch)}</code> <span class="quiet">Lauf ${a.run}, ${esc(a.status)}</span>${bmCreated(a.created)}`;
  const p = a.proposed;
  const bad = p && (p.problems || []).length ? ` · nicht übernehmbar: ${p.problems.map(esc).join('; ')}` : '';
  const prop = p ? ` <span class="chip warn">Übernehmen vorgeschlagen${p.other ? ': ' + esc(p.branch || 'detached HEAD') + (p.created ? ' (im Lauf angelegt)' : '') : ''} (${esc(p.sha.slice(0, 8))}${p.ahead > 0 ? ', ' + p.ahead + ' Commits' : ''})${bad}</span>
    <span class="small">${esc(p.reason)}</span>` : '';
  return `<code>${esc(a.branch)}</code> <span class="quiet">Lauf ${a.run}, ${esc(a.status)}${a.taken ? ', übernommen' : ''}</span>${prop}`;
}
function bmCleanup(c) {
  if (!c) return '';
  const when = c.ts ? new Date(c.ts * 1000).toLocaleString('de-CH', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '';
  if (!c.done) return `<div class="small warn-t">Aufräumen beim Abschluss (${esc(when)}, Versuch ${c.tries}): ${(c.errors || []).map(e => esc(e.where + ': ' + e.error)).join('; ') || 'nicht fertig'}${c.tries >= 3 ? ' · versucht es nicht mehr von selbst, «Aufräumen» unten geht von Hand' : ' · nächster Versuch in einer Stunde'}</div>`;
  return `<div class="small quiet">Von selbst aufgeräumt (${esc(when)}): ${c.removed} Worktrees entfernt${(c.kept || []).length ? `, ${c.kept.length} bleiben: ${c.kept.slice(0, 3).map(k => esc(k.why)).join('; ')}` : ''}. Branches bleiben.</div>`;
}
document.addEventListener('click', ev => {
  const b = ev.target.closest && ev.target.closest('[data-bmfresh]'); if (!b) return;
  b.disabled = true; bmLoad(b.dataset.bmfresh, true);
});
