// 0.46: Worktrees aufräumen, auf diesem Rechner und auf den Agenten-Rechnern (Wunsch: «cleanup von work trees muss funktionieren,
// auf agenten und auf localhost»). Liste je Ort; «Entfernen» nimmt nur saubere, deren Commit auf einem Branch liegt. Branches bleiben.
let WT = null, WTBUSY = false;
const WT_KIND = { agent: 'Agent', apply: 'Agent (Übernehmen)', test: 'Testen', ide: 'IntelliJ', integrate: 'Übernehmen', other: 'tinyops' };
function wtAge(s) { return s < 3600 ? Math.max(1, Math.round(s / 60)) + ' min' : s < 86400 ? Math.round(s / 3600) + ' h' : Math.round(s / 86400) + ' Tage'; }
async function openWtDlg() {
  $('wtDlg').showModal(); WT = null; wtDraw(); await wtLoad();
}
async function wtLoad() {
  try { WT = await api('GET', '/api/worktrees'); } catch (e) { WT = { error: e.message, locations: [] }; }
  wtDraw();
}
function wtItem(loc, w) {
  const what = w.run ? `${WT_KIND[w.kind] || 'Agent'} · Lauf ${w.run}${w.ticket ? ' · ' + esc(w.ticket) : ''}${w.name ? ' «' + esc(w.name) + '»' : ''}${w.run_status ? ' · ' + esc(w.run_status) : ''}` : esc(WT_KIND[w.kind] || 'tinyops');
  return `<label class="wtitem ${w.can ? '' : 'keep'}"><input type="checkbox" data-wtp="${esc(loc.id)}|${esc(w.path)}" ${w.can ? 'checked' : 'disabled'}>
    <div><div><b>${what}</b> <span class="quiet small">${w.exists ? 'seit ' + wtAge(w.age_s) + ' unverändert' : 'Ordner fehlt'}</span></div>
    <div class="small"><code>${esc(w.path)}</code>${w.branch ? ` · <code>${esc(w.branch)}</code>` : w.sha ? ` · ${esc(w.sha.slice(0, 8))}` : ''}</div>
    ${w.can ? '' : `<div class="small warn-t">Bleibt: ${esc(w.why)}</div>`}</div></label>`;
}
function wtDraw() {
  const el = $('wtDlgBody'); if (!el) return;
  const head = `<h2 style="margin:0 0 4px">Worktrees aufräumen</h2><div class="small quiet">Alles, was tinyops unter <code>.tinyops-wt</code> angelegt hat: für Agenten-Läufe, IntelliJ, «Jetzt testen» und «Übernehmen». Entfernt wird nur, was sauber ist und dessen Commit auf einem Branch liegt; die Branches bleiben. Geänderte und laufende bleiben stehen.</div>`;
  if (!WT) { el.innerHTML = head + '<div class="empty">Lese die Worktrees, auch auf den Agenten-Rechnern …</div>'; return; }
  if (WT.error) { el.innerHTML = head + `<div class="banner bad">${esc(WT.error)}</div>`; return; }
  const locs = WT.locations.map(loc => {
    const n = loc.items.filter(w => w.can).length;
    return `<section class="wtloc"><div class="wtlochead"><b>${esc(loc.name)}</b><span class="quiet small">${loc.agents.length ? 'Agenten: ' + loc.agents.map(esc).join(', ') + ' · ' : ''}${loc.repos} Repos · ${loc.items.length} Worktrees</span><span class="sp"></span>
      ${n ? `<button class="primary" data-wtclean="${esc(loc.id)}" ${WTBUSY ? 'disabled' : ''}>Angehakte entfernen</button>` : ''}</div>
      ${loc.error ? `<div class="banner bad small">${esc(loc.error)}</div>` : ''}
      ${loc.items.map(w => wtItem(loc, w)).join('') || (loc.error ? '' : '<div class="small quiet">Keine Worktrees von tinyops.</div>')}</section>`;
  }).join('');
  el.innerHTML = head + `<div class="row small" style="margin:10px 0"><span>${WT.total} Worktrees, ${WT.can} können weg.</span><span class="sp"></span><button data-wtreload="1" ${WTBUSY ? 'disabled' : ''}>Neu einlesen</button></div>` + locs;
}
document.addEventListener('click', async ev => {
  const t = ev.target; if (!t.closest) return;
  if (t.closest('#wsWtBtn')) { openWtDlg(); return; }
  if (!t.closest('#wtDlg')) return;
  if (t.closest('[data-wtreload]')) { WT = null; wtDraw(); await wtLoad(); return; }
  const b = t.closest('[data-wtclean]');
  if (b) {
    const loc = b.dataset.wtclean;
    const paths = [...document.querySelectorAll('#wtDlg [data-wtp]:checked')].map(x => x.dataset.wtp.split('|')).filter(([l]) => l === loc).map(([, p]) => p);
    if (!paths.length) { toast('Nichts angehakt.'); return; }
    WTBUSY = true; wtDraw();
    try {
      const r = await post('/api/worktrees/clean', { loc, paths });
      toast(r.message + (r.kept && r.kept.length ? ' ' + r.kept.map(k => k.path.split('/').pop() + ': ' + k.why).join('; ') : ''));
    } catch (e) { toast(e.message); }
    WTBUSY = false; WT = null; wtDraw(); await wtLoad();
    if (typeof loadWs === 'function') loadWs(true);
  }
});
