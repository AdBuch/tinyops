// 2026.53.8: Testen auf dem Agenten-Rechner. Der Agent startet seinen Stand dort selbst (tinyops-env test), hier siehst du denselben
// Stand und startest, stoppst oder liest Logs. Zustand vom Server (testspot.py); gelesen wird nur, wenn der Kasten zu sehen ist.
const TE = {};
const TE_L = { startet: 'startet …', 'läuft': 'läuft', stoppt: 'stoppt …', gestoppt: 'nicht gestartet', fehler: 'Fehler', unklar: 'unklar, der letzte Befehl brach ab' };
const teBusy = d => !!d && (d.state === 'startet' || d.state === 'stoppt');
function teLoad(run, force) {
  const c = TE[run] = TE[run] || {};
  if (c.busy || (!force && c.t && Date.now() - c.t < (teBusy(c.d) ? 4000 : 60000))) return;
  c.busy = true;
  api('GET', '/api/testenv?run=' + run).then(d => { c.d = d; }).catch(e => { c.d = { ok: false, why: e.message }; })
    .finally(() => { c.busy = false; c.t = Date.now(); tePaint(run); if (teBusy(c.d)) setTimeout(() => { if (document.querySelector(`[data-te="${run}"]`)) teLoad(run, true); }, 4000); });
}
function teInner(run) {
  const c = TE[run] || {}, d = c.d;
  if (!d) return '<span class="small quiet">Sehe auf dem Agenten-Rechner nach …</span>';
  if (!d.ok) return `<span class="small quiet">${esc(d.why)}</span>${/Einstellungen/.test(d.why) ? ' <button type="button" class="linkish small" data-tesetup="1">Einstellen</button>' : ''}`;
  const on = d.state === 'läuft', busy = teBusy(d), any = on || d.state === 'fehler' || d.state === 'unklar';
  return `<div class="terow"><span class="chip ${on ? 'sq-ok' : d.state === 'fehler' ? 'sq-bad' : any ? 'warn' : ''}">${busy ? '<span class="agspin"></span> ' : ''}${esc(TE_L[d.state] || d.state)}</span>
      ${state.remote ? '<span class="small quiet">Starten und stoppen geht nur am Rechner.</span>' : `${(d.targets || []).length ? d.targets.map((t, i) => `<button type="button" class="${any || busy || i ? '' : 'primary'}" data-tedo="up" data-tetarget="${esc(t.id)}" data-terun="${run}" ${busy ? 'disabled' : ''}>${ic('play')} ${esc(t.label)}</button>`).join('') : `<button type="button" class="${any || busy ? '' : 'primary'}" data-tedo="up" data-terun="${run}" ${busy ? 'disabled' : ''}>${ic('play')} ${(d.build && d.push ? 'Bauen, pushen und ' : d.build ? 'Bauen und ' : d.push ? 'Pushen und ' : '') + (on ? 'neu ausrollen' : 'starten')}</button>`}${any ? `<button type="button" data-tedo="down" data-terun="${run}" ${busy ? 'disabled' : ''}>Stoppen</button>` : ''}${d.logs && any ? `<button type="button" data-tedo="logs" data-terun="${run}">Logs</button>` : ''}`}
      ${on && d.url ? `<a class="ibtn" href="${esc(d.url)}" target="_blank" rel="noopener">${ic('ext')} Öffnen</a>` : ''}</div>
    <div class="small quiet">${esc(d.kind)} · <code data-copy="${esc(d.name)}">${esc(d.name)}</code>${d.kube && d.kube.namespace ? ` im Namespace <code>${esc(d.kube.namespace)}</code>${d.kube.context ? ' (' + esc(d.kube.context) + ')' : ''}` : ''}${d.sha ? ` · Stand <code>${esc(d.sha.slice(0, 8))}</code>${d.dirty ? `, dazu ${d.dirty} nicht committete Dateien` : ''}` : ''}${(d.images || []).length ? `<br>Images ${d.images.map(x => `<code data-copy="${esc(x + (d.tag ? ':' + d.tag : ''))}">${esc(x.split('/').pop() + (d.tag ? ':' + d.tag : ''))}</code>`).join(' ')}` : d.repo ? `<br>Image <code data-copy="${esc(d.repo + (d.tag ? ':' + d.tag : ''))}">${esc(d.repo + (d.tag ? ':' + d.tag : ''))}</code>` : ''}</div>
    ${d.state === 'fehler' && d.log ? `<details class="small" open><summary>Ausgabe${d.rc ? ' (Exit ' + esc(d.rc) + ')' : ''}</summary><pre class="log">${esc(d.log)}</pre></details>` : d.log && any ? `<details class="small"><summary>Ausgabe</summary><pre class="log">${esc(d.log)}</pre></details>` : ''}
    ${c.logs !== undefined ? `<details class="small" open><summary>Logs</summary><pre class="log">${esc(c.logs)}</pre></details>` : ''}`;
}
function tePaint(run) { document.querySelectorAll(`[data-te="${run}"]`).forEach(b => { const h = teInner(run); if (b.dataset.sig !== h) { b.dataset.sig = h; b.innerHTML = h; } }); }
// Kasten zu einem Lauf; title sagt, wessen Stand es ist
function teBox(run, title) {
  setTimeout(() => teLoad(run), 0);
  return `<div class="tebox"><b>${esc(title || 'Auf dem Agenten-Rechner testen')}</b><div data-te="${run}" aria-live="polite">${teInner(run)}</div></div>`;
}
// Weiche: eigene Aufgabe zeigt den Stand des Entwicklers, die Review-Aufgabe den jüngsten Reviewer mit Repository
function teOwn(e) { const r = wRuns(e).filter(x => !x.mr && x.phase === 'develop' && x.wt && !x.active).sort((a, b) => b.id - a.id)[0]; return r ? teBox(r.id, `Auf dem Agenten-Rechner: Stand von ${r.agent_name} (Lauf ${r.id})`) : ''; }
function teReview(e) {
  const rs = wRvRuns(e), r = rs.find(x => x.wt && x.mode === 'worktree');
  return r ? teBox(r.id, `Auf dem Agenten-Rechner: Stand aus Lauf ${r.id} (${r.agent_name})`) : rs.length ? '<div class="small quiet">Auf dem Agenten-Rechner testen geht nach einem Review mit «Ganzes Repository».</div>' : '';
}
// Review-Ansichten: der jüngste fertige Lauf mit ganzem Repository (Zeilen aus /api/review/state)
function teRuns(rs) { const r = [...rs].sort((a, b) => b.id - a.id).find(x => !x.active && x.only_changes === false); return r ? teBox(r.id, `Auf dem Agenten-Rechner testen: Stand ${r.sha} aus Lauf ${r.id}`) : ''; }
document.addEventListener('click', async ev => {
  const t = ev.target; if (!t.closest) return;
  if (t.closest('[data-tesetup]')) { setView('settings'); setTimeout(() => { const s = $('te-setup'); if (s) { const d = s.closest('details'); if (d) d.open = true; s.scrollIntoView({ block: 'start' }); } }, 400); return; }
  const b = t.closest('[data-tedo]'); if (!b) return;
  const run = +b.dataset.terun, what = b.dataset.tedo, c = TE[run] = TE[run] || {};
  if (what === 'down' && !confirm('Testumgebung stoppen und wegräumen? Ihre Daten gehen dabei verloren.')) return;
  b.disabled = true;
  try {
    const r = await post('/api/testenv', { run, do: what, ...(b.dataset.tetarget ? { target: b.dataset.tetarget } : {}) });
    if (what === 'logs') { c.logs = r.text; tePaint(run); return; }
    delete c.logs; c.d = Object.assign({}, c.d, { state: what === 'up' ? 'startet' : 'stoppt' }); tePaint(run); setTimeout(() => teLoad(run, true), 1500);
  } catch (e) { toast(e.message); teLoad(run, true); }
  finally { b.disabled = false; }
});

// -- Einstellungen: Kubernetes je Rechner, Befehle je Projekt
const kubeOf = i => (i === 'local' ? (S.kube = S.kube || {}) : (CN[i].kube = CN[i].kube || {}));
function kubeFields(i) {
  const k = kubeOf(i);
  return `<div class="grid3 tekube"><label class="sm">Kubernetes-Kontext<input type="text" data-kube="${i}" data-kf="context" list="kctx-${i}" value="${esc(k.context || '')}" placeholder="leer = aktueller dort" spellcheck="false"></label>
      <label class="sm">Namespace zum Testen<input type="text" data-kube="${i}" data-kf="namespace" value="${esc(k.namespace || '')}" placeholder="z. B. dlp-agent" spellcheck="false"></label>
      <div class="sm" style="align-self:end"><button type="button" data-kubetest="${i}">Kubernetes prüfen</button></div></div><datalist id="kctx-${i}"></datalist>
    <div id="kube-res-${i}"></div><div class="ferr" data-err="${i === 'local' ? 'kube' : `connections.${i}.kube`}"></div>`;
}
// Bauplan: Antwort des Analyse-Agenten prüfen (Server) und je Projekt übernehmen
const TEP = { open: false, text: '', d: null };
const tePlanFor = f => P.findIndex(p => [p.name, p.path].some(n => String(n || '').split('/').pop().trim().toLowerCase() === f.project.toLowerCase()));
function tePlanBox(plan) {
  if (!plan) return '<div class="small quiet" style="margin-top:6px">Noch kein Bauplan. Oben den Prompt kopieren und die Antwort einfügen.</div>';
  return `<ul class="small tesum">${(plan.shown || []).map(x => `<li>${esc(x)}</li>`).join('') || `<li>${plan.images.length} ${plan.images.length === 1 ? 'Image' : 'Images'}: ${plan.images.map(i => esc(i.name)).join(', ')}</li>`}</ul>
    ${(plan.hints || []).concat(plan.open || []).length ? `<details class="small"><summary>${(plan.hints || []).concat(plan.open || []).length === 1 ? '1 offener Punkt' : (plan.hints || []).concat(plan.open || []).length + ' offene Punkte'}</summary><ul>${(plan.hints || []).concat(plan.open || []).map(x => `<li>${esc(x)}</li>`).join('')}</ul></details>` : ''}
    <details class="small"><summary>Bauplan als JSON</summary><pre class="log">${esc(JSON.stringify({ ...plan, shown: undefined, hints: undefined }, null, 2))}</pre></details>`;
}
function tePlanFound() {
  const d = TEP.d; if (!d) return ''; if (d.error) return `<div class="banner bad">${esc(d.error)}</div>`;
  const ok = d.projects.filter(f => f.plan && tePlanFor(f) >= 0).length;
  return `${d.projects.map(f => { const i = tePlanFor(f);
    return `<div class="renv"><b>${esc(f.project)}</b> ${f.error ? `<span class="chip sq-bad">abgelehnt</span><div class="small warn-t">${esc(f.error)}</div>` : i < 0 ? '<span class="chip warn">kein Projekt in tinyops</span>' : '<span class="chip sq-ok">passt</span>'}${f.plan ? tePlanBox({ ...f.plan, shown: f.summary }) : ''}</div>`; }).join('')}
    ${d.open.length ? `<div class="small"><b>Offen insgesamt</b><ul>${d.open.map(x => `<li>${esc(x)}</li>`).join('')}</ul></div>` : ''}
    <div class="row"><button type="button" class="primary" data-teapply="1" ${ok ? '' : 'disabled'}>${ok} ${ok === 1 ? 'Bauplan' : 'Baupläne'} übernehmen</button><span class="small quiet">Gilt nach dem Speichern der Einstellungen.</span></div>`;
}
document.addEventListener('click', async ev => {
  const t = ev.target; if (!t.closest || !t.closest('#te-plan')) return;
  TEP.open = true;
  if (t.closest('[data-teprompt]')) { try { copyText((await api('GET', '/api/testenv/plan')).prompt, 'Prompt'); } catch (e) { toast(e.message); } return; }
  if (t.closest('[data-teparse]')) {
    TEP.text = $('te-answer').value;
    try { TEP.d = await post('/api/testenv/plan', { text: TEP.text }); } catch (e) { TEP.d = { error: e.message }; }
    $('te-found').innerHTML = tePlanFound(); return;
  }
  if (t.closest('[data-teapply]') && TEP.d && TEP.d.projects) {
    const got = TEP.d.projects.filter(f => f.plan && tePlanFor(f) >= 0);
    got.forEach(f => { P[tePlanFor(f)].agent_env = { kind: 'plan', plan: { ...f.plan, shown: f.summary } }; });
    TEP.d = null; TEP.text = ''; renderTestSetup(); toast(`${got.length} übernommen. Jetzt die Einstellungen speichern.`);
  }
});
function renderTestSetup() {
  const box = $('te-setup'); if (!box) return;
  const K = S.test_kinds || [], L = { image: 'Image ohne Tag', build: 'Bauen', push: 'Pushen', up: 'Starten', down: 'Stoppen', logs: 'Logs', url: 'Adresse zum Öffnen' };
  box.innerHTML = `<div class="agbox"><b>Dieser Rechner</b> <span class="quiet small">für dich und für lokale Agenten</span>${kubeFields('local')}</div>
    <div class="small quiet">Für Agenten-Rechner stehen Kontext und Namespace oben bei der Verbindung. Der Zugang selbst (kubeconfig, ServiceAccount) bleibt auf jenem Rechner; tinyops gibt nichts weiter und legt keine Namespaces an.</div>
    <details class="agbox" id="te-plan" ${TEP.open ? 'open' : ''}><summary><b>Bauplan aus einer Analyse</b> <span class="quiet small">Maven, Docker, dann Harbor und Kubernetes oder Compose</span></summary>
      <div class="small" style="margin:8px 0">1. Prompt kopieren und einem Agenten geben, der den Ordner mit deinen Repos sieht. 2. Seine Antwort hier einfügen. 3. Ansehen und übernehmen.</div>
      <div class="row"><button type="button" data-teprompt="1">${ic('copy')} Prompt kopieren</button></div>
      <textarea id="te-answer" rows="6" spellcheck="false" placeholder="Antwort des Agenten mit dem JSON-Block" style="width:100%;font-family:var(--mono);font-size:12.5px;margin-top:8px">${esc(TEP.text)}</textarea>
      <div class="row"><button type="button" class="primary" data-teparse="1">Prüfen</button></div><div id="te-found">${tePlanFound()}</div></details>
    ${P.length ? P.map((p, i) => { const e = p.agent_env || {};
      return `<div class="renv"><div class="row" style="gap:8px"><b>${esc(p.name || '#' + p.id)}</b><select data-tek="${i}" aria-label="Wie ${esc(p.name)} auf dem Agenten-Rechner startet"><option value="">nicht eingerichtet</option>${K.map(k => `<option value="${k.id}" ${e.kind === k.id ? 'selected' : ''}>${esc(k.label)}</option>`).join('')}</select></div>
        ${e.kind === 'plan' ? tePlanBox(e.plan) : e.kind ? `<div class="grid2" style="margin-top:6px">${Object.keys(L).map(f => `<label class="sm">${L[f]}<input type="text" data-tef="${i}:${f}" value="${esc(e[f] || '')}" ${f === 'image' ? 'placeholder="registry.example.ch/team/app"' : f === 'build' || f === 'push' ? 'placeholder="leer = nicht"' : ''} spellcheck="false" style="font-family:var(--mono);font-size:12.5px"></label>`).join('')}</div>` : ''}</div>`; }).join('') : '<div class="empty">Erst Projekte unter GitLab wählen.</div>'}
    <div class="small quiet">Platzhalter: <code>{helm}</code> und <code>{kubectl}</code> (mit Kontext und Namespace), <code>{name}</code>, <code>{port}</code>, <code>{sha}</code>, <code>{branch}</code>, <code>{ticket}</code>, <code>{namespace}</code>. <code>{image}</code> (Name mit Tag), <code>{repo}</code>, <code>{tag}</code>. Die Befehle laufen im Worktree des Laufs, nacheinander: Bauen, Pushen, Starten.<br>Den Tag setzt tinyops je Stand (<code>ti-…</code>), Releases bleiben unberührt. Auf dem Agenten-Rechner einmal <code>docker login</code> ausführen; der Cluster braucht im Namespace Zugriff auf die Registry. In der Registry löscht tinyops nichts: am besten dort eine Aufräumregel für <code>ti-*</code> setzen.</div>`;
}
document.addEventListener('input', ev => {
  const d = ev.target.dataset || {};
  if (d.kube !== undefined) kubeOf(d.kube === 'local' ? 'local' : +d.kube)[d.kf] = ev.target.value.trim();
  else if (d.tef) { const [i, f] = d.tef.split(':'); P[+i].agent_env[f] = ev.target.value; }
});
document.addEventListener('change', ev => {
  const d = ev.target.dataset || {}; if (d.tek === undefined) return;
  const k = (S.test_kinds || []).find(x => x.id === ev.target.value);
  if (k && k.id === 'plan') { P[+d.tek].agent_env = { kind: 'plan', plan: null }; renderTestSetup(); return; }
  P[+d.tek].agent_env = k ? { kind: k.id, image: k.image || '', build: k.build || '', push: k.push || '', up: k.up, down: k.down, logs: k.logs, url: k.url } : null; renderTestSetup();
});
document.addEventListener('click', ev => {
  const b = ev.target.closest && ev.target.closest('[data-kubetest]'); if (!b) return;
  const i = b.dataset.kubetest === 'local' ? 'local' : +b.dataset.kubetest, out = $('kube-res-' + i), c = i === 'local' ? null : CN[i];
  busy(b, 'Prüfe …', async () => {
    try {
      const r = await api('POST', '/api/settings/test/kube', { connection: c ? { ...c, id: c.id || agSlug(c.name) } : null, kube: kubeOf(i) });
      out.innerHTML = stepsHtml(r); $('kctx-' + i).innerHTML = (r.contexts || []).map(x => `<option value="${esc(x)}">`).join('');
    } catch (e) { out.innerHTML = `<div class="banner bad">${esc(e.message)}</div>`; }
  });
});
