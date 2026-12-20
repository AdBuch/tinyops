// 0.49: Universen. Ein Ticket-Stand mit seinen Anwendungen und Umsystemen, in IntelliJ unter einem Namen (universe.py).
// «Universum» neben «In IntelliJ öffnen» legt eines an; Workspaces und die Seitenleiste zeigen, was offen ist.
let UNI = null, UNI_T = 0, UNIV = null;
const UNI_ST = { startet: 'Umsysteme starten …', stoppt: 'Umsysteme stoppen …', 'läuft': 'Umsysteme laufen', gestoppt: 'Umsysteme gestoppt', fehler: 'Umsysteme: Fehler' };
async function uniLoad(full) {
  try { UNI = await api('GET', '/api/universes' + (full ? '?full=1' : '')); UNI_T = Date.now(); } catch (e) { return; }
  if ($('uniBox')) $('uniBox').innerHTML = uniHtml();
  if (typeof renderRail === 'function' && $('fRailCards')) renderRail();
  if (view === 'focus' && typeof renderFocus === 'function' && state && state.flow) renderFocus();     // 2026.50.2: Knöpfe «In IntelliJ öffnen»
  if ((UNI.items || []).some(u => u.job === 'startet' || u.job === 'stoppt')) setTimeout(() => uniLoad(), 2500);
}
// 2026.50.2: «In IntelliJ öffnen» einer Aufgabe öffnet ihr Universum, wenn es eines gibt (Rückmeldung vom 09.12.: «genau das, was der
// IntelliJ-Knopf machen sollte»); sonst wie bisher den Commit des MR.
function uniOf(key) { return key && UNI ? (UNI.items || []).find(u => u.key === key && u.exists !== false) || null : null; }
function uniIdeBtns(u, cls, tool) {
  const lab = (t, sm) => tool ? `<span>${t}</span><small>${esc(sm)}</small>` : `<span>${t}</span>`;
  return `<button type="button" class="${cls || ''}" data-uopen="${esc(u.name)}" title="Universum ${esc(u.name)} in IntelliJ: alle geladenen Repos, nur seine Run-Configs, eigene Ports">${ic('ide')}${lab('In IntelliJ öffnen', 'Universum ' + u.name)}</button>`
    + `<button type="button" class="${cls || ''}" data-uedit="${esc(u.name)}" title="Repos dazunehmen, Branches oder Run-Configs ändern">${ic('planet')}${lab('Universum bearbeiten', u.name)}</button>`;
}
const uniSlug = s => String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 30);
function uniState(u) {
  if (u.job) return UNI_ST[u.job] || u.job;
  if (!u.compose) return 'ohne Umsysteme';
  return u.up ? 'Umsysteme laufen (zuletzt)' : 'Umsysteme aus';
}
// 2026.51.11: Repos aus einem Lauf ziehen nach jedem fertigen Entwickeln-Lauf der Aufgabe nach (unifollow.py)
function uniFollow(u) {
  const f = u.follow || [];
  if (!f.length) return '';
  const at = ts => ts ? new Date(ts * 1000).toLocaleTimeString('de-CH', { hour: '2-digit', minute: '2-digit' }) : '';
  return f.map(x => {
    if (x.state === 'nachgezogen' || x.state === 'aktuell')
      return `<div class="small quiet" title="Zieht nach jedem fertigen Entwickeln-Lauf dieser Aufgabe nach">${ic('branch')} ${esc(x.repo)}: Lauf ${x.run} <code data-copy="${esc(x.sha)}" title="${esc(x.sha)}">${esc(String(x.sha || "").slice(0, 8))}</code> ${x.state === 'aktuell' ? 'war schon aktuell' : 'nachgezogen'} ${esc(at(x.ts))}</div>`;
    const why = x.why ? ': ' + esc(x.why) : '';
    if (x.state === 'bleibt') return `<div class="small warn-t">${esc(x.repo)}: Lauf ${x.run} nicht nachgezogen${why}</div>`;
    return `<div class="small bad-t">${esc(x.repo)}: Lauf ${x.run} nicht geholt${why}${x.gave_up ? ' · nicht mehr von selbst; der nächste Lauf versucht es wieder' : ' · nächster Versuch in einer Stunde'}</div>`;
  }).join('');
}
function uniCard(u, small) {
  const busy = u.job === 'startet' || u.job === 'stoppt';
  const main = (u.ports || []).filter(p => !String(p.name).includes(':')).slice(0, 4);
  return `<div class="uni ${u.up ? 'up' : ''} ${u.job === 'fehler' ? 'err' : ''}" data-uname="${esc(u.name)}">
    <div class="unihead"><b>${esc(u.name)}</b>${u.key ? `<span class="chip tk">${esc(u.key)}</span>` : ''}<span class="quiet small">${esc(u.variant_name || '')}</span></div>
    <div class="small"><span class="unidot"></span>${esc(uniState(u))}${!u.exists ? ' · <b class="bad-t">Ordner fehlt</b>' : ''}</div>
    ${uniFollow(u)}
    ${!small && main.length ? `<div class="small quiet">${main.map(p => `${esc(p.name)} <code data-copy="${p.port}">${p.port}</code>`).join(' · ')}</div>` : ''}
    <div class="row small unibtns">
      <button data-uact="open" title="${esc(u.path)}">${ic('ide')} IntelliJ</button>
      <button data-uact="edit" title="Repos dazunehmen, Branches oder Run-Configs ändern; gleicher Ordner, gleiche Ports">${ic('edit')} Bearbeiten</button>
      ${u.compose ? (u.up || u.job === 'läuft' ? `<button data-uact="down" ${busy ? 'disabled' : ''}>Umsysteme stoppen</button>` : `<button data-uact="up" ${busy ? 'disabled' : ''}>${ic('play')} Umsysteme starten</button>`) : ''}
      ${small ? '' : `<button class="quiet-btn" data-copy="cd &quot;${esc(u.path)}&quot; &amp;&amp; source universe.env" title="Befehl für das Terminal kopieren">${ic('copy')} Terminal</button>
      <button class="quiet-btn" data-uact="remove" title="Umsysteme mit ihren Daten stoppen und den Ordner löschen. Worktrees, die es selbst angelegt hat, gehen mit, wenn sie sauber sind; Branches bleiben.">Entfernen</button>`}
    </div>
    ${!small && (u.warnings || []).length ? `<div class="small warn-t">${u.warnings.map(esc).join('<br>')}</div>` : ''}
    ${!small && u.log && u.job === 'fehler' ? `<details><summary class="quiet small">Ausgabe</summary><pre class="log" style="max-height:20vh">${esc(u.log)}</pre></details>` : ''}
  </div>`;
}
function uniHtml() {
  if (!UNI) return '<div class="quiet small">Universen werden gelesen …</div>';
  const it = UNI.items || [], vs = UNI.variants || [];
  return `<div class="wshead" style="margin-top:22px"><h3 style="margin:0">Universen <small class="quiet">${it.length} von ${UNI.max}</small></h3><span class="sp"></span>
      <button id="uniVarBtn" title="Vorlagen und welche Branches vorgewählt werden">Varianten${vs.length ? ' (' + vs.length + ')' : ''}</button><button id="uniNewBtn" class="primary">${ic('planet')} Neues Universum</button></div>
    ${it.length ? `<div class="unigrid">${it.map(u => uniCard(u)).join('')}</div>` : `<div class="empty small">Noch kein Universum. «Neues Universum» hier, oder «Universum» bei einer Aufgabe (rechts unter Werkzeuge, im Detail-Panel oben, Ctrl+K).</div>`}
    ${!UNI.docker ? '<div class="small quiet">Docker ist auf diesem Rechner nicht gefunden; Universen gehen ohne Umsysteme.</div>' : ''}`;
}
function uniRail() {
  const it = (UNI && UNI.items) || [];
  if (!it.length) return '';
  return `<section class="rcard"><h3>Universen <small>${it.length}</small></h3>${it.map(u => uniCard(u, true)).join('')}</section>`;
}
// -- 0.49.1: Universum anlegen. Ein Dialog mit allem: Aggregator, Run-Configs, Profile, Umsysteme und je Repo die Quelle
// (dein Checkout, ein Branch, MR oder Lauf, als Release). Branches, die zum Ticket passen (Einstellung «Branches vorwählen»), sind vorgewählt.
let UD = null;
const UD_KIND = { spring: 'Spring Boot', app: 'Anwendung', npm: 'npm', shell: 'Shell', debug: 'Remote-Debug', other: '' };
async function udPrepare(extra) {
  const q = new URLSearchParams(Object.assign({ key: UD.key || '', src: JSON.stringify(UD.src || {}), variant: UD.variant || '', template: UD.template || '', edit: UD.edit || '' }, extra || {}));
  UD.prep = await api('GET', '/api/universes/prepare?' + q);
  const t = UD.prep.template, v = UD.prep.variant;
  UD.template = t ? t.path : (UD.template || '');
  if (t && UD.prep.edit && !UD.sel) UD.sel = Object.assign({ template: t.path, variant: v && v.id }, UD.prep.edit.sel);
  if (t && (!UD.sel || UD.sel.template !== t.path || UD.sel.variant !== (v && v.id))) {     // neue Auswahl: aus der Variante, sonst leer
    UD.sel = { template: t.path, variant: v && v.id, configs: (v && v.configs) || LS.get('uniCfg:' + t.name, []), profiles: (v && v.profiles) || [],
      compose: (v && v.compose) || [] };
  }
}
async function openUniDlg(src) {
  if ($('wsDlg').open) $('wsDlg').close();            // aus «Ausprobieren»: dieser Dialog ersetzt ihn
  // 2026.50.2: {edit: name} öffnet ein bestehendes Universum mit der Auswahl von damals, zum Erweitern
  const ed = src.edit ? ((UNI && UNI.items) || []).find(u => u.name === src.edit) : null;
  UD = { src: src.kind === 'key' || !src.kind ? {} : src, key: src.key || (ed && ed.key) || '', variant: ed ? (ed.variant || '') : LS.get('uniVar', ''),
    template: ed ? ed.template : LS.get('uniTpl', ''), sel: null, ask: !src.key && !src.kind && !ed, edit: src.edit || '' };
  UD.name = src.edit || uniSlug(src.key || (src.run ? 'run-' + src.run : src.iid ? 'mr-' + src.iid : ''));
  $('uniDlgBody').innerHTML = '<div class="quiet">Lese Aggregator und Branches …</div>';
  $('uniDlg').showModal();
  try { await udPrepare(); } catch (e) { $('uniDlgBody').innerHTML = `<div class="banner bad">${esc(e.message)}</div>`; return; }
  udDraw();
}
function udRow(r) {
  const pk = r.pick || {}, cur = pk.kind === 'branch' ? 'b:' + pk.ref : pk.kind;
  if (cur === 'release') return '';                    // 2026.50.2: nicht geladene stehen unten in der Liste zum Hinzufügen
  const opt = (val, label) => `<option value="${esc(val)}" ${val === cur ? 'selected' : ''}>${esc(label)}</option>`;
  const hit = r.branches.filter(b => b.match), rest = r.branches.filter(b => !b.match).slice(0, 150);
  const bl = b => b.name + (b.local ? '' : '  (nur origin)');
  return `<tr data-urepo="${esc(r.name)}" class="${cur !== 'checkout' ? 'swap' : ''}"><td><b>${esc(r.name)}</b>${!r.exists ? '<br><small class="bad-t">kein Checkout</small>' : ''}</td><td>
    <select data-urk="${esc(r.name)}" ${!r.exists && !r.source ? 'disabled' : ''}>
      ${r.source ? opt(r.source, r.source === 'mr' ? 'Stand des MR (Commit)' : 'Branch des Agent-Laufs') : ''}
      ${hit.length ? `<optgroup label="Passt zu ${esc(UD.prep.key || '')}">${hit.map(b => opt('b:' + b.name, bl(b))).join('')}</optgroup>` : ''}
      ${opt('checkout', 'dein Checkout' + (r.current ? ' (' + r.current + ')' : ''))}
      ${rest.length ? `<optgroup label="Andere Branches">${rest.map(b => opt('b:' + b.name, bl(b))).join('')}</optgroup>` : ''}
    </select></td><td><button type="button" class="quiet-btn" data-udrm="${esc(r.name)}" title="Nicht laden: das Modul fällt weg, Maven nimmt das Release">${ic('x')} nicht laden</button></td></tr>`;
}
function udDraw() {
  const P = UD.prep, t = P.template, S = UD.sel || {}, vs = P.variants || [];
  const has = (a, x) => (a || []).includes(x);
  const tpls = [...new Set((P.templates || []).concat(UD.template ? [UD.template] : []))];
  $('uniDlgBody').innerHTML = `<h2 style="margin-top:0">${ic('planet')} ${P.edit ? 'Universum «' + esc(P.edit.name) + '» bearbeiten' : 'Universum'}${P.key ? ' für ' + esc(P.key) : ''}</h2>
    <div class="small quiet">Ein Worktree deines Aggregators neben deinen Repos${P.git === false ? ' (hier als Kopie: der Aggregator ist kein eigenes Git-Repo)' : ''}: nur die Repos, die du lädst, je als Worktree auf ihrem Branch, nur die gewählten Run-Configs (eigene Ports, Profil <code>tinyops</code>) und die Umsysteme aus Docker Compose. Deine Checkouts bleiben, wie sie sind.</div>
    <div class="udgrid">
      ${UD.ask ? `<label>Ticket <input id="udKey" value="${esc(UD.key)}" placeholder="z. B. DLP-124" spellcheck="false"></label>` : ''}
      <label>Name <input id="uniName" value="${esc(UD.name || uniSlug(P.key) || 'test')}" spellcheck="false" ${P.edit ? 'disabled' : ''}></label>
      <label>Vorlage <select id="udVar"><option value="">ohne, selbst wählen</option>${vs.map(v => `<option value="${esc(v.id)}" ${P.variant && P.variant.id === v.id ? 'selected' : ''}>${esc(v.name)}</option>`).join('')}</select></label>
      <label>Aggregator <span class="row"><select id="udTpl" ${P.edit ? 'disabled title="Beim Bearbeiten bleibt der Aggregator"' : ''}><option value="">wählen …</option>${tpls.map(x => `<option ${t && x === t.path ? 'selected' : ''}>${esc(x)}</option>`).join('')}<option value="?">anderer Ordner …</option></select></span></label>
    </div>
    ${P.error ? `<div class="banner bad">${esc(P.error)}</div>` : ''}
    ${!t ? `<div class="banner warn">${(P.templates || []).length ? 'Wähle oben den Aggregator.' : 'In deinen Workspaces ist kein Aggregator gefunden (Ordner mit pom.xml, Modulen unter ../ und .idea/runConfigurations oder .run). Wähle «anderer Ordner …» und gib den Pfad an.'}</div>` : `
    <section class="udsec"><div class="row"><h3>Repos und Branches</h3><span class="sp"></span><button id="udFetch" class="quiet-btn" title="git fetch --prune in allen Repos des Aggregators, nur lesend">${ic('down')} Branches abholen</button></div>
      <div class="small quiet">Nur was du hier lädst, kommt ins Universum, je als Worktree auf dem gewählten Branch (steht dein Checkout schon darauf, nimmt es ihn). Alles andere bleibt draussen; Maven nimmt dafür das Release.</div>
      ${udLoaded().length ? `<table class="udrepos">${P.repos.map(udRow).join('')}</table>` : '<div class="empty small">Noch kein Repo geladen.</div>'}
      ${udRest().length ? `<div class="udadd"><span class="small quiet">Hinzufügen:</span>${udRest().map(r => `<button type="button" data-udadd="${esc(r.name)}" ${!r.exists && !r.source ? 'disabled title="kein Checkout auf diesem Rechner"' : ''} class="${r.suggest ? 'hit' : ''}">${ic('plus')} ${esc(r.name)}${r.suggest ? ` <small>${esc(r.suggest)}</small>` : ''}</button>`).join('')}
        ${udRest().filter(r => r.suggest).length > 1 ? `<button type="button" class="quiet-btn" data-udadd="*">alle mit passendem Branch</button>` : ''}</div>
        <div class="small quiet">Passend zum Ticket: Branches wie <code>${esc((P.pattern || '').replace(/\{key\}/g, P.key || '{key}'))}</code> (Einstellung in «Varianten»). Sie sind ein Vorschlag, geladen wird erst auf deinen Klick.</div>` : ''}
      ${P.git === false && !P.edit ? '<div class="small warn-t">Der Aggregator ist kein eigenes Git-Repo: tinyops kopiert, was es braucht (wie bisher), statt einen Worktree anzulegen.</div>' : ''}</section>
    <section class="udsec"><h3>Run-Configs <small class="quiet">aus ${esc(t.name)}</small></h3>
      <div class="udcfg">${t.configs.filter(c => c.kind !== 'compound').map(c => `<label class="row small"><input type="checkbox" data-udc value="${esc(c.name)}" ${has(S.configs, c.name) ? 'checked' : ''}> ${esc(c.name)} <span class="quiet">${esc(UD_KIND[c.kind] || '')}${c.profiles && c.profiles.length ? ' · ' + esc(c.profiles.join(',')) : ''}</span></label>`).join('') || '<span class="quiet small">Der Aggregator hat keine Run-Configs.</span>'}</div>
      <label class="small udprof">Zusätzliche Spring-Profile <input id="udProf" value="${esc((S.profiles || []).join(', '))}" placeholder="z. B. h2, oder dein persönliches Profil für Oracle oder MSSQL"></label></section>
    <section class="udsec"><h3>Umsysteme <small class="quiet">Docker Compose${P.docker ? '' : ', hier nicht installiert'}</small></h3>
      ${t.compose.length ? t.compose.map(cf => `<div class="small"><code>${esc(cf.rel)}</code></div><div class="row small" style="flex-wrap:wrap;gap:4px 14px;margin-bottom:6px">${cf.services.map(sv => `<label class="row"><input type="checkbox" data-udm="${esc(cf.file)}" value="${esc(sv)}" ${(S.compose || []).some(c => c.file === cf.file && c.services.includes(sv)) ? 'checked' : ''}> ${esc(sv)}</label>`).join('')}</div>`).join('') : '<span class="quiet small">Keine Compose-Datei in den Repos.</span>'}
      <div class="small quiet">Aus dem gewählten Branch, wenn das Repo eingetauscht ist. Kubernetes kommt mit 0.50, mit derselben Auswahl.</div></section>
    <div class="udfoot">
      <label class="small row"><input type="checkbox" id="uniOpen" ${!P.edit && LS.get('uniOpen', true) ? 'checked' : ''}> IntelliJ danach öffnen</label>
      <label class="small row">Als Vorlage merken <input id="udSave" placeholder="Name, leer lassen = nicht merken" style="width:16em"></label>
      <span class="sp"></span>${P.edit ? '<span class="quiet small">Gleicher Ordner, gleiche Ports; neue Repos kommen als Worktree dazu.</span>' : `<span class="quiet small">${P.open} von ${P.max} offen</span>`}<button class="primary" id="uniGo">${P.edit ? 'Universum aktualisieren' : 'Universum anlegen'}</button>
    </div>`}`;
}
const udLoaded = () => ((UD.prep && UD.prep.repos) || []).filter(r => (r.pick || {}).kind !== 'release');
const udRest = () => ((UD.prep && UD.prep.repos) || []).filter(r => (r.pick || {}).kind === 'release');
function udRead() {
  const d = $('uniDlgBody');
  if ($('uniName')) UD.name = $('uniName').value;
  if ($('udKey')) UD.key = $('udKey').value.trim().toUpperCase();
  if (!UD.sel || !d.querySelector('[data-udc],#udProf')) return;
  UD.sel.configs = [...d.querySelectorAll('[data-udc]:checked')].map(x => x.value);
  UD.sel.profiles = ($('udProf') ? $('udProf').value : '').split(/[,\s]+/).filter(Boolean);
  const m = {};
  d.querySelectorAll('[data-udm]:checked').forEach(x => { (m[x.dataset.udm] = m[x.dataset.udm] || []).push(x.value); });
  UD.sel.compose = Object.entries(m).map(([file, services]) => ({ file, services }));
  (UD.prep.repos || []).forEach(r => {
    const el = d.querySelector(`[data-urk="${CSS.escape(r.name)}"]`);
    if (el) r.pick = el.value.startsWith('b:') ? { kind: 'branch', ref: el.value.slice(2) } : { kind: el.value };
  });
}
async function udReload(extra) {
  udRead();
  const keep = (UD.prep.repos || []).reduce((o, r) => (o[r.name] = r.pick, o), {});
  try { await udPrepare(extra); } catch (e) { return toast(e.message); }
  // 2026.50.2: die Auswahl je Repo bleibt beim Neuladen (z. B. nach «Branches abholen»); nur ein anderer Aggregator oder eine andere Vorlage setzt sie zurück
  if (UD.keepPicks !== false) (UD.prep.repos || []).forEach(r => { if (keep[r.name]) r.pick = keep[r.name]; });
  UD.keepPicks = true;
  udDraw();
}
document.addEventListener('change', async ev => {
  const t = ev.target;
  if (!UD || !t.closest || !t.closest('#uniDlg')) return;
  if (t.id === 'udVar') { udRead(); UD.variant = t.value; LS.set('uniVar', t.value); const v = (UD.prep.variants || []).find(x => x.id === t.value); if (v) UD.template = v.template; UD.sel = null; UD.keepPicks = false; return udReload(); }
  if (t.id === 'udTpl') {
    let p = t.value;
    if (p === '?') { p = prompt('Pfad zum Aggregator (Ordner mit pom.xml und Run-Configs):', UD.template || '~/'); if (!p) return udDraw(); }
    udRead(); UD.template = p; LS.set('uniTpl', p); UD.variant = ''; UD.sel = null; UD.keepPicks = false; return udReload();
  }
  if (t.id === 'udKey') { udRead(); if (!$('uniName').value || $('uniName').value === 'test') UD.name = uniSlug(UD.key); return udReload(); }
  if (t.dataset && t.dataset.urk) t.closest('tr').classList.toggle('swap', t.value !== 'checkout');
});
async function udCreate(btn) {
  udRead();
  const P = UD.prep, S = UD.sel, open = $('uniOpen').checked, save = ($('udSave').value || '').trim();
  LS.set('uniOpen', open); LS.set('uniTpl', P.template.path); LS.set('uniCfg:' + P.template.name, S.configs);
  const repos = {};
  P.repos.forEach(r => { repos[r.name] = r.pick; });
  await busy(btn, 'Lege an …', async () => {
    try {
      const r = await post(P.edit ? '/api/universes/update' : '/api/universes/create', { name: P.edit ? P.edit.name : UD.name, key: UD.key || P.key || '', template: P.template.path, variant: UD.variant || '',
        configs: S.configs, profiles: S.profiles, compose: S.compose, repos, source: UD.src, open });
      if (save) {                                     // 2026.50.2: erst wenn das Universum steht (vorher blieb sie auch bei einem Fehler)
        try {
          const vs = (P.variants || []).filter(v => v.name !== save).concat([{ name: save, template: P.template.path, configs: S.configs, profiles: S.profiles, compose: S.compose,
            drop: P.repos.filter(r => r.pick.kind === 'release').map(r => r.name), load: P.repos.filter(r => r.pick.kind !== 'release').map(r => r.name) }]);
          const sv = await post('/api/universes/variants', { variants: vs });
          LS.set('uniVar', (sv.variants.find(v => v.name === save) || {}).id || '');
        } catch (e) { setTimeout(() => toast('Universum steht, Vorlage nicht gespeichert: ' + e.message), 1500); }
      }
      $('uniDlg').close();
      toast(r.launched ? `IntelliJ öffnet ${r.name}` : (r.hint || (P.edit ? `Universum ${r.name} aktualisiert` : `Universum ${r.name} bereit`)));
      if (!r.launched && open && !state.demo) copyText(r.path, 'Pfad des Universums');
      if ((r.warnings || []).length) setTimeout(() => toast(r.warnings[0]), 1200);
      uniLoad();
    } catch (e) { toast(e.message); }
  });
}
// -- Varianten (Einstellungen, nur am Rechner)
async function openUniVarDlg() {
  await uniLoad(true);
  UNIV = JSON.parse(JSON.stringify((UNI && UNI.variants) || []));
  uniVarDraw(UNIV.length ? 0 : -1);
  $('uniVarDlg').showModal();
}
async function uniVarDraw(sel) {
  const el = $('uniVarBody'), v = UNIV[sel];
  const tpls = (UNI && UNI.templates) || [];
  let info = null;
  if (v && v.template) { try { info = await api('GET', '/api/universes/template?path=' + encodeURIComponent(v.template)); } catch (e) { info = { error: e.message }; } }
  const has = (arr, x) => (arr || []).includes(x);
  const KIND = { spring: 'Spring Boot', app: 'Anwendung', npm: 'npm', compound: 'Gruppe', shell: 'Shell', debug: 'Remote-Debug', other: '' };
  el.innerHTML = `<h2 style="margin-top:0">Universen: Varianten</h2>
    <div class="small quiet">Eine Variante sagt, was zu einem Universum gehört: ein Aggregator (Ordner mit <code>pom.xml</code>, der die Repos über <code>../</code> einbindet, und Run-Configs), welche Run-Configs, zusätzliche Spring-Profile und welche Dienste aus den Compose-Dateien der Repos.</div>
    <label class="small" style="display:grid;gap:3px;margin-top:10px"><b>Branches vorwählen, die passen zu</b><input id="uvPat" value="${esc((UNI && UNI.branch_pattern) || '*{key}*')}" spellcheck="false" style="font-family:var(--mono)"><span class="quiet">{key} wird der Ticket-Key; mehrere Muster mit Komma, z. B. <code>feature/{key}*, bugfix/{key}*</code>. Gilt für alle Repos im Dialog «Universum».</span></label>
    <label class="small" style="display:grid;gap:3px;margin-top:10px"><b>Neuer Branch aus dem Ticket heisst</b><input id="uvNew" value="${esc((UNI && UNI.new_branch_pattern) || 'feature/{key}')}" spellcheck="false" style="font-family:var(--mono)"><span class="quiet">Für «Branch anlegen» bei einer Aufgabe; {key} wird der Ticket-Key, {key_lower} klein, z. B. <code>bugfix/{key}</code>.</span></label>
    <div class="univtabs">${UNIV.map((x, i) => `<button class="${i === sel ? 'on' : ''}" data-uvsel="${i}">${esc(x.name || 'Neu')}</button>`).join('')}<button data-uvnew="1">${ic('plus')} Neue Variante</button></div>
    ${!v ? `<div class="empty small">${tpls.length ? `Gefundene Aggregatoren: ${tpls.map(t => `<code>${esc(t)}</code>`).join(', ')}` : 'Kein Aggregator in den Workspaces gefunden (Ordner mit pom.xml, Modulen unter ../ und .idea/runConfigurations oder .run).'}</div>` : `
    <div class="univform">
      <label>Name <input data-uv="name" value="${esc(v.name || '')}" placeholder="z. B. Mailhandler mit Postgres, Redis und ActiveMQ"></label>
      <label>Aggregator <select data-uv="template"><option value="">wählen …</option>${[...new Set(tpls.concat(v.template ? [v.template] : []))].map(t => `<option ${t === v.template ? 'selected' : ''}>${esc(t)}</option>`).join('')}<option value="?">anderer Ordner …</option></select></label>
      ${info && info.error ? `<div class="banner bad">${esc(info.error)}</div>` : ''}
      ${info && !info.error ? `
      <fieldset><legend>Run-Configs</legend>${info.configs.filter(c => c.kind !== 'compound').map(c => `<label class="row small"><input type="checkbox" data-uvl="configs" value="${esc(c.name)}" ${has(v.configs, c.name) ? 'checked' : ''}> ${esc(c.name)} <span class="quiet">${esc(KIND[c.kind] || c.type)}${c.profiles && c.profiles.length ? ' · ' + esc(c.profiles.join(',')) : ''}</span></label>`).join('')}</fieldset>
      <label>Zusätzliche Spring-Profile <input data-uv="profiles" value="${esc((v.profiles || []).join(', '))}" placeholder="z. B. h2 oder dein persönliches Profil (oracle, mssql)"></label>
      <fieldset><legend>Umsysteme (Docker Compose)</legend>${info.compose.length ? info.compose.map(cf => `<div class="small"><code>${esc(cf.rel)}</code></div><div class="row small" style="flex-wrap:wrap;gap:4px 14px">${cf.services.map(s => `<label class="row"><input type="checkbox" data-uvc="${esc(cf.file)}" value="${esc(s)}" ${(v.compose || []).some(c => c.file === cf.file && c.services.includes(s)) ? 'checked' : ''}> ${esc(s)}</label>`).join('')}</div>`).join('') : '<span class="quiet small">Keine Compose-Datei in den Repos des Aggregators.</span>'}</fieldset>
      <fieldset><legend>Als Release nehmen <small class="quiet">(Modul fällt heraus, Maven holt das Artefakt)</small></legend><div class="row small" style="flex-wrap:wrap;gap:4px 14px">${info.repos.map(r => `<label class="row"><input type="checkbox" data-uvl="drop" value="${esc(r)}" ${has(v.drop, r) ? 'checked' : ''}> ${esc(r)}</label>`).join('')}</div></fieldset>` : ''}
      <button class="quiet-btn" data-uvdel="${sel}" style="justify-self:start">Variante löschen</button>
    </div>`}
    <div class="row" style="margin-top:14px"><button class="primary" id="uvSave">Speichern</button><span class="quiet small">Steht in deiner config.json unter «universes». Nur am Rechner.</span></div>`;
  el.dataset.sel = sel;
}
function uniVarRead() {
  const el = $('uniVarBody'), sel = +el.dataset.sel, v = UNIV[sel];
  if ($('uvPat') && UNI) UNI.branch_pattern = $('uvPat').value;
  if ($('uvNew') && UNI) UNI.new_branch_pattern = $('uvNew').value;
  if (!v) return;
  el.querySelectorAll('[data-uv]').forEach(x => { v[x.dataset.uv] = x.dataset.uv === 'profiles' ? x.value.split(/[,\s]+/).filter(Boolean) : x.value; });
  for (const k of ['configs', 'drop']) if (el.querySelector(`[data-uvl="${k}"]`)) v[k] = [...el.querySelectorAll(`[data-uvl="${k}"]:checked`)].map(x => x.value);
  if (el.querySelector('[data-uvc]')) {
    const m = {};
    el.querySelectorAll('[data-uvc]:checked').forEach(x => { (m[x.dataset.uvc] = m[x.dataset.uvc] || []).push(x.value); });
    v.compose = Object.entries(m).map(([file, services]) => ({ file, services }));
  }
}
document.addEventListener('change', ev => {
  const t = ev.target;
  if (t.dataset && t.dataset.uv === 'template') {
    if (t.value === '?') { const p = prompt('Pfad zum Aggregator (Ordner mit pom.xml und Run-Configs):', '~/'); if (!p) return uniVarDraw(+$('uniVarBody').dataset.sel); t.add(new Option(p, p, true, true)); }
    uniVarRead(); uniVarDraw(+$('uniVarBody').dataset.sel);
  }
});
document.addEventListener('click', async ev => {
  const t = ev.target.closest && ev.target.closest('[data-uni],[data-uopen],[data-uedit],[data-uact],#uniVarBtn,#uniNewBtn,#uniGo,#udFetch,[data-uvsel],[data-uvnew],[data-uvdel],#uvSave,[data-udadd],[data-udrm]');
  if (!t) return;
  if (t.dataset.udadd || t.dataset.udrm) {              // 2026.50.2: Repos laden und wieder herausnehmen
    udRead();
    (UD.prep.repos || []).forEach(r => {
      if (t.dataset.udrm === r.name) { r.pick = { kind: 'release' }; toast(`${r.name}: wird nicht geladen, Maven nimmt das Release.`); }   // 2026.51.7 (Feinschliff): sichtbare Rückmeldung statt Mehrfachklick
      else if (t.dataset.udadd === r.name || (t.dataset.udadd === '*' && r.suggest && r.pick.kind === 'release'))
        r.pick = r.source ? { kind: r.source } : r.suggest ? { kind: 'branch', ref: r.suggest } : { kind: 'checkout' };
    });
    return udDraw();
  }
  if (t.dataset.uni) { ev.preventDefault(); return openUniDlg(JSON.parse(t.dataset.uni)); }
  if (t.dataset.uedit) { ev.preventDefault(); return openUniDlg({ edit: t.dataset.uedit }); }
  if (t.dataset.uopen) {
    ev.preventDefault();
    return busy(t, 'öffne …', async () => {
      try { const r = await post('/api/universes/open', { name: t.dataset.uopen }); toast(r.launched ? 'IntelliJ öffnet ' + t.dataset.uopen : (r.hint || 'Pfad kopiert')); if (!r.launched) copyText(r.path, 'Pfad'); }
      catch (e) { toast(e.message); }
    });
  }
  if (t.id === 'uniVarBtn') return openUniVarDlg();
  if (t.id === 'uniNewBtn') return openUniDlg({});
  if (t.id === 'uniGo') return udCreate(t);
  if (t.id === 'udFetch') {
    udRead();
    return busy(t, 'Hole …', async () => {
      try { const r = await post('/api/universes/fetch', { template: UD.prep.template.path, key: UD.key || UD.prep.key || '' }); if ((r.errors || []).length) toast(r.errors[0]); }
      catch (e) { return toast(e.message); }
      await udReload();
    });
  }
  if (t.dataset.uvsel) { uniVarRead(); return uniVarDraw(+t.dataset.uvsel); }
  if (t.dataset.uvnew) { uniVarRead(); UNIV.push({ name: '', template: ((UNI && UNI.templates) || [])[0] || '', configs: [], profiles: [], compose: [], drop: [] }); return uniVarDraw(UNIV.length - 1); }
  if (t.dataset.uvdel) { if (!confirm('Diese Variante löschen? Angelegte Universen bleiben.')) return; UNIV.splice(+t.dataset.uvdel, 1); return uniVarDraw(UNIV.length ? 0 : -1); }
  if (t.id === 'uvSave') {
    uniVarRead();
    try { const r = await post('/api/universes/variants', { variants: UNIV, branch_pattern: $('uvPat') ? $('uvPat').value : undefined, new_branch_pattern: $('uvNew') ? $('uvNew').value : undefined }); UNIV = r.variants; toast('Varianten gespeichert'); $('uniVarDlg').close(); uniLoad(true); } catch (e) { toast(e.message); }
    return;
  }
  if (t.dataset.uact) {
    const name = t.closest('[data-uname]').dataset.uname, a = t.dataset.uact;
    if (a === 'edit') { await uniLoad(); return openUniDlg({ edit: name }); }
    if (a === 'remove' && !confirm(`Universum «${name}» entfernen?\n\nUmsysteme stoppen (mit ihren Daten), den Ordner entfernen und die Worktrees, die es selbst angelegt hat, wenn sie sauber sind. Branches bleiben.`)) return;
    if (a === 'up' && !confirm(`Umsysteme von «${name}» starten?\n\ndocker compose -p tinyops-${name} up auf diesem Rechner.`)) return;
    await busy(t, '…', async () => {
      try {
        let r = await post('/api/universes/' + a, { name });
        if (a === 'open') { toast(r.launched ? 'IntelliJ öffnet ' + name : (r.hint || 'Pfad kopiert')); if (!r.launched) copyText(r.path, 'Pfad'); }
        else if (a === 'remove') toast('Entfernt');
      } catch (e) {
        if (a === 'remove' && e.data && e.data.force && confirm(e.message)) { try { await post('/api/universes/remove', { name, force: true }); toast('Entfernt'); } catch (e2) { toast(e2.message); } }
        else toast(e.message);
      }
    });
    uniLoad();
  }
});
