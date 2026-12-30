# Pipeline: jede Woche ein Feature und ein Refactoring

**Stand:** 2026-12-08 (ein Lauf je Lane: bauen, höchstens drei Codex-Review-Runden, direkt releasen; Dienstag ohne Bericht). Ursprünglich dein Vorschlag vom 03.12. (abends bauen, morgens releasen); seit dem 07.12. auf deinen Wunsch in einem Abendlauf. Dieses Dokument ist die Anleitung für die geplanten Läufe; jeder Lauf beginnt ohne Erinnerung und liest zuerst diese Datei.

## Woche

| Wann (Zürich) | Wer | Was |
|---|---|---|
| Freitag 18 Uhr | tinyops bei dir | Wochenbericht als Commit auf `bericht/<jahr>-<kw>` in dein privates Repo (Einstellung unter Prüfen → Wochenbericht) |
| Sonntag ca. 20 Uhr | Claude, geplanter Lauf «Feature bauen und releasen» | offene PRs der Lane zuerst abschliessen, Bericht lesen, oberstes offenes Feature bauen, PR, bis zu drei Codex-Review-Runden, mergen, Release |
| Dienstag ca. 20 Uhr | Claude, «Refactoring bauen und releasen» | offene PRs der Lane zuerst abschliessen, oberstes offenes Refactoring aus `docs/roadmap.json` bauen (ohne Bericht), PR, bis zu drei Codex-Review-Runden, mergen, Release |

Die Morgenläufe (Montag, Mittwoch) gibt es seit dem 07.12. nicht mehr. **Seit 08.12.:** Der Dienstagslauf (Refactoring) liest keinen Wochenbericht und braucht keinen Zugriff auf das Feedback-Repo; er arbeitet nach der Reihenfolge in `docs/roadmap.json`. Der Bericht kommt weiter nur freitags und wird im Sonntagslauf eingearbeitet.

Installiert wird weiter nur auf deinen Klick in tinyops (mit Selbsttest und Rückfall). Dringendes geht jederzeit als nächste Laufnummer dazwischen.

### Endspurt bis 31.12.2026 (E25)

- **Zusätzliche Feature-Läufe:** Neben Sonntag laufen weitere Abendläufe der Lane `feature` (je eine eigene Laufnummer). Sie folgen diesem Dokument wie der Sonntagslauf; einen Wochenbericht lesen nur der Sonntagslauf und ein Lauf, der ihn neu vorfindet.
- **Stück wählen im Endspurt:** Bis 31.12. baut jeder Feature-Lauf nach offenen Korrekturen (`fix`) das oberste offene, nicht blockierte Stück mit Kennung `e-…` aus `docs/roadmap.json`, vor `next.feature` aus dem Bericht. Kleine Stücke (`small`) dürfen mitlaufen. Sind alle `e-…` erledigt oder blockiert, gilt wieder `next.feature`.
- **Prüfliste:** je Endspurt-Release höchstens **3** Punkte von Hand statt 6; alles andere mit automatischen Tests.
- **Abhängigkeiten:** Die `e-…`-Stücke bauen in ihrer Reihenfolge aufeinander auf. Ist ein PR eines früheren Endspurt-Laufs noch offen, wird er zuerst abgeschlossen (wie «Offenes zuerst»); bleibt er blockiert, baut der Lauf nur ein Stück, das nicht darauf aufbaut, oder meldet die Blockade.
- **Architektur zuerst, damit kein Refactoring nachkommt** (dein Wunsch vom 18.12.): Jedes `e-…`-Stück folgt [AGENTS.md](../AGENTS.md). Neue Fachlogik in ihren Fachbereich (z. B. `ablauf.py`, `relay.py`, eigene Module wie Koordinator oder Branch-Karte) mit Regeln ohne App, Git, SSH, Prozesse, Dateien und HTTP als übergebene Adapter, Tests mit Ersatzadaptern. Keine neuen App-Mixins, keine Querzugriffe auf mutable App-Attribute; `area_*` und Routen reichen nur durch. Grenzen (Bereich über 1'000 Zeilen, Oberflächendatei über 1'200) nicht überschreiten, sondern vorher teilen. Der PR nennt Fachbereich, Grenzen und Abnahme; die Review-Anfrage an Codex bittet ausdrücklich, auf Fachlogik in Adaptern und neue App-Attribute zu achten.
- **Reviews nicht abkürzen:** Auch im Endspurt gilt die volle Review-Schleife (bis drei Codex-Runden, sauberes Review für den exakten HEAD vor dem Merge).
- Die Lane `refactoring` läuft dienstags weiter wie bisher. Ab 01.01.2027 gilt wieder nur der Wochentakt.

## Eingaben

1. **Wochenbericht:** im privaten Repo (Einstellung `feedback.repo`, z. B. `AdBuch/tinyops-feedback`), der neueste Branch `bericht/<jahr>-<kw>`, Dateien `bericht.json` (für Maschinen) und `bericht.md`.
   - `next.feature` und `next.refactoring`: das oberste offene, nicht zurückgestellte und nicht blockierte Stück in deiner Reihenfolge.
   - `roadmap`: deine Reihenfolge, deine Notizen je Punkt (`note`), «später» (`later`), eigene Punkte (`wish`).
   - `qa`: Zahlen der Prüfliste; `bericht.md` enthält die Fehler mit deinen Notizen.
   - `problems`: Warnungen und Fehler aus dem Log der Woche, zusammengefasst.
   - Nutzung und deine `tinyops:`-Wünsche stehen in `bericht.md`.
2. **Roadmap im Repo:** `docs/roadmap.json` (Punkte, Lane, Plan-Woche, Status), `docs/ROADMAP.md` (Inhalt je Punkt), `docs/MAINTENANCE-ROADMAP.md` (Slots mit Einstieg und Abnahme), `docs/DECISIONS.md` (was gilt) und [AGENTS.md](../AGENTS.md) (Architekturregeln für alle Änderungen).
3. Gilt nur für den Sonntagslauf (Feature); der Dienstagslauf (Refactoring) liest keinen Bericht und überspringt diesen Punkt. Vor jedem geplanten Feature-Lauf den Zugriff auf das private Feedback-Repo mit der Identität des geplanten Laufs prüfen (z. B. `gh repo view` und `gh api` für den neuesten Berichtsbranch). Die Claude-Code-GitHub-Integration muss für beide Repos autorisiert sein; alternativ eine separat konfigurierte, nur lesende GitHub-App- oder Fine-grained-Token-Identität mit Contents: read für das Feedback-Repo verwenden. Zugangsdaten ausschliesslich im geschützten Laufzeit-Secret, niemals in Agentenprompts, Logs, öffentlichen PRs oder Commits. Keine Tokens aus tinyops übernehmen. Bei 401/403/404 zuerst zwischen fehlender Berechtigung und tatsächlich fehlendem Bericht unterscheiden; einen Zugriffsausfall ausdrücklich als Blockade melden und keine neuen Feature-/Refactoring-Arbeiten auf Basis eines vermeintlich leeren Berichts starten. Bereits offene Sicherheitskorrekturen dürfen weiterlaufen. Nur bei nachweislich zugänglichem Repo und tatsächlich fehlendem Wochenbericht gilt die Reihenfolge aus `docs/roadmap.json`; das steht dann im PR.

## Bauen (Sonntag Feature, Dienstag Refactoring)

1. `main` holen. Lane `feature` (Sonntag) oder `refactoring` (Dienstag). Nur sonntags den neuesten Bericht lesen und Schritte 2–3 ausführen; dienstags direkt weiter mit Schritt 4 nach `docs/roadmap.json`.
2. **Bericht einarbeiten** (vor allem anderen, eigener kleiner Commit direkt auf `main`, «Roadmap: Bericht <jahr>-<kw> eingearbeitet»):
   - **Wünsche:** `bericht.json → wishes` hat für jeden Wunsch eine Kennung (`wunsch-JJJJMMTTHHMM`). Jeder Wunsch, dessen Kennung noch in keinem `items[].wishes` steht, wird eingebaut: passt er zu einem bestehenden Stück, dort ergänzen (Summary, Kennung in `wishes`); sonst ein neues Stück direkt nach dem verwandten. Sinngemäss, ohne interne Namen.
   - **Reibung:** `bericht.md` hat den Abschnitt «Was nicht lief, wie es sollte» (seit 2026.53.11), je Zeile eine feste Kennung (`run.failed`, `talk.none` …), Anzahl und Vergleich mit dem Zeitraum davor. Die ein bis drei häufigsten oder am stärksten gewachsenen Zeilen werden ein Stück oder eine Ergänzung: Ursache im Code oder im Auftragstext (`prompts/`) suchen, Kennung im Summary nennen. Ist ein Problem schon eingeplant, nur die Zahl nachführen; ist eine Korrektur ausgeliefert und die Zahl sinkt nicht, das Stück wieder öffnen.
   - **Klein heisst sofort:** Ist ein Wunsch in unter einer Stunde machbar und ohne Entscheidung von dir, `small: true` und ganz oben in der Lane einplanen; kleine Stücke laufen im nächsten Release mit (höchstens drei je Release). Fehler bekommen `fix: true` und kommen vor allem anderen.
   - **Antworten:** `bericht.json → questions` enthält deine Antworten. Beantwortete Fragen in `docs/roadmap.json` auf `closed`, das Stück entsprechend anpassen (Blockade lösen, Summary schärfen), Entscheidungen in `docs/DECISIONS.md`.
   - **Neue Fragen:** Braucht ein Stück eine Entscheidung oder Auskunft, die nur du geben kannst, eine Frage unter `questions` anlegen (`id`, `item`, `text`, wenn möglich 2–4 `options`, `hint`, `status: open`, `asked`). tinyops holt `docs/roadmap.json` von `main` (höchstens alle 6 Stunden) und zeigt die Fragen im Fokus und im Tab Roadmap; deine Antwort kommt mit dem nächsten Bericht. Fragen allgemein formulieren, ohne interne Namen.
3. **Zuerst Fehler:** Hat die Prüfliste im Bericht ✗ zu einem Release der letzten zwei Wochen, oder steht im Log ein neuer Fehler, der sich einem Code-Pfad zuordnen lässt: zuerst eine eigene Korrektur (eigener PR, eigene Laufnummer, «Korrektur» im Changelog). Dann weiter mit Schritt 3.
4. **Stück wählen:** sonntags `next.feature` aus dem Bericht, dienstags und ohne Bericht das oberste offene, nicht blockierte Stück aus `docs/roadmap.json`. Ist es zu gross für eine Nacht, den ersten sinnvollen Teil bauen und den Rest im PR und in `docs/roadmap.json` (Status bleibt `open`, Notiz im Summary) festhalten.
5. **Version:** `python3 tools/release.py next`. Branch `pipeline/<version>-<id>`.
6. **Bauen** nach [AGENTS.md](../AGENTS.md) und den Regeln unten, mit Tests. Im PR Fachbereich, betroffene Grenzen und Abnahme nennen. Je Akzeptanzkriterium ein oder mehrere Commits; die Nachricht beginnt mit dem Kriterium (`AK1: …`) und sagt, was der Commit tut.
7. **Dokumentieren:** `VERSION` in `server.py`, `CHANGELOG.md` (Abschnitt `## [<version>]` mit `### Neu/Geändert/Behoben/Intern/Grenzen`, Änderungen für dich mit Grund), `QA-CHECKLIST.md` (`## <version>`, höchstens 6 Punkte von Hand, insgesamt höchstens 59; dafür alte zusammenlegen; was ein Test prüft, mit `[auto: test_modul.Klasse]`), README falls Bedienung neu, `docs/roadmap.json` (Status `running`), `docs/ROADMAP.md` (Zeile im Wochenplan), bei Refactorings das Fortschrittsprotokoll in `docs/MAINTENANCE-ROADMAP.md`, neue Regeln in `docs/DECISIONS.md`.
8. **Prüfen:** `cd tests && TINYOPS_NO_WATCHDOG=1 python3 -m unittest discover -s . -p 'test_*.py'`, Selbsttest, `python3 tools/release.py check` (mit `TINYOPS_FORBIDDEN` oder `--names`, wenn vorhanden). Neue Routen: `TINYOPS_ROUTES_WRITE=1` für den Schnappschuss. Neue Migration: Eintrag in `tests/test_dbschema.py`.
9. **PR öffnen** gegen `main`, Titel `<version>: <Titel>`, Label `pipeline`. Inhalt: worum es geht, welches Stück (`id`) und warum dieses (Bericht, Notiz), was sich für dich ändert, je geänderter Datei eine Zeile «was – warum (Integration oder welche Funktion)», wie getestet, was bewusst nicht gemacht ist. Dann einen Kommentar `@codex review` mit zwei Sätzen, worauf Codex achten soll (Sicherheitsregeln unten, Datenmigrationen, Grenzen des Stücks). Danach im selben Lauf weiter mit «Releasen».

## Releasen (im selben Abendlauf, direkt nach dem Bauen)

0. **Offenes zuerst:** Liegen zu Beginn des Laufs noch offene PRs mit Label `pipeline` dieser Lane (von einem früheren Lauf), werden sie vor dem Bauen nach diesem Abschnitt abgeschlossen, Korrekturen und PRs, von denen andere abhängen, zuerst.
1. **Review-Schleife, höchstens drei Runden je PR** (Runden früherer Läufe zählen mit). Eine Runde: `@codex review` für den aktuellen HEAD anfordern (beim Öffnen des PR schon geschehen), auf das Ergebnis warten (Codex-Kommentar mit `codex-review-state`, `code_review.commit_sha` = HEAD, `status` completed), bis zu 30 Minuten; kommt nichts, einmal neu anfordern und nochmals bis 30 Minuten warten. Jeden Befund beheben (eigener Commit «Review: …», Regressionstest, push) oder sachlich im Thread begründen; jede so gepushte Änderung bekommt sofort einen neuen Kommentar `@codex review` (nächste Runde). Ein Review gilt nur für den exakten HEAD; nach jedem neuen Commit ist es veraltet. Threads schliessen ist keine Freigabe.
2. **Sicherheit:** Berührt der PR Sicherheits-, Berechtigungs-, Shell-, Git- oder Datenverlustthemen, nennt die Review-Anfrage diese Punkte ausdrücklich. Ein eigenes `@codex security review` ist kein Gate mehr: Codex beantwortet es in diesem Repo nur als normales Code-Review (Entscheid vom 07.12.).
3. **Prüfen** wie beim Bauen, dazu CI auf dem HEAD grün (`gh api repos/<owner>/<repo>/commits/<sha>/check-runs`, bis alle `completed`).
4. **Autonom mergen** durch Claude, ohne menschliche Code-Freigabe, wenn: sauberes Codex-Review für den aktuellen HEAD, keine offenen Findings, alle Prüfungen grün, HEAD seit der Prüfung unverändert, PR mergebar. Abhängige PRs in Reihenfolge; ändert sich ein HEAD durch Aktualisierung auf main, neu prüfen und neu reviewen (zählt als Runde). Merge-Commit, kein Squash, damit die Commits je Kriterium bleiben. Der Ablauf «Auto-Tag» setzt den Tag, «Release» baut die Launcher. Auf das Release warten, `docs/roadmap.json` auf `done` setzen (eigener kleiner Commit auf `main`).
5. **Melden:** kurzer Kommentar im PR mit Link zum Release, Review-Runden, Findings und Korrekturen, finalem HEAD und Testergebnissen; dieselbe Zusammenfassung als Ergebnis des Laufs. Keine routinemässige menschliche Code-Prüfung verlangen.
6. **Nicht mergen, sondern stehen lassen und melden**, wenn: Tests, Selbsttest oder CI rot; nach drei Runden kein sauberes Review des finalen HEAD vorliegt (Blockade mit den offenen Befunden melden, du entscheidest); Codex auch nach erneuter Anforderung nicht antwortet (der nächste Lauf der Lane setzt fort, ohne dass das als Runde zählt); der PR eine Sicherheitsregel unten aufweichen würde; das Stück eine Entscheidung braucht, die nur du treffen kannst (dann zusätzlich eine Frage in `docs/roadmap.json → questions`).

## Regeln, die jeder Lauf einhält

- Ein Thema je Release, dazu höchstens drei kleine Stücke (`small`). Refactoring ändert kein Verhalten (Abnahme aus der Wartungsroadmap).
- **Feinschliff aus der Nutzung:** Jedes Feature-Release bringt zusätzlich ein bis drei kleine Verbesserungen an der Oberfläche, abgeleitet aus dem Nutzungsteil des Berichts: tote Klicks, Mehrfachklicks, lange Blicke ohne Aktion, langsame Antworten, oft geöffnete Hilfe, ungenutzte Ansichten. Je Verbesserung im Changelog unter `### Feinschliff (aus der Nutzung)` die Beobachtung (Zahl, Ansicht) und was sich ändert. Nur was die Beobachtung direkt behebt (Beschriftung, Klickfläche, Reihenfolge, Rückmeldung, Ladezeit); keine neuen Funktionen.
- Sicherheitsregeln aus `docs/DECISIONS.md` gelten unverändert. Insbesondere:
  - GitLab nur lesend, ausser deinen Entwürfen (E14).
  - Agenten sehen keine Tokens und erben keine `TINYOPS_*`-Zugangsdaten.
  - tinyops pusht keinen Code. Agenten pushen nur ihren Lauf-Branch, wenn eingeschaltet. Ausnahmen: der Wochenbericht (E19) und ein neu aus dem Ticket angelegter Branch, wenn du beim Anlegen den Haken setzt (E33, ohne --force, nie geschützte Branches).
  - Images baut und pusht tinyops nur zum Testen auf dem Agenten-Rechner (E37): nur in die beim Projekt eingetragene Registry, nur mit eigenem Tag (`<Ticket>-SNAPSHOT` oder `ti-…`), nie `latest` oder eine Version, ohne Zugangsdaten zu kennen.
  - Jira schreibt nur mit `allow_create` und Bestätigung. Der Helpdesk bleibt nur lesend.
  - Modelle und Sprache nur im eigenen Netz, ausser `allow_remote`; restricted nur an lokale Agenten.
  - Nie Browser-Cookies. Jeder Aufruf nach aussen über `apicalls.record`.
  - Gekoppelte Geräte und Sitzungen mit Zugangsschlüssel ändern keine Einstellungen und lösen keine Aktionen am Rechner aus (einzige Ausnahme ab Endspurt H, E36: Antworten, Nachrichten an Agenten, Ablauf weiter, «Getestet», nur mit Schalter je Gerät, Standard aus).
  - Updates nur auf Klick, ohne sudo.
- Keine internen Namen, Adressen, Herstellernamen oder persönlichen Mail-Adressen im Repo. Das Repo ist öffentlich. Inhalte aus dem Wochenbericht nur sinngemäss übernehmen, nie wörtlich mit internen Namen.
- Dateigrössen: kein Bereich über 1'000 Zeilen, keine Oberflächendatei über 1'200. Neue Stile in `static/css/`, neue Skriptteile in `ui.PARTS`.
- Commits enden mit den Zeilen zur Urheberschaft, die der Lauf mitbekommt.
