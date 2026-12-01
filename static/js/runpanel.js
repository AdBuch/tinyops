// 0.47: Agentenpanel neu (Wunsch vom 25.11.: «sehr kompliziert und unübersichtlich, klare Trennung Chat / Akzeptanzkriterien / Review-Kommentare»).
// Oben der Kasten «Jetzt» mit dem, was jetzt zu tun ist (Rückfrage, Freigabe, oder: läuft). Darunter Reiter: Gespräch, Kriterien,
// Review-Punkte, Änderungen, Log. Alle Reiter stehen im DOM (nur einer sichtbar), damit Entwürfe und Haken beim Neuzeichnen bleiben.
const RUNTAB = {};                     // Lauf → gewählter Reiter
const RUNPICK = {};                    // Lauf → Index der abgewählten Review-Punkte
const RT_L = { talk: 'Gespräch', crit: 'Kriterien', find: 'Review-Punkte', chg: 'Änderungen', log: 'Log' };

// Review-Punkte eines Laufs: beim Review die eigenen, beim Entwickeln die der Reviews am selben Ticket (jüngster zuerst)
function runFindings(r) {
  if ((r.phase || 'develop') === 'review') return [{ run: r, items: r.findings || [] }];
  return AG().runs.filter(x => x.ticket === r.ticket && x.phase === 'review' && (x.findings || []).length && x.id !== r.id)
    .sort((a, b) => b.id - a.id).map(x => ({ run: x, items: x.findings }));
}
function runDefaultTab(r) {
  if (r.question) return 'talk';
  if (r.active) return 'log';
  if (r.phase === 'review' && (r.findings || []).length) return 'find';
  if ((r.criteria || []).length && r.phase !== 'plan') return 'crit';
  return r.review_brief || r.result ? 'chg' : 'talk';
}
function runTabsHtml(r, panes) {
  const cur = RUNTAB[r.id] && panes[RUNTAB[r.id]] !== undefined ? RUNTAB[r.id] : runDefaultTab(r);
  RUNTAB[r.id] = cur;
  const crit = r.criteria || [], fs = runFindings(r).reduce((n, g) => n + g.items.length, 0);
  const badge = { talk: (r.thread || []).filter(m => m.who === 'du').length || '', crit: crit.length ? `${(r.ak || {}).ok || 0}/${crit.length}` : '',
    find: fs || '', chg: r.result ? (r.result.commits || []).length || '' : '', log: r.active ? '●' : '' };
  const tabs = Object.keys(RT_L).filter(k => panes[k] !== undefined).map(k => `<button type="button" role="tab" class="rtab ${k === cur ? 'on' : ''}" data-rtab="${k}" aria-selected="${k === cur}">
    ${RT_L[k]}${badge[k] !== '' ? ` <span class="rbadge ${k === 'log' && r.active ? 'live' : ''}">${badge[k]}</span>` : ''}</button>`).join('');
  return `<div class="rtabs" role="tablist" aria-label="Lauf ${r.id}">${tabs}</div>` +
    Object.entries(panes).map(([k, html]) => `<div class="rpane" data-rpane="${k}" role="tabpanel" ${k === cur ? '' : 'hidden'}>${html || '<div class="small quiet">Noch nichts.</div>'}</div>`).join('');
}
function runNowHtml(r, logText) {
  if (r.question) return `<div class="rnow">${agQuestionHtml(r)}</div>`;
  if (r.status === 'zugewiesen') return '<div class="rnow"><div class="small">Zugewiesen, noch nicht gestartet.</div></div>';
  if (r.active) {
    const last = String(logText || '').trim().split('\n').filter(l => l.trim()).pop() || '';
    return `<div class="rnow live"><div class="row" style="gap:8px;align-items:center"><span class="agspin"></span><b>${esc(r.agent_name)} arbeitet</b>
      <span class="quiet small">seit ${fmtSecs(r.secs || 0)}</span><span class="sp"></span><button class="quiet-btn" data-rtab="log">Log ansehen</button></div>
      ${last ? `<div class="rlast small"><code>${esc(last.slice(0, 220))}</code></div>` : ''}</div>`;
  }
  return `<div class="rnow">${agGateHtml(r)}</div>`;
}
function runFindHtml(r) {
  const groups = runFindings(r);
  if (!groups.length || !groups.some(g => g.items.length)) {
    return `<div class="small quiet">${r.phase === 'review' ? 'Keine Befunde mit Datei und Zeile. Der Befund steht unter «Änderungen» im Bericht.' : 'Noch kein Review mit Befunden zu diesem Ticket.'}</div>`;
  }
  const off = RUNPICK[r.id] || new Set();
  const own = (r.phase || 'develop') === 'review';
  const canBack = own && !r.active && r.status !== 'zugewiesen' && r.gate !== 'back';
  return groups.map(g => `<div class="rfind"><div class="small quiet">${g.run.id === r.id ? 'Befunde dieses Reviews' : `Aus dem Review von ${esc(g.run.agent_name)} <button type="button" class="linkish" data-arun="${g.run.id}">Lauf ${g.run.id}</button>${g.run.gate === 'back' ? ' · ging zurück ans Entwickeln' : ''}`}</div>
    <ul class="rvf">${g.items.map((f, i) => `<li class="${canBack && g.run.id === r.id && off.has(i) ? 'off' : ''}">
      ${canBack && g.run.id === r.id ? `<input type="checkbox" data-rpick="${i}" ${off.has(i) ? '' : 'checked'} aria-label="Diesen Punkt jetzt umsetzen lassen">` : ''}
      <div><div class="rvh"><span class="chip ${SEV_CHIP[f.severity] || ''}">${esc(f.severity)}</span><code>${esc(f.path)}${f.line ? ':' + f.line : ''}</code></div><div class="rvt">${esc(f.text)}</div></div></li>`).join('')}</ul></div>`).join('')
    + (canBack ? `<div class="tcfoot"><button class="primary" id="agPickBack" ${r.next_run ? 'disabled' : ''}>↺ Angehakte zurück ans Entwickeln</button>
      <span class="small quiet">Nur die angehakten gehen jetzt an den Entwickler; die anderen stehen als «nicht in dieser Runde» dabei.</span></div>` : '');
}
// Log lesbar: Werkzeugaufrufe, Ergebnisse, Fehler markiert; lange Ausgaben zugeklappt (ausser am Ende, wo es gerade läuft)
function fmtLog(text) {
  const lines = String(text || '').split('\n');
  const cls = l => /^\s*●/.test(l) ? 'lm' : /^\s*▸/.test(l) ? 'lt' : /^\s*✗/.test(l) || /\b(error|exception|traceback|failed|fehlgeschlagen)\b/i.test(l) ? 'lb'
    : /^\s*→/.test(l) ? 'lo' : /^\s*\$ /.test(l) ? 'lt' : '';
  const out = []; let grp = [];
  const flush = last => {
    if (!grp.length) return;
    if (grp.length >= 6 && !last) out.push(`<details class="lgrp"><summary>${grp.length} Zeilen Ausgabe</summary>${grp.join('')}</details>`);
    else out.push(...grp);
    grp = [];
  };
  lines.forEach(l => {
    const c = cls(l), h = `<div class="ll ${c}">${esc(l) || '&nbsp;'}</div>`;
    if (c === 'lo' || (c === '' && grp.length && !l.trim().length)) grp.push(h); else { flush(false); out.push(h); }
  });
  flush(true);
  return out.join('');
}
function runLogHtml(r, text) {
  return `<div class="row small" style="margin-bottom:6px;gap:8px"><input type="search" id="agLogQ" placeholder="Im Log suchen" aria-label="Im Log suchen" autocomplete="off">
      <span class="quiet">${r.active ? 'läuft, aktualisiert sich' : 'letzte 120 Zeilen'}</span><span class="sp"></span>
      ${r.attach ? '<button id="agAttach" title="Im Terminal einfügen, um live mitzulesen und einzugreifen">Befehl zum Mitlesen kopieren</button>' : ''}</div>
    <div class="log fmt" id="agLog" data-raw="${esc(String(text || '').length)}">${fmtLog(text)}</div>
    <details style="margin-top:6px"><summary class="quiet small">Gesendeter Prompt</summary>${promptBoxHtml('agSent', 'So ging er an den Agenten', r.prompt_text || '(nur beim Start gesendet)', false)}</details>`;
}
function logFilter() {
  const q = ($('agLogQ') || {}).value || '', lg = $('agLog'); if (!lg) return;
  const ql = q.trim().toLowerCase();
  lg.querySelectorAll('.ll').forEach(x => { x.hidden = !!ql && !x.textContent.toLowerCase().includes(ql); });
  lg.querySelectorAll('details.lgrp').forEach(d => { if (ql) d.open = !!d.querySelector('.ll:not([hidden])'); });
}
document.addEventListener('input', ev => { if (ev.target && ev.target.id === 'agLogQ') logFilter(); });
document.addEventListener('click', ev => {
  const t = ev.target.closest && ev.target.closest('#agBody [data-rtab]');
  if (!t) return;
  const box = $('agBody'), k = t.dataset.rtab, id = +(box.dataset.run || 0);
  if (id) RUNTAB[id] = k;
  box.querySelectorAll('.rtab').forEach(b => { b.classList.toggle('on', b.dataset.rtab === k); b.setAttribute('aria-selected', b.dataset.rtab === k); });
  box.querySelectorAll('.rpane').forEach(p => { p.hidden = p.dataset.rpane !== k; });
  if (k === 'log') { const lg = $('agLog'); if (lg) lg.scrollTop = lg.scrollHeight; }
});
document.addEventListener('change', ev => {
  const c = ev.target.closest && ev.target.closest('#agBody [data-rpick]');
  if (!c) return;
  const id = +($('agBody').dataset.run || 0), i = +c.dataset.rpick;
  const s = RUNPICK[id] || (RUNPICK[id] = new Set());
  if (c.checked) s.delete(i); else s.add(i);
  c.closest('li').classList.toggle('off', !c.checked);
});

// 0.47: Vorlagen der Phasen direkt (Wunsch: «klarer Zugriff direkt auf alle 4 default prompts»). Deine Fassung gilt für alle Tickets;
// was du im Auftrag für ein Ticket änderst, gilt nur dort. Platzhalter wie {key}, {title}, {brief} füllt tinyops beim Aufbau.
let TPL = null, TPLCUR = null, AG_REDRAW = null;
async function openTplDlg(id) {
  $('tplDlg').showModal();
  try { TPL = (await api('GET', '/api/prompts/templates')).templates; } catch (e) { TPL = []; toast(e.message); }
  TPLCUR = id && TPL.find(t => t.id === id) ? id : (TPL[0] || {}).id;
  tplDraw();
}
function tplDraw() {
  const t = TPL.find(x => x.id === TPLCUR); if (!t) { $('tplDlgBody').innerHTML = '<div class="empty">Keine Vorlagen.</div>'; return; }
  $('tplDlgBody').innerHTML = `<h2 style="margin:0 0 4px">Vorlagen der Agenten</h2>
    <div class="small quiet">Daraus baut tinyops den Auftrag je Phase. Deine Fassung gilt für alle Tickets; im Auftragsdialog änderst du den Text nur für ein Ticket.</div>
    <div class="rtabs" role="tablist">${TPL.map(x => `<button type="button" class="rtab ${x.id === TPLCUR ? 'on' : ''}" data-tpl="${esc(x.id)}">${esc(x.label)}${x.custom ? ' <span class="rbadge" title="Deine Fassung">eigene</span>' : ''}</button>`).join('')}</div>
    ${t.missing.length ? `<div class="banner warn small">In deiner Fassung fehlen Platzhalter der mitgelieferten: ${t.missing.map(m => `<code>{${esc(m)}}</code>`).join(', ')}. Was sie einsetzen (z. B. Ticket und Kriterien), bekommt der Agent dann nicht.</div>` : ''}
    <textarea id="tplText" class="full" rows="22" spellcheck="false" aria-label="Vorlage ${esc(t.label)}">${esc(t.text)}</textarea>
    <div class="row" style="margin-top:8px;gap:8px;flex-wrap:wrap"><button class="primary" id="tplSave">Für alle Tickets speichern</button>
      ${t.custom ? '<button id="tplReset" title="Deine Fassung löschen, wieder die mitgelieferte nehmen">Auf Standard zurücksetzen</button>' : ''}
      <span class="small quiet">Platzhalter: ${[...new Set((t.default.match(/\{\w+\}/g) || []))].map(m => `<code>${esc(m)}</code>`).join(' ')}</span>
      <span class="sp"></span><button data-tplclose="1">Schliessen</button></div>`;
}
async function tplSave(reset) {
  const t = TPL.find(x => x.id === TPLCUR);
  if (reset && !confirm(`Deine Fassung «${t.label}» löschen und wieder die mitgelieferte nehmen?`)) return;
  try {
    const x = await post('/api/prompts/template', reset ? { name: t.name, reset: true } : { name: t.name, text: $('tplText').value });
    Object.assign(t, x); tplDraw();
    toast(reset ? 'Wieder die mitgelieferte Vorlage' : `Vorlage «${t.label}» gespeichert, gilt ab dem nächsten Auftrag`);
    if (AG_REDRAW && $('agDlg').open) AG_REDRAW();
  } catch (e) { toast(e.message); }
}
document.addEventListener('click', ev => {
  const t = ev.target; if (!t.closest) return;
  const open = t.closest('[data-tplopen]'); if (open) { openTplDlg(open.dataset.tplopen); return; }
  if (!t.closest('#tplDlg')) return;
  const tab = t.closest('[data-tpl]');
  if (tab) { const cur = TPL.find(x => x.id === TPLCUR); if (cur && $('tplText').value !== cur.text && !confirm('Deine Änderung an dieser Vorlage ist nicht gespeichert. Trotzdem wechseln?')) return; TPLCUR = tab.dataset.tpl; tplDraw(); return; }
  if (t.closest('#tplSave')) tplSave(false);
  else if (t.closest('#tplReset')) tplSave(true);
  else if (t.closest('[data-tplclose]')) $('tplDlg').close();
});
