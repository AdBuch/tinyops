// 0.48: Befehlsleiste (Ctrl+K, auf dem Mac Cmd+K): jede Aufgabe, jeder Lauf, jede Ansicht und die Aktionen der Aufgabe in der Mitte
// per Tastatur. Tippen filtert, Pfeile wählen, Enter führt aus. Ausgeführt wird über dieselben Knöpfe wie mit der Maus.
let CMD = { all: [], shown: [], sel: 0 };
// Einen Knopf der Oberfläche auslösen, ohne dass er sichtbar sein muss (dieselben Wege wie ein Klick)
function cmdClick(attrs) {
  const b = document.createElement('button');
  Object.entries(attrs).forEach(([k, v]) => b.setAttribute(k, v));
  b.hidden = true; document.body.appendChild(b); b.click(); b.remove();
}
function cmdItems() {
  const out = [], add = (label, hint, fn, kw) => out.push({ label, hint, fn, kw: ((kw || '') + ' ' + label + ' ' + hint).toLowerCase() });
  const g = state && state.flow ? focusGroups() : { hero: null }, h = g.hero;
  if (h) {
    const k = eKey(h), n = h.d.next, items = h.t === 'card' ? h.c.items || [] : h.t === 'review' ? [h.r] : [];
    if (n.kind !== 'done') add(n.label, `${k}: nächster Schritt (a)`, () => { const el = $('fHero').querySelector('[data-fgo]'); doNext(h, el || $('fHero')); }, 'weiter next');
    add('Details öffnen', `${k} (Enter)`, () => openFx(h.id), 'detail panel');
    const br = items.find(x => x.branch); if (br) add('Branch kopieren', `${k}: ${br.branch}`, () => copyText(br.branch, 'Branch kopiert'), 'git');
    const mr = items.find(x => x.iid && x.ide); if (mr) add('In IntelliJ öffnen', `${k}: ${mrNo(mr)}`, () => cmdClick({ 'data-ide': JSON.stringify({ host: mr.host || 'gitlab', project_id: mr.project_id, iid: mr.iid }) }), 'ide idea');
    if (h.t === 'card' && h.c.key && typeof openUniDlg === 'function') add('Universum anlegen', `${k}: Branches, Run-Configs, Umsysteme`, () => openUniDlg(mr ? { kind: 'mr', host: mr.host || 'gitlab', project_id: mr.project_id, iid: mr.iid, key: h.c.key } : { kind: 'key', key: h.c.key }), 'universum universe intellij runconfig');
    if (typeof rvOk === 'function' && rvOk(h)) add(h.t === 'card' ? 'Co-Review mit Agent' : 'Review mit Agent', k, () => cmdClick({ 'data-rvfx': h.id }), 'review agent');
    if (h.t !== 'review') add(state.flow.pinned === h.id ? 'Fokus lösen (Zeit stoppen)' : 'Zeit starten (anheften)', k, () => cmdClick({ 'data-fpin': state.flow.pinned === h.id ? '' : h.id }), 'zeit time pin');
    if (state.focus && h.t !== 'review') add('Fokus-Sitzung starten', k, () => cmdClick({ 'data-fsess': h.id }), 'session timer');
    if (h.t === 'card' && AG().enabled) AG().agents.forEach(a => add(`Agent ${a.name} zuweisen`, k, () => openAgentDlg({ ticket: h.c.key || h.c.id, agent: a.id, pid: (h.c.items || [])[0] && h.c.items[0].project_id }), 'agent zuweisen assign'));
  }
  focusEntries().forEach(e => add(eTitle(e), `${eKey(e)} · in die Mitte holen`, () => { setView('focus'); setPick(e.id); renderFocus(); }, 'aufgabe ' + eOrig(e) + ' ' + eKey(e)));
  AG().runs.slice(0, 40).forEach(r => add(`Lauf ${r.id}: ${r.agent_name}, ${r.phase_label || ''}`, `${r.ticket} · ${r.status}`, () => openRunDlg(r.id), 'agent lauf run'));
  [['focus', 'Fokus'], ['reviews', 'Reviews'], ['board', 'Board'], ['ws', 'Workspaces'], ['overview', 'Listen'], ['time', 'Zeit'], ['qa', 'Prüfen'], ['settings', 'Einstellungen']]
    .forEach(([v, l]) => add(`Zu «${l}»`, 'Ansicht', () => setView(v), 'ansicht view gehe'));
  add('Neue Aufgabe festhalten', 'n', () => { setView('focus'); setTimeout(() => $('fAdd').focus(), 0); }, 'aufgabe neu task');
  if (F().ideas) add('Idee festhalten', 'i', () => openIdeaDrop(), 'idee');
  if (typeof voiceOn === 'function' && voiceOn()) add('Sprachbefehl', 'v', () => vcOpen(), 'voice sprache mikrofon');
  if (AG().enabled) add('Vorlagen der Agenten', 'Prompts je Phase', () => openTplDlg('develop'), 'prompt vorlage template');
  add('Worktrees aufräumen', 'Workspaces', () => openWtDlg(), 'worktree cleanup');
  if (typeof openUniVarDlg === 'function') add('Universen: Varianten und Vorwahl der Branches', 'Workspaces', () => openUniVarDlg(), 'universum universe compose testen branch');
  if (typeof openUniDlg === 'function') add('Neues Universum', 'Workspaces', () => openUniDlg({}), 'universum universe intellij runconfig testen');
  if (typeof themeSet === 'function') THEMES.forEach(([k, l]) => add(`Darstellung: ${l}`, k === themeGet() ? 'aktiv' : 'Design', () => themeSet(k), 'design theme dunkel hell dark light bahnhof farbe'));
  add('GitLab, Jira und Sonar abgleichen', 'Neu laden', () => $('refresh').click(), 'refresh sync reload');
  add('Nutzungsbericht und Prüfliste', 'Prüfen', () => setView('qa'), 'bericht report qa');
  return out;
}
function cmdFilter() {
  const q = ($('cmdQ').value || '').trim().toLowerCase().split(/\s+/).filter(Boolean);
  const hit = it => q.every(w => it.kw.includes(w));
  const rank = it => (q.length && it.label.toLowerCase().startsWith(q[0]) ? 0 : 1);
  CMD.shown = CMD.all.filter(hit).sort((a, b) => rank(a) - rank(b)).slice(0, 14);
  CMD.sel = Math.min(CMD.sel, Math.max(0, CMD.shown.length - 1));
  $('cmdList').innerHTML = CMD.shown.length ? CMD.shown.map((it, i) => `<li role="option" id="cmd-${i}" class="${i === CMD.sel ? 'on' : ''}" aria-selected="${i === CMD.sel}" data-cmdi="${i}">
    <span>${esc(it.label)}</span><small>${esc(it.hint)}</small></li>`).join('') : '<li class="none">Nichts gefunden. Anders schreiben, z. B. ein Ticket-Key oder «Review».</li>';
  $('cmdQ').setAttribute('aria-activedescendant', CMD.shown.length ? 'cmd-' + CMD.sel : '');
}
function cmdOpen() {
  if (!state) return;
  CMD = { all: cmdItems(), shown: [], sel: 0 };
  const d = $('cmdDlg'); if (!d.open) d.showModal();
  $('cmdQ').value = ''; cmdFilter(); $('cmdQ').focus();
  if (typeof uxPanel === 'function') uxPanel('cmd', true);
}
function cmdRun(i) {
  const it = CMD.shown[i]; if (!it) return;
  $('cmdDlg').close();
  if (typeof uxPush === 'function') uxPush({ k: 'click', t: 'Befehl «' + it.label.replace(/\d+/g, '#').slice(0, 40) + '»', c: 'cmd' });
  try { it.fn(); } catch (e) { toast(e.message); }
}
document.addEventListener('keydown', ev => {
  if ((ev.ctrlKey || ev.metaKey) && !ev.altKey && (ev.key === 'k' || ev.key === 'K')) { ev.preventDefault(); if ($('cmdDlg').open) $('cmdDlg').close(); else cmdOpen(); return; }
  if (ev.target && ev.target.id === 'cmdQ') {
    if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') { ev.preventDefault(); CMD.sel = Math.max(0, Math.min(CMD.shown.length - 1, CMD.sel + (ev.key === 'ArrowDown' ? 1 : -1))); cmdFilter(); const li = $('cmd-' + CMD.sel); li && li.scrollIntoView({ block: 'nearest' }); }
    else if (ev.key === 'Enter') { ev.preventDefault(); cmdRun(CMD.sel); }
  }
});
document.addEventListener('input', ev => { if (ev.target && ev.target.id === 'cmdQ') { CMD.sel = 0; cmdFilter(); } });
document.addEventListener('click', ev => {
  const t = ev.target; if (!t.closest) return;
  if (t.closest('[data-cmd]')) { cmdOpen(); return; }
  const li = t.closest('#cmdList [data-cmdi]'); if (li) cmdRun(+li.dataset.cmdi);
});
$('cmdDlg').addEventListener('close', () => { if (typeof uxPanel === 'function') uxPanel('cmd', false); });
