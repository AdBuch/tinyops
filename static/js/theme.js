// 0.49: Darstellung je Gerät: wie das System, Hell (bisher), Dunkel, Bahnhof (Abfahrtstafel: Papier, Tinte, eine schwere Linie,
// Zuricc-Schrift, Rauten statt Punkte). Nur im Browser gespeichert; geht auch auf gekoppelten Geräten, ändert keine Einstellungen.
const THEMES = [['auto', 'Wie das System'], ['light', 'Hell'], ['dark', 'Dunkel'], ['bahnhof', 'Bahnhof']];
const THEME_COLOR = { light: '#2747d6', dark: '#171b22', bahnhof: '#EFEDE8' };
function themeGet() { const t = LS.get('theme', 'auto'); return THEMES.some(x => x[0] === t) ? t : 'auto'; }
function themeSet(t) {
  if (!THEMES.some(x => x[0] === t)) t = 'auto';
  LS.set('theme', t);
  if (t === 'auto') delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = t;
  const m = document.querySelector('meta[name=theme-color]');
  if (m) m.content = THEME_COLOR[t] || (matchMedia('(prefers-color-scheme: dark)').matches ? THEME_COLOR.dark : THEME_COLOR.light);
  const b = $('themeBtn'); if (b) b.title = 'Darstellung: ' + THEMES.find(x => x[0] === t)[1] + ' (wechseln)';
  if ($('themeMenu')) themeMenuDraw();
}
function themeMenuDraw() {
  const cur = themeGet();
  $('themeMenu').innerHTML = THEMES.map(([k, l]) => `<button type="button" role="menuitemradio" aria-checked="${k === cur}" data-theme-set="${k}"><i class="sw sw-${k}"></i>${esc(l)}</button>`).join('');
}
function themeMenu(open) {
  const m = $('themeMenu');
  if (open === undefined) open = m.hidden;
  if (open) themeMenuDraw();
  m.hidden = !open; $('themeBtn').setAttribute('aria-expanded', String(open));
  if (open) (m.querySelector('[aria-checked=true]') || m.querySelector('button')).focus();
}
document.addEventListener('click', ev => {
  const t = ev.target.closest && ev.target.closest('#themeBtn,[data-theme-set]');
  if (!t) { if ($('themeMenu') && !$('themeMenu').hidden) themeMenu(false); return; }
  if (t.id === 'themeBtn') return themeMenu();
  themeSet(t.dataset.themeSet); themeMenu(false); $('themeBtn').focus();
});
document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && $('themeMenu') && !$('themeMenu').hidden) { themeMenu(false); $('themeBtn').focus(); } });
themeSet(themeGet());
