// 2026.53.1: Reiter «Reviews»: nur Arbeit von anderen, die auf dein Review wartet. Oben die Zahl, darunter die Liste, das Älteste zuerst.
// Was offen ist, wie viele und ob die Zahl vollständig ist, entscheidet der Server (flow.review_panel). Die Knöpfe sind dieselben wie im Fokus.
const RVP = () => (state && state.flow && state.flow.review_panel) || null;
// Art des Reviews nach dem Autor: der Reviewer schreibt für Senior, Junior oder Apprentice anders; der Massstab bleibt gleich
const LEVEL_L = { senior: 'Senior', junior: 'Junior', apprentice: 'Apprentice' };
function levelSel(r) {
  const cur = ((RVP() || {}).level || {})[r.id] || '';
  return `<label class="rvlv" title="Gilt für alle MRs von ${esc(r.author)}. Bleibt in tinyops."><span>${esc(r.author || '?')}</span><select data-rvlevel="${esc(r.id)}" aria-label="Review-Art für ${esc(r.author)}"><option value="">Art wählen …</option>${Object.entries(LEVEL_L).map(([k, l]) => `<option value="${k}" ${k === cur ? 'selected' : ''}>${l}</option>`).join('')}</select></label>`;
}
const rvDays = d => d < 1 ? 'heute' : d === 1 ? 'seit 1 Tag' : `seit ${d} Tagen`;
function reviewsBadge() {
  const p = RVP(), n = p ? p.open.length : 0, part = !!p && !p.complete;
  document.querySelectorAll('[data-rvn]').forEach(b => {
    b.hidden = !n && !part; b.textContent = part ? (n ? n + '?' : '?') : n;
    b.title = part ? 'Zahl unvollständig: eine Quelle fehlt gerade' : n === 1 ? '1 offenes Review' : n + ' offene Reviews';
  });
}
function rvpRow(e) {
  const r = e.r, d = r.age_days || 0;
  const ci = r.pipeline === 'failed' ? '<span class="chip sq-bad">Pipeline rot</span>' : r.pipeline === 'running' ? '<span class="chip">Pipeline läuft</span>' : '';
  return `<li class="rvprow${r.waiting ? ' back' : ''}">
    <button type="button" class="rvpt" data-dfopen="${esc(e.id)}" title="Änderungen ansehen"><b>${esc(eTitle(e))}</b>
      <small>${srcTags(e)}<span>${esc(r.project)} ${esc(mrNo(r))}</span><span>von ${esc(r.author || '?')}</span><span class="${!r.waiting && d >= 3 ? 'old' : ''}">${esc(rvDays(d))}</span></small>
      <small>${esc(r.status)} ${ci}</small></button>
    <div class="rvpb">${levelSel(r)}${rvBtn(e, 'ghost')}<button type="button" class="${r.waiting ? '' : 'primary'}" data-dfopen="${esc(e.id)}">${ic('list')}<span>Diff ansehen</span></button></div></li>`;
}
function renderReviews() {
  const box = $('viewReviews'); if (!box || !state) return;
  if (DF.id && dfKeep(box)) return;            // offener Diff bleibt stehen, der Abgleich zeichnet ihn nicht neu
  const p = RVP();
  if (!p) {
    box.innerHTML = `<h1>Reviews</h1><p class="empty">${state.configured ? 'Der Stand ist gerade nicht lesbar. «Neu laden» versucht es noch einmal.' : 'Noch nicht verbunden. GitLab oder GitHub unter Einstellungen eintragen.'}</p>`;
    return;
  }
  const by = Object.fromEntries(focusEntries().filter(e => e.t === 'review').map(e => [e.r.id, e]));
  const rows = ids => ids.map(id => by[id]).filter(Boolean).map(rvpRow).join('');
  const n = p.open.length, bopen = box.querySelector('details') ? box.querySelector('details').open : false;
  const warn = p.loading ? '<p class="rvpw" role="status">Wird noch geladen, die Zahl kann steigen.</p>'
    : p.missing.length ? `<p class="rvpw bad" role="status">${ic('alert')} ${esc(p.missing.join(' und '))} nicht vollständig gelesen: Die Zahl kann falsch sein.</p>` : '';
  box.innerHTML = `<div class="rvph"><strong id="rvpN">${n}</strong><div><h1>${n === 1 ? 'offenes Review' : 'offene Reviews'}</h1>
      <span class="quiet">Arbeit von anderen, die auf dich wartet${n ? `. Das älteste ${esc(rvDays(p.oldest))}.` : '.'}</span></div></div>${warn}
    ${n ? `<ul class="rvpl">${rows(p.open)}</ul>` : p.complete ? '<p class="empty">Nichts offen. Niemand wartet auf dein Review.</p>' : ''}
    ${p.back.length ? `<details class="rvpd"${bopen ? ' open' : ''}><summary>Liegt beim Autor <span class="quiet">${p.back.length}</span></summary><ul class="rvpl">${rows(p.back)}</ul></details>` : ''}`;
}
document.addEventListener('change', async ev => {
  const s = ev.target && ev.target.closest && ev.target.closest('[data-rvlevel]'); if (!s) return;
  const r = (state.flow.reviews || []).find(x => x.id === s.dataset.rvlevel); if (!r) return;
  try { await post('/api/review/level', { host: r.host || 'gitlab', author: r.author, level: s.value }); toast(s.value ? `${r.author}: Reviews als ${LEVEL_L[s.value]}` : `${r.author}: keine Review-Art`); }
  catch (err) { toast(err.message); }
  await load();
});
