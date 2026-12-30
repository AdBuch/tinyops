"""Oberfläche im echten Browser (0.33): Playwright gegen den Demo-Server.

Deckt ab, was sonst von Hand in der Prüfliste stand: Ansichten laden ohne JavaScript-Fehler, Handy-Breite ohne seitliches
Scrollen, Agenten-Zyklus mit Freigabe, «Kurz vorab», Prompt ansehen/bearbeiten, Testsitzung in Prüfen, Einstellungen.
Ohne Playwright (pip install playwright && python -m playwright install chromium) werden die Tests übersprungen.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

try:
    from playwright.sync_api import sync_playwright
except ImportError:                     # pragma: no cover - je nach Umgebung
    sync_playwright = None

REPORT = "## Kurz\nRetry mit Backoff bei 429.\n\n## Was und warum\n- `core/retry.py` – RetryPolicy – damit 429 nicht abbricht\n\n## Zuerst ansehen\nDie Schleife.\n"
WORK = ("mkdir -p core && printf 'x = 1\\n' > core/retry.py && echo n > notes.txt && git add -A && "
        "git -c user.name=A -c user.email=a@x commit -qm retry; tinyops-check true; tinyops-ak 1 erfüllt 'Test grün'; "
        "tinyops-manual 'Import mit 429 starten' 'Kein Abbruch'; printf '%s' | tinyops-report" % REPORT.replace("'", "").replace("\n", "\\n"))

_srv = _url = _dir = _pw = _browser = None


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def setUpModule():
    global _srv, _url, _dir, _pw, _browser
    if sync_playwright is None:
        raise unittest.SkipTest("Playwright fehlt (pip install playwright && python -m playwright install chromium)")
    _dir = Path(tempfile.mkdtemp(prefix="tinyops-ui-"))
    ws = _dir / "ws" / "dlp-core"
    ws.mkdir(parents=True)
    for cmd in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A"]):
        subprocess.run(cmd, cwd=ws, check=True)
    (ws / "README").write_text("a\n")
    subprocess.run(["git", "add", "-A"], cwd=ws, check=True)
    subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@x", "commit", "-qm", "init"], cwd=ws, check=True)
    port = _free_port()
    cfg = {"data_dir": str(_dir / "data"), "port": port, "time": {"enabled": True}, "connections": [], "ide_command": "true {path}",
           "projects": [{"id": 1, "name": "dlp-core", "data_class": "internal"}, {"id": 2, "name": "dlp-ui", "data_class": "internal"}],
           "agents": [{"id": "ui", "name": "UI-Agent", "kind": "custom", "connection": "local", "workspace_root": str(_dir / "ws"),
                       "cloud": False, "command": WORK}]}
    (_dir / "config.json").write_text(json.dumps(cfg))
    env = dict(os.environ, TINYOPS_NO_WATCHDOG="1", TINYOPS_HOME=str(_dir / "home"))
    _srv = subprocess.Popen([sys.executable, str(ROOT / "server.py"), "--demo", "--config", str(_dir / "config.json")], cwd=ROOT, env=env,
                            stdout=open(_dir / "server.log", "w"), stderr=subprocess.STDOUT)
    _url = "http://127.0.0.1:%d/" % port
    for _ in range(100):
        try:
            urllib.request.urlopen(_url, timeout=1)
            break
        except OSError:
            if _srv.poll() is not None:
                break
            time.sleep(0.2)
    else:
        raise RuntimeError("Demo-Server startet nicht: %s" % (_dir / "server.log").read_text()[-2000:])
    if _srv.poll() is not None:
        raise RuntimeError("Demo-Server beendet: %s" % (_dir / "server.log").read_text()[-2000:])
    _pw = sync_playwright().start()
    try:
        _browser = _pw.chromium.launch()
    except Exception as e:              # Chromium nicht installiert
        _pw.stop()
        _srv.terminate()
        raise unittest.SkipTest("Chromium für Playwright fehlt: %s" % str(e)[:200])


def tearDownModule():
    if _browser:
        _browser.close()
    if _pw:
        _pw.stop()
    if _srv:
        _srv.terminate()
        try:
            _srv.wait(5)
        except subprocess.TimeoutExpired:
            _srv.kill()


class UiCase(unittest.TestCase):
    width, height = 1280, 900

    def setUp(self):
        self.ctx = _browser.new_context(viewport={"width": self.width, "height": self.height})
        self.pg = self.ctx.new_page()
        self.errors = []
        self.pg.on("pageerror", lambda e: self.errors.append(str(e)))
        self.pg.goto(_url)
        self.wait_js("!!document.querySelector('.tab') && typeof AG === 'function' && !!AG()", 15000)
        self.pg.keyboard.press("Escape")

    def tearDown(self):
        self.ctx.close()
        self.assertEqual(self.errors, [], "JavaScript-Fehler im Browser")

    def wait_js(self, expr, timeout=8000):
        """Wie wait_for_function, aber über evaluate: die CSP von tinyops verbietet eval (also wait_for_function mit Text)."""
        end = time.time() + timeout / 1000
        while time.time() < end:
            try:
                if self.pg.evaluate("() => { try { return !!(%s); } catch (e) { return false; } }" % expr):
                    return
            except Exception:
                pass
            self.pg.wait_for_timeout(150)
        self.fail("Wartete vergeblich auf: " + expr)

    VIEWS = {"Fokus": ("focus", "viewFocus"), "Reviews": ("reviews", "viewReviews"), "Board": ("board", "viewBoard"), "Workspaces": ("ws", "viewWs"), "Listen": ("overview", "viewOverview"),
             "Zeit": ("time", "viewTime"), "Prüfen": ("qa", "viewQa"), "Einstellungen": ("settings", "viewSettings")}

    def tab(self, name):
        """Ansicht wechseln wie ein Mensch: sichtbaren Reiter (oben) oder Knopf der unteren Leiste (Handy) anklicken."""
        v, box = self.VIEWS[name]
        btn = self.pg.locator('.tab[data-view="%s"]:visible, .bn[data-view="%s"]:visible' % (v, v)).first
        if btn.count():
            btn.click()
        else:                               # auf dem Handy nicht in der unteren Leiste: über die Adresse
            self.pg.evaluate("location.hash = '#%s'; setView && setView('%s')" % (v, v))
        self.wait_js("!document.getElementById('%s').hidden" % box)
        self.pg.wait_for_timeout(400)

    def wait_run(self, n=60):
        for _ in range(n):
            st = self.pg.evaluate("post('/api/agents/refresh', {}).then(load).then(() => AG().runs.length ? AG().runs[0].status : '')")
            if st and st not in ("läuft", "zugewiesen"):
                return st
            self.pg.wait_for_timeout(500)
        return st


class Views(UiCase):
    def test_focus_hero_with_pictograms(self):
        pg = self.pg
        pg.wait_for_selector(".hero .htitle", state="visible")
        self.assertTrue(pg.locator(".hero .htitle").first.is_visible())
        self.assertGreater(pg.locator(".hero .hpics svg.pic").count(), 0)          # Repo und Branch als Piktogramm (0.32)
        self.assertGreater(pg.locator(".fm svg.pic").count() + pg.locator(".picn svg.pic").count(), 0)
        pg.wait_for_selector(".hero .hwork h4")                                    # 0.36: Arbeitsfläche statt nur Titel
        self.assertIn("Worum es geht", pg.locator(".hero .hwork").inner_text())

    def test_no_projectron_left(self):
        for name in ("Zeit", "Einstellungen"):                                              # E1 (0.34): nur noch BCS
            self.tab(name)
            txt = self.pg.locator("#" + self.VIEWS[name][1]).inner_text()
            self.assertNotIn("MCP", txt, name)
            self.assertNotIn("Projectron", txt, name)

    def test_all_tabs_render(self):
        for name in self.VIEWS:
            self.tab(name)
            box = self.VIEWS[name][1]
            self.assertTrue(self.pg.locator("#" + box).is_visible(), name)
            self.assertGreater(len(self.pg.locator("#" + box).inner_text().strip()), 20, "%s ist leer" % name)

    def test_settings_sections_have_help(self):
        pg = self.pg
        self.tab("Einstellungen")
        self.wait_js("document.querySelectorAll('#viewSettings section').length > 5")
        sects = pg.evaluate("[...document.querySelectorAll('#viewSettings section[id]')].map(s => [s.id, !!s.querySelector('details.help')])")
        self.assertGreater(len(sects), 10)
        self.assertEqual([sid for sid, has in sects if not has], [], "Abschnitte ohne Hilfe")
        self.assertTrue(pg.locator("#st-save").is_disabled())                 # Demo: Speichern aus, mit Hinweis
        self.assertIn("Speichern ist ausgeschaltet", pg.locator("#viewSettings").inner_text())


class Detail(UiCase):
    def test_keys_open_detail_with_history_and_close(self):
        pg = self.pg
        pg.wait_for_selector("#viewFocus [data-fid]")
        pg.locator("body").click(position={"x": 5, "y": 300})
        on = "[...document.querySelectorAll('#fList [data-fid]')].findIndex(r => r.classList.contains('on'))"
        i0 = pg.evaluate(on)
        pg.keyboard.press("j")
        pg.keyboard.press("j")
        pg.keyboard.press("k")
        self.assertEqual(pg.evaluate(on), i0 + 1)                                           # 0.48: j/k wählen links, die Mitte folgt
        self.assertEqual(pg.evaluate("document.querySelector('#fList .frow.on').dataset.fid"), pg.evaluate("document.querySelector('#fHero [data-fid]').dataset.fid"))
        pg.keyboard.press("i")
        pg.wait_for_selector("#ideaDlg[open]")                                               # i: Idee festhalten
        self.assertEqual(pg.evaluate("document.activeElement.id"), "ideaQuick")
        pg.keyboard.press("Escape")
        self.wait_js("!document.getElementById('ideaDlg').open")
        pg.locator("body").click(position={"x": 5, "y": 300})                              # Fokus aus dem Dialog zurück auf die Seite
        self.wait_js("!/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)")
        pg.keyboard.press("n")
        self.wait_js("document.activeElement.id === 'fAdd'")                                 # n: neue Aufgabe
        pg.locator("body").click(position={"x": 5, "y": 300})
        pg.keyboard.press("Enter")
        self.wait_js("!document.getElementById('fx').hidden")                               # Enter öffnet das Detail
        self.assertIn("Verlauf", pg.locator("#fx").inner_text())
        txt = pg.locator("#fx").inner_text()
        for w in ("Planen", "Testen", "Fertig", "MRs und Branches", "Teilschritte"):                 # Stationen, MRs, Teilschritte
            self.assertIn(w, txt)
        pg.keyboard.press("Escape")
        self.wait_js("document.getElementById('fx').hidden")                                # Esc schliesst
        pg.locator("#fHero .hero .hnext p").first.click()
        self.wait_js("!document.getElementById('fx').hidden")                               # Klick in die Mitte öffnet die Details
        pg.mouse.click(5, 600)                                                               # ins Leere neben dem Panel
        self.wait_js("document.getElementById('fx').hidden")


class PinAndTime(UiCase):
    def test_pin_starts_time_and_pause(self):
        pg = self.pg
        pg.wait_for_selector("#viewFocus [data-fid]")
        pg.locator("#fList .frow[data-fid]:not(.on)").first.click()                          # 0.48: erst in die Mitte holen,
        pg.locator("#fList .frow.on").first.click()                                          # ein zweiter Klick öffnet die Details
        self.wait_js("!document.getElementById('fx').hidden")
        pg.locator("#fx [data-fpin]:not([data-fpin=''])").first.click()
        pg.wait_for_selector(".htime:has-text('Zeit läuft')")                             # Zeit läuft im Fokus-Kopf
        pg.keyboard.press("Escape")                                                       # 0.48: die Aufgabe steht in der Mitte, das Panel liegt darüber
        self.wait_js("document.getElementById('fx').hidden")
        pg.click("[data-tpause]")
        self.wait_js("!document.querySelector('.htime') || !/Zeit läuft/.test(document.querySelector('.htime').innerText)")


class SettingsNav(UiCase):
    def test_side_menu_stays_visible(self):
        pg = self.pg
        self.tab("Einstellungen")
        pg.wait_for_selector(".setnav")
        pg.mouse.wheel(0, 4000)
        pg.wait_for_timeout(400)
        box = pg.locator(".setnav").bounding_box()
        self.assertTrue(box and 0 <= box["y"] < self.height, box)                       # bleibt beim Scrollen sichtbar


class FocusSession(UiCase):
    def test_start_park_minimize_reopen(self):
        pg = self.pg
        pg.wait_for_selector("[data-fsess]")
        pg.locator("[data-fsess]").first.click()
        pg.wait_for_selector("#fsDlg[open]")
        pg.click('[data-fsmin="25"]')
        pg.click("#fsGo")
        self.wait_js("!document.getElementById('fmode').hidden")                            # Vollbild mit Uhr
        self.assertTrue(pg.locator("#fmClock").is_visible())
        pg.fill("#fmPark", "Gedanke für später")
        pg.keyboard.press("Enter")
        pg.wait_for_selector(".toast:has-text('Geparkt')")
        self.assertEqual(pg.locator("#fmPark").input_value(), "")                          # Feld leer, Cursor bleibt
        self.assertEqual(pg.evaluate("document.activeElement.id"), "fmPark")
        pg.click('[data-fmmin="1"]')                                                         # klein machen
        self.wait_js("document.getElementById('fmode').hidden")
        self.wait_js("!document.getElementById('fbar').hidden")                             # Leiste mit Uhr bleibt
        self.tab("Board")
        self.assertTrue(pg.locator("#fbar").is_visible())                                   # auch in anderen Ansichten
        pg.locator("#fbar").click(position={"x": 60, "y": 20})
        self.wait_js("!document.getElementById('fmode').hidden")                            # Klick öffnet wieder
        pg.click('[data-fmend="abgebrochen"]')
        self.wait_js("document.getElementById('fmode').hidden")


class MrTry(UiCase):
    def test_try_dialog_prompts_git_env(self):
        pg = self.pg
        self.tab("Listen")
        b = pg.locator("[data-mrtry]:visible").first
        b.scroll_into_view_if_needed()
        b.click()
        pg.wait_for_selector("#wsDlg[open] #mtPrompt")
        self.assertEqual(pg.locator("#mtPrompt option").all_inner_texts(), ["review-brief", "smoke-test", "repro-test"])
        self.assertTrue(pg.locator("#mtGit").is_visible())
        self.assertIn("keine eingetragen", pg.locator("#wsDlgBody").inner_text())          # ohne Review-Umgebung: Hinweis statt Knopf
        pg.click("#wsDlg > .dlgx")                                                         # 0.36: × oben rechts in jedem Dialog
        self.wait_js("!document.getElementById('wsDlg').open")
        b.click()
        pg.wait_for_selector("#wsDlg[open] #mtPrompt")
        pg.mouse.click(3, 450)                                                             # Klick daneben schliesst
        self.wait_js("!document.getElementById('wsDlg').open")


class ThemeAndUniverse(UiCase):
    """0.49: Darstellung wählen (bleibt nach dem Neuladen) und «Universum» für einen MR."""
    def test_theme_menu_persists(self):
        pg = self.pg
        pg.click("#themeBtn")
        pg.wait_for_selector("#themeMenu:not([hidden]) [data-theme-set=bahnhof]")
        pg.click("[data-theme-set=bahnhof]")
        self.assertEqual(pg.evaluate("document.documentElement.dataset.theme"), "bahnhof")
        self.assertIn("Zuricc", pg.evaluate("getComputedStyle(document.body).fontFamily"))
        pg.reload()
        self.wait_js("!!document.querySelector('.tab')")
        self.assertEqual(pg.evaluate("document.documentElement.dataset.theme"), "bahnhof")
        pg.click("#themeBtn")
        pg.click("[data-theme-set=dark]")
        self.assertEqual(pg.evaluate("getComputedStyle(document.body).backgroundColor"), "rgb(15, 18, 23)")
        pg.click("#themeBtn")
        pg.click("[data-theme-set=auto]")
        self.assertIsNone(pg.evaluate("document.documentElement.dataset.theme || null"))
        self.assertEqual(pg.evaluate("fetch('/fonts/Zuricc-Black.woff2').then(r => r.status + ' ' + r.headers.get('content-type'))"), "200 font/woff2")

    def test_universe_dialog_and_workspaces(self):
        pg = self.pg
        self.tab("Listen")
        b = pg.locator("[data-mrtry]:visible").first
        b.scroll_into_view_if_needed()
        b.click()
        pg.click("#wsDlg[open] [data-uni]")
        pg.wait_for_selector("#uniDlg[open] [data-udadd]")
        self.assertFalse(pg.evaluate("document.getElementById('wsDlg').open"))
        self.assertEqual(pg.locator("#uniDlg [data-urk]").count(), 0)                 # 2026.50.2: Standard «nicht laden»
        self.assertEqual(pg.locator("#uniDlg [data-udadd]").count(), 3)               # je Repo ein Knopf zum Hinzufügen
        pg.click("#uniDlg [data-udadd=dlp-core]")
        self.assertEqual(pg.locator("#uniDlg [data-urk]").count(), 1)                 # geladen, mit Branch-Wähler
        self.assertGreater(pg.locator("#uniDlg [data-udc]").count(), 0)               # Run-Configs zum Ankreuzen
        self.assertEqual(pg.locator("#uniDlg [data-udm]").count(), 3)                 # Compose-Dienste
        pg.click("#uniGo")
        self.wait_js("!document.getElementById('uniDlg').open")
        self.tab("Workspaces")
        self.wait_js("document.querySelectorAll('#uniBox .uni').length === 1")
        self.assertIn("Umsysteme laufen", pg.locator("#uniBox").inner_text())
        pg.click("#uniNewBtn")                                                       # Neues Universum: mit Ticket-Feld
        pg.wait_for_selector("#uniDlg[open] #udKey")
        pg.fill("#udKey", "DLP-900")
        pg.dispatch_event("#udKey", "change")
        self.wait_js("!!document.querySelector('#uniDlg [data-udadd=dlp-core].hit')")             # passender Branch nur als Vorschlag
        pg.click("#uniDlg [data-udadd=dlp-core]")
        self.wait_js("[...document.querySelectorAll('#uniDlg [data-urk]')].some(s => s.value === 'b:feature/DLP-900-filter')")
        pg.keyboard.press("Escape")
        pg.click("#uniVarBtn")
        pg.wait_for_selector("#uniVarDlg[open] #uvPat")
        pg.wait_for_selector("#uniVarDlg[open] [data-uvl=configs]")
        self.assertEqual(pg.locator("#uniVarDlg [data-uvc]").count(), 3)


class Roadmap(UiCase):
    """2026.49.4: Prüfen → Roadmap sortieren (↑ und Ziehen), Notiz, eigener Punkt; Wochenbericht mit Vorschau."""
    def test_sort_note_wish_and_preview(self):
        pg = self.pg
        self.tab("Prüfen")
        pg.click("[data-qtab=roadmap]")
        pg.wait_for_selector(".rmlist[data-lane=feature] .rmrow")
        ids = lambda: pg.eval_on_selector_all(".rmlist[data-lane=feature] .rmrow", "els => els.map(e => e.dataset.rmid)")   # noqa: E731
        before = ids()
        pg.locator(".rmlist[data-lane=feature] .rmrow").nth(1).locator("[data-rmmove='-1']").click()
        self.wait_js("document.querySelector('.rmlist[data-lane=feature] .rmrow').dataset.rmid === %r" % before[1])
        src, dst = pg.locator(".rmlist[data-lane=feature] .rmrow").nth(2), pg.locator(".rmlist[data-lane=feature] .rmrow").nth(0)
        sb, db = src.bounding_box(), dst.bounding_box()
        pg.mouse.move(sb["x"] + 120, sb["y"] + 15)
        pg.mouse.down()
        pg.mouse.move(db["x"] + 120, db["y"] + 20, steps=8)
        pg.mouse.up()
        self.wait_js("document.querySelector('.rmlist[data-lane=feature] .rmrow').dataset.rmid === %r" % before[2])
        pg.fill(".rmadd[data-lane=refactoring] input", "Mein Aufräumwunsch")
        pg.press(".rmadd[data-lane=refactoring] input", "Enter")
        self.wait_js("document.querySelector('.rmlist[data-lane=refactoring] .rmrow b').textContent === 'Mein Aufräumwunsch'")
        pg.locator(".rmlist[data-lane=feature] .rmrow").nth(0).locator("[data-rmnoteb]").click()
        pg.fill("[data-rmnote]", "bitte zuerst")
        pg.locator("[data-rmnote]").blur()
        self.wait_js("!!document.querySelector('[data-rmnote]') && document.querySelector('[data-rmnote]').value === 'bitte zuerst'")
        pg.click("[data-qtab=report]")
        pg.click("#fbPrev")
        pg.wait_for_selector(".fbprev")
        txt = pg.locator(".fbprev").inner_text()
        self.assertIn("Mein Aufräumwunsch", txt)
        self.assertIn("bitte zuerst", txt)
        resp = []
        pg.on("response", lambda r: "/api/settings/feedback" in r.url and resp.append(r.status))
        pg.click("#fbSave")                                                          # 2026.49.6: kam als 404 an
        self.wait_js("true")
        pg.wait_for_timeout(500)
        self.assertEqual(resp, [400], "Demo lehnt ab, aber die Route antwortet")
        # 2026.49.7: Fragen der Pipeline beantworten; Zahl am Reiter geht runter
        pg.click("[data-qtab=roadmap]")
        pg.wait_for_selector(".rmq1 [data-qopt]")
        n0 = int(pg.locator('.tab[data-view="qa"] .qbadge').inner_text())
        pg.locator(".rmq1").nth(0).locator("[data-qopt]").nth(0).click()
        self.wait_js("document.querySelector('.rmq1').classList.contains('done')")
        self.assertEqual(int(pg.locator('.tab[data-view="qa"] .qbadge').inner_text()), n0 - 1)
        self.assertIn("aus deinem Wunsch", pg.locator(".rmlist[data-lane=feature]").inner_text())
        pg.click("[data-qtab=list]")
        pg.wait_for_selector(".qsess")


class Mobile(UiCase):
    width, height = 390, 844

    def test_no_horizontal_scroll(self):
        for name in (None, "Board", "Workspaces", "Listen", "Zeit", "Prüfen", "Einstellungen"):
            if name:
                self.tab(name)
            w = self.pg.evaluate("document.documentElement.scrollWidth")
            wide = [] if w <= self.width + 1 else self.pg.evaluate(      # 0.40: bei einem Fehler sagen, was übersteht
                "[...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); return r.width && r.right > %d; })"
                ".slice(0, 6).map(e => e.tagName + '.' + e.className + '#' + e.id + ' ' + Math.round(e.getBoundingClientRect().right) + ' ' + (e.textContent || '').trim().slice(0, 60))" % (self.width + 1))
            self.assertLessEqual(w, self.width + 1, "seitliches Scrollen in %s: %s" % (name or "Fokus", wide))


class AgentCycle(UiCase):
    def test_plan_gate_develop_brief_manual(self):
        pg = self.pg
        self.tab("Listen")
        for i in range(5):                          # die Liste wird beim Abgleich neu gezeichnet; dann einfach nochmals
            try:
                sel = pg.locator("select[data-aassign]:visible").first
                sel.scroll_into_view_if_needed(timeout=3000)
                sel.select_option("ui", timeout=3000)
                break
            except Exception:
                if i == 4:
                    raise
                pg.wait_for_timeout(300)
        pg.wait_for_selector("#agPrompt", state="attached")
        pg.click('[data-aph="plan"]')
        pg.wait_for_timeout(800)
        self.assertIn("Planen:", pg.locator('[data-pview="agPrompt"] h3').first.inner_text())
        self.assertIn("Leitplanken", " ".join(pg.locator('[data-pview="agPrompt"] h4').all_inner_texts()))
        pg.click('[data-pv="edit"]')
        self.assertTrue(pg.locator("#agPrompt").is_visible())
        self.assertTrue(pg.locator("#agPrompt").input_value().startswith("# Planen:"))
        pg.click('[data-pv="view"]')
        self.assertTrue(pg.locator('[data-pcopy="agPrompt"]').is_visible())
        pg.click("#agStart")
        self.assertEqual(self.wait_run(), "fertig")
        rid = pg.evaluate("AG().runs[0].id")
        pg.evaluate("openRunDlg(%d)" % rid)
        pg.wait_for_selector(".gatebox")
        self.assertEqual(pg.locator(".cycle .ph").count(), 4)
        pg.click("#agGateOk")
        pg.wait_for_selector(".gatebox.ok")
        pg.click("#agNext")
        pg.wait_for_selector("#agPrompt", state="attached")
        self.assertIn("Freigegebener Plan", pg.locator("#agPrompt").input_value())
        pg.click("#agStart")
        self.assertEqual(self.wait_run(), "fertig")
        rid = pg.evaluate("AG().runs[0].id")
        pg.evaluate("openRunDlg(%d)" % rid)
        pg.wait_for_selector('.rtabs [data-rtab="crit"].on')                                  # 0.47: Reiter; offen ist, was die Freigabe braucht
        pg.click('.rtabs [data-rtab="chg"]')
        pg.wait_for_selector(".brief")
        self.assertIn("Retry mit Backoff", pg.locator(".brief").inner_text())                  # «Kurz vorab» aus dem Bericht
        self.assertIn("RetryPolicy", pg.locator(".bfiles").inner_text())
        self.assertIn("Keine Begründung", pg.locator(".bfiles").inner_text())                   # notes.txt ohne Begründung
        self.assertTrue(pg.locator("#agGateOk").is_disabled())
        pg.click('.rtabs [data-rtab="crit"]')
        n = pg.locator("[data-mck]").count()
        self.assertGreaterEqual(n, 5)
        for i in range(n):
            pg.locator('[data-mck="%d"]' % i).check()
            pg.wait_for_timeout(250)
        self.wait_js("!document.querySelector('#agGateOk').disabled")
        pg.click("#agGateOk")
        pg.wait_for_selector(".gatebox.ok")
        self.assertIn("Review", pg.locator(".gatebox.ok").inner_text())
        pg.click('.rtabs [data-rtab="chg"]')
        pg.wait_for_selector("#agTry b")
        self.assertIn("Ausprobieren", pg.locator("#agTry").inner_text())
        # 0.36: direkt weiterführen, ohne Umweg über den Startdialog
        pg.click('.rtabs [data-rtab="talk"]')
        pg.fill("#agCont", "Bitte noch einen Test für den Timeout.")
        before = pg.evaluate("AG().runs.length")
        pg.click("#agContGo")
        self.wait_js("AG().runs.length > %d" % before, 15000)
        self.assertEqual(self.wait_run(), "fertig")
        self.assertIn("Auftrag des Menschen", pg.evaluate("AG().runs[0].prompt_text"))
        pg.wait_for_selector("#agDlg[open] #agCont")
        # 0.40: das Gespräch steht im Lauf (eigener Befehl: neue Sitzung, mit Hinweis), die vier Rollen in der Leiste
        pg.wait_for_selector(".agthread .msg.me")
        self.assertIn("Bitte noch einen Test für den Timeout.", pg.locator(".agthread").inner_text())
        self.assertIn("neue Sitzung", pg.locator(".agcont").inner_text())
        self.assertEqual(pg.locator(".cycle .ph").all_inner_texts()[1].split("\n")[0], "Entwickeln")


class QaSession(UiCase):
    def test_next_five_and_session_counter(self):
        pg = self.pg
        self.tab("Prüfen")
        pg.wait_for_selector(".qsess")
        before = pg.locator(".qsess [data-qset]").count()
        self.assertGreater(before, 0)
        self.assertLessEqual(pg.locator(".qsess .qitem, .qsess li").count() or 5, 5)
        pg.locator('.qsess [data-s="ok"]').first.click()
        pg.wait_for_timeout(1200)
        self.assertIn("in dieser Sitzung 1 erledigt", pg.locator(".qsess").inner_text())

    def test_text_click_opens_note(self):
        """0.35: Klick auf den Text eines Prüfpunkts (im Nutzungsbericht 27 tote Klicks) öffnet eine Notiz."""
        pg = self.pg
        self.tab("Prüfen")
        pg.wait_for_selector("[data-qtxt]")
        qid = pg.locator("[data-qtxt]").first.get_attribute("data-qtxt")
        # am Anfang des Texts klicken, nicht in der Mitte: dort kann Code stehen, und ein Klick auf Code kopiert (2026.49.8)
        pg.locator('[data-qtxt="%s"] .tx' % qid).first.click(position={"x": 2, "y": 4})
        self.wait_js("!!document.querySelector('#viewQa textarea[data-qnote=\"%s\"]')" % qid)
        self.assertEqual(pg.evaluate("document.activeElement.dataset.qnote"), qid)

    def test_auto_items_folded_and_not_next(self):
        """0.33 (r33-01/02): Punkte mit Test stehen zugeklappt unten und nie in «Als Nächstes testen»."""
        pg = self.pg
        self.tab("Prüfen")
        pg.wait_for_selector("details.qauto", state="attached")
        self.assertIn("prüft ein automatischer Test", pg.locator("details.qauto summary").first.text_content())
        nxt = pg.evaluate("[...document.querySelectorAll('.qsess [data-qset]')].map(b => b.dataset.qset)")
        autos = pg.evaluate("QA.sections.flatMap(s => s.items).filter(i => i.status === 'auto').map(i => i.id)")
        self.assertTrue(autos)
        self.assertFalse(set(nxt) & set(autos))


class Offline(UiCase):
    def test_banner_and_reconnect(self):
        """0.35: Ist tinyops kurz weg, kommt ein Hinweis oben statt Fehlermeldungen, und er verschwindet beim Wiederverbinden."""
        pg = self.pg
        pg.route("**/api/overview*", lambda r: r.abort())
        # andere Anfragen (Kontingent, Ziel der Fokus-Aufgabe) können dazwischen gelingen und den Hinweis kurz wegnehmen: bis er steht, neu laden
        self.wait_js("document.getElementById('offline') || (load(), false)", 15000)
        self.assertIn("Keine Verbindung", pg.evaluate("document.getElementById('offline') ? document.getElementById('offline').textContent : 'Keine Verbindung'"))
        pg.unroute("**/api/overview*")
        pg.evaluate("load()")
        self.wait_js("!document.getElementById('offline')")


class Tokens(UiCase):
    def test_overview_top_collapsed(self):
        """0.35.1: Zugänge oben in den Einstellungen, zugeklappt; «Eintragen» springt zum Abschnitt."""
        pg = self.pg
        self.tab("Einstellungen")
        pg.wait_for_selector("#tokBox")
        self.assertFalse(pg.evaluate("document.getElementById('tokBox').open"))
        self.assertLess(pg.locator("#tokBox").bounding_box()["y"], pg.locator(".setgrid").bounding_box()["y"])
        self.assertNotIn("Unbekanntes Secret", pg.locator("#tokBox").text_content())      # bcs_token ist speicherbar
        pg.locator("#tokBox > summary").click()
        pg.locator('[data-tokgo="time"]').click()
        self.wait_js("document.querySelector('.setnav [data-goto=\"time\"]').classList.contains('on')")


class AppAndPhone(UiCase):
    def test_settings_section_and_manifest(self):
        """0.36: App-Hülle verlinkt, Abschnitt «App und Handy» mit Koppeln; Agenten zum Ziehen in der Seitenleiste."""
        pg = self.pg
        self.assertEqual(pg.evaluate("document.querySelector('link[rel=manifest]').getAttribute('href')"), "/manifest.webmanifest")
        self.wait_js("document.querySelectorAll('[data-agdrag]').length > 0", 15000)     # erscheint, sobald die Agenten geladen sind
        self.tab("Einstellungen")
        pg.wait_for_selector("#s-app")
        txt = pg.locator("#s-app").inner_text()
        self.assertIn("Handy koppeln", txt)
        self.assertTrue(pg.locator("#app-code").is_disabled())                 # Demo: Koppeln aus
        self.wait_js("!!document.querySelector('#app-devs') && /Gerät/.test(document.querySelector('#app-devs').textContent)")


class FxLayout(UiCase):
    def test_buttons_below_chips_one_draft(self):
        """0.36.3: In «MRs und Branches» stehen die Knöpfe unter Titel und Chips, und «Draft» kommt nur einmal."""
        pg = self.pg
        q = "focusEntries().find(e => e.t === 'card' && (e.c.items || []).some(i => i.draft))"
        self.wait_js(q, 15000)
        fid = pg.evaluate("(%s).id" % q)
        pg.evaluate("openFx(%r)" % fid)
        it = pg.locator("#fx .fxitem:has(.chip.draft)").first
        it.wait_for()
        self.assertEqual(it.locator(".chip.draft").count(), 1)
        nm, bt = it.locator(".nm").bounding_box(), it.locator(".ibtns").bounding_box()
        self.assertGreaterEqual(bt["y"], nm["y"] + nm["height"] - 1)


class SidePanel(UiCase):
    def test_agent_window_is_side_panel(self):
        """0.39: Das Agentenfenster ist ein Seitenpanel; die Seite daneben bleibt bedienbar, Esc schliesst es."""
        pg = self.pg
        self.tab("Listen")
        for i in range(5):
            try:
                sel = pg.locator("select[data-aassign]:visible").first
                sel.scroll_into_view_if_needed(timeout=3000)
                sel.select_option("ui", timeout=3000)
                break
            except Exception:
                if i == 4:
                    raise
                pg.wait_for_timeout(300)
        pg.wait_for_selector("#agDlg[open] #agPrompt", state="attached")
        self.assertTrue(pg.evaluate("$('agDlg').classList.contains('side') && !$('agDlg').matches(':modal')"))
        box = pg.locator("#agDlg").bounding_box()
        self.assertGreater(box["x"], 300)                                    # rechts, nicht in der Mitte über allem
        pg.locator('.tab[data-view="focus"]').click()                        # daneben klicken geht und schliesst nicht
        self.wait_js("!document.getElementById('viewFocus').hidden")
        self.assertTrue(pg.evaluate("$('agDlg').open"))
        pg.keyboard.press("Escape")
        self.wait_js("!$('agDlg').open")

    def test_detail_clicks_copy_and_explain(self):
        """0.39: Im Detail-Panel kopiert ein Klick auf Branch-Code, Chips mit Erklärung zeigen sie (tote Klicks im Nutzungsbericht)."""
        pg = self.pg
        self.ctx.grant_permissions(["clipboard-read", "clipboard-write"])
        q = "focusEntries().find(e => e.t === 'card' && (e.c.items || []).some(i => i.branch))"
        self.wait_js(q, 15000)
        pg.evaluate("openFx((%s).id)" % q)
        code = pg.locator("#fx code[data-copy]").first
        code.wait_for()
        want = code.get_attribute("data-copy")
        code.click()
        self.wait_js("[...document.querySelectorAll('.toast')].some(t => t.textContent === 'Kopiert')")
        self.assertEqual(pg.evaluate("navigator.clipboard.readText()"), want)
        chip = pg.locator("#fx .chip[title]").first
        if chip.count():
            title = chip.get_attribute("title")
            chip.click()
            self.wait_js("[...document.querySelectorAll('.toast')].some(t => t.textContent === %s)" % json.dumps(title))


class BranchInto(UiCase):
    def test_take_agent_branch_into_feature(self):
        """0.41: Agent-Branch in den Feature-Branch übernehmen (Demo: ohne git): Ziel, Commits, Weg wählen, Ergebnis mit Push-Befehl."""
        pg = self.pg
        card = "{id: 'c1', items: [{branch: 'agent/dlp-5656-13', by_agent: true, project_id: 1, project: 'dlp-core'}, {branch: 'feature/DLP-5656_SMB', iid: 64, project_id: 1, project: 'dlp-core'}]}"
        self.wait_js("state && state.jira", 15000)
        self.assertEqual(pg.evaluate("brTargets(%s, %s.items[0])" % (card, card)), ["feature/DLP-5656_SMB"])
        self.assertIn("data-brinto", pg.evaluate("fxItem(%s, %s.items[0])" % (card, card)))           # Knopf am Agent-Branch
        pg.evaluate("openBranchDlg({host: 'gitlab', project_id: 1, source: 'agent/dlp-5656-13', targets: ['feature/DLP-5656_SMB-for-non-root', 'main'], card: 'x'})")
        pg.wait_for_selector("#brDlg[open] input[name=brhow]")
        txt = pg.locator("#brDlgBody").inner_text()
        self.assertIn("3 Commits aus agent/dlp-5656-13", txt)
        self.assertIn("keine Konflikte erwartet", txt)
        self.assertTrue(pg.evaluate("document.querySelector('input[name=brhow][value=ff]').disabled"))
        self.assertEqual(pg.evaluate("document.querySelector('input[name=brhow]:checked').value"), "rebase")
        pg.locator("[data-brc]").nth(1).uncheck()                       # 0.47: ein Haken heisst «nur diese», stellt auf Cherry-Pick
        self.assertEqual(pg.evaluate("document.querySelector('input[name=brhow]:checked').value"), "pick")
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('[data-brc]')].map(x => x.checked)")[:2], [True, False])
        pg.check("input[name=brhow][value=pick]")
        self.assertFalse(pg.evaluate("document.querySelector('[data-brc]').disabled"))
        pg.click("#brGo")
        pg.wait_for_selector("#brPush")
        self.assertIn("push origin feature/DLP-5656_SMB-for-non-root", pg.locator("#brDlgBody").inner_text())
        self.assertIn("tinyops pusht nie", pg.locator("#brDlgBody").inner_text())


class Terms(UiCase):
    def test_score_switch_and_areas(self):
        """E3/E4 (0.35): Spielstand abschaltbar, «Bereiche und Wochenziel», kein «Fokus-Modus» mehr."""
        pg = self.pg
        self.tab("Einstellungen")
        self.wait_js("!!document.getElementById('ft-score')")
        txt = pg.locator("#viewSettings").inner_text()
        self.assertIn("Fokus: Bereiche, Wochenziel, Spielstand", txt)      # 0.35.1: Spielstand-Schalter steht hier, nicht unter Weiteres
        self.assertNotIn("Fokusbereiche", txt)
        sec = pg.locator("#s-focusareas")
        self.assertEqual(sec.locator("#ft-score").count(), 1)
        self.assertEqual(pg.locator("#s-more #ft-score").count(), 0)
        self.tab("Fokus")
        self.assertNotIn("Fokus-Modus", pg.locator("#viewFocus").inner_text())
        self.assertEqual(pg.locator("#viewFocus .lvl").count(), 0)


class Sidebar(UiCase):
    """2026.51.6 (f-sidebar, Wunsch vom 07.12.): Seitenleisten im Fokus brechen um statt Scrollbalken zu zeigen; Agenten stehen oben."""
    width = 1600
    OVER = """(() => { const out = []; for (const id of ['fStack', 'fRail']) { const el = document.getElementById(id);
        if (el.scrollWidth > el.clientWidth + 1) out.push(id + ' ' + el.scrollWidth + '>' + el.clientWidth);
        el.querySelectorAll('.ftitle, .rcard, .hdq .tt').forEach(x => { if (x.scrollWidth > x.clientWidth + 1) out.push(id + ' ' + x.className + ': ' + x.textContent.slice(0, 40)); }); }
        return out; })()"""

    def test_no_horizontal_overflow_and_agents_first(self):
        pg = self.pg
        self.wait_js("document.querySelectorAll('#fStack .ftitle').length > 3 && document.querySelectorAll('#fRail .rcard').length > 3", 15000)
        self.wait_js("document.querySelectorAll('[data-agdrag]').length > 0", 15000)
        for w in (1600, 1300):
            pg.set_viewport_size({"width": w, "height": 900})
            pg.wait_for_timeout(300)
            self.assertEqual(pg.evaluate(self.OVER), [], "Breite %d" % w)
        cols = pg.evaluate("getComputedStyle(document.getElementById('fRail')).gridTemplateColumns.split(' ').length")
        self.assertGreater(cols, 1, "bei 1300 px bleibt das mehrspaltige Raster unter der Mitte (Review vom 19.12.)")
        first = pg.evaluate("document.querySelector('#fRail .rcard h3').textContent")
        self.assertTrue(first.startswith("Agenten"), first)
        self.assertTrue(pg.evaluate("document.querySelector('#fRail .rcard').closest('#fRailAgents') !== null"))

    def test_version_shows_whats_new(self):
        """Feinschliff (Bericht 2026-51: 10 tote Klicks auf die Version): Klick zeigt, was in dieser Version neu ist."""
        pg = self.pg
        self.wait_js("document.getElementById('ver').textContent.length > 0", 15000)
        pg.click("#ver")
        self.wait_js("document.getElementById('logDlg').open && document.getElementById('logText').textContent.includes('## [')")
        js = (ROOT / "static" / "js" / "weiche.js").read_text(encoding="utf-8")
        self.assertIn("closest('#viewWeiche code')", js, "Code in der Weiche kopiert sich")
        self.assertIn('data-copy="${esc(x.branch)}">${esc(short(x.branch, 34))}', js, "gekürzter Branch kopiert den vollen Namen (Review vom 19.12.)")
        self.assertIn('data-copy="${esc(m.sha)}">${esc(m.sha.slice(0, 8))}', js, "gekürzter SHA kopiert den vollen Wert (Review vom 19.12.)")
        import re
        cut = [m for m in re.findall(r"<code(?![^>]*data-copy)[^>]*>\$\{esc\((?:short\(|[^)]*\.slice\()", js)]
        self.assertEqual(cut, [], "jeder gekürzt angezeigte Code in der Weiche trägt den vollen Wert in data-copy")


class ReviewsTab(UiCase):
    """2026.53.1: eigener Reiter mit der Zahl der offenen Reviews."""
    def test_count_list_and_details(self):
        pg = self.pg
        self.wait_js("RVP() && RVP().complete && document.querySelector('.tab [data-rvn]').textContent === '3'", 15000)
        self.tab("Reviews")
        self.assertEqual(pg.locator("#rvpN").inner_text(), "3")
        rows = pg.locator("#viewReviews .rvprow")
        self.assertEqual(rows.count(), 3)
        self.assertIn("Sonar: Quality Gate anpassen", rows.first.inner_text())       # das älteste zuerst
        self.assertNotIn("Vendex-Adapter", pg.locator("#viewReviews").inner_text())  # eigene Arbeit steht nie hier

    def test_diff_with_findings_rating_and_level(self):
        """Diff ansehen, Befunde an der Zeile, bewerten, Review-Art je Autor. Die Vorprüfung ist erfunden (in der Demo startet kein Agent)."""
        pg, sent = self.pg, []
        svc = "src/app/policy/policy-table.component.ts"
        fs = [{"path": svc, "line": 15, "severity": "hoch", "text": "text can be null", "from": "agent"}, {"path": svc, "line": 999, "severity": "klein", "text": "weit weg", "from": "agent"},
              {"path": svc, "line": 15, "side": "old", "severity": "mittel", "text": "alte Zeile <b>x</b>", "from": "agent"}]
        run = {"id": 7, "status": "fertig", "agent": "Qwen", "findings": fs, "sha": "a1b2c3d4", "edited": False, "summary": "mit kleinen Punkten", "active": False, "ticket": "", "goal": "",
               "grade": {"grade": "not_yet", "label": "noch nicht", "why": "1 Befund mit Schwere hoch", "said": "mit kleinen Punkten", "count": {"hoch": 1, "mittel": 1, "klein": 1}}, "quality": {"up": 3, "down": 1}}

        def rate(route):
            b = route.request.post_data_json
            sent.append(b)
            next(f for f in fs if f["text"] == b["text"])["rated"] = b["value"]
            route.fulfill(json={"ok": True})
        pg.route("**/api/review/state", lambda r: r.fulfill(json={"key": "k", "runs": [run], "drafts": 0, "token": False, "sha": "a1b2c3d4", "url": "u", "can_start": True}))
        pg.route("**/api/review/rate", rate)
        self.wait_js("RVP() && RVP().complete", 15000)
        self.tab("Reviews")
        pg.locator("#viewReviews .rvprow").first.locator(".rvpt").click()
        self.wait_js("document.querySelectorAll('.dft tr.nt .dfn').length === 3")            # zwei Befunde und ein Kommentar an ihrer Zeile
        self.assertEqual(pg.locator(".dff").count(), 3)
        self.assertEqual(pg.locator(".dffiles h4").all_inner_texts(), ["Oberfläche 1", "Tests 1", "Bilder und Dateien 1"])
        self.assertIn("findet ohne Gross- und Kleinschreibung", pg.locator(".dftests").inner_text())
        self.assertIn("weit weg", pg.locator(".dfb > .dfn").inner_text())                     # ohne sichtbare Zeile: über der Datei
        self.assertEqual(pg.locator(".dfn b b, .dfn p b").count(), 0, "Text der Befunde ist nie HTML")
        self.assertIn("noch nicht", pg.locator(".dfgrade").inner_text())
        self.assertIn("3 von 4", pg.locator(".dfgrade").inner_text())
        pg.locator(".dfn", has_text="text can be null").get_by_role("button", name="Daneben").click()
        self.wait_js("document.querySelectorAll('.dfr[aria-pressed=true]').length === 1")
        self.assertEqual((sent[0]["value"], sent[0]["at"]), (-1, svc + ":15"))
        pg.locator("[data-dfsplit='1']").click()
        self.assertEqual(pg.locator(".dft.split .dfn").count(), 3, "nebeneinander zeigt dieselben Hinweise, jeden einmal")
        w = pg.evaluate("[...document.querySelector('.dft.split tr:not(.h):not(.nt)').children].map(x => x.getBoundingClientRect().width)")
        self.assertTrue(w[0] < 60 and w[2] < 60 and abs(w[1] - w[3]) < 3, w)
        pg.locator("[data-dfsplit='0']").click()
        pg.evaluate("load()")
        pg.wait_for_timeout(800)
        self.assertEqual(pg.locator(".df").count(), 1, "der Abgleich schliesst den Diff nicht")
        # Suite mit dem Namen einer geerbten Eigenschaft bricht die Ansicht nicht; ein neu gestarteter Lauf erscheint ohne Neuöffnen (Review vom 28.12.)
        pg.evaluate("(() => { DF.d.files.find(f => f.group === 'test').tests[0].suite = 'toString'; dfDraw(); })()")
        self.assertIn("toString", pg.locator(".dftests").inner_text())
        run.update(status="läuft", active=True)
        pg.evaluate("(() => { DF.t = 0; renderReviews(); })()")
        self.wait_js("document.querySelector('.df').innerText.includes('Qwen prüft gerade')")
        pg.locator(".dfhead [data-rvlevel]").select_option("apprentice")
        self.wait_js("Object.values(RVP().level).filter(x => x === 'apprentice').length === 3")   # gilt für alle MRs dieses Autors
        pg.locator(".dfhead [data-rvlevel]").select_option("")
        self.wait_js("Object.values(RVP().level).every(x => !x)")
        pg.locator("[data-dfback]").click()
        self.assertEqual(pg.locator("#rvpN").inner_text(), "3")

    def test_unknown_is_said_and_back_is_apart(self):
        pg = self.pg
        self.wait_js("RVP() && RVP().complete", 15000)
        self.tab("Reviews")
        pg.evaluate("""(() => { const p = RVP(); p.back = [p.open.pop()]; p.missing = ['GitHub']; p.complete = false;
            state.flow.reviews.find(r => r.id === p.back[0]).waiting = true; reviewsBadge(); renderReviews(); })()""")
        self.assertEqual(pg.locator(".tab [data-rvn]").inner_text(), "2?")
        self.assertIn("GitHub nicht vollständig gelesen", pg.locator("#viewReviews").inner_text())
        self.assertIn("Liegt beim Autor", pg.locator("#viewReviews summary").inner_text())
        pg.evaluate("(() => { const p = RVP(); p.open = []; renderReviews(); })()")
        self.assertNotIn("Nichts offen", pg.locator("#viewReviews").inner_text())    # unbekannt ist nicht «nichts»


class ReviewScope(UiCase):
    """2026.53.2: «Nur die Änderungen» braucht keinen Klon und geht als api an den Start."""
    def test_only_changes_or_repo(self):
        pg, sent = self.pg, []
        opts = {"agents": [{"id": "ui", "ok": True, "why": "", "reviewer": True, "built": False, "api": False}], "keys": [], "ticket": None, "mr_desc": 0, "target": "main", "mine": False,
                "draft": False, "can_changes": True, "level": "", "author": "kollege"}
        pg.route("**/api/review/options", lambda r: r.fulfill(json=opts))
        pg.route("**/api/agents/access", lambda r: r.fulfill(json={"repo": {"state": "missing", "path": "/x", "clone": {}}}))
        pg.route("**/api/review/state", lambda r: r.fulfill(json={"key": "k", "runs": [], "drafts": 0, "token": False, "sha": "a1b2c3d4", "url": "u", "can_start": True}))
        pg.route("**/api/review/start", lambda r: (sent.append(r.request.post_data_json), r.fulfill(json={"id": 1, "agent": "Qwen", "api": True})))
        self.wait_js("RVP() && RVP().complete", 15000)
        self.tab("Reviews")
        pg.locator("#viewReviews .rvprow").first.locator("[data-rvfx]").click()
        self.wait_js("document.querySelector('[name=rvScope][value=changes]') && document.querySelector('[name=rvScope][value=changes]').checked")
        self.assertEqual(pg.get_by_text("Jetzt klonen").count(), 0)
        self.assertTrue(pg.locator("[data-rvrun]").is_enabled())
        pg.locator("[name=rvScope][value=repo]").check()
        self.wait_js("!!document.querySelector('[data-rvclone]')")                          # erst jetzt zählt, ob das Projekt beim Agenten liegt
        self.assertFalse(pg.locator("[data-rvrun]").is_enabled())
        pg.locator("[name=rvScope][value=changes]").check()
        pg.locator("[data-rvrun]").click()
        pg.wait_for_timeout(500)
        self.assertIs(sent[0]["api"], True)


class ReviewUnknownProject(UiCase):
    """2026.53.4: Projekt nicht eingerichtet: lokaler Agent wählbar, Cloud erst mit dem Haken, der nur für dieses Review gilt."""
    def open(self, local):
        pg, self.sent = self.pg, []
        ags = [{"id": "wolke", "ok": False, "why": "x", "reviewer": True, "built": False, "api": False, "release": True}]
        if local:
            ags.insert(0, {"id": "lokal", "ok": True, "why": "", "reviewer": True, "built": False, "api": True, "release": False})
        opts = {"agents": ags, "known": False, "keys": [], "ticket": None, "mr_desc": 0, "target": "main", "mine": False, "draft": False, "can_changes": True, "level": "", "author": "k"}
        pg.route("**/api/review/options", lambda r: r.fulfill(json=opts))
        pg.route("**/api/review/state", lambda r: r.fulfill(json={"key": "k", "runs": [], "drafts": 0, "token": False, "sha": "a1b2c3d4", "url": "u", "can_start": True}))
        pg.route("**/api/review/start", lambda r: (self.sent.append(r.request.post_data_json), r.fulfill(json={"id": 1, "agent": "A", "api": True})))
        self.wait_js("RVP() && RVP().complete", 15000)
        pg.evaluate("localStorage.setItem('tinyops.rvScope', JSON.stringify('repo'))")      # frühere Wahl darf hier nicht sperren
        self.tab("Reviews")
        self.form()

    def form(self, n=0):
        self.pg.locator("#viewReviews .rvprow").nth(n).locator("[data-rvfx]").click()
        self.wait_js("!!document.querySelector('[data-rvag]')")

    def test_local_agent_is_ready(self):
        self.open(True)
        self.assertEqual(self.pg.evaluate("RV.form.v.agents"), ["lokal"])
        self.assertTrue(self.pg.locator("[name=rvScope][value=changes]").is_checked())
        self.assertTrue(self.pg.locator("[name=rvScope][value=repo]").is_disabled())
        self.pg.locator("[data-rvrun]").click()
        self.pg.wait_for_timeout(400)
        self.assertEqual((self.sent[0]["agents"], self.sent[0]["api"], "cloud_ok" in self.sent[0]), (["lokal"], True, False))

    def test_cloud_with_tick_only_for_this_review(self):
        self.open(False)
        self.assertFalse(self.pg.locator("[data-rvrun]").is_enabled())
        self.pg.locator("#rvCloudOk").check()
        self.assertEqual(self.pg.evaluate("RV.form.v.agents"), ["wolke"])
        self.pg.locator("#fx [data-fxclose], #fx .fxx").first.click() if self.pg.locator("#fx [data-fxclose], #fx .fxx").count() else self.pg.keyboard.press("Escape")
        self.form(1)
        self.assertFalse(self.pg.locator("#rvCloudOk").is_checked(), "der Haken geht nicht auf den nächsten MR über")
        self.pg.locator("#rvCloudOk").check()
        self.pg.locator("[data-rvrun]").click()
        self.pg.wait_for_timeout(400)
        self.assertIs(self.sent[0]["cloud_ok"], True)


class ReviewTeam(UiCase):
    """2026.53.5: mehrere Reviewer: Auswahl, Befunde einer Runde zusammen, Review-Aufgabe und eigene Aufgabe klar getrennt."""
    AGS = [{"id": i, "ok": True, "why": "", "reviewer": True, "built": False, "api": False, "release": False} for i in ("ui", "b", "c", "d")]

    def run_row(self, i, agent, sev, text, **kw):
        return dict({"id": i, "status": "fertig", "agent": agent, "agent_id": agent, "active": False, "sha": "a1b2c3d4", "only_changes": True, "edited": False, "tests": None, "quality": {},
                     "summary": "Bericht " + agent, "grade": {"grade": "not_yet", "label": "Noch nicht", "why": "x", "said": "Noch nicht", "count": {"hoch": 1, "mittel": 0, "klein": 0}},
                     "findings": [{"path": "a.py", "line": 3, "severity": sev, "text": text, "rated": 0}]}, **kw)

    def test_choose_and_see_together(self):
        pg, sent = self.pg, []
        runs = []
        pg.route("**/api/review/options", lambda r: r.fulfill(json={"agents": self.AGS, "known": True, "keys": [], "ticket": None, "mr_desc": 0, "target": "main", "mine": False, "draft": False, "can_changes": True, "level": "", "author": "k"}))
        rnd = {"sha": "a1b2c3d4", "runs": [11, 12], "active": 0, "groups": [[[11, 0], [12, 0]]], "grade": "not_yet", "label": "Noch nicht", "agree": True}
        pg.route("**/api/review/state", lambda r: r.fulfill(json={"key": "k", "runs": runs, "round": rnd if runs else None, "drafts": 0, "token": True, "sha": "a1b2c3d4", "url": "u", "can_start": True}))

        def start(r):
            sent.append(r.request.post_data_json)
            runs[:] = [self.run_row(12, "Bert", "mittel", "aus Lauf zwölf"), self.run_row(11, "Anna", "hoch", "<b>elf</b>")]
            r.fulfill(json={"id": 11, "agent": "Anna, Bert", "api": True, "runs": [{"id": 11, "agent": "Anna"}, {"id": 12, "agent": "Bert"}], "failed": []})
        pg.route("**/api/review/start", start)
        pg.route("**/api/review/drafts", lambda r: (sent.append(r.request.post_data_json), r.fulfill(json={"created": 1, "positioned": 1, "general": 0, "why": {}, "replaced": 0})))
        self.wait_js("RVP() && RVP().complete", 15000)
        self.tab("Reviews")
        pg.locator("#viewReviews .rvprow [data-rvfx]").first.click()
        self.wait_js("!!document.querySelector('[data-rvag]')")
        for a in ("b", "c"):
            pg.locator("[data-rvag=%s]" % a).click()
        self.assertTrue(pg.locator("[data-rvag=d]").is_disabled(), "höchstens drei")
        pg.locator("[data-rvag=c]").click()
        self.assertIn("2 Reviews starten", pg.locator("[data-rvrun]").inner_text())
        pg.locator("[data-rvrun]").click()
        self.wait_js("document.querySelectorAll('#rvBox .rvteam li').length === 2")
        self.assertEqual(sent[0]["agents"], ["ui", "b"])
        self.assertIn("2 Reviewer an derselben Stelle", pg.locator("#rvBox").inner_text())
        self.assertEqual(pg.locator("#rvBox .rvone p b").count(), 0, "Text der Befunde ist nie HTML")
        self.assertEqual([x.is_checked() for x in pg.locator("#rvBox [data-rvsel]").all()], [True, False], "am selben Ort ist nur einer angehakt")
        pg.locator("#rvBox [data-rvsel][data-rvof='12']").check()
        pg.locator("#rvBox [data-rvsel][data-rvof='11']").uncheck()
        pg.locator("#rvBox [data-rvdraft]").click()
        pg.wait_for_timeout(300)
        self.assertEqual(sent[1]["picks"], [{"run": 12, "only": [0]}])
        pg.locator("#rvBox [data-rvedit='11']").click()
        self.assertIn("Anna", pg.locator("#rvBox h4").inner_text())
        self.assertEqual(pg.locator("#rvBox .rvpath").count(), 1)

    def test_diff_shows_only_the_current_round(self):
        pg = self.pg
        live = dict(self.run_row(12, "Bert", "hoch", "x"), status="läuft", active=True, findings=[], grade=None, sha="bbbbbbbb")
        old = self.run_row(9, "Anna", "hoch", "alter Befund")
        runs = [live, dict(live, id=11, agent="Anna", agent_id="Anna"), old]
        pg.route("**/api/review/state", lambda r: r.fulfill(json={"key": "k", "runs": runs, "round": {"sha": "bbbbbbbb", "runs": [11, 12], "active": 2, "groups": [], "grade": None, "label": "", "agree": True},
                                                                  "drafts": 0, "token": True, "sha": "bbbbbbbb", "url": "u", "can_start": True}))
        self.wait_js("RVP() && RVP().complete", 15000)
        self.tab("Reviews")
        pg.locator("#viewReviews .rvprow [data-dfopen]").first.click()
        self.wait_js("document.querySelector('.df') && document.querySelector('.df').innerText.includes('prüfen gerade')")
        self.assertNotIn("alter Befund", pg.locator(".df").inner_text())
        self.assertEqual(pg.locator(".dfgrade").count(), 0)

    def stages(self, *runs, crew=None):
        """Eigene Aufgabe mit diesen Läufen zeigen; gibt zurück, welche Ansicht von selbst offen ist."""
        pg = self.pg
        self.wait_js("!!(state && state.flow)", 15000)
        pg.evaluate("setView('weiche')")
        self.wait_js("!!document.querySelector('#wMain .whead')")
        return pg.evaluate("""([runs, crew]) => { const e = wEntries().find(e => e.t === 'card' && !e.c.idea_id && e.c.key), id = e.id; WSEL = id; stForget(id);
          AG().agents = ['anna', 'bert', 'cara'].map(i => ({ id: i, name: i, cloud: false, roles: {} }));
          AG().runs = runs.map(r => Object.assign({ ticket: id, phase_label: r.phase, agent_name: r.agent, status: 'fertig', active: false, findings: [], criteria: [], manual: [], thread: [], where: 'lokal', gate: '', summary: '', ask: '',
            tree: { access: 'liest', place: 'x', branch: '', from: 'f', of: '', sha: '', commits: 0, warn: '' } }, r));
          CREW = { [id]: crew || {} }; renderWeiche(); return stView(e); }""", [list(runs), crew])

    def test_four_views(self):
        """2026.53.9: Planen, Entwickeln, Review, Testen; offen ist, wo die Aufgabe steht, und es springt nichts."""
        pg = self.pg
        plan, dev = {"id": 1, "phase": "plan", "agent": "anna", "summary": "## Kurz\n\nMit **Backoff**\n\n| a | b |\n|---|---|\n| 1 | 2 |"}, {"id": 2, "phase": "develop", "agent": "bert"}
        self.assertEqual(self.stages(plan), "plan")
        self.assertEqual([x.inner_text() for x in pg.locator(".stnav .sth b").all()], ["Planen", "Entwickeln", "Review", "Testen", "Kollegen"])
        self.assertIn("Plan lesen und freigeben", pg.locator("#wMain .wdec").first.inner_text())
        self.assertEqual(pg.locator("#wMain [data-wgate='1']").count(), 1, "ein Ort zum Freigeben")
        self.assertEqual(pg.locator("#wMain .strep td").count(), 2, "der Bericht ist gerendert")
        self.assertEqual(self.stages(plan, dict(plan, id=3, agent="cara")), "plan")
        self.assertEqual(pg.locator("#wMain [data-wgate]").count(), 2, "bei mehreren Plänen je einer")
        ok = dict(plan, gate="ok")
        self.assertEqual(self.stages(ok), "develop")
        self.assertEqual(self.stages(ok, dev), "review")
        self.assertEqual(self.stages(ok, dev, crew={"develop": ["bert"], "review": ["anna"]}), "review")
        self.assertEqual(self.stages(ok, dev, crew={"develop": ["bert"]}), "test", "ohne Reviewer folgt der eigene Test")
        self.assertEqual(pg.locator("#wMain .wdec [data-wgate='2']").count(), 1)
        self.stages(ok, dict(dev, manual=[{"i": 0, "kind": "review", "step": "Diff gelesen", "done": False}, {"i": 1, "kind": "test", "step": "Ausprobiert", "done": True}]), crew={"develop": ["bert"]})
        self.assertEqual(pg.locator("#wMain [data-wman]").count(), 2, "alle Punkte, die die Abnahme verlangt")
        self.assertIn("noch ein Punkt", pg.locator("#wMain .wdec").first.inner_text())
        self.assertEqual(self.stages(ok, dev, {"id": 3, "phase": "review", "agent": "anna"}), "test")
        # Kollegen erst nach dem eigenen Test: Abnahme steht bei «Du bist dran» und öffnet die Station
        self.assertIn("Selbst testen", pg.locator("#wMain .wdec").first.inner_text())
        self.assertEqual(pg.locator("#wMain .wdec [data-wgate='2']").count(), 1)
        mine = dict(dev, gate="ok", gate_note="selbst getestet, weiter zu den Kollegen")
        self.assertEqual(self.stages(ok, mine, {"id": 3, "phase": "review", "agent": "anna"}), "peers")
        self.assertEqual(self.stages(ok, mine, {"id": 3, "phase": "develop", "agent": "bert"}), "review", "neuer Stand: wieder von vorn")
        # Freigabe des Codes im Lauf-Dialog heisst «weiter ins Review», nicht «selbst getestet»
        self.assertEqual(self.stages(ok, dict(dev, gate="ok"), {"id": 3, "phase": "review", "agent": "anna"}), "test")
        self.assertEqual(self.stages(ok, mine, {"id": 3, "phase": "review", "agent": "anna", "findings": [{"severity": "hoch", "path": "A", "line": 1, "text": "x"}]}), "review", "spätere Befunde heben die Abnahme auf")
        self.assertEqual(self.stages(ok, dev, {"id": 3, "phase": "test", "agent": "cara", "gate": "ok"}), "peers")
        # Mit eingeschaltetem Ablauf erst, wenn er durch ist
        self.assertEqual(self.stages(ok, dev, {"id": 3, "phase": "test", "agent": "cara"}), "test")
        for do, who, n in (("start", "", 0), ("wait", "agent", 0), ("done", "du", 1), ("wait", "du", 1)):
            got = pg.evaluate("""([d, who]) => { WAB[WSEL] = { on: true, next: { do: d, why: 'x', who } }; renderWeiche();
              return document.querySelectorAll("#wMain .wdec [data-wgate='3']").length; }""", [do, who])
            self.assertEqual(got, n, do + who)
        pg.evaluate("delete WAB[WSEL]")
        bad = {"id": 3, "phase": "review", "agent": "anna", "findings": [{"severity": "hoch", "path": "A.java", "line": 3, "text": "Das `x` ist **falsch** <img src=x onerror=alert(1)>"}]}
        self.assertEqual(self.stages(ok, dev, bad), "review")
        self.assertEqual(pg.locator("#wMain .stgrid .stf b").inner_text(), "falsch")
        self.assertEqual(pg.locator("#wMain .stf img").count(), 0)
        pg.locator("[data-stv=develop]").click()
        self.assertEqual(pg.locator("#wMain [data-wback]").count(), 0, "zurückgegeben wird dort, wo die Befunde stehen")
        pg.locator("#wMain .wdec [data-stv=review]").click()
        self.assertEqual(pg.locator("#wMain [data-wback]").get_attribute("data-wback"), "3")
        # Neue Runde: die Leiste zeigt sie, die offene Ansicht bleibt
        pg.evaluate("AG().runs.push(Object.assign({}, AG().runs[1], { id: 4, status: 'läuft', active: true })); renderWeiche()")
        self.assertIn("Runde 2", pg.locator(".stnav").inner_text())
        self.assertEqual(pg.locator(".stt.on").get_attribute("data-stv"), "review")
        self.assertIn("jetzt", pg.locator("[data-stv=develop]").first.inner_text())
        pg.evaluate("AG().runs[3].status = 'fertig'; AG().runs[3].active = false; renderWeiche()")
        self.assertIn("noch nicht geprüft", pg.locator(".stnav [data-stv=review]").inner_text())
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), self.width)

    def test_coordinator_belongs_to_planning(self):
        """2026.53.12: der Koordinator steht in «Planen», und ein spätes Gespräch mit ihm wirft die Aufgabe nicht zurück."""
        pg, co, dev = self.pg, {"id": 1, "phase": "coordinate", "agent": "cara", "summary": "Universum **läuft**"}, {"id": 2, "phase": "develop", "agent": "bert"}
        nav = lambda: pg.locator(".stnav [data-stv=plan]").inner_text()
        self.assertEqual(self.stages(dict(co, active=True, status="läuft")), "plan")
        self.assertIn("richtet ein", nav())
        self.assertEqual(self.stages(co, crew={"plan": ["anna"], "develop": ["bert"]}), "plan")
        self.assertIn("eingerichtet", nav())
        self.assertEqual(pg.locator("[aria-label=Einrichtung] .strep b").filter(has_text="läuft").count() + pg.locator("[aria-label=Einrichtung] strong").count(), 1)
        self.assertEqual(self.stages(co, crew={"develop": ["bert"]}), "develop")
        self.assertEqual(self.stages(dict(co, status="fehlgeschlagen")), "plan")
        self.assertIn("wurde nicht fertig", pg.locator("#wMain .wdec").first.inner_text())
        self.assertEqual(self.stages(co, dev, dict(co, id=3, ask="[tinyops] Antwort auf deine Frage:\nx", resume_of="1")), "review")

    def test_coordinator_gets_his_run_back(self):
        """2026.53.12: «Zurückgeben» geht beim Koordinator in seine Sitzung, nicht zu einem Entwickler."""
        pg, sent = self.pg, []
        html = lambda ph: pg.evaluate("p => agGateHtml({ id: 1, phase: p, phase_label: p, status: 'fertig', gate: 'back', gate_note: 'Port fehlt', manual: [], agent: 'cara' })", ph)
        self.wait_js("!!(state && state.flow)", 15000)
        self.assertIn("Zurück an den Koordinator", html("coordinate"))
        self.assertIn("Zurück ans Entwickeln", html("review"))
        pg.route("**/api/agents/tail", lambda r: r.fulfill(json={"text": ""}))
        pg.route("**/api/agents/continue", lambda r: (sent.append(r.request.post_data_json), r.fulfill(json={"id": 2, "session": True})))
        self.stages({"id": 1, "phase": "coordinate", "agent": "cara", "gate": "back", "gate_note": "Port fehlt", "qa": [], "checks": []})
        pg.evaluate("AG().agents.forEach(a => Object.assign(a, { roles: [], active: 0, kind: 'custom' })); openRunDlg(1)")
        pg.locator("#agBackGo").click()
        pg.wait_for_timeout(400)
        self.assertEqual(sent, [{"run": 1, "text": "Port fehlt"}])
        pg.unroute("**/api/agents/tail")
        pg.unroute("**/api/agents/continue")
        pg.evaluate("agClose()")

    def test_talks_of_agents(self):
        """2026.53.11: die Runde zeigt Gespräche mit Nummer, Art und Stand; was sich nicht klärt, steht bei «Du bist dran»."""
        pg = self.pg
        item = lambda i, run, role, text, **kw: dict({"id": i, "run": run, "role": role, "name": role, "text": text, "end": False, "sent": []}, **kw)
        th = lambda i, kind, state, items, **kw: dict({"id": i, "kind": kind, "label": kind.capitalize(), "from": "review", "to": "develop", "state": state, "why": "", "items": items, "du": "", "can": True}, **kw)
        ts = [th("2.0", "frage", "offen", [item("2.0", 2, "review", "Gilt **503** auch? <img src=x onerror=alert(1)>")]),
              th("2.1", "einwand", "du", [item("2.1", 2, "review", "Schritt 3 bricht AK2"), item("3.0", 3, "develop", "Nein")], why="Nach 4 Beiträgen nicht einig."),
              th("2.2", "hinweis", "zugestellt", [item("2.2", 2, "review", "Port 8089")])]
        self.stages({"id": 1, "phase": "develop", "agent": "bert"}, {"id": 2, "phase": "review", "agent": "anna", "thread": [{"who": "agent", "to": "develop", "say": 0, "sent": [], "text": "Gilt 503 auch?", "run": 2, "kind": "frage"}]},
                    {"id": 3, "phase": "develop", "agent": "bert", "talk": True, "resume_of": "1"})
        self.assertEqual(pg.evaluate("stNow(fEntry(WSEL))"), "test", "eine reine Antwort ist kein Schritt")
        self.assertEqual(pg.evaluate("""() => { const o = AG().runs, r = (says, id, x) => Object.assign({}, o[1], { id, says, findings: [] }, x);
          const f = says => { AG().runs = [o[0], r([], 2, { findings: [{ severity: 'hoch' }] }), r(says, 3, { talk: true, resume_of: '2' })]; return wIsStep(AG().runs[2]); };
          const out = [f([{ end: false }]), f([{ end: true }])]; AG().runs = o; return out; }"""), [False, True], "zurückgezogen nur mit Zustimmung")
        self.assertEqual(pg.evaluate("""() => { const o = AG().runs, ak = (...s) => s.map((state, i) => ({ n: i + 1, text: '', state })), r = (id, criteria, x) => Object.assign({}, o[1], { id, phase: 'test', findings: [], criteria }, x);
          AG().runs = [r(1, ak('open', 'open', 'open')), r(2, ak('', 'ok', ''), { talk: true, resume_of: '1' }), r(3, ak('', '', 'ok'), { talk: true, resume_of: '2' })];
          const n = wOpenAk(AG().runs[2]); AG().runs = o; return n; }"""), 1, "nicht erneut Gemeldetes bleibt offen")
        pg.evaluate("ts => { wAbLoad = () => {}; WTALK = { [WSEL]: ts }; WAB = {}; renderWeiche(); }", ts)
        self.assertIn("brauchen deinen Entscheid", pg.locator("#wMain .wdec").first.inner_text())
        self.assertIn("in der Runde ansehen", pg.evaluate("(WCHAT[WSEL] = 'anna', renderWeiche(), document.querySelector('.wchat').innerText)"))
        pg.locator("#wMain .wdec [data-wtab=runde]").click()
        self.assertEqual(pg.locator(".wtks > .wtk").count(), 3)
        self.assertEqual(pg.locator(".wtk img").count(), 0)
        self.assertEqual(pg.locator(".wtk strong, .wtk b").filter(has_text="503").count(), 1)
        self.assertIn("nicht einig", pg.locator(".wtk.s-du").inner_text())
        self.assertFalse(pg.locator(".wtkd").evaluate("d => d.open"), "Erledigtes ist zugeklappt")
        self.assertEqual(pg.locator(".wtab.rund .wdot").inner_text(), "2")
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), self.width)
        sent = []
        pg.route("**/api/agents/talk", lambda r: (sent.append(r.request.post_data_json), r.fulfill(json={"run": 9})))
        pg.locator("[data-wtin='2.1']").fill("AK2 gilt")
        pg.locator("[data-wtin='2.1']").press("Enter")
        pg.wait_for_timeout(300)
        self.assertEqual({k: sent[0][k] for k in ("thread", "do", "text")}, {"thread": "2.1", "do": "decide", "text": "AK2 gilt"})
        pg.unroute("**/api/agents/talk")

    def test_branches_colleagues_and_sonar(self):
        """2026.53.9: Branches mit Worktrees in jeder Ansicht; im Review die Kommentare am MR und die Sonar-Findings."""
        pg = self.pg
        self.stages({"id": 1, "phase": "develop", "agent": "bert", "project_id": 1, "finished": 1, "tree": {"access": "schreibt", "place": "Worktree", "branch": "agent/x-1", "from": "f", "of": "", "sha": "abc", "commits": 2, "warn": ""}},
                    {"id": 2, "phase": "review", "agent": "anna", "project_id": 1, "active": True, "status": "läuft"})
        self.wait_js("!BM.busy[WSEL] && !!BM.d[WSEL]")          # die echte Antwort zuerst, sonst überschreibt sie die Testdaten
        pg.evaluate("""() => { const e = fEntry(WSEL), x = e.c.items.find(x => x.iid) || e.c.items[0]; Object.assign(x, { iid: 41, project_id: 1, sonar: 'ERROR', reviewers: ['kollege'], approved_by: [] });
          BM.sig[e.id] = '1fertig,2läuft'; BM.t[e.id] = Date.now(); BM.d[e.id] = { universes: [], errors: [{ where: 'devops', error: 'nicht erreichbar' }], repos: [{ project_id: 1, name: 'core', feature: [x.branch], mrs: [], agent_branches: [{ branch: 'agent/x-1', run: 1, status: 'fertig' }],
            worktrees: [{ where: 'hier', path: '/w/a', branch: x.branch, warnings: [] }, { where: 'hier', path: '/w/b', branch: 'agent/x-1', run: 1, warnings: ['nicht gepusht'] }, { where: 'hier', path: '/w/c<b>', branch: 'alt', warnings: ['3 geänderte Dateien, nicht committet'] }] }] }; renderWeiche(); }""")
        for v in ("plan", "develop", "test", "review"):
            pg.locator(f"[data-stv={v}]").first.click()
            self.assertEqual(pg.locator("#wMain .xbr tbody tr").count(), 4, v)
        t = pg.locator("#wMain .xbr").inner_text()
        for w in ("3 Worktrees", "2 mit Hinweis", "nicht gepusht", "3 geänderte Dateien", "devops: nicht erreichbar", "Gate rot"):
            self.assertIn(w, t)
        self.wait_js("document.querySelectorAll('.xsq .xfind li').length >= 3")
        self.assertEqual(pg.locator(".xrev").count(), 0)
        pg.locator("[data-stv=peers]").first.click()
        self.wait_js("document.querySelectorAll('.xrev .stf > li').length === 3")
        self.assertIn("nach deinem eigenen Test", pg.locator("#wMain").inner_text())
        self.assertIn("@kollege · noch offen", pg.locator(".xrev").inner_text())
        self.assertIn("3 offene Punkte", pg.locator(".stnav [data-stv=peers]").inner_text())
        pg.locator("[data-stv=review]").first.click()
        self.assertTrue(pg.locator("[data-xsend]").first.is_disabled(), "solange ein Agent arbeitet, geht nichts an den Entwickler")
        pg.evaluate("AG().runs[1].active = false; AG().runs[1].status = 'fertig'; BM.sig[WSEL] = '1fertig,2fertig'; renderWeiche()")
        self.assertIn("Selbst testen", pg.locator("#wMain .wdec").first.inner_text(), "der eigene Test geht den Kollegen vor")
        pg.evaluate("AG().runs[0].gate = 'ok'; AG().runs[0].gate_note = ST_SELF; renderWeiche()")
        self.assertIn("3 offene Punkte von Kollegen", pg.locator("#wMain .wdec").first.inner_text())
        n = pg.locator(".xsq .xfind li").count()
        pg.locator(".xsq [data-xpick]").first.uncheck()
        # Mehrere Repos: ohne Entwickler in diesem Projekt kein Knopf, und ein neuerer in einem anderen bekommt die Findings nicht
        pg.evaluate("AG().runs[0].project_id = 3; renderWeiche()")
        self.assertEqual(pg.locator("[data-xsend^='1:']").count(), 0)
        pg.evaluate("AG().runs[0].project_id = 1; AG().runs.push(Object.assign({}, AG().runs[0], { id: 5, project_id: 2 })); renderWeiche()")
        sent = []
        pg.route("**/api/agents/back", lambda r: (sent.append(r.request.post_data_json), r.fulfill(json={"id": 9})))
        self.assertIn(str(n - 1), pg.locator("[data-xsend]").first.inner_text())
        pg.locator("[data-xsend]").first.click()
        pg.wait_for_timeout(300)
        self.assertEqual((sent[0]["run"], sent[0]["note"].count("\n- ")), (1, n - 1))
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), self.width)
        # Am Branch nennt Sonar auch Altlasten: nichts vorgewählt, und der Auftrag behauptet nicht, es sei neuer Code
        f = "{ rule: 'r', path: 'p', line: 1, text: 't', severity: 'MAJOR' }"
        self.assertEqual(pg.evaluate(f"[xPicked('1:41:', {f}), xPicked('1::zweig', {f}), xSonarNote([{f}], false).text.includes('neuen Code')]"), [True, False, False])

    def test_branch_row_shows_the_latest_run(self):
        """Fortsetzung auf demselben Branch: der laufende Lauf steht da, der alte Hinweis nicht mehr."""
        tree = {"access": "schreibt", "place": "Worktree", "branch": "agent/x-1", "from": "f", "of": "", "sha": "abc", "commits": 2, "warn": "2 Dateien nicht committet"}
        self.stages({"id": 1, "phase": "develop", "agent": "bert", "project_id": 1, "tree": tree},
                    {"id": 2, "phase": "develop", "agent": "bert", "project_id": 1, "active": True, "status": "läuft", "tree": dict(tree, warn="")})
        self.wait_js("!BM.busy[WSEL] && !!BM.d[WSEL]")
        self.pg.evaluate("BM.d[WSEL].repos = [{ project_id: 1, name: 'core', feature: [], mrs: [], agent_branches: [], worktrees: [{ where: 'hier', path: '/w/b', branch: '', run: 1, warnings: [] }] }]; renderWeiche()")
        t = self.pg.locator("#wMain .xbr tr.xk-agent").inner_text()
        self.assertIn("Lauf 2", t)
        self.assertNotIn("nicht committet", t)

    def test_reviews_for_colleagues_stay_visible(self):
        pg = self.pg
        self.wait_js("!!(state && state.flow)", 15000)
        pg.evaluate("setView('weiche')")
        self.wait_js("!!document.querySelector('.wgrp')")
        want = pg.evaluate("wEntries().filter(e => e.t === 'review' && e.d.next.kind !== 'done').length")
        self.assertIn(f"Reviews für Kollegen {want}", " ".join(pg.locator("#wList").inner_text().split()))
        self.assertEqual(pg.evaluate("[...document.querySelectorAll('#wMore [data-wsel]')].filter(b => (wEntries().find(e => e.id === b.dataset.wsel) || {}).t === 'review').length"), 0)

    def test_agent_chat_is_rendered_markdown(self):
        pg = self.pg
        long = "Zeile\n\n" * 60
        self.stages({"id": 1, "phase": "develop", "agent": "anna", "thread": [{"who": "du", "run": 1, "text": "Bitte **so**"}, {"who": "agent", "run": 1, "text": "- a\n  - b\n\n```\n<b>x</b>\n```"},
                     {"who": "agent", "run": 1, "to": "review", "say": 0, "sent": [], "text": "Schau [hier](https://example.ch/a) und [da](javascript:alert(1))"}, {"who": "agent", "run": 1, "text": long}]})
        pg.locator("[data-stv=develop]").click()
        self.assertEqual(pg.locator(".wmsgs > li").count(), 4)
        self.assertEqual(pg.locator(".wmsgs > li.me b").last.inner_text(), "so")
        self.assertEqual(pg.locator(".wmsgs > li ul ul li").inner_text(), "b")
        self.assertIn("<b>x</b>", pg.locator(".wmsgs pre").inner_text())
        self.assertEqual([a.get_attribute("href") for a in pg.locator(".wmsgs .mdv a").all()], ["https://example.ch/a"])
        pg.locator(".wmsgs [data-mdmore]").click()
        pg.evaluate("renderWeiche()")
        self.assertEqual(pg.locator(".wmsgs .mdcut").count(), 0, "aufgeklappt bleibt aufgeklappt")
        pg.locator("[data-wtab=runde]").click()
        self.assertEqual(pg.locator(".wmsgs > li.say a").count(), 1)

    def test_own_task_and_review_task_are_named(self):
        pg = self.pg
        self.wait_js("!!(state && state.flow)", 15000)
        pg.evaluate("setView('weiche')")
        self.wait_js("!!document.querySelector('#wMain .whead')")
        ids = pg.evaluate("(() => { const l = wEntries(); return [l.find(e => e.t === 'card' && !e.c.idea_id && e.c.key).id, l.find(e => e.t === 'review' && rvMr(e)).id]; })()")
        pg.evaluate("""id => { WSEL = id; const run = (i, phase, agent, extra) => Object.assign({ id: i, ticket: id, phase, phase_label: phase, agent, agent_name: agent, status: 'fertig', active: false, findings: [], criteria: [], manual: [], where: 'lokal', gate: '',
            tree: { access: phase === 'review' ? 'liest' : 'schreibt', place: 'eigener Worktree', branch: phase === 'review' ? '' : 'agent/x-1', from: 'f', of: '', sha: 'abc', commits: 1, warn: '' } }, extra);
          AG().runs = [run(1, 'develop', 'dev'), run(2, 'review', 'anna', { findings: [{ severity: 'hoch' }] }), run(3, 'review', 'bert'), run(4, 'review', 'mr', { mr: { iid: 5 } })];
          CREW = { [id]: { develop: ['ui'], review: ['ui', 'b'], review_mode: 'all' } }; renderWeiche(); }""", ids[0])
        pg.locator("[data-stv=review]").click()
        t = pg.locator("#wMain").inner_text()
        self.assertIn("Eigene Aufgabe", t)
        self.assertEqual(pg.locator("#wMain .wchain .wstepr").count(), 3, "das Review eines MR steht nicht in der Kette")
        self.assertEqual(pg.locator("#wMain [data-wback]").get_attribute("data-wback"), "2,3")
        self.assertTrue(pg.locator("[name=wRvMode][value=all]").is_checked())
        pg.locator("[data-stv=develop]").click()
        self.assertGreaterEqual(pg.locator("#wMain .xbr tbody tr").count(), 1)
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), self.width)
        pg.evaluate("id => { WSEL = id; renderWeiche(); }", ids[1])
        t = pg.locator("#wMain").inner_text()
        self.assertIn("Review-Aufgabe", t)
        self.assertEqual(pg.locator("#wMain .xbr, #wMain .wablauf").count(), 0)
        # Der ältere Reviewer schlägt einen Schritt von Hand vor, der jüngste keinen: er steht trotzdem da, mit seinem Lauf
        pg.evaluate("""id => { const m = rvMr(fEntry(id)); m.sha = m.sha || 'abcdef1234'; const run = (i, a, manual) => ({ id: i, ticket: 'x', phase: 'review', agent: a, agent_name: a, status: 'fertig', active: false, findings: [], criteria: [], manual, mr: { iid: m.iid, project_id: m.project_id, sha: m.sha } });
          AG().runs = [run(21, 'anna', [{ i: 0, kind: 'test', step: 'Kunde speichern', done: false }]), run(22, 'bert', [])]; renderWeiche(); }""", ids[1])
        self.assertEqual(pg.locator("#wMain [data-wman]").get_attribute("data-wman"), "21:0")
        # Einer gescheitert: nicht «in GitLab entscheiden», sondern neu starten, und nur ihn (Runde 6)
        pg.evaluate("""id => { AG().agents = ['anna', 'bert'].map(i => ({ id: i, name: i, cloud: false, roles: {} })); AG().runs[0].manual = []; AG().runs[1].status = 'fehlgeschlagen';
          CREW = { [id]: { review: ['anna', 'bert'], review_mode: 'all' } }; renderWeiche(); }""", ids[1])
        self.assertIn("bert wurde nicht fertig", pg.locator("#wMain .wdec").inner_text())
        sent = []
        pg.route("**/api/review/start", lambda r: (sent.append(r.request.post_data_json), r.fulfill(json={"id": 9, "agent": "bert", "api": True, "runs": [{"id": 9}], "failed": []})))
        pg.locator("#wMain .wdec [data-wgo]").click()
        pg.wait_for_timeout(400)
        self.assertEqual(sent[0]["agents"], ["bert"])


class TestSpot(UiCase):
    """2026.53.8: Testen auf dem Agenten-Rechner: Einstellungen und Kasten zum Lauf."""
    def test_settings(self):
        pg, sent = self.pg, []
        pg.route("**/api/settings/test/kube", lambda r: (sent.append(r.request.post_data_json), r.fulfill(json={"ok": True, "contexts": ["dev"], "steps": [{"id": "k", "title": "Grenze", "status": "warn", "detail": "<b>mehr</b>", "hint": ""}]})))
        self.tab("Einstellungen")
        self.wait_js("!!document.querySelector('#te-setup [data-kube]')")
        pg.evaluate("document.querySelector('#te-setup').closest('details') && (document.querySelector('#te-setup').closest('details').open = true)")
        pg.locator("#te-setup [data-kube=local][data-kf=context]").fill("dev")
        pg.locator("#te-setup [data-kube=local][data-kf=namespace]").fill("ich")
        pg.locator("#te-setup [data-kubetest=local]").click()
        self.wait_js("document.querySelector('#kube-res-local').innerText.includes('Grenze')")
        self.assertEqual(sent[0]["kube"], {"context": "dev", "namespace": "ich"})
        self.assertEqual(pg.locator("#kube-res-local b", has_text="mehr").count(), 0)
        self.assertEqual(pg.evaluate("collect().kube.namespace"), "ich")
        pg.evaluate("P.length || (P.push({ id: 1, name: 'core' }), renderTestSetup())")
        pg.locator("[data-tek='0']").select_option("helm")
        pg.locator("[data-tef='0:up']").fill("{helm} upgrade x")
        self.assertEqual(pg.evaluate("collect().projects[0].agent_env.up"), "{helm} upgrade x")

    def test_plan_from_an_analysis(self):
        """Antwort des Agenten einfügen, prüfen, übernehmen; zwei Ziele im Kasten."""
        pg, text = self.pg, (Path(__file__).resolve().parent.parent / "prompts" / "build-analysis.md").read_text(encoding="utf-8")
        self.tab("Einstellungen")
        self.wait_js("!!document.querySelector('#te-setup')")
        pg.evaluate("P.push({ id: 9901, name: 'shop-app' }); renderTestSetup(); for (let e = document.querySelector('#te-plan'); e; e = e.parentElement) if (e.tagName === 'DETAILS') e.open = true")
        pg.locator("#te-answer").fill("kaputt")
        pg.locator("[data-teparse]").click()
        self.wait_js("document.querySelector('#te-found').innerText.includes('JSON')")
        pg.locator("#te-answer").fill(text.replace("shop-legacy hat", "<b>x</b> hat"))
        pg.locator("[data-teparse]").click()
        self.wait_js("document.querySelector('#te-found').innerText.includes('<Ticket>-SNAPSHOT')")
        self.assertIn("<b>x</b>", pg.locator("#te-found").inner_text())
        pg.locator("[data-teapply]").click()
        self.assertEqual(pg.evaluate("collect().projects.find(p => p.name === 'shop-app').agent_env.plan.images.length"), 2)
        sent, st = [], {"ok": True, "kind": "Bauplan", "name": "ti-x-1", "port": 1, "logs": True, "url": "", "state": "gestoppt", "rc": "", "sha": "", "dirty": 0, "ts": 0, "log": "",
                        "targets": [{"id": "cluster", "label": "Harbor und Kubernetes"}, {"id": "compose", "label": "Compose, ohne Pushen"}], "images": ["reg.ch/t/web"], "tag": "X-1-SNAPSHOT"}
        pg.route("**/api/testenv**", lambda r: r.fulfill(json=dict(st)) if r.request.method == "GET" else (sent.append(r.request.post_data_json), r.fulfill(json={"ok": True})))
        pg.evaluate("setView('dashboard'); document.querySelector('main, body').insertAdjacentHTML('afterbegin', teBox(1))")
        self.wait_js("document.querySelector('[data-te=\"1\"]').innerText.includes('web:X-1-SNAPSHOT')")
        pg.locator("[data-te='1'] [data-tetarget=compose]").click()
        self.wait_js("true")
        pg.wait_for_timeout(300)
        self.assertEqual(sent, [{"run": 1, "do": "up", "target": "compose"}])

    def test_box_follows_the_state(self):
        pg, sent, st = self.pg, [], {"ok": True, "kind": "Helm", "name": "ti-x-1", "port": 18001, "logs": True, "url": "http://localhost:18001", "state": "gestoppt", "rc": "", "sha": "", "dirty": 0, "ts": 0, "log": "", "kube": {"context": "", "namespace": "ns"}}
        pg.route("**/api/testenv**", lambda r: r.fulfill(json=dict(st)) if r.request.method == "GET" else (sent.append(r.request.post_data_json), st.update(state="läuft", sha="abcdef123456", log="<i>x</i>"), r.fulfill(json={"ok": True})))
        self.wait_js("!!(state && state.flow)", 15000)
        pg.evaluate("setView('dashboard' in window ? 'dashboard' : 'reviews'); document.querySelector('main, body').insertAdjacentHTML('afterbegin', teBox(1))")
        self.wait_js("document.querySelector('[data-te=\"1\"]').innerText.includes('nicht gestartet')")
        self.assertEqual(pg.locator("[data-te='1'] [data-tedo=down]").count(), 0)
        pg.locator("[data-te='1'] [data-tedo=up]").click()
        self.wait_js("document.querySelector('[data-te=\"1\"]').innerText.includes('abcdef12')")
        self.assertEqual(sent, [{"run": 1, "do": "up"}])
        self.assertEqual(pg.locator("[data-te='1'] pre i").count(), 0)
        self.assertEqual(pg.locator("[data-te='1'] [data-tedo=down]").count(), 1)


class PhoneOutside(UiCase):
    """2026.53.2: von aussen mit dem Handy: eigene Startansicht, Einstellungen fehlen, Antworten überleben den Abgleich."""
    width, height = 390, 844

    def test_start_view(self):
        pg, sent = self.pg, []

        def over(route):
            r = route.fetch()
            d = r.json()
            d["remote"] = True
            if d.get("agents"):
                d["agents"]["runs"] = [{"id": 991, "agent": "x", "agent_name": "Qwen", "ticket": "DLP-101", "title": "Retry", "status": "läuft", "active": True, "phase": "develop", "findings": [], "qa": [],
                                        "question": {"id": 5, "question": "Welche <b>Variante</b>?", "options": ["A", "B"], "blocking": True}}] + [x for x in d["agents"]["runs"] if not x.get("question")]
            route.fulfill(json=d)
        pg.route("**/api/overview", over)
        pg.route("**/api/agents/answer", lambda r: (sent.append(r.request.post_data_json), r.fulfill(json={"ok": True})))
        pg.goto(_url)
        self.wait_js("!document.getElementById('viewMobil').hidden && document.querySelectorAll('#viewMobil .mq').length === 1 && document.querySelectorAll('#viewMobil [data-dfopen]').length === 3", 15000)
        self.assertEqual(pg.locator("#viewMobil .mq p b").count(), 0, "Text der Frage ist nie HTML")
        self.assertEqual([x for x in pg.locator("#bottomnav button:visible").all_inner_texts() if "Einstellungen" in x or "Fokus" in x], [])
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 390)
        pg.locator("#mAns991").fill("eigene Antwort")
        pg.evaluate("load()")
        pg.wait_for_timeout(600)
        self.assertEqual(pg.locator("#mAns991").input_value(), "eigene Antwort")
        pg.locator(".mq .primary").click()
        pg.wait_for_timeout(500)
        self.assertEqual((sent[0]["run"], sent[0]["qid"], sent[0]["text"]), (991, 5, "eigene Antwort"))
        # Am Rechner beantwortet, der Agent fragt schon das Nächste: die Antwort geht nie an die neue Frage (Review vom 28.12.)
        pg.locator("#mAns991").fill("für die alte")
        pg.evaluate("(() => { const q = AG().runs.find(r => r.id === 991).question; q.id = 6; q.question = 'Neue Frage'; q.options = []; renderMobil(); })()")
        pg.locator(".mq .primary").click()
        self.wait_js("document.getElementById('viewMobil').innerText.includes('Nicht geschickt') && document.querySelector('.mq p').innerText === 'Neue Frage'")
        self.assertEqual(len(sent), 1)
        self.assertIn("für die alte", pg.locator("#viewMobil [role=alert]").inner_text())
        # Option geklickt, während ein eigener Entwurf im Feld steht: beide bleiben lesbar, nichts wird geschickt (Runde 2)
        pg.locator("[data-mlost]").click()
        pg.evaluate("(() => { const q = AG().runs.find(r => r.id === 991).question; q.id = 7; q.options = ['A']; renderMobil(); })()")
        pg.locator("#mAns991").fill("mein Entwurf")
        pg.evaluate("document.activeElement.blur(); renderMobil()")
        self.assertEqual(pg.locator("#mAns991").input_value(), "mein Entwurf", "gleiche Frage: der Entwurf bleibt im Feld")
        pg.evaluate("(() => { const f = state.flow; state.flow = null; renderMobil(); state.flow = f; renderMobil(); })()")
        self.assertEqual(pg.locator("#mAns991").input_value(), "mein Entwurf", "Stand kurz nicht lesbar: der Entwurf bleibt")
        pg.evaluate("AG().runs.find(r => r.id === 991).question.id = 8")
        pg.locator(".mq button", has_text="A").first.click()
        self.wait_js("document.querySelector('#viewMobil [role=alert]').innerText.includes('mein Entwurf')")
        self.assertIn("«A»", pg.locator("#viewMobil [role=alert]").inner_text())
        self.assertEqual((len(sent), pg.locator("#mAns991").input_value()), (1, ""))
        pg.locator("#viewMobil [data-dfopen]").first.click()
        self.wait_js("!!document.querySelector('.df .dft')")
        self.assertLessEqual(pg.evaluate("document.documentElement.scrollWidth"), 390)

    def test_not_at_the_machine(self):
        self.wait_js("!!(state && state.flow)", 15000)
        self.assertFalse(self.pg.evaluate("document.body.classList.contains('mob') || view === 'mobil'"))


class AccessPage(UiCase):
    """2026.53.2: Einstellungen sagen, wo tinyops wirklich lauscht und ob von aussen schon etwas ankam."""
    def test_state_and_help(self):
        pg = self.pg

        def st(route):
            r = route.fetch()
            d = r.json()
            d["demo"] = False
            d["access"].update(network=True, bind="127.0.0.1, 10.8.0.14")
            d["listen"].update(status={"127.0.0.1": {"state": "on", "why": ""}, "10.8.0.14": {"state": "wait", "why": "fehlt"}}, seen={},
                               ifaces=[{"ip": "10.8.0.14", "name": "wg0", "kind": "vpn"}, {"ip": "172.17.0.1", "name": "docker0", "kind": "virtual"}])
            route.fulfill(json=d)
        pg.route("**/api/settings", st)
        self.tab("Einstellungen")
        self.wait_js("!!document.querySelector('.accst')", 10000)
        t = pg.locator(".accst").text_content() + pg.locator(".accwhy").text_content()
        for want in ("10.8.0.14:8765" if ":8765" in t else "10.8.0.14:", "wartet", "noch keine Anfrage", "ufw allow in on wg0"):
            self.assertIn(want, t)
        self.assertEqual(pg.locator(".savebar [data-accrestart]").count(), 1, "gespeichert, aber noch nicht neu gestartet: steht unten in der Leiste")
        self.assertEqual(pg.locator("[data-accip]").count(), 1, "Docker-Netze werden nicht angeboten")
        pg.evaluate("document.querySelector('[data-accip]').click()")
        self.assertEqual(pg.evaluate("[document.getElementById('acc-only').value, document.getElementById('acc-net').checked]"), ["10.8.0.14", True])


class Screens(UiCase):
    """2026.51.8 (direkt beauftragt am 19.12.): die drei Bildschirme Full HD, 2300×1440 und 4K (mit 100 % und 150 % Skalierung)
    und das Handy. Keine Ansicht scrollt seitlich, breite Bildschirme nutzen die Breite, Höhen passen auf den Bildschirm."""
    SIZES = (("Notebook", 1440, 900), ("klein", 1280, 800), ("Full HD", 1920, 1080), ("2300x1440", 2300, 1440), ("4K 150 %", 2560, 1440), ("4K 100 %", 3840, 2160))
    VIEWS = ("focus", "weiche", "reviews", "mobil", "board", "ws", "overview", "time", "qa", "settings")
    USED = """(() => { const v = [...document.querySelectorAll('[id^=view]')].find(e => !e.hidden && e.offsetParent !== null);
        let l = 1e9, r = 0; v.querySelectorAll('*').forEach(x => { const q = x.getBoundingClientRect(); if (q.width && q.height) { l = Math.min(l, q.left); r = Math.max(r, q.right); } });
        return { id: v.id, doc: document.documentElement.scrollWidth, vw: innerWidth, used: (r - l) / innerWidth }; })()"""

    def show(self, v):
        self.pg.evaluate("setView(%r)" % v)
        self.pg.wait_for_timeout(500)
        return self.pg.evaluate(self.USED)

    def test_wide_screens(self):
        pg = self.pg
        self.wait_js("document.querySelectorAll('#fStack .ftitle').length > 3", 15000)
        for name, w, h in self.SIZES:
            pg.set_viewport_size({"width": w, "height": h})
            for v in self.VIEWS:
                m = self.show(v)
                self.assertLessEqual(m["doc"], m["vw"], "%s, %s: seitlicher Scrollbalken" % (name, v))
                if v in ("focus", "qa", "time", "ws"):
                    self.assertGreater(m["used"], 0.6, "%s, %s nutzt nur %d %% der Breite" % (name, v, m["used"] * 100))
            self.assertEqual(float(pg.evaluate("getComputedStyle(document.documentElement).zoom")), 1.0,
                             "%s: kein CSS-zoom, er vergrösserte die 100vh-Höhen mit (Review vom 19.12.)" % name)
            pg.evaluate("document.body.style.letterSpacing = '1.4px'")       # breitere Schrift als hier (CI vom 28.12.): die Kopfzeile bleibt im Bild
            self.assertLessEqual(self.show("reviews")["doc"], w, "%s: Kopfzeile mit breiter Schrift" % name)
            pg.evaluate("document.body.style.letterSpacing = ''")
            for box in ("viewOverview", "fStack"):        # Höhen aus 100vh passen auf den Bildschirm
                pg.evaluate("setView(%r)" % ("overview" if box == "viewOverview" else "focus"))
                pg.wait_for_timeout(300)
                bottom = pg.evaluate("document.getElementById(%r).getBoundingClientRect().bottom" % box)
                self.assertLessEqual(bottom, h + 1, "%s: %s ragt unter den Bildschirm" % (name, box))

    def test_weiche_chat_beside_on_wide(self):
        pg = self.pg
        pg.set_viewport_size({"width": 2300, "height": 1440})
        self.show("weiche")
        self.wait_js("!!document.querySelector('#wMain .wcol')", 15000)
        pg.evaluate("""(() => { const s = document.createElement('section'); s.className = 'wchat';
            s.innerHTML = '<h3>Gespräch</h3><ol class="wmsgs"><li>eins</li><li>zwei</li></ol>'; document.getElementById('wMain').appendChild(s); })()""")
        col, chat = pg.evaluate("[...['.wcol', '.wchat']].map(q => document.querySelector('#wMain ' + q).getBoundingClientRect().toJSON())")
        self.assertGreaterEqual(chat["left"], col["right"], "Gespräch rechts neben der Aufgabe")
        self.assertLess(abs(chat["top"] - col["top"]), 2)
        pg.set_viewport_size({"width": 1920, "height": 1080})
        pg.wait_for_timeout(200)
        col, chat = pg.evaluate("[...['.wcol', '.wchat']].map(q => document.querySelector('#wMain ' + q).getBoundingClientRect().toJSON())")
        self.assertGreaterEqual(chat["top"], col["bottom"] - 1, "bei Full HD unter der Aufgabe wie bisher")


class Screens4K(UiCase):
    """2026.51.10: 4K mit 100 % (43 Zoll, wie 2×2 Full HD): die Weiche legt ihre Abschnitte in zwei Spalten statt bei 1100 px zu enden."""
    width, height = 3840, 2160

    def test_weiche_two_columns(self):
        self.pg.evaluate("setView('weiche')")
        self.wait_js("!!document.querySelector('#wMain .wcol .wablauf')", 15000)
        self.pg.locator("[data-stv=plan]").click()              # 2026.53.9: Aufstellung und Ablauf stehen in «Planen» nebeneinander
        r = self.pg.evaluate("""(() => { const g = q => document.querySelector('#wMain .wcol > ' + q).getBoundingClientRect().toJSON();
            return { main: document.getElementById('wMain').getBoundingClientRect().width, setup: g('section.wsetup'), ablauf: g('.wablauf'), dec: g('.wdec') }; })()""")
        self.assertGreater(r["main"], 3000, "die Mitte nutzt die Breite")
        self.assertGreaterEqual(r["ablauf"]["left"], r["setup"]["right"], "Ablauf rechts neben der Aufstellung")
        self.assertLess(abs(r["ablauf"]["top"] - r["setup"]["top"]), 2)
        self.assertGreater(r["dec"]["width"], r["setup"]["width"] * 1.8, "die Entscheidung über die ganze Breite")
        self.assertLessEqual(self.pg.evaluate("document.documentElement.scrollWidth"), 3840)
        # «Aufräumen» (fertige Aufgabe) und ein Review-Abschnitt sind auch .wsetup, gehören aber über die ganze Breite (Review vom 19.12.)
        sp = self.pg.evaluate("""(() => { const c = document.querySelector('#wMain .wcol'), s = document.createElement('section');
            s.className = 'wsetup'; s.innerHTML = '<h3>Aufräumen</h3>'; c.insertBefore(s, c.querySelector('.wauf'));
            const r = [s, c.querySelector('.wauf'), c.querySelector('.wablauf')].map(x => x.getBoundingClientRect().toJSON()); s.remove(); return r; })()""")
        self.assertGreater(sp[0]["width"], sp[1]["width"] * 1.8, "Aufräumen über die ganze Breite")
        self.assertLess(abs(sp[2]["top"] - sp[1]["top"]), 2, "Ablauf bleibt neben der Aufstellung")
        rv = self.pg.evaluate("""(() => { const c = document.createElement('div'); c.className = 'wcol'; c.innerHTML = '<section class="wsetup" aria-label="Review">Review</section>';
            document.getElementById('wMain').prepend(c); const w = c.firstChild.getBoundingClientRect().width, all = c.getBoundingClientRect().width; c.remove(); return [w, all]; })()""")
        self.assertGreater(rv[0], rv[1] * 0.95, "Review-Abschnitt ohne Aufstellung über die ganze Breite")
        self.pg.evaluate("""(() => { if (document.querySelector('#wMain > .wchat')) return; const c = document.createElement('section'); c.className = 'wchat';
            c.innerHTML = '<h3>Gespräch</h3><ol class="wmsgs"><li>eins</li></ol>'; document.getElementById('wMain').appendChild(c); })()""")
        self.pg.wait_for_timeout(200)
        w = self.pg.evaluate("[document.getElementById('wMain').getBoundingClientRect().width, document.querySelector('#wMain > .wcol').getBoundingClientRect().width]")
        self.assertGreater(w[0], 3000, "auch mit Gespräch nutzt die Mitte die Breite")
        self.assertGreater(w[1], 1800, "zwei Spalten links vom Gespräch")


class ScreensPhone(UiCase):
    """Handy: die Weiche ist einspaltig und scrollt nicht seitlich (vorher 511 statt 390 px)."""
    width, height = 390, 844

    def test_no_side_scroll(self):
        for v in ("focus", "weiche", "reviews", "qa", "settings"):
            self.pg.evaluate("setView(%r)" % v)
            self.pg.wait_for_timeout(500)
            doc = self.pg.evaluate("document.documentElement.scrollWidth")
            self.assertLessEqual(doc, 390, v)
        self.pg.evaluate("setView('weiche')")
        self.wait_js("!!document.querySelector('#wMain .wcol')", 15000)
        lst, main = self.pg.evaluate("['wList', 'wMain'].map(i => document.getElementById(i).getBoundingClientRect().toJSON())")
        self.assertGreaterEqual(main["top"], lst["bottom"] - 1, "Mitte unter der Liste, nicht daneben")
        self.assertLess(main["left"], 5)


if __name__ == "__main__":
    unittest.main()
