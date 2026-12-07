// 2026.49.9: Branch aus dem Ticket (Wunsch vom 04.12.). «Branch anlegen» bei einer Aufgabe mit Ticket-Key: Name nach Muster
// (Universen → Varianten, Standard feature/{key}), in den angehakten Repos, lokal vom Ziel-Branch. tinyops schaltet nicht um und pusht nie;
// der Push-Befehl steht zum Kopieren da. Welche Repos du je Jira-Projekt anhakst, merkt sich dieser Browser.
let NB = null;
const nbProj = key => String(key || '').split('-')[0];
// Repo des MR der Aufgabe als Vorwahl; Name für die Vorschau im Knopf aus dem Muster, das die Universen schon geladen haben
function nbSrc(e) { const mr = ((e && e.t === 'card' && e.c.items) || []).find(x => x.iid && x.project_id != null); return mr ? { kind: 'mr', host: mr.host || 'gitlab', project_id: mr.project_id, iid: mr.iid } : {}; }
const nbName = key => String((typeof UNI !== 'undefined' && UNI && UNI.new_branch_pattern) || 'feature/{key}').replace('{key_lower}', key.toLowerCase()).replace('{key}', key);
async function openNewBranch(o) {
  NB = { o, prep: null, res: null, err: '' };
  $('nbDlgBody').innerHTML = '<div class="quiet">Lese Repos und Branches …</div>';
  $('nbDlg').showModal();
  try { NB.prep = await api('GET', '/api/branch/new?' + new URLSearchParams({ key: o.key, src: JSON.stringify(o.src || {}) })); }
  catch (e) { NB.err = e.message; }
  if (NB.prep) {
    const mem = LS.get('nbRepos:' + nbProj(o.key), []);
    NB.prep.repos.forEach(r => { r.on = r.pick || mem.includes(r.name); });
  }
  nbDraw();
}
const NB_WHY = { mr: 'Repo des MR', aggregator: 'aus dem Aggregator', projekt: 'Projekt' };
function nbDraw() {
  const P = NB.prep, R = NB.res;
  const head = `<h2 style="margin-top:0">${ic('branch')} Branch anlegen${NB.o.key ? ' für ' + esc(NB.o.key) : ''}</h2>`;
  if (NB.err) { $('nbDlgBody').innerHTML = head + `<div class="banner bad">${esc(NB.err)}</div><div class="row" style="margin-top:12px"><button data-nbclose="1">Schliessen</button></div>`; return; }
  if (R) {
    $('nbDlgBody').innerHTML = head + `<div class="small"><code>${esc(R.name)}</code></div>
      <ul class="nbres">${R.results.map(x => `<li class="${x.ok ? 'ok-t' : 'bad-t'}"><b>${esc(x.name)}</b>: ${esc(x.state)}${x.base ? ` <span class="quiet">von <code>${esc(x.base)}</code></span>` : ''}${x.note ? `<div class="quiet small">${esc(x.note)}</div>` : ''}</li>`).join('')}</ul>
      ${R.push ? `<div class="small quiet" style="margin-top:8px">Gepusht hat tinyops nichts. Wenn du so weit bist:</div><pre class="log nbpush">${esc(R.push)}</pre>` : ''}
      <div class="row" style="margin-top:12px">${R.push ? `<button class="primary" data-copy="${esc(R.push)}">${ic('copy')} Push-Befehl kopieren</button>` : ''}<button data-nbclose="1">Schliessen</button></div>`;
    return;
  }
  const rows = P.repos.length ? P.repos.map((r, i) => `<label class="nbrow">
      <input type="checkbox" data-nbon="${i}" ${r.on ? 'checked' : ''} aria-label="${esc(r.name)}">
      <span><b>${esc(r.name)}</b> <span class="quiet small">${esc(NB_WHY[r.why] || '')}${r.current ? ' · ausgecheckt: ' + esc(r.current) : ''}</span>
        ${r.exists ? `<span class="chip">${r.exists === 'lokal' ? 'gibt es schon' : 'gibt es auf origin'}</span>` : ''}</span>
      <span class="small">von <input data-nbtgt="${i}" value="${esc(r.target)}" list="nbT${i}" spellcheck="false" aria-label="Ziel-Branch für ${esc(r.name)}"><datalist id="nbT${i}">${r.branches.map(b => `<option value="${esc(b)}">`).join('')}</datalist></span>
    </label>`).join('') : '<div class="empty small">Kein Repo gefunden. Einstellungen → IntelliJ und Review-Umgebung → Pfad je Projekt, oder einen Aggregator unter Universen → Varianten.</div>';
  $('nbDlgBody').innerHTML = head + `
    <label class="small" style="display:grid;gap:3px"><b>Name</b><input id="nbName" value="${esc(P.name)}" spellcheck="false" style="font-family:var(--mono)"><span class="quiet">Muster <code>${esc(P.pattern)}</code> (Universen → Varianten).</span></label>
    <div class="nbrepos">${rows}</div>
    <label class="small row" style="margin-top:8px"><input type="checkbox" id="nbFetch" ${LS.get('nbFetch', true) ? 'checked' : ''}> Ziel-Branch vorher abholen (<code>git fetch origin &lt;ziel&gt;</code>)</label>
    <div class="small quiet">Lokal angelegt, dein Checkout bleibt, wo er ist. Gepusht wird nicht; den Befehl bekommst du danach zum Kopieren.</div>
    <div class="row" style="margin-top:12px"><button class="primary" id="nbGo" ${P.repos.length ? '' : 'disabled'}>${ic('branch')} Anlegen</button><button data-nbclose="1">Abbrechen</button></div>`;
}
function nbRead() {
  if (!NB || !NB.prep) return;
  NB.prep.repos.forEach((r, i) => { const c = document.querySelector(`[data-nbon="${i}"]`), t = document.querySelector(`[data-nbtgt="${i}"]`); if (c) r.on = c.checked; if (t) r.target = t.value.trim(); });
  if ($('nbName')) NB.prep.name = $('nbName').value.trim();
}
document.addEventListener('click', async ev => {
  const t = ev.target.closest && ev.target.closest('[data-nbr],#nbGo,[data-nbclose]');
  if (!t) return;
  if (t.dataset.nbr) { ev.preventDefault(); return openNewBranch(JSON.parse(t.dataset.nbr)); }
  if (t.dataset.nbclose) return $('nbDlg').close();
  if (t.id === 'nbGo') {
    nbRead();
    const sel = NB.prep.repos.filter(r => r.on);
    if (!sel.length) return toast('Mindestens ein Repo anhaken.');
    LS.set('nbRepos:' + nbProj(NB.o.key), sel.map(r => r.name));
    LS.set('nbFetch', $('nbFetch').checked);
    await busy(t, 'Lege an …', async () => {
      try {
        NB.res = await post('/api/branch/new', { key: NB.o.key, name: NB.prep.name, src: NB.o.src || {}, fetch: $('nbFetch').checked,
          repos: sel.map(r => ({ path: r.path, target: r.target })) });
        nbDraw();
      } catch (e) { toast(e.message); }
    });
  }
});
