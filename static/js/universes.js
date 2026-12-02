// 0.49: Universen. Ein Ticket-Stand mit seinen Anwendungen und Umsystemen, in IntelliJ unter einem Namen (universe.py).
// «Universum» neben «In IntelliJ öffnen» legt eines an; Workspaces und die Seitenleiste zeigen, was offen ist.
let UNI = null, UNI_T = 0, UNIV = null;
const UNI_ST = { startet: 'Umsysteme starten …', stoppt: 'Umsysteme stoppen …', 'läuft': 'Umsysteme laufen', gestoppt: 'Umsysteme gestoppt', fehler: 'Umsysteme: Fehler' };
async function uniLoad(full) {
  try { UNI = await api('GET', '/api/universes' + (full ? '?full=1' : '')); UNI_T = Date.now(); } catch (e) { return; }
  if ($('uniBox')) $('uniBox').innerHTML = uniHtml();
  if (typeof renderRail === 'function' && $('fRailCards')) renderRail();
  if ((UNI.items || []).some(u => u.job === 'startet' || u.job === 'stoppt')) setTimeout(() => uniLoad(), 2500);
}
const uniSlug = s => String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 30);
function uniState(u) {
  if (u.job) return UNI_ST[u.job] || u.job;
  if (!u.compose) return 'ohne Umsysteme';
  return u.up ? 'Umsysteme laufen (zuletzt)' : 'Umsysteme aus';
}
function uniCard(u, small) {
  const busy = u.job === 'startet' || u.job === 'stoppt';
  const main = (u.ports || []).filter(p => !String(p.name).includes(':')).slice(0, 4);
  return `<div class="uni ${u.up ? 'up' : ''} ${u.job === 'fehler' ? 'err' : ''}" data-uname="${esc(u.name)}">
    <div class="unihead"><b>${esc(u.name)}</b>${u.key ? `<span class="chip tk">${esc(u.key)}</span>` : ''}<span class="quiet small">${esc(u.variant_name || '')}</span></div>
    <div class="small"><span class="unidot"></span>${esc(uniState(u))}${!u.exists ? ' · <b class="bad-t">Ordner fehlt</b>' : ''}</div>
    ${!small && main.length ? `<div class="small quiet">${main.map(p => `${esc(p.name)} <code data-copy="${p.port}">${p.port}</code>`).join(' · ')}</div>` : ''}
    <div class="row small unibtns">
      <button data-uact="open" title="${esc(u.path)}">${ic('ide')} IntelliJ</button>
      ${u.compose ? (u.up || u.job === 'läuft' ? `<button data-uact="down" ${busy ? 'disabled' : ''}>Umsysteme stoppen</button>` : `<button data-uact="up" ${busy ? 'disabled' : ''}>${ic('play')} Umsysteme starten</button>`) : ''}
      ${small ? '' : `<button class="quiet-btn" data-copy="cd &quot;${esc(u.path)}&quot; &amp;&amp; source universe.env" title="Befehl für das Terminal kopieren">${ic('copy')} Terminal</button>
      <button class="quiet-btn" data-uact="remove" title="Umsysteme mit ihren Daten stoppen und den Ordner löschen. Der Worktree des Tickets bleibt (Worktrees aufräumen).">Entfernen</button>`}
    </div>
    ${!small && (u.warnings || []).length ? `<div class="small warn-t">${u.warnings.map(esc).join('<br>')}</div>` : ''}
    ${!small && u.log && u.job === 'fehler' ? `<details><summary class="quiet small">Ausgabe</summary><pre class="log" style="max-height:20vh">${esc(u.log)}</pre></details>` : ''}
  </div>`;
}
function uniHtml() {
  if (!UNI) return '<div class="quiet small">Universen werden gelesen …</div>';
  const it = UNI.items || [], vs = UNI.variants || [];
  return `<div class="wshead" style="margin-top:22px"><h3 style="margin:0">Universen <small class="quiet">${it.length} von ${UNI.max}</small></h3><span class="sp"></span>
      <button id="uniVarBtn" title="Welche Anwendungen und Umsysteme zu einem Universum gehören">Varianten${vs.length ? ' (' + vs.length + ')' : ' einrichten'}</button></div>
    ${it.length ? `<div class="unigrid">${it.map(u => uniCard(u)).join('')}</div>` : `<div class="empty small">Noch kein Universum. ${vs.length ? '«Universum» neben «In IntelliJ öffnen» legt eines für einen MR oder Agent-Lauf an.' : 'Zuerst eine Variante einrichten: welcher Aggregator, welche Run-Configs, welche Umsysteme.'}</div>`}
    ${!UNI.docker ? '<div class="small quiet">Docker ist auf diesem Rechner nicht gefunden; Universen gehen ohne Umsysteme.</div>' : ''}`;
}
function uniRail() {
  const it = (UNI && UNI.items) || [];
  if (!it.length) return '';
  return `<section class="rcard"><h3>Universen <small>${it.length}</small></h3>${it.map(u => uniCard(u, true)).join('')}</section>`;
}
// -- «Jetzt testen»: Universum für einen MR oder Lauf anlegen
async function openUniDlg(src) {
  if (!UNI || Date.now() - UNI_T > 10000) await uniLoad();
  const d = $('uniDlg'), vs = (UNI && UNI.variants) || [], last = LS.get('uniVar', '');
  if ($('wsDlg').open) $('wsDlg').close();            // aus «Ausprobieren»: dieser Dialog ersetzt ihn
  const name = uniSlug(src.key || (src.run ? 'run-' + src.run : 'test'));
  $('uniDlgBody').innerHTML = `<h2 style="margin-top:0">Universum für ${esc(src.key || (src.iid ? '!' + src.iid : 'Lauf ' + src.run))}</h2>
    <div class="small quiet">Ein eigener Ordner neben deinen Repos mit dem Stand ${src.kind === 'run' ? 'des Agent-Laufs' : 'des MR'} als Worktree, den Run-Configs der Variante (eigene Ports, Profil <code>tinyops</code>) und seinen Umsystemen. Deine Checkouts und das Repo bleiben, wie sie sind.</div>
    ${vs.length ? `<div class="univars">${vs.map((v, i) => `<label class="univ"><input type="radio" name="univ" value="${esc(v.id)}" ${(last ? v.id === last : i === 0) ? 'checked' : ''}><span><b>${esc(v.name)}</b><small class="quiet">${esc((v.configs || []).join(', '))}${(v.compose || []).length ? ' · ' + esc(v.compose.flatMap(c => c.services).join(', ')) : ''}${(v.profiles || []).length ? ' · Profil ' + esc(v.profiles.join(', ')) : ''}</small></span></label>`).join('')}</div>
      <label class="small">Name <input id="uniName" value="${esc(name)}" pattern="[a-z0-9][a-z0-9-]{1,40}" spellcheck="false"></label>
      <label class="small row"><input type="checkbox" id="uniOpen" ${LS.get('uniOpen', true) ? 'checked' : ''}> IntelliJ danach öffnen</label>
      <div class="row" style="margin-top:12px"><button class="primary" id="uniGo">Universum anlegen</button><span class="quiet small">${(UNI.items || []).length} von ${UNI.max} offen</span></div>`
      : `<div class="banner warn" style="margin-top:12px">Noch keine Variante. Lege fest, welcher Aggregator, welche Run-Configs und welche Umsysteme dazugehören.</div><button class="primary" id="uniSetup">Varianten einrichten</button>`}`;
  d.showModal();
  if ($('uniSetup')) $('uniSetup').onclick = () => { d.close(); openUniVarDlg(); };
  if ($('uniGo')) $('uniGo').onclick = async () => {
    const v = (d.querySelector('input[name=univ]:checked') || {}).value, open = $('uniOpen').checked;
    LS.set('uniVar', v); LS.set('uniOpen', open);
    await busy($('uniGo'), 'Lege an …', async () => {
      try {
        const r = await post('/api/universes/create', { variant: v, name: $('uniName').value, key: src.key || '', open, source: src });
        d.close();
        toast(r.launched ? `IntelliJ öffnet ${r.name}` : (r.hint || `Universum ${r.name} bereit`));
        if (!r.launched && open && !state.demo) copyText(r.path, 'Pfad des Universums');
        if ((r.warnings || []).length) setTimeout(() => toast(r.warnings[0]), 1200);
        uniLoad();
      } catch (e) { toast(e.message); }
    });
  };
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
    <div class="univtabs">${UNIV.map((x, i) => `<button class="${i === sel ? 'on' : ''}" data-uvsel="${i}">${esc(x.name || 'Neu')}</button>`).join('')}<button data-uvnew="1">${ic('plus')} Neue Variante</button></div>
    ${!v ? `<div class="empty small">${tpls.length ? `Gefundene Aggregatoren: ${tpls.map(t => `<code>${esc(t)}</code>`).join(', ')}` : 'Kein Aggregator in den Workspaces gefunden (Ordner mit pom.xml, Modulen unter ../ und .idea/runConfigurations oder .run).'}</div>` : `
    <div class="univform">
      <label>Name <input data-uv="name" value="${esc(v.name || '')}" placeholder="z. B. Mailhandler mit Postgres, Redis und ActiveMQ"></label>
      <label>Aggregator <select data-uv="template"><option value="">wählen …</option>${[...new Set(tpls.concat(v.template ? [v.template] : []))].map(t => `<option ${t === v.template ? 'selected' : ''}>${esc(t)}</option>`).join('')}</select></label>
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
  if (t.dataset && t.dataset.uv === 'template') { uniVarRead(); uniVarDraw(+$('uniVarBody').dataset.sel); }
});
document.addEventListener('click', async ev => {
  const t = ev.target.closest && ev.target.closest('[data-uni],[data-uact],#uniVarBtn,[data-uvsel],[data-uvnew],[data-uvdel],#uvSave');
  if (!t) return;
  if (t.dataset.uni) { ev.preventDefault(); return openUniDlg(JSON.parse(t.dataset.uni)); }
  if (t.id === 'uniVarBtn') return openUniVarDlg();
  if (t.dataset.uvsel) { uniVarRead(); return uniVarDraw(+t.dataset.uvsel); }
  if (t.dataset.uvnew) { uniVarRead(); UNIV.push({ name: '', template: ((UNI && UNI.templates) || [])[0] || '', configs: [], profiles: [], compose: [], drop: [] }); return uniVarDraw(UNIV.length - 1); }
  if (t.dataset.uvdel) { if (!confirm('Diese Variante löschen? Angelegte Universen bleiben.')) return; UNIV.splice(+t.dataset.uvdel, 1); return uniVarDraw(UNIV.length ? 0 : -1); }
  if (t.id === 'uvSave') {
    uniVarRead();
    try { const r = await post('/api/universes/variants', { variants: UNIV }); UNIV = r.variants; toast('Varianten gespeichert'); $('uniVarDlg').close(); uniLoad(true); } catch (e) { toast(e.message); }
    return;
  }
  if (t.dataset.uact) {
    const name = t.closest('[data-uname]').dataset.uname, a = t.dataset.uact;
    if (a === 'remove' && !confirm(`Universum «${name}» entfernen?\n\nUmsysteme stoppen (mit ihren Daten) und den Ordner löschen. Der Worktree des Tickets bleibt.`)) return;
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
