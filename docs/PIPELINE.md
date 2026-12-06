# Pipeline: jede Woche ein Feature und ein Refactoring

**Stand:** 2026-12-06 (autonome Review- und Release-Regeln). Dein Vorschlag vom 03.12.: Claude baut abends, Codex prüft über Nacht, morgens kommt das Release. Dieses Dokument ist die Anleitung für die geplanten Läufe; jeder Lauf beginnt ohne Erinnerung und liest zuerst diese Datei.

## Woche

| Wann (Zürich) | Wer | Was |
|---|---|---|
| Freitag 18 Uhr | tinyops bei dir | Wochenbericht als Commit auf `bericht/<jahr>-<kw>` in dein privates Repo (Einstellung unter Prüfen → Wochenbericht) |
| Sonntag ca. 20 Uhr | Claude, geplanter Lauf «Feature bauen» | Bericht lesen, oberstes offenes Feature bauen, PR öffnen, `@codex review` |
| Montag ca. 6 Uhr | Claude, «Feature releasen» | Review umsetzen oder begründen, Prüfungen, mergen, Release |
| Dienstag ca. 20 Uhr | Claude, «Refactoring bauen» | dasselbe für das oberste offene Refactoring |
| Mittwoch ca. 6 Uhr | Claude, «Refactoring releasen» | wie Montag |

Installiert wird weiter nur auf deinen Klick in tinyops (mit Selbsttest und Rückfall). Dringendes geht jederzeit als nächste Laufnummer dazwischen.

## Eingaben

1. **Wochenbericht:** im privaten Repo (Einstellung `feedback.repo`, z. B. `AdBuch/tinyops-feedback`), der neueste Branch `bericht/<jahr>-<kw>`, Dateien `bericht.json` (für Maschinen) und `bericht.md`.
   - `next.feature` und `next.refactoring`: das oberste offene, nicht zurückgestellte und nicht blockierte Stück in deiner Reihenfolge.
   - `roadmap`: deine Reihenfolge, deine Notizen je Punkt (`note`), «später» (`later`), eigene Punkte (`wish`).
   - `qa`: Zahlen der Prüfliste; `bericht.md` enthält die Fehler mit deinen Notizen.
   - `problems`: Warnungen und Fehler aus dem Log der Woche, zusammengefasst.
   - Nutzung und deine `tinyops:`-Wünsche stehen in `bericht.md`.
2. **Roadmap im Repo:** `docs/roadmap.json` (Punkte, Lane, Plan-Woche, Status), `docs/ROADMAP.md` (Inhalt je Punkt), `docs/MAINTENANCE-ROADMAP.md` (Slots mit Einstieg und Abnahme), `docs/DECISIONS.md` (was gilt).
3. Vor jedem geplanten Bau-Lauf den Zugriff auf das private Feedback-Repo mit der Identität des geplanten Laufs prüfen (z. B. `gh repo view` und `gh api` für den neuesten Berichtsbranch). Die Claude-Code-GitHub-Integration muss für beide Repos autorisiert sein; alternativ eine separat konfigurierte, nur lesende GitHub-App- oder Fine-grained-Token-Identität mit Contents: read für das Feedback-Repo verwenden. Zugangsdaten ausschliesslich im geschützten Laufzeit-Secret, niemals in Agentenprompts, Logs, öffentlichen PRs oder Commits. Keine Tokens aus tinyops übernehmen. Bei 401/403/404 zuerst zwischen fehlender Berechtigung und tatsächlich fehlendem Bericht unterscheiden; einen Zugriffsausfall ausdrücklich als Blockade melden und keine neuen Feature-/Refactoring-Arbeiten auf Basis eines vermeintlich leeren Berichts starten. Bereits offene Sicherheitskorrekturen dürfen weiterlaufen. Nur bei nachweislich zugänglichem Repo und tatsächlich fehlendem Wochenbericht gilt die Reihenfolge aus `docs/roadmap.json`; das steht dann im PR.

## Bauen (Sonntag Feature, Dienstag Refactoring)

1. `main` holen. Den neuesten Bericht lesen. Lane `feature` (Sonntag) oder `refactoring` (Dienstag).
2. **Bericht einarbeiten** (vor allem anderen, eigener kleiner Commit direkt auf `main`, «Roadmap: Bericht <jahr>-<kw> eingearbeitet»):
   - **Wünsche:** `bericht.json → wishes` hat für jeden Wunsch eine Kennung (`wunsch-JJJJMMTTHHMM`). Jeder Wunsch, dessen Kennung noch in keinem `items[].wishes` steht, wird eingebaut: passt er zu einem bestehenden Stück, dort ergänzen (Summary, Kennung in `wishes`); sonst ein neues Stück direkt nach dem verwandten. Sinngemäss, ohne interne Namen.
   - **Klein heisst sofort:** Ist ein Wunsch in unter einer Stunde machbar und ohne Entscheidung von dir, `small: true` und ganz oben in der Lane einplanen; kleine Stücke laufen im nächsten Release mit (höchstens drei je Release). Fehler bekommen `fix: true` und kommen vor allem anderen.
   - **Antworten:** `bericht.json → questions` enthält deine Antworten. Beantwortete Fragen in `docs/roadmap.json` auf `closed`, das Stück entsprechend anpassen (Blockade lösen, Summary schärfen), Entscheidungen in `docs/DECISIONS.md`.
   - **Neue Fragen:** Braucht ein Stück eine Entscheidung oder Auskunft, die nur du geben kannst, eine Frage unter `questions` anlegen (`id`, `item`, `text`, wenn möglich 2–4 `options`, `hint`, `status: open`, `asked`). tinyops holt `docs/roadmap.json` von `main` (höchstens alle 6 Stunden) und zeigt die Fragen im Fokus und im Tab Roadmap; deine Antwort kommt mit dem nächsten Bericht. Fragen allgemein formulieren, ohne interne Namen.
3. **Zuerst Fehler:** Hat die Prüfliste im Bericht ✗ zu einem Release der letzten zwei Wochen, oder steht im Log ein neuer Fehler, der sich einem Code-Pfad zuordnen lässt: zuerst eine eigene Korrektur (eigener PR, eigene Laufnummer, «Korrektur» im Changelog). Dann weiter mit Schritt 3.
4. **Stück wählen:** `next.<lane>` aus dem Bericht, sonst das oberste offene, nicht blockierte Stück aus `docs/roadmap.json`. Ist es zu gross für eine Nacht, den ersten sinnvollen Teil bauen und den Rest im PR und in `docs/roadmap.json` (Status bleibt `open`, Notiz im Summary) festhalten.
5. **Version:** `python3 tools/release.py next`. Branch `pipeline/<version>-<id>`.
6. **Bauen** nach den Regeln unten, mit Tests. Je Akzeptanzkriterium ein oder mehrere Commits; die Nachricht beginnt mit dem Kriterium (`AK1: …`) und sagt, was der Commit tut.
7. **Dokumentieren:** `VERSION` in `server.py`, `CHANGELOG.md` (Abschnitt `## [<version>]` mit `### Neu/Geändert/Behoben/Intern/Grenzen`, Änderungen für dich mit Grund), `QA-CHECKLIST.md` (`## <version>`, höchstens 6 Punkte von Hand, insgesamt höchstens 59; dafür alte zusammenlegen; was ein Test prüft, mit `[auto: test_modul.Klasse]`), README falls Bedienung neu, `docs/roadmap.json` (Status `running`), `docs/ROADMAP.md` (Zeile im Wochenplan), bei Refactorings das Fortschrittsprotokoll in `docs/MAINTENANCE-ROADMAP.md`, neue Regeln in `docs/DECISIONS.md`.
8. **Prüfen:** `cd tests && TINYOPS_NO_WATCHDOG=1 python3 -m unittest discover -s . -p 'test_*.py'`, Selbsttest, `python3 tools/release.py check` (mit `TINYOPS_FORBIDDEN` oder `--names`, wenn vorhanden). Neue Routen: `TINYOPS_ROUTES_WRITE=1` für den Schnappschuss. Neue Migration: Eintrag in `tests/test_dbschema.py`.
9. **PR öffnen** gegen `main`, Titel `<version>: <Titel>`, Label `pipeline`. Inhalt: worum es geht, welches Stück (`id`) und warum dieses (Bericht, Notiz), was sich für dich ändert, je geänderter Datei eine Zeile «was – warum (Integration oder welche Funktion)», wie getestet, was bewusst nicht gemacht ist. Dann einen Kommentar `@codex review` mit zwei Sätzen, worauf Codex achten soll (Sicherheitsregeln unten, Datenmigrationen, Grenzen des Stücks).

## Releasen (Montag Feature, Mittwoch Refactoring)

1. Die offenen PRs mit Label `pipeline` der Lane nehmen, Korrekturen zuerst.
2. **Autonome Review-Schleife:** Für jeden PR maximal fünf abgeschlossene Codex-Code-Review-Runden insgesamt. Jeden Befund beheben (eigener Commit «Review: …»), Regressionstest ergänzen und pushen; sachlich begründete Nicht-Befunde im Thread dokumentieren. Danach erneut `@codex review` anfordern. Threads nicht allein durch Schliessen als Freigabe werten. Auf den Abschluss für den exakten aktuellen HEAD-SHA achten; nach jedem neuen Commit ist das vorherige Review veraltet. Bei Sicherheits-, Berechtigungs-, Shell-, Git- oder Datenverlustthemen zusätzlich `@codex security review` für den finalen HEAD anfordern. Bei fehlendem Review einmal erneut anfordern; wenn kein Ergebnis im verfügbaren Laufzeitfenster eintrifft, PR offen lassen und im nächsten geplanten Lauf fortsetzen. Nach fünf Runden ohne sauberes Ergebnis nicht mergen, Blockade melden. Kein Merge ohne abgeschlossenes, sauberes Review des finalen HEAD.
3. **Prüfen** wie beim Bauen, dazu CI auf dem PR grün (`gh pr checks --watch`).
4. **Autonom mergen** durch Claude, ohne menschliche Code-Freigabe, ausschliesslich wenn alle Review-Gates und Prüfungen erfüllt sind, keine ungelösten Findings verbleiben, der geprüfte HEAD unverändert ist und der PR mergebar ist. Abhängige PRs in Reihenfolge mergen; nach Aktualisierung auf main erneut prüfen und bei geändertem HEAD erneut reviewen. Merge-Commit, kein Squash, damit die Commits je Kriterium bleiben. Der Ablauf «Auto-Tag» setzt den Tag, «Release» baut die Launcher. Auf das Release warten, `docs/roadmap.json` auf `done` setzen (eigener kleiner Commit auf `main`).
5. **Melden:** kurzer Kommentar im PR mit Link zum Release, Review-Runden, Findings und Korrekturen, finalem HEAD und Testergebnissen; dieselbe Zusammenfassung als Ergebnis des Laufs. Keine routinemässige menschliche Code-Prüfung verlangen.
6. **Nicht mergen, sondern stehen lassen und melden**, wenn: Tests, Selbsttest oder CI rot; das finale Codex-Review fehlt, ist veraltet oder enthält ungelöste Findings; eine Sicherheitsregel unten berührt wird; das Stück eine Entscheidung braucht, die nur du treffen kannst (dann zusätzlich eine Frage in `docs/roadmap.json → questions`).

## Regeln, die jeder Lauf einhält

- Ein Thema je Release, dazu höchstens drei kleine Stücke (`small`). Refactoring ändert kein Verhalten (Abnahme aus der Wartungsroadmap).
- **Feinschliff aus der Nutzung:** Jedes Feature-Release bringt zusätzlich ein bis drei kleine Verbesserungen an der Oberfläche, abgeleitet aus dem Nutzungsteil des Berichts: tote Klicks, Mehrfachklicks, lange Blicke ohne Aktion, langsame Antworten, oft geöffnete Hilfe, ungenutzte Ansichten. Je Verbesserung im Changelog unter `### Feinschliff (aus der Nutzung)` die Beobachtung (Zahl, Ansicht) und was sich ändert. Nur was die Beobachtung direkt behebt (Beschriftung, Klickfläche, Reihenfolge, Rückmeldung, Ladezeit); keine neuen Funktionen.
- Sicherheitsregeln aus `docs/DECISIONS.md` gelten unverändert. Insbesondere:
  - GitLab nur lesend, ausser deinen Entwürfen (E14).
  - Agenten sehen keine Tokens und erben keine `TINYOPS_*`-Zugangsdaten.
  - tinyops pusht keinen Code. Agenten pushen nur ihren Lauf-Branch, wenn eingeschaltet. Der Wochenbericht (E19) ist die einzige Ausnahme.
  - Images baut und pusht tinyops nicht.
  - Jira schreibt nur mit `allow_create` und Bestätigung. Der Helpdesk bleibt nur lesend.
  - Modelle und Sprache nur im eigenen Netz, ausser `allow_remote`; restricted nur an lokale Agenten.
  - Nie Browser-Cookies. Jeder Aufruf nach aussen über `apicalls.record`.
  - Gekoppelte Geräte und Sitzungen mit Zugangsschlüssel ändern keine Einstellungen und lösen keine Aktionen am Rechner aus.
  - Updates nur auf Klick, ohne sudo.
- Keine internen Namen, Adressen, Herstellernamen oder persönlichen Mail-Adressen im Repo. Das Repo ist öffentlich. Inhalte aus dem Wochenbericht nur sinngemäss übernehmen, nie wörtlich mit internen Namen.
- Dateigrössen: kein Bereich über 1'000 Zeilen, keine Oberflächendatei über 1'200. Neue Stile in `static/css/`, neue Skriptteile in `ui.PARTS`.
- Commits enden mit den Zeilen zur Urheberschaft, die der Lauf mitbekommt.
