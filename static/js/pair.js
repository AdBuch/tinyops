// App und Handy: als App installieren, Geräte koppeln.
// 0.36: tinyops als App (PWA) und Handy koppeln
const PWA = { prompt: null, installed: window.matchMedia && matchMedia('(display-mode: standalone)').matches };
window.addEventListener('beforeinstallprompt', ev => { ev.preventDefault(); PWA.prompt = ev; if ($('app-install')) { $('app-install').disabled = false; $('app-inst-msg').textContent = 'Öffnet tinyops in einem eigenen Fenster, mit Symbol im Dock oder Startmenü.'; } });
window.addEventListener('appinstalled', () => { PWA.prompt = null; PWA.installed = true; toast('tinyops ist als App installiert.'); });
if ('serviceWorker' in navigator && window.isSecureContext && !navigator.webdriver) navigator.serviceWorker.register('/sw.js').catch(() => { /* ohne App-Hülle geht es auch */ });
let appCodeT = null;
async function appDevices() {
  const box = $('app-devs'); if (!box) return;
  try {
    const r = await api('GET', '/api/pair/devices');
    box.innerHTML = r.devices.length ? `<b class="small">Gekoppelte Geräte</b><ul class="devlist">${r.devices.map(d => `<li><span>${esc(d.name)}</span><span class="quiet small">gekoppelt ${fmtDay(d.created)} · zuletzt ${d.last_seen ? devAgo(d.last_seen) : 'nie'}</span><button data-devrm="${d.id}">Entfernen</button></li>`).join('')}</ul>`
      : '<div class="small quiet">Noch kein Gerät gekoppelt.</div>';
  } catch (e) { box.innerHTML = `<div class="small quiet">${esc(e.message)}</div>`; }
}
const fmtDay = ts => new Date(ts * 1000).toLocaleDateString('de-CH');
const devAgo = ts => { const m = Math.round((Date.now() / 1000 - ts) / 60); return m < 2 ? 'gerade' : m < 60 ? `vor ${m} min` : m < 1440 ? `vor ${Math.round(m / 60)} h` : fmtDay(ts); };
function wireApp() {
  if (!$('app-code')) return;
  appDevices();
  $('app-install').onclick = async () => { if (!PWA.prompt) return; PWA.prompt.prompt(); try { await PWA.prompt.userChoice; } catch (e) { /* egal */ } PWA.prompt = null; $('app-install').disabled = true; };
  $('app-code').onclick = async () => {
    try {
      const r = await post('/api/pair/start', {}), url = (r.phone_url || val('app-phone') || 'https://<Adresse>') + '/pair';
      clearInterval(appCodeT);
      const tick = () => { const s = r.expires - Math.floor(Date.now() / 1000); const el = $('app-cdown'); if (!el) { clearInterval(appCodeT); return; }
        if (s <= 0) { $('app-codebox').innerHTML = '<div class="small quiet">Code abgelaufen. Bei Bedarf einen neuen erzeugen.</div>'; clearInterval(appCodeT); appDevices(); return; }
        el.textContent = `noch ${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
      // 0.39: QR-Code (Prüfbericht r36-05): Kamera aufs Bild, der Code steht dann schon im Feld
      $('app-codebox').innerHTML = `<div class="paircode${r.qr ? ' withqr' : ''}">${r.qr ? `<div class="pqr" title="Mit der Kamera des Handys scannen">${r.qr}</div>` : ''}<div><div class="pc">${esc(r.code)}</div><div class="small">${r.qr ? 'Mit der Kamera scannen, oder auf' : 'Auf'} dem Handy öffnen: <b>${esc(url)}</b> <button class="quiet-btn" id="app-cpy">kopieren</button><br>${r.qr ? 'Der Code steht nach dem Scannen schon im Feld' : 'Code eintippen'}. Gilt einmal, <span id="app-cdown"></span>.</div>
        ${r.phone_url ? '' : '<div class="small" style="color:var(--warn)">Oben noch die Adresse fürs Handy eintragen und speichern, sonst lässt tinyops das Handy nicht herein.</div>'}</div></div>`;
      $('app-cpy').onclick = () => copyText(url, 'Adresse');
      tick(); appCodeT = setInterval(tick, 1000);
      const poll = setInterval(() => { if (!$('app-cdown')) { clearInterval(poll); return; } appDevices(); }, 5000);
    } catch (e) { toast(e.message); }
  };
  $('app-devs').onclick = async ev => {
    const b = ev.target.closest('[data-devrm]'); if (!b) return;
    if (!confirm('Dieses Gerät entfernen? Es sieht tinyops danach nicht mehr, bis du es neu koppelst.')) return;
    try { await post('/api/pair/revoke', { id: +b.dataset.devrm }); appDevices(); toast('Gerät entfernt'); } catch (e) { toast(e.message); }
  };
}

// 0.46: Zugriff aus dem Netz (Wunsch: «alles, was nicht 127.0.0.1 ist, vorerst nur mit Accesskey»). Ohne Schlüssel bleibt tinyops auf diesem Rechner.
function accessHtml() {
  const a = S.access || {}, l = S.listen || {};
  const want = a.network ? (a.bind || '0.0.0.0') : '127.0.0.1';
  const restart = !S.demo && (l.bind !== want || (a.network && a.key && a.key.set && !l.key));
  return `<h3 style="margin:18px 0 6px">Zugriff aus dem Netz</h3>
    <div class="small quiet">Ohne Tailscale oder Proxy: das Handy im selben WLAN oder VPN öffnet tinyops direkt über die Adresse dieses Rechners. Dafür braucht es einen Zugangsschlüssel; ohne ihn lässt tinyops niemanden von aussen herein. Gekoppelte Geräte (oben) gehen auch so. Dieser Rechner selbst braucht keinen Schlüssel.</div>
    <label class="check" style="margin-top:8px"><input type="checkbox" id="acc-net" ${a.network ? 'checked' : ''} ${S.demo ? 'disabled' : ''}>
      <span><strong>Aus dem Netz erreichbar</strong> <span class="quiet small">(nur mit Zugangsschlüssel oder gekoppeltem Gerät)</span></span></label>
    <div class="ferr" data-err="access.network"></div>
    ${field('acc-only', 'Nur auf diesen Adressen (optional)', (a.only || []).join(', '), { ph: 'z. B. die Adresse deines VPN', err: 'access.only', help: 'Zum Beispiel nur im VPN: die Adresse dieses Rechners im VPN eintragen. Dieser Rechner selbst (127.0.0.1) geht immer. Leer heisst alle Adressen.' })}
    <div class="row" style="margin:8px 0;align-items:center;gap:10px"><span class="small" id="acc-state">Zugangsschlüssel: ${a.key && a.key.set ? `<b class="ok-t">gespeichert</b> <span class="quiet">(${esc(a.key.source)})</span>` : '<b class="warn-t">keiner</b>'}</span>
      <button id="acc-key" ${S.demo ? 'disabled title="Im Demo-Modus aus"' : ''}>${a.key && a.key.set ? 'Neuen Schlüssel erzeugen' : 'Schlüssel erzeugen'}</button></div>
    <div id="acc-keybox"></div>
    ${field('acc-hosts', 'Weitere Namen dieses Rechners (optional)', (a.allowed_hosts || []).join(', '), { ph: 'mein-rechner.local', err: 'access.allowed_hosts', help: 'Nur nötig, wenn das Handy einen Namen statt der IP-Adresse benutzt. Die IP-Adresse, über die es kommt, erlaubt tinyops von selbst.' })}
    <div class="small">Läuft gerade auf <code>${esc(l.bind || '127.0.0.1')}:${esc(S.server.port)}</code>${l.lan && l.lan.length ? ` · Adressen dieses Rechners: ${l.lan.map(x => `<code>${esc(x)}</code>`).join(', ')}` : ''}</div>
    ${restart ? `<div class="banner warn small" style="margin-top:8px">Gespeichert, gilt nach dem Neustart. <button id="acc-restart">Jetzt neu starten</button></div>` : ''}`;
}
document.addEventListener('click', async ev => {
  const t = ev.target;
  if (t.id === 'acc-key') {
    if (S.access && S.access.key && S.access.key.set && !confirm('Neuen Schlüssel erzeugen? Der alte gilt nach dem Neustart nicht mehr; Geräte, die ihn benutzen, brauchen den neuen Link.')) return;
    try {
      const r = await post('/api/settings/access_key', {});
      S.access.key = { set: true, source: Object.values(r.where || {})[0] || r.where || '' };
      $('acc-state').innerHTML = 'Zugangsschlüssel: <b class="ok-t">gespeichert</b>'; $('acc-key').textContent = 'Neuen Schlüssel erzeugen';
      $('acc-keybox').innerHTML = `<div class="paircode${r.qr ? ' withqr' : ''}">${r.qr ? `<div class="pqr" title="Mit der Kamera des Handys scannen">${r.qr}</div>` : ''}<div>
        <div class="small">Schlüssel: <code>${esc(r.key)}</code> <button class="quiet-btn" id="acc-cpy">${ic('copy')} Kopieren</button></div>
        ${r.urls.map(x => `<div class="small"><code style="overflow-wrap:anywhere">${esc(x)}</code></div>`).join('')}
        <div class="small quiet" style="margin-top:6px">Einmal auf dem Handy öffnen (oder den QR-Code scannen); danach merkt es sich den Zugang. Der Schlüssel steht hier nur jetzt. Gilt nach dem Neustart; «Aus dem Netz erreichbar» anhaken und speichern.</div></div></div>`;
      $('acc-cpy').onclick = () => copyText(r.key, 'Schlüssel');
      toast('Schlüssel gespeichert');
    } catch (e) { toast(e.message); }
  }
  if (t.id === 'acc-restart') {
    if (!confirm('tinyops jetzt neu starten? Die Seite verbindet sich danach von selbst wieder.')) return;
    try { await post('/api/settings/restart', {}); toast('tinyops startet neu …'); } catch (e) { toast(e.message); }
  }
});

