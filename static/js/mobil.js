// 2026.53.2: Oberfläche fürs Handy von aussen (VPN, WLAN). «Für dich» zeigt nur, was auf dich wartet: Fragen der Agenten, Reviews, deine
// nächsten Schritte, und was gerade läuft. Reviews und Diff sind dieselben Ansichten wie am Rechner. Am Rechner ändert sich nichts.
// Was ein Gerät darf, entscheidet weiter der Server (machine_only); Einstellungen fehlen hier, weil sie nur am Rechner gehen.
const mobilOn = () => !!(state && state.remote) && matchMedia('(max-width: 960px)').matches;
function mobilData() {
  if (!state || !state.flow || !state.board) return null;
  const runs = state.agents ? state.agents.runs || [] : [], p = RVP() || { open: [], complete: false }, g = focusGroups(true);
  const revs = Object.fromEntries(focusEntries().filter(e => e.t === 'review').map(e => [e.r.id, e]));
  return { ask: runs.filter(r => r.question), rev: p.open.map(id => revs[id]).filter(Boolean), p, todo: g.mine.concat(g.hd), run: runs.filter(r => r.active && !r.question) };
}
function mobilSync() {
  document.body.classList.toggle('mob', mobilOn());
  const d = mobilData(), n = d ? d.ask.length + d.rev.length + d.todo.length : 0;
  document.querySelectorAll('[data-mobn]').forEach(b => { b.hidden = !n; b.textContent = n; });
}
matchMedia('(max-width: 960px)').addEventListener('change', mobilSync);
let MOB_LOST = [];                                     // nicht geschickte Texte, deren Frage weg ist: bleiben lesbar, bis du sie ausblendest
const mobLost = x => { if (x && !MOB_LOST.includes(x)) MOB_LOST.push(x); };
const mobOpen = (rid, qid) => { const r = AG().runs.find(x => x.id === +rid); return !!(r && r.question && String(r.question.id) === String(qid)); };
function renderMobil() {
  const box = $('viewMobil'); if (!box || !state) return;
  const d = mobilData(), T = [...box.querySelectorAll('textarea[data-rid]')];
  if (d && T.some(t => t === document.activeElement && mobOpen(t.dataset.rid, t.dataset.qid))) return;       // du tippst gerade: nichts neu zeichnen
  // Entwürfe hängen an ihrer Frage: ist sie noch offen, kommen sie zurück ins Feld, sonst stehen sie oben. Verloren geht nichts.
  const drafts = d ? T.map(t => ({ rid: t.dataset.rid, qid: t.dataset.qid, v: t.value })).filter(x => x.v.trim()) : [];
  drafts.filter(x => !mobOpen(x.rid, x.qid)).forEach(x => mobLost(x.v.trim()));
  if (!d && T.some(t => t.value.trim())) return;          // Stand kurz nicht lesbar: Entwürfe stehen lassen
  if (!d) { box.innerHTML = '<p class="quiet" role="status">Stand wird geholt …</p>'; return; }
  const n = d.ask.length + d.rev.length + d.todo.length, all = LS.get('mobAll', false);
  const sec = (t, cnt, body) => cnt ? `<section><h2>${t} <span>${cnt}</span></h2>${body}</section>` : '';
  const ask = r => { const q = r.question;
    return `<div class="mq"><small>${esc(r.agent_name)} · ${esc(r.key || r.ticket || '')}${q.blocking === false ? ' · arbeitet weiter' : ' · wartet'}</small><div class="mdv mdn">${mdHtml(q.question)}</div>
      ${(q.options || []).map(o => `<button type="button" data-mans="${r.id}" data-qid="${esc(q.id)}" data-v="${esc(o)}">${esc(o)}</button>`).join('')}
      <textarea id="mAns${r.id}" data-rid="${r.id}" data-qid="${esc(q.id)}" rows="2" maxlength="4000" placeholder="Eigene Antwort" aria-label="Eigene Antwort"></textarea><button type="button" class="primary" data-mans="${r.id}" data-qid="${esc(q.id)}">Antwort schicken</button></div>`; };
  const row = (attr, t, s) => `<button type="button" class="mrow" ${attr}><b>${esc(t)}</b><small>${s}</small></button>`;
  const todo = all ? d.todo : d.todo.slice(0, 5);
  box.innerHTML = `<h1>${n ? `${n} ${n === 1 ? 'wartet' : 'warten'} auf dich` : 'Nichts wartet auf dich'}</h1>
    ${MOB_LOST.length ? `<div class="rvpw" role="alert">Nicht geschickt: ${MOB_LOST.map(x => `«${esc(x)}»`).join(', ')}. Die Frage war schon beantwortet. <button type="button" class="linkish" data-mlost="1">Ausblenden</button></div>` : ''}
    ${d.p.complete ? '' : '<p class="rvpw">GitLab oder GitHub ist gerade nicht vollständig gelesen; es kann etwas fehlen.</p>'}
    ${sec('Fragen der Agenten', d.ask.length, d.ask.map(ask).join(''))}
    ${sec('Reviews', d.rev.length, d.rev.slice(0, 3).map(e => row(`data-dfopen="${esc(e.id)}"`, eTitle(e), `${esc(e.r.project)} ${esc(mrNo(e.r))} von ${esc(e.r.author || '?')}, ${esc(rvDays(e.r.age_days || 0))}`)).join('')
      + (d.rev.length > 3 ? '<button type="button" class="linkish mmore" data-mview="reviews">Alle Reviews</button>' : ''))}
    ${sec('Deine nächsten Schritte', d.todo.length, todo.map(e => row(`data-fopen="${esc(e.id)}"`, eTitle(e), `${esc(eKey(e))} · ${esc(e.d.next.label)}`)).join('')
      + (d.todo.length > todo.length ? `<button type="button" class="linkish mmore" data-mall="1">${d.todo.length - todo.length} weitere</button>` : ''))}
    ${sec('Läuft gerade', d.run.length, d.run.map(r => row(`data-arun="${r.id}"`, r.title || r.ticket || '', `${esc(r.agent_name)} · ${esc(r.status)}`)).join(''))}`;
  drafts.forEach(x => { const t = $('mAns' + x.rid); if (t && t.dataset.qid === x.qid) t.value = x.v; });
}
document.addEventListener('click', async ev => {
  const t = ev.target; if (!t.closest) return;
  const v = t.closest('[data-mview]'); if (v) { setView(v.dataset.mview); return; }
  if (t.closest('[data-mlost]')) { MOB_LOST = []; renderMobil(); return; }
  if (t.closest('[data-mall]')) { LS.set('mobAll', true); renderMobil(); return; }
  const a = t.closest('[data-mans]'); if (!a) return;
  const i = $('mAns' + a.dataset.mans), text = a.dataset.v || (i ? i.value.trim() : ''); if (!text) { if (i) i.focus(); return; }
  // Die Antwort gehört zur angezeigten Frage, nie zur nächsten (Review vom 28.12.): die Nummer steht am Knopf, der Server prüft sie noch einmal
  const rid = a.dataset.mans, qid = a.dataset.qid;
  if (!mobOpen(rid, qid)) { mobLost(text); if (i) i.blur(); renderMobil(); return; }
  a.disabled = true;
  try {
    await post('/api/agents/answer', { run: +rid, qid: +qid, text });
    if (i && i.value.trim() === text) i.value = '';          // ein anderer Entwurf im Feld wird nicht still verworfen
    if (i) i.blur();
    toast('Antwort geschickt. Der Agent arbeitet weiter.'); await load();
  } catch (err) { toast(err.message); a.disabled = false; await load(); if (!mobOpen(rid, qid)) { mobLost(text); if (i) i.blur(); renderMobil(); } }
});
