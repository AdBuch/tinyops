// 0.48: Fokus als Dashboard (dein Konzept vom 01.12.): links die Aufgaben gestapelt, in der Mitte gross die offene Aktion der
// gewählten Aufgabe mit der Timeline «Heute» (wer macht wann was, was steht an), rechts die Werkzeuge der Aufgabe und dein Tag.
// Klick auf eine Aufgabe links holt sie in die Mitte; Details gibt es über «Details», Enter oder einen zweiten Klick.
let FPICK = null;
try { FPICK = sessionStorage.getItem('tinyops.pick') || null; } catch (e) { /* egal */ }
function setPick(id) {
  FPICK = id || null;
  try { if (FPICK) sessionStorage.setItem('tinyops.pick', FPICK); else sessionStorage.removeItem('tinyops.pick'); } catch (e) { /* egal */ }
}
// Schlüssel, unter dem Läufe und Zeit eine Aufgabe kennen (Ticket-Key, Karten-ID, Helpdesk-Key)
function eKeys(e) {
  if (!e) return [];
  if (e.t === 'card') return [e.c.key, e.c.id, e.id].filter(Boolean);
  if (e.t === 'hd') return [e.h.key, 'hd:' + e.h.key, e.id];
  return [e.id];
}
const OWN_CHIP = { me: ['du bist dran', 'warn'], agent: ['Agent arbeitet', 'run'], ci: ['CI läuft', 'run'], others: ['wartet auf andere', ''], other: ['nur lesen', ''], none: ['', ''] };
function stateChip(e) {
  const n = e.d.next;
  if (n.kind === 'blocked') return ['blockiert', 'bad'];
  if (n.kind === 'done') return ['fertig', 'ok'];
  if (n.kind === 'wait' && n.owner === 'agent') {
    const r = AG().runs.find(x => x.id === (n.action || {}).run);
    return [r ? `${r.agent_name} arbeitet` : 'Agent arbeitet', 'run'];
  }
  return OWN_CHIP[n.owner] || OWN_CHIP.me;
}

// -- Timeline «Heute»
const tlHH = ts => { const d = new Date(ts * 1000); return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0'); };
function tlHtml(tl, cur) {
  if (!tl || !tl.lanes) return '';
  const span = Math.max(1800, tl.end - tl.start), pct = t => Math.max(0, Math.min(100, (t - tl.start) / span * 100));
  const keys = new Set(eKeys(cur));
  const hours = [];
  const h0 = new Date(tl.start * 1000); h0.setMinutes(0, 0, 0);
  const step = span > 9 * 3600 ? 2 : 1;
  for (let t = h0.getTime() / 1000 + 3600; t < tl.end; t += 3600) if (new Date(t * 1000).getHours() % step === 0) hours.push(t);
  const lanes = tl.lanes.filter(l => l.blocks.length || !l.me);
  const ln = lanes.map((l, li) => `<div class="tlrow${l.me ? ' me' : ''}"><div class="tlname" title="${esc(l.name)}"><i style="--lc:var(--lane${l.me ? 'me' : li % 6})"></i>${esc(l.name)}</div>
    <div class="tltrack">${l.blocks.map(b => {
      const on = !keys.size || keys.has(b.key);
      const tip = `${b.key || ''}${b.title ? ' ' + b.title : ''}: ${tlHH(b.start)}–${tlHH(b.end)}${b.kind === 'plan' ? ' (geschätzt)' : b.kind === 'wait' ? ' (wartet auf dich)' : b.kind === 'fail' ? ' (nicht fertig geworden)' : ''}`;
      return `<button type="button" class="tlb ${esc(b.kind)}${on ? '' : ' dim'}" style="left:${pct(b.start).toFixed(2)}%;width:${Math.max(.6, pct(b.end) - pct(b.start)).toFixed(2)}%;--lc:var(--lane${l.me ? 'me' : li % 6})"
        data-tlb="${esc(b.key || '')}" ${b.run ? `data-tlrun="${b.run}"` : ''} title="${esc(tip)}" aria-label="${esc(tip)}"><span>${esc(b.label || b.key || '')}</span></button>`;
    }).join('')}</div></div>`).join('');
  const nx = (tl.next || []).map(n => `<li><span class="tlat">${n.at ? 'um ' + tlHH(n.at) : 'jetzt'}</span><span><b>${esc(n.who)}</b> ${esc(n.text)}</span>
    ${n.run ? `<button type="button" class="quiet-btn" data-arun="${n.run}">Lauf ${n.run}</button>` : ''}</li>`).join('');
  const empty = !lanes.some(l => l.blocks.length);
  return `<section class="tlcard" aria-label="Heute">
    <div class="tlhead"><h3>Heute</h3><span class="small quiet">${cur ? `Hervorgehoben: ${esc(eKey(cur))}. ` : ''}Gestrichelt ist geschätzt, Orange wartet auf dich.</span></div>
    ${empty ? '<div class="small quiet">Heute noch kein Agent gelaufen und keine Zeit erfasst. Was ein Agent tut, erscheint hier mit Uhrzeit.</div>' : `<div class="tlscroll"><div class="tlgrid">
      <div class="tlhours">${hours.map(t => `<span style="left:${pct(t).toFixed(2)}%">${tlHH(t)}</span>`).join('')}</div>
      <div class="tllanes">${ln}<div class="tlnoww" aria-hidden="true"><div class="tlnow" style="left:${pct(tl.now).toFixed(2)}%"><span>${tlHH(tl.now)}</span></div></div></div></div></div>`}
    ${nx ? `<h4>Als Nächstes</h4><ol class="tlnext">${nx}</ol>` : ''}
  </section>`;
}

// -- Werkzeuge rechts: was man mit der Aufgabe in der Mitte tun kann, ohne sie zu öffnen
function toolsHtml(e) {
  if (!e) return '';
  const b = [];
  const items = e.t === 'card' ? e.c.items || [] : e.t === 'review' ? [e.r] : [];
  const br = items.find(x => x.branch) || null, mr = items.find(x => x.iid && x.ide);
  if (br) b.push(`<button type="button" class="tool" data-dcopy="${esc(br.branch)}">${ic('copy')}<span>Branch kopieren</span><small>${esc(short(br.branch, 22))}</small></button>`);
  const uu = e.t === 'card' && typeof uniOf === 'function' ? uniOf(e.c.key) : null;     // 2026.50.2: Universum vor Commit des MR
  if (uu) b.push(uniIdeBtns(uu, 'tool', true));
  if (mr && !uu) b.push(`<button type="button" class="tool" data-ide="${esc(JSON.stringify({ host: mr.host || 'gitlab', project_id: mr.project_id, iid: mr.iid }))}">${ic('ide')}<span>In IntelliJ öffnen</span><small>${esc(mrNo(mr))}</small></button>`);
  const ukey = e.t === 'card' ? e.c.key || '' : '';                 // 0.49.1: für jede Aufgabe mit Key, nicht nur mit MR
  if ((mr || ukey) && !uu) b.push(`<button type="button" class="tool" data-uni="${esc(JSON.stringify(mr ? { kind: 'mr', host: mr.host || 'gitlab', project_id: mr.project_id, iid: mr.iid, key: ukey } : { kind: 'key', key: ukey }))}">${ic('planet')}<span>Universum</span><small>Branches, Run-Configs, Umsysteme</small></button>`);
  if (ukey) b.push(`<button type="button" class="tool" data-nbr="${esc(JSON.stringify({ key: ukey, src: nbSrc(e) }))}">${ic('branch')}<span>Branch anlegen</span><small>${esc(short(nbName(ukey), 22))}</small></button>`);
  if (e.t === 'card' && e.d.phase >= 4 && e.d.phase <= 6) b.push(`<button type="button" class="tool" data-dtest="${esc(e.id)}">${ic('play')}<span>Jetzt testen</span><small>Prüfliste</small></button>`);
  if (typeof rvOk === 'function' && rvOk(e)) b.push(`<button type="button" class="tool" data-rvfx="${esc(e.id)}">${ic('users')}<span>${e.t === 'card' ? 'Co-Review mit Agent' : 'Review mit Agent'}</span></button>`);
  if (e.t !== 'review') b.push(state.flow.pinned === e.id ? `<button type="button" class="tool" data-fpin="">${ic('clock')}<span>Zeit läuft</span><small>Fokus lösen</small></button>`
    : `<button type="button" class="tool" data-fpin="${esc(e.id)}">${ic('clock')}<span>Zeit starten</span><small>anheften</small></button>`);
  if (state.focus && e.t !== 'review') b.push(`<button type="button" class="tool" data-fsess="${esc(e.id)}">${ic('flame')}<span>Fokus-Sitzung</span></button>`);
  b.push(`<button type="button" class="tool" data-fopen="${esc(e.id)}">${ic('list')}<span>Details</span><kbd>Enter</kbd></button>`);
  if (F().ideas) b.push(`<button type="button" class="tool" data-fidea="1">${ic('bulb')}<span>Idee festhalten</span><kbd>i</kbd></button>`);
  b.push(`<button type="button" class="tool" data-cmd="1">${ic('search')}<span>Befehl suchen</span><kbd>Ctrl K</kbd></button>`);
  return `<section class="rcard tools" aria-label="Werkzeuge"><h3>Werkzeuge <small>${esc(eKey(e))}</small></h3>${b.join('')}</section>`;
}

// -- Dein Tag: Fokuszeit und wie lange fertige Agenten auf dich warteten (soll sinken)
function dayHtml(tl) {
  if (!tl) return '';
  const m = s => s == null ? '–' : s < 3600 ? Math.round(s / 60) + ' min' : (s / 3600).toFixed(1).replace('.', ',') + ' h';
  const w = tl.wait || {}, better = w.today != null && w.yesterday != null ? (w.today < w.yesterday ? 'ok' : w.today > w.yesterday ? 'bad' : '') : '';
  return `<dl class="dday"><dt>Fokuszeit heute</dt><dd>${m(tl.focus_secs)}</dd>
    <dt title="Median, wie lange ein fertiger Lauf heute auf deine Freigabe oder den nächsten Schritt wartete">Agenten warteten auf dich</dt>
    <dd class="${better}">${m(w.today)}${w.yesterday != null ? ` <small>(gestern ${m(w.yesterday)})</small>` : ''}</dd>
    ${w.now ? `<dt>Warten gerade</dt><dd class="warn">${w.now} Lauf${w.now === 1 ? '' : 'e'}</dd>` : ''}</dl>`;
}

// -- Agent in der Mitte: wartet ein Lauf auf dich, steht hier, was er sagt, und der Weg in den richtigen Reiter
function heroRunHtml(e) {
  const n = e.d.next, id = (n.action || {}).run;
  const r = id && AG().runs.find(x => x.id === id);
  if (!r) return '';
  const fs = (r.phase === 'review' ? r.findings || [] : []);
  const crit = r.criteria || [], ok = (r.ak || {}).ok || 0;
  const brief = r.review_brief && r.review_brief.short ? r.review_brief.short : (r.summary || '').split('\n').find(l => l.trim() && !l.startsWith('#')) || '';
  const tab = r.question ? 'talk' : r.active ? 'log' : fs.length ? 'find' : crit.length ? 'crit' : 'chg';
  return `<div class="hrun"><div class="hrunh"><span class="chip ${r.active ? 'run' : ''}">${esc(r.phase_label || '')}</span><b>${esc(r.agent_name)}</b><span class="small quiet">Lauf ${r.id} · ${esc(r.status)}${r.secs ? ' · ' + fmtSecs(r.secs) : ''}</span></div>
    ${brief ? `<p class="hrunb">${esc(brief.slice(0, 300))}</p>` : ''}
    ${fs.length ? `<ul class="rvf hrunf">${fs.slice(0, 4).map(f => `<li><div class="rvh"><span class="chip ${SEV_CHIP[f.severity] || ''}">${esc(f.severity)}</span><code>${esc(short(f.path, 40))}${f.line ? ':' + f.line : ''}</code></div><div class="rvt">${esc(f.text)}</div></li>`).join('')}</ul>${fs.length > 4 ? `<div class="small quiet">und ${fs.length - 4} weitere</div>` : ''}` : ''}
    ${crit.length ? `<div class="small">Kriterien: ${ok} von ${crit.length} erfüllt gemeldet</div>` : ''}
    <div class="row" style="gap:8px;margin-top:8px;flex-wrap:wrap"><button type="button" data-hrun="${r.id}" data-htab="${tab}">${r.question ? 'Frage beantworten' : fs.length ? 'Review-Punkte wählen' : crit.length ? 'Kriterien und Freigabe' : 'Lauf öffnen'}</button>
      ${tab !== 'log' ? `<button type="button" class="quiet-btn" data-hrun="${r.id}" data-htab="log">Log</button>` : ''}</div></div>`;
}

document.addEventListener('click', ev => {
  const t = ev.target; if (!t.closest) return;
  const cp = t.closest('[data-dcopy]'); if (cp) { copyText(cp.dataset.dcopy, 'Branch kopiert'); return; }
  const tst = t.closest('[data-dtest]');
  if (tst) { openFx(tst.dataset.dtest); setTimeout(() => { const s = document.querySelector('#fx .tc, #fx [data-tcstart]'); if (s) s.scrollIntoView({ block: 'start' }); }, 250); return; }
  const hr = t.closest('[data-hrun]'); if (hr) { RUNTAB[+hr.dataset.hrun] = hr.dataset.htab; openRunDlg(+hr.dataset.hrun); return; }
  const pk = t.closest('[data-fpick]'); if (pk) { setPick(pk.dataset.fpick); renderFocus(); return; }
  const tb = t.closest('[data-tlb]');
  if (tb) {
    if (tb.dataset.tlrun) { openRunDlg(+tb.dataset.tlrun); return; }
    const e = focusEntries().find(x => eKeys(x).includes(tb.dataset.tlb));
    if (e) { setPick(e.id); renderFocus(); } else if (tb.dataset.tlb) toast(tb.title);
  }
});
