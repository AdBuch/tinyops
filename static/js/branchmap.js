// -- Branch-Karte je Aufgabe (2026.51.7, Endspurt A, E27): Repos, Feature- und Agent-Branches, Worktrees mit Ort, Universen, MR,
// gegen git geprüft. Liest erst beim Aufklappen (Scan hier und auf den Agenten-Rechnern), danach eine Minute gemerkt.
const BM = { d: {}, t: {}, busy: {}, err: {}, open: {} };
function bmLoad(key, fresh) {
  if (!key || BM.busy[key] || (!fresh && BM.d[key] && Date.now() - BM.t[key] < 60000)) return;
  BM.busy[key] = true;
  api('GET', '/api/branchmap?task=' + encodeURIComponent(key) + (fresh ? '&fresh=1' : ''))
    .then(d => { BM.d[key] = d; BM.err[key] = ''; }).catch(e => { BM.err[key] = e.message; })
    .finally(() => { BM.busy[key] = false; BM.t[key] = Date.now(); if (view === 'weiche') renderWeiche(); });
}
function bmWt(w) {
  const tail = String(w.path || '').split('/').slice(-2).join('/');
  const pushed = w.pushed === true ? '<span class="chip" title="Commit liegt auf einem Remote">gepusht</span>' : '';
  const warn = (w.warnings || []).map(x => `<span class="chip warn">${esc(x)}</span>`).join('');
  return `<li>${ic('branch')} <code title="${esc(w.path)}">${esc(w.branch || '(ohne Branch) ' + (w.sha || ''))}</code>
    <span class="quiet">${esc(w.where)} · ${esc(tail)}${w.run ? ' · Lauf ' + w.run : ''}</span>${pushed}${warn || '<span class="chip">ok</span>'}</li>`;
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
function bmHtml(key) {
  const d = BM.d[key];
  if (!d) return `<div class="small quiet">${BM.err[key] ? esc(BM.err[key]) : 'Lese Worktrees hier und auf den Agenten-Rechnern …'}</div>`;
  const repos = d.repos.map(r => `<li class="bmrepo"><b>${esc(r.name)}</b>
      ${r.feature.length ? `<div class="small">Feature-Branch: ${r.feature.map(b => `<code>${esc(b)}</code>`).join(' ')}</div>` : ''}
      ${r.mrs.length ? `<div class="small">MR: ${r.mrs.map(m => `<a href="${esc(m.url)}" target="_blank" rel="noopener">!${m.iid}</a>${m.draft ? ' (Draft)' : ''}`).join(' ')}</div>` : ''}
      ${r.agent_branches.length ? `<div class="small">Agent-Branches: ${r.agent_branches.map(bmAgentBranch).join(' · ')}</div>` : ''}
      ${r.worktrees.length ? `<ul class="bmwt">${r.worktrees.map(bmWt).join('')}</ul>` : '<div class="small quiet">Kein Worktree.</div>'}</li>`).join('');
  const unis = d.universes.map(u => `<li>${ic('planet')} Universum <b>${esc(u.name)}</b> <span class="quiet">${u.up ? 'läuft' : 'gestoppt'} · ${Object.keys(u.repos || {}).length} Repos</span></li>`).join('');
  const errs = (d.errors || []).map(x => `<div class="warn-t small">${esc(x.where)}: ${esc(x.error)}</div>`).join('');
  return `${errs}${repos || unis ? `<ul class="bmlist">${repos}${unis}</ul>` : '<div class="small quiet">Noch keine Branches oder Worktrees zu dieser Aufgabe.</div>'}${bmCleanup(d.cleanup)}
    <div class="wbtns"><button type="button" data-bmfresh="${esc(key)}">Neu prüfen</button></div>`;
}
function wBranchMap(e) {
  if (e.t !== 'card' || e.c.idea_id) return '';
  const d = BM.d[e.id], open = !!BM.open[e.id];
  if (open) bmLoad(e.id);
  const sum = d ? `${d.worktrees} Worktrees${d.warnings ? ` · <span class="warn-t">${d.warnings} mit Warnung</span>` : d.errors.length ? ' · nicht alle Orte erreichbar' : ' · stimmt'}` : 'gegen git prüfen';
  return `<details class="wsetup wbm" data-bmkey="${esc(e.id)}" ${open ? 'open' : ''}><summary><h3>Branch-Karte <small>${sum}</small></h3></summary>${open ? bmHtml(e.id) : ''}</details>`;
}
document.addEventListener('toggle', ev => {
  const k = ev.target && ev.target.dataset && ev.target.dataset.bmkey; if (k === undefined) return;
  if (BM.open[k] === ev.target.open) return;
  BM.open[k] = ev.target.open; if (ev.target.open) { bmLoad(k); renderWeiche(); }
}, true);
document.addEventListener('click', ev => {
  const b = ev.target.closest && ev.target.closest('[data-bmfresh]'); if (!b) return;
  b.disabled = true; bmLoad(b.dataset.bmfresh, true);
});
