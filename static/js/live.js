// 0.48: Aktualisieren ohne Neuladen. Der Server meldet über /api/events (Server-Sent Events), wenn sich Läufe ändern; dann holt die
// Seite den Stand. Solange die Verbindung steht, fragt sie nicht mehr selbst alle 5 s nach. Bricht sie ab, gilt wieder das alte Nachfragen.
let LIVE = false, LIVE_ES = null, LIVE_T = null;
function liveKick() {
  clearTimeout(LIVE_T);
  LIVE_T = setTimeout(() => {
    const ae = document.activeElement;
    if ($('agDlg').open || (ae && ae.dataset && ae.dataset.aassign) || (state && state.sync && state.sync.running)) return;   // das Panel holt sich selbst nach
    load();
    if (typeof uniLoad === 'function' && UNI) uniLoad();
  }, 700);
}
function liveStart() {
  if (!window.EventSource || LIVE_ES) return;
  try { LIVE_ES = new EventSource('/api/events'); } catch (e) { return; }
  LIVE_ES.addEventListener('hello', () => { LIVE = true; });
  LIVE_ES.addEventListener('change', liveKick);
  LIVE_ES.onerror = () => { LIVE = false; };      // der Browser verbindet sich selbst wieder (retry: 3000)
}
