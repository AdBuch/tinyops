// 2026.49.4: Prüfen hat drei Reiter: Prüfliste, Roadmap (deine Reihenfolge per Drag & Drop, Notizen, «später», eigene Punkte) und
// Wochenbericht (was tinyops freitags in dein privates Repo legt; daraus baut die Pipeline das nächste Feature und Refactoring).
let QTAB = LS.get('qtab', 'list'), RM = null, RMDRAG = null, FBP = null;
function qaNav() {
  const t = (k, l) => `<button class="${QTAB === k ? 'on' : ''}" data-qtab="${k}">${l}</button>`;
  return `<nav class="qtabs" aria-label="Prüfen">${t('list', 'Prüfliste')}${t('roadmap', 'Roadmap')}${t('report', 'Wochenbericht')}</nav>`;
}
async function loadRm() {
  try { RM = await api('GET', '/api/roadmap'); RMQ = RM.open_questions || 0; rmBadge(); } catch (e) { $('viewQa').innerHTML = qaNav() + `<div class="banner bad">${esc(e.message)}</div>`; return; }
  renderPipe();
}
function rmState() {
  const order = {}, notes = {}, later = [], wishes = [];
  for (const lane of Object.keys(RM.lanes)) {
    order[lane] = RM.lanes[lane].map(r => r.id);
    RM.lanes[lane].forEach(r => { if (r.note) notes[r.id] = r.note; if (r.later) later.push(r.id); if (r.wish) wishes.push({ id: r.id, lane, title: r.title }); });
  }
  return { order, notes, later, wishes };
}
async function rmSave() {
  try { RM = await post('/api/roadmap/prio', rmState()); renderPipe(); } catch (e) { toast(e.message); loadRm(); }
}
function rmRow(r, i, lane) {
  const st = r.status === 'done' ? '<span class="chip ok-c">erledigt</span>' : r.status === 'blocked' ? `<span class="chip warn-c" title="${esc(r.blocked)}">blockiert</span>` : '';
  const next = RM.next[lane] === r.id ? `<span class="chip rmnext">als Nächstes</span>` : '';
  return `<li class="rmrow ${r.later ? 'later' : ''} ${r.status}" draggable="${r.status !== 'done'}" data-rmid="${esc(r.id)}" data-lane="${lane}">
    <span class="rmgrip" title="${r.status === 'done' ? '' : 'ziehen zum Sortieren'}">${r.status === 'done' || r.later ? '·' : i + 1}</span>
    <div class="rmmain"><div class="rmt"><b>${esc(r.title)}</b>${next}${st}${r.wish ? '<span class="chip">dein Punkt</span>' : ''}${r.fix ? '<span class="chip bad-c">Korrektur</span>' : ''}${r.small ? '<span class="chip">klein, kommt gleich mit</span>' : ''}${(r.wishes || []).length ? '<span class="chip" title="aus deinem Wunsch im Bericht">aus deinem Wunsch</span>' : ''}<span class="quiet small">${esc(r.plan || '')}</span></div>
      ${r.summary ? `<div class="small quiet">${esc(r.summary)}</div>` : ''}${r.status === 'blocked' && r.blocked ? `<div class="small warn-t">${esc(r.blocked)}</div>` : ''}
      ${r.note || RM.editing === r.id ? `<textarea data-rmnote="${esc(r.id)}" placeholder="Notiz für die Pipeline: worauf achten, was zuerst …">${esc(r.note || '')}</textarea>` : ''}</div>
    ${r.status === 'done' ? '' : `<span class="rmbtns"><button class="quiet-btn" data-rmmove="-1" title="nach oben" aria-label="nach oben">↑</button><button class="quiet-btn" data-rmmove="1" title="nach unten" aria-label="nach unten">↓</button>
      <button class="quiet-btn" data-rmnoteb="1" title="Notiz">Notiz</button><button class="quiet-btn" data-rmlater="1">${r.later ? 'wieder rein' : 'später'}</button>${r.wish ? '<button class="quiet-btn" data-rmdel="1" title="Punkt löschen">×</button>' : ''}</span>`}
  </li>`;
}
// 2026.49.7: Fragen der Pipeline an dich. Oben in der Roadmap, als Karte im Fokus und als Zahl am Reiter «Prüfen».
let RMQ = 0;
function rmBadge() {
  const t = document.querySelector('.tab[data-view="qa"]');
  if (t) { let b = t.querySelector('.qbadge'); if (!b && RMQ) { b = document.createElement('span'); b.className = 'qbadge'; t.appendChild(b); } if (b) { b.textContent = RMQ; b.hidden = !RMQ; } }
  if (typeof renderRail === 'function' && $('fRailCards')) renderRail();
}
async function rmPoll() {
  try { const r = await api('GET', '/api/roadmap'); RMQ = r.open_questions || 0; if (QTAB !== 'list' && $('viewQa') && $('viewQa').querySelector('.qtabs')) RM = r; } catch (e) { return; }
  rmBadge();
}
function pipeRail() {
  if (!RMQ) return '';
  return `<section class="rcard rmq"><h3>${RMQ === 1 ? 'Eine offene Frage' : RMQ + ' offene Fragen'} der Pipeline</h3><div class="small">Damit die nächsten Releases weiterkommen, braucht es deine Antwort. Meist reicht ein Klick.</div>
    <button class="primary" data-gorm="1" style="margin-top:6px">Beantworten</button></section>`;
}
function rmTitle(id) {
  for (const k of Object.keys((RM && RM.lanes) || {})) { const r = RM.lanes[k].find(x => x.id === id); if (r) return r.title; }
  return id;
}
function rmQuestions() {
  const qs = (RM && RM.questions) || [];
  if (!qs.length) return '';
  return `<section class="pcard rmqs"><h2>Fragen der Pipeline an dich <small class="quiet">${qs.filter(q => !q.answer).length} offen</small></h2>
    <div class="small quiet">Deine Antwort geht mit dem nächsten Wochenbericht an die Pipeline; sie räumt die Frage dann weg.</div>
    ${qs.map(q => `<div class="rmq1 ${q.answer ? 'done' : ''}" data-qid="${esc(q.id)}"><div><b>${esc(q.text)}</b>${q.item ? ` <span class="chip">${esc(rmTitle(q.item))}</span>` : ''}</div>
      ${q.hint ? `<div class="small quiet">${esc(q.hint)}</div>` : ''}
      ${q.options.length ? `<div class="row small" style="flex-wrap:wrap;gap:6px">${q.options.map(o => `<button class="${q.answer === o ? 'on' : ''}" data-qopt="${esc(o)}">${esc(o)}</button>`).join('')}</div>` : ''}
      <textarea data-qans="${esc(q.id)}" placeholder="${q.options.length ? 'oder in eigenen Worten …' : 'Deine Antwort …'}">${q.options.includes(q.answer) ? '' : esc(q.answer || '')}</textarea>
      ${q.answer ? `<div class="small ok-t">beantwortet${q.answered ? ' ' + new Date(q.answered * 1000).toLocaleString('de-CH') : ''}</div>` : ''}</div>`).join('')}</section>`;
}
async function rmAnswer(id, text) {
  try { RM = await post('/api/roadmap/answer', { id, text }); RMQ = RM.open_questions || 0; rmBadge(); renderPipe(); toast(text ? 'Antwort gespeichert' : 'Antwort entfernt'); } catch (e) { toast(e.message); }
}
function renderRoadmap() {
  const lane = k => {
    const rows = RM.lanes[k], open = rows.filter(r => r.status !== 'done' && !r.later), later = rows.filter(r => r.later && r.status !== 'done'), done = rows.filter(r => r.status === 'done');
    return `<section class="pcard rmlane"><div class="row"><h2>${esc(RM.labels[k])}</h2><span class="quiet small">${open.length} offen</span></div>
      <ol class="rmlist" data-lane="${k}">${open.map((r, i) => rmRow(r, i, k)).join('')}</ol>
      ${later.length ? `<div class="small quiet rmsub">Später</div><ol class="rmlist" data-lane="${k}">${later.map((r, i) => rmRow(r, i, k)).join('')}</ol>` : ''}
      <form class="rmadd row" data-lane="${k}"><input name="t" placeholder="Eigener Punkt: was soll kommen?" maxlength="160"><button>Hinzufügen</button></form>
      ${done.length ? `<details class="small"><summary class="quiet">${done.length} erledigt</summary><ol class="rmlist">${done.map((r, i) => rmRow(r, i, k)).join('')}</ol></details>` : ''}</section>`;
  };
  const fb = RM.feedback || {};
  return `<div class="phead"><h1>Roadmap</h1><span class="sp"></span><span class="small quiet">Ziehen oder ↑↓ sortiert. Die Pipeline baut sonntags das oberste offene Feature, dienstags das oberste Refactoring. Dein Stand geht mit dem Wochenbericht mit${fb.enabled ? ` (${esc(fb.weekday_l)} ${fb.hour} Uhr)` : ', sobald du ihn einrichtest'}.</span></div>
    <div class="small quiet" style="margin:-6px 0 10px">Stand ${RM.source === 'github' ? 'von GitHub' : 'aus deiner Version'}${RM.fetched ? ', geholt ' + new Date(RM.fetched * 1000).toLocaleTimeString('de-CH', { hour: '2-digit', minute: '2-digit' }) : ''} · <button class="linklike" id="rmRefresh">neu holen</button></div>
    ${rmQuestions()}
    <div class="rmgrid">${lane('feature')}${lane('refactoring')}</div>`;
}
function renderReport() {
  const f = (RM && RM.feedback) || {};
  const days = ['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag'];
  const inc = f.include || {};
  return `<div class="phead"><h1>Wochenbericht</h1><span class="sp"></span>${f.last ? `<span class="small quiet">zuletzt gesendet ${new Date(f.last * 1000).toLocaleString('de-CH')}</span>` : ''}</div>
    <section class="pcard"><div class="small">Einmal je Woche legt tinyops einen Bericht als Commit auf <code>bericht/${esc(f.now || '<jahr>-<kw>')}</code> in dein <b>privates</b> Repo: deine Roadmap-Reihenfolge mit Notizen, die Prüfliste, Warnungen und Fehler aus dem Log, Nutzung und deine Wünsche. Daraus baut die Pipeline (docs/PIPELINE.md) sonntags das nächste Feature und dienstags das nächste Refactoring. Ein öffentliches Repo lehnt tinyops ab. Nur hierhin pusht tinyops selbst (Entscheid E19).</div>
      <div class="fbform">
        <label class="row small"><input type="checkbox" id="fbOn" ${f.enabled ? 'checked' : ''}> jede Woche senden</label>
        <label>Privates Repo <input id="fbRepo" value="${esc(f.repo || '')}" placeholder="AdBuch/tinyops-feedback" spellcheck="false"></label>
        <label>Wann <span class="row"><select id="fbDay">${days.map((d, i) => `<option value="${i}" ${i === (f.weekday ?? 4) ? 'selected' : ''}>${d}</option>`).join('')}</select>
          <select id="fbHour">${Array.from({ length: 24 }, (_, h) => `<option value="${h}" ${h === (f.hour ?? 18) ? 'selected' : ''}>${h}:00</option>`).join('')}</select></span></label>
        <label>Token ${f.token ? '<span class="chip ok-c">gespeichert</span>' : '<span class="chip warn-c">fehlt</span>'} <input id="fbTok" type="password" autocomplete="off" placeholder="${f.token ? 'neu eintragen, sonst leer lassen' : 'GitHub, fein eingeschränkt: nur dieses Repo, Contents: Read and write'}"></label>
        <fieldset class="small"><legend>Was mitgeht</legend>${[['roadmap', 'Roadmap'], ['qa', 'Prüfliste'], ['errors', 'Log-Fehler'], ['usage', 'Nutzung und Wünsche']].map(([k, l]) => `<label class="row"><input type="checkbox" data-fbinc="${k}" ${inc[k] !== false ? 'checked' : ''}> ${l}</label>`).join('')}</fieldset>
      </div>
      <div class="row" style="margin-top:10px"><button class="primary" id="fbSave">Speichern</button><button id="fbPrev">Vorschau</button><button id="fbSend" ${f.repo && f.token ? '' : 'disabled'}>Jetzt senden (${esc(f.now || '')})</button>
        <span class="quiet small">${f.sent_now ? 'diese Woche gesendet' : f.enabled ? `nächster: ${esc(f.weekday_l)} ${f.hour}:00` : 'aus'}${f.git ? '' : ' · git fehlt'}</span></div>
    </section>
    ${FBP ? `<section class="pcard"><div class="row"><h2 style="margin:0;font-size:16px">Vorschau ${esc(FBP.week)}</h2><span class="sp"></span><button class="quiet-btn" id="fbCopy">${ic('copy')} Kopieren</button></div><div class="md fbprev">${mdHtml(FBP.markdown)}</div></section>` : ''}`;
}
function renderPipe() {
  if (!RM) { $('viewQa').innerHTML = qaNav() + '<div class="quiet">Lade …</div>'; return loadRm(); }
  const focus = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.rmnote : null;
  $('viewQa').innerHTML = qaNav() + (QTAB === 'roadmap' ? renderRoadmap() : renderReport());
  if (focus) { const t = $('viewQa').querySelector(`[data-rmnote="${CSS.escape(focus)}"]`); if (t) { t.focus(); t.selectionStart = t.value.length; } }
}
function rmFind(id) { for (const k of Object.keys(RM.lanes)) { const i = RM.lanes[k].findIndex(r => r.id === id); if (i >= 0) return [k, i]; } return [null, -1]; }
document.addEventListener('click', async ev => {
  const g = ev.target.closest && ev.target.closest('[data-gorm]');
  if (g) { QTAB = 'roadmap'; LS.set('qtab', QTAB); RM = null; return setView('qa'); }
  // 2026.52.4 Feinschliff: Klick auf die Frage (nicht auf eine Option) setzt den Cursor ins Antwortfeld, statt ins Leere zu gehen
  const qc = ev.target.closest && ev.target.closest('#viewQa .rmq1');
  if (qc && !ev.target.closest('button,textarea,a,input,select')) { const ta = qc.querySelector('textarea[data-qans]'); if (ta) ta.focus(); return; }
  const t = ev.target.closest && ev.target.closest('[data-qtab],[data-rmmove],[data-rmlater],[data-rmnoteb],[data-rmdel],[data-qopt],#rmRefresh,#fbSave,#fbPrev,#fbSend,#fbCopy');
  if (!t || !t.closest('#viewQa')) return;
  if (t.dataset.qopt) return rmAnswer(t.closest('[data-qid]').dataset.qid, t.dataset.qopt);
  if (t.id === 'rmRefresh') return busy(t, '…', async () => { try { RM = await api('GET', '/api/roadmap?refresh=1'); RMQ = RM.open_questions || 0; rmBadge(); renderPipe(); } catch (e) { toast(e.message); } });
  if (t.dataset.qtab) { QTAB = t.dataset.qtab; LS.set('qtab', QTAB); return QTAB === 'list' ? (QA ? renderQa() : loadQa()) : (RM = null, renderPipe()); }
  const row = t.closest('[data-rmid]');
  if (row) {
    const [lane, i] = rmFind(row.dataset.rmid), rows = RM.lanes[lane], r = rows[i];
    if (t.dataset.rmmove) { const j = i + +t.dataset.rmmove; if (j < 0 || j >= rows.length || rows[j].status === 'done') return; rows.splice(i, 1); rows.splice(j, 0, r); return rmSave(); }
    if (t.dataset.rmlater) { r.later = !r.later; return rmSave(); }
    if (t.dataset.rmnoteb) { RM.editing = r.id; renderPipe(); const ta = $('viewQa').querySelector(`[data-rmnote="${CSS.escape(r.id)}"]`); if (ta) ta.focus(); return; }
    if (t.dataset.rmdel) { rows.splice(i, 1); return rmSave(); }
  }
  const fbBody = () => ({ enabled: $('fbOn').checked, repo: $('fbRepo').value.trim(), weekday: +$('fbDay').value, hour: +$('fbHour').value, token: $('fbTok').value.trim(),
    include: Object.fromEntries([...document.querySelectorAll('[data-fbinc]')].map(x => [x.dataset.fbinc, x.checked])) });
  if (t.id === 'fbSave') return busy(t, 'Speichere …', async () => { try { RM.feedback = await post('/api/settings/feedback', fbBody()); toast('Wochenbericht gespeichert'); renderPipe(); } catch (e) { toast(e.message); } });
  if (t.id === 'fbPrev') return busy(t, 'Baue …', async () => { try { FBP = await api('GET', '/api/feedback/preview'); renderPipe(); } catch (e) { toast(e.message); } });
  if (t.id === 'fbCopy') return FBP && copyText(FBP.markdown, 'Wochenbericht');
  if (t.id === 'fbSend') {
    if (!confirm(`Wochenbericht ${RM.feedback.now} jetzt in ${RM.feedback.repo} hochladen?`)) return;
    return busy(t, 'Sende …', async () => { try { const r = await post('/api/feedback/send', {}); toast(`Gesendet: ${r.branch}`); RM = null; renderPipe(); } catch (e) { toast(e.message); } });
  }
});
document.addEventListener('change', ev => {
  const t = ev.target;
  if (t.dataset && t.dataset.qans) return rmAnswer(t.dataset.qans, t.value.trim());
  if (t.dataset && t.dataset.rmnote && RM) { const [lane, i] = rmFind(t.dataset.rmnote); RM.lanes[lane][i].note = t.value.trim(); RM.editing = null; rmSave(); }
});
document.addEventListener('submit', ev => {
  const f = ev.target.closest && ev.target.closest('.rmadd');
  if (!f) return;
  ev.preventDefault();
  const title = f.t.value.trim();
  if (!title) return;
  RM.lanes[f.dataset.lane].unshift({ id: 'w-' + Date.now(), lane: f.dataset.lane, title, wish: true, status: 'open', note: '', later: false });
  rmSave();
});
// Drag & Drop innerhalb einer Lane (zwischen den Lanes nicht: ein Feature wird kein Refactoring)
document.addEventListener('dragstart', ev => { const r = ev.target.closest && ev.target.closest('.rmrow'); if (!r) return; RMDRAG = r.dataset.rmid; r.classList.add('drag'); ev.dataTransfer.effectAllowed = 'move'; ev.dataTransfer.setData('text/plain', RMDRAG); });
document.addEventListener('dragend', ev => { document.querySelectorAll('.rmrow.drag,.rmrow.over').forEach(x => x.classList.remove('drag', 'over')); RMDRAG = null; });
document.addEventListener('dragover', ev => {
  const r = ev.target.closest && ev.target.closest('.rmrow');
  if (!r || !RMDRAG || r.dataset.lane !== rmFind(RMDRAG)[0] || r.classList.contains('done')) return;
  ev.preventDefault();
  document.querySelectorAll('.rmrow.over').forEach(x => x !== r && x.classList.remove('over'));
  r.classList.add('over');
});
document.addEventListener('drop', ev => {
  const r = ev.target.closest && ev.target.closest('.rmrow');
  if (!r || !RMDRAG) return;
  ev.preventDefault();
  const [lane, i] = rmFind(RMDRAG), [lane2, j] = rmFind(r.dataset.rmid);
  if (lane !== lane2 || i === j) return;
  const rows = RM.lanes[lane], [it] = rows.splice(i, 1);
  it.later = rows[j > i ? j - 1 : j] ? rows[j > i ? j - 1 : j].later : it.later;     // in den Bereich «später» gezogen: dann später
  rows.splice(j, 0, it);
  rmSave();
});
setTimeout(rmPoll, 4000);                                  // Fragen der Pipeline: beim Start und alle 30 Minuten
setInterval(rmPoll, 30 * 60 * 1000);
