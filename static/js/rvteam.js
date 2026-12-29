// 2026.53.5: Mehrere Reviewer am selben Stand. Auswahl im Start-Formular, Befunde einer Runde zusammen, und «Wer arbeitet wo» für die Weiche.
// Welche Läufe zusammengehören und welche Befunde am selben Ort liegen, sagt der Server (reviewteam.py, handover.py).
const RV_MOST = 3;
function rvAgentsHtml(v) {
  const o = RV.form.o, byId = Object.fromEntries((AG().agents || []).map(a => [a.id, a])), full = v.agents.length >= RV_MOST;
  if (!o.agents.length) return '<div class="small quiet">Kein Agent eingerichtet (Einstellungen → Coding-Agenten).</div>';
  return `<fieldset class="rvags"><legend>Wer prüft <small>bis zu ${RV_MOST}, jeder für sich auf demselben Commit</small></legend>${o.agents.map(a => {
    const ag = byId[a.id] || { name: a.id }, may = rvMay(a, v), on = v.agents.includes(a.id);
    return `<label class="${on ? 'on' : ''}${may ? '' : ' off'}"><input type="checkbox" data-rvag="${esc(a.id)}" ${on ? 'checked' : ''} ${!may || (full && !on) ? 'disabled' : ''}><span>${esc(agOptLabel(ag, 'review'))}${a.built ? ' <small class="warn-t">hat mitgebaut</small>' : ''}${may ? '' : ` <small>${esc(a.release ? 'Cloud, für dieses Projekt nicht freigegeben' : a.why)}</small>`}</span></label>`; }).join('')}</fieldset>${o.agents.some(a => a.built && v.agents.includes(a.id)) ? '<div class="small rvinfo warn-t">Ein gewählter Agent hat am MR mitgebaut. Für eine echte zweite Meinung nimm einen anderen.</div>' : ''}`;
}
const rvRound = d => (d && d.round && d.round.runs.length > 1 ? d.round.runs.map(id => d.runs.find(r => r.id === id)).filter(Boolean) : null);
// Am selben Ort ist nur der erste (schwerste) Befund angehakt, der nicht «daneben» ist; der andere bleibt sichtbar und wählbar
function rvDup(run, i) {
  const d = [RV.d, (typeof DF !== 'undefined' && DF.st) || null].find(x => x && x.round && x.round.runs.includes(run.id)); if (!d) return false;
  const g = d.round.groups.find(x => x.some(([r, k]) => r === run.id && k === i)); if (!g || g.length < 2) return false;
  const first = g.find(([r, k]) => (((d.runs.find(x => x.id === r) || {}).findings || [])[k] || {}).rated !== -1) || g[0];
  return !(first[0] === run.id && first[1] === i);
}
const rvPicks = rs => rs.map(r => ({ run: r.id, only: rvOnly(r) })).filter(p => p.only.length);
function rvTeamHtml(d, rs, start, drafts) {
  const ro = d.round, live = ro.active, by = Object.fromEntries(rs.map(r => [r.id, r]));
  const who = rs.map(r => `<li><b>${esc(r.agent)}</b><span>${r.active ? '<span class="agspin"></span> prüft' : r.status === 'fertig' ? `${esc((r.grade || {}).label || 'fertig')} · ${r.findings.length} ${r.findings.length === 1 ? 'Befund' : 'Befunde'}` : esc(r.status)}${r.only_changes ? ' · nur die Änderungen' : ''}</span>
    <button type="button" class="linkish" data-arun="${r.id}">Lauf ${r.id}</button>${r.status === 'fertig' ? `<button type="button" class="linkish" data-rvedit="${r.id}">${r.findings.length ? 'Bearbeiten' : 'Befund hinzufügen'}</button>` : ''}${r.edited ? `<button type="button" class="linkish" data-rvreset="${r.id}">Original</button>` : ''}
    ${r.summary ? `<details class="small"><summary>Bericht</summary><div class="hdtxt">${esc(r.summary)}</div></details>` : ''}</li>`).join('');
  const verdict = ro.label ? `<p class="small">${ro.agree ? 'Einig' : 'Nicht einig, das strengste Urteil zählt'}: <b>${esc(ro.label)}</b></p>` : '';
  const one = (rid, i) => { const r = by[rid], x = r && r.findings[i]; if (!x) return '';
    return `<div class="rvone"><div class="rvh"><label><input type="checkbox" data-rvsel="${i}" data-rvof="${rid}" ${rvOff(r, i) ? '' : 'checked'} aria-label="In GitLab übernehmen, ${esc(r.agent)}"><span class="chip ${SEV_CHIP[x.severity] || ''}">${esc(x.severity)}</span></label><code data-copy="${esc(x.path + rvAt(x, '-'))}" title="Klick kopiert">${esc(short(x.path, 52))}${esc(rvAt(x))}</code><span class="rvby">${esc(r.agent)}</span>${rvPlaced(x)}</div><p>${esc(x.text)}</p></div>`; };
  const list = ro.groups.map(g => `<li class="${g.length > 1 ? 'same' : ''}">${g.length > 1 ? `<small class="rvsame">${g.length} Reviewer an derselben Stelle</small>` : ''}${g.map(([r, i]) => one(r, i)).join('')}</li>`).join('');
  const n = rs.reduce((s, r) => s + rvOnly(r).length, 0), stale = ro.sha && d.sha && ro.sha !== d.sha;
  const act = ro.groups.length && !live ? `<div class="tcfoot">${d.token ? `<button class="primary" data-rvdraft="team" ${n ? '' : 'disabled'} title="Ersetzt die Entwürfe, die tinyops an diesem MR angelegt hat; deine eigenen bleiben">${ic('chat')} ${n} als Entwürfe in GitLab</button>` : '<span class="small quiet">Für Entwürfe in GitLab: Review-Token unter Einstellungen → GitLab.</span>'}<button data-rvcopy="team">${ic('copy')} Kopieren</button></div>` : '';
  return `<div class="tctop">${live ? '' : start}<span class="small quiet">${rs.length} Reviewer auf ${esc(ro.sha)}${stale ? ` · MR jetzt auf ${esc(d.sha)}` : ''}</span><span class="sp"></span>${drafts}</div>
    <ul class="rvteam">${who}</ul>${verdict}${RV.edit && by[RV.edit.run] ? `<h4>Befunde von ${esc(by[RV.edit.run].agent)}</h4>${rvEditHtml()}` : `${live && ro.groups.length ? '<p class="small quiet">Noch nicht alle sind fertig. Anlegen geht, wenn die Runde vollständig ist.</p>' : ''}${list ? `<ul class="rvf">${list}</ul>` : live ? '' : '<p class="small quiet">Keiner hat einen Befund mit Ort gemeldet. Die Berichte stehen oben.</p>'}${act}`}${teRuns(rs)}`;
}

// -- Weiche: zwei Arten von Arbeit, klar benannt
function wKind(e) {
  return e.t === 'review' ? `<p class="wkind rv"><b>Review-Aufgabe</b> Arbeit von anderen. Agenten lesen nur; Befunde werden deine Entwürfe in GitLab. Nichts davon geht an einen Entwickler.</p>`
    : e.t === 'card' && !e.c.idea_id ? `<p class="wkind own"><b>Eigene Aufgabe</b> Entwickeln und Review im Wechsel. Nur der Entwickler schreibt den Code; Befunde gehen an ihn zurück, bis die Reviewer nichts Wichtiges mehr finden.</p>` : '';
}
// Alle prüfen oder Ersatz: die Wahl steht bei der Besetzung (crew.py, review_mode)
function wMode(crew) {
  const n = (crew.review || []).length; if (n < 2) return '';
  const all = crew.review_mode === 'all';
  return `<div class="wrvmode small" role="radiogroup" aria-label="Mehrere Reviewer">${[['all', 'Alle prüfen'], ['first', 'Einer prüft, die anderen sind Ersatz']].map(([k, l]) => `<label><input type="radio" name="wRvMode" value="${k}" ${(k === 'all') === all ? 'checked' : ''}> ${l}</label>`).join('')}</div>`;
}
// Wer arbeitet wo: je Rolle Recht, Arbeitsbaum, Stand und was weitergeht. Zeilen aus handover.tree (Lauf → tree)
function wWhere(e) {
  if (e.t !== 'card' || e.c.idea_id) return '';
  const rs = wRuns(e).filter(r => r.tree && !r.mr).sort((a, b) => a.id - b.id), last = new Map();
  rs.forEach(r => last.set(r.phase + ':' + r.agent, r));
  const rows = [...last.values()].sort((a, b) => a.id - b.id);
  if (!rows.length) return '';
  const warn = rows.filter(r => r.tree.warn).length, open = LS.get('weiche.where', false) || warn;
  return `<details class="wsetup wwhere" ${open ? 'open' : ''}><summary><h3>Wer arbeitet wo <small>${warn ? `<span class="warn-t">${warn} mit Hinweis</span>` : 'Rechte und Arbeitsbäume'}</small></h3></summary>
    <div class="wwt"><table><thead><tr><th>Rolle</th><th>Darf</th><th>Arbeitsbaum</th><th>Ausgangsstand</th><th>Ergebnis</th></tr></thead><tbody>${rows.map(r => { const t = r.tree;
      return `<tr><td><b>${esc(r.phase_label || r.phase)}</b><small>${esc(r.agent_name)} · <button type="button" class="linkish" data-arun="${r.id}">Lauf ${r.id}</button></small></td>
        <td><span class="chip ${t.access === 'schreibt' ? 'warn' : ''}">${esc(t.access)}</span></td><td>${esc(t.place)}<small>${esc(r.where || '')}</small></td>
        <td>${t.from ? `<code data-copy="${esc(t.from)}">${esc(short(t.from, 30))}</code>` : '–'}${t.of ? `<small>aus Lauf ${esc(t.of)}</small>` : ''}</td>
        <td>${t.branch ? `<code class="ag" data-copy="${esc(t.branch)}">${esc(short(t.branch, 30))}</code><small>${t.commits} ${t.commits === 1 ? 'Commit' : 'Commits'}${t.sha ? ', bis ' + esc(t.sha) : ''}${r.taken ? ', übernommen' : ''}</small>` : '<span class="quiet">nur Bericht und Befunde</span>'}${t.warn ? `<small class="warn-t">${esc(t.warn)}</small>` : ''}</td></tr>`; }).join('')}</tbody></table></div>
    <p class="small quiet">Weiter geht nur, was committet ist. Der nächste Agent startet auf genau diesem Branch und Commit; fehlt er an seinem Ort, startet er nicht. Auf deinen Feature-Branch kommt etwas nur mit «Übernehmen in …» im Lauf.</p></details>`;
}
document.addEventListener('toggle', ev => { const d = ev.target; if (d.classList && d.classList.contains('wwhere') && ev.isTrusted && d.contains(document.activeElement)) LS.set('weiche.where', d.open); }, true);
document.addEventListener('change', ev => {
  const t = ev.target; if (!t || !t.matches) return;
  if (t.matches('[data-rvag]') && RV.form && RV.form.v) {
    const v = RV.form.v, id = t.dataset.rvag; v.agents = v.agents.filter(x => x !== id).concat(t.checked ? [id] : []).slice(0, RV_MOST);
    rvDraw(); const again = document.querySelector(`[data-rvag="${CSS.escape(id)}"]`); if (again) again.focus(); return;
  }
  if (t.name === 'wRvMode') { const e = fEntry(WSEL); if (!e) return; const c = Object.assign({}, wCrew(e)); if (t.value === 'all') c.review_mode = 'all'; else delete c.review_mode; wCrewSave(e.id, c); }
});
