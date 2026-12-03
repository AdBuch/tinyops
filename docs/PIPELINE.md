# Pipeline: jede Woche ein Feature und ein Refactoring

**Stand:** 2026-12-03 (2026.49.4). Dein Vorschlag vom 03.12.: Claude baut abends, Codex prüft über Nacht, morgens kommt das Release. Dieses Dokument ist die Anleitung für die geplanten Läufe; jeder Lauf beginnt ohne Erinnerung und liest zuerst diese Datei.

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
3. Fehlt der Bericht der Woche, gilt die Reihenfolge aus `docs/roadmap.json`. Das steht dann im PR.

## Bauen (Sonntag Feature, Dienstag Refactoring)

1. `main` holen. Den neuesten Bericht lesen. Lane `feature` (Sonntag) oder `refactoring` (Dienstag).
2. **Zuerst Fehler:** Hat die Prüfliste im Bericht ✗ zu einem Release der letzten zwei Wochen, oder steht im Log ein neuer Fehler, der sich einem Code-Pfad zuordnen lässt: zuerst eine eigene Korrektur (eigener PR, eigene Laufnummer, «Korrektur» im Changelog). Dann weiter mit Schritt 3.
3. **Stück wählen:** `next.<lane>` aus dem Bericht, sonst das oberste offene, nicht blockierte Stück aus `docs/roadmap.json`. Ist es zu gross für eine Nacht, den ersten sinnvollen Teil bauen und den Rest im PR und in `docs/roadmap.json` (Status bleibt `open`, Notiz im Summary) festhalten.
4. **Version:** `python3 tools/release.py next`. Branch `pipeline/<version>-<id>`.
5. **Bauen** nach den Regeln unten, mit Tests. Je Akzeptanzkriterium ein oder mehrere Commits; die Nachricht beginnt mit dem Kriterium (`AK1: …`) und sagt, was der Commit tut.
6. **Dokumentieren:** `VERSION` in `server.py`, `CHANGELOG.md` (Abschnitt `## [<version>]` mit `### Neu/Geändert/Behoben/Intern/Grenzen`, Änderungen für dich mit Grund), `QA-CHECKLIST.md` (`## <version>`, höchstens 6 Punkte von Hand, insgesamt höchstens 59; dafür alte zusammenlegen; was ein Test prüft, mit `[auto: test_modul.Klasse]`), README falls Bedienung neu, `docs/roadmap.json` (Status `running`), `docs/ROADMAP.md` (Zeile im Wochenplan), bei Refactorings das Fortschrittsprotokoll in `docs/MAINTENANCE-ROADMAP.md`, neue Regeln in `docs/DECISIONS.md`.
7. **Prüfen:** `cd tests && TINYOPS_NO_WATCHDOG=1 python3 -m unittest discover -s . -p 'test_*.py'`, Selbsttest, `python3 tools/release.py check` (mit `TINYOPS_FORBIDDEN` oder `--names`, wenn vorhanden). Neue Routen: `TINYOPS_ROUTES_WRITE=1` für den Schnappschuss. Neue Migration: Eintrag in `tests/test_dbschema.py`.
8. **PR öffnen** gegen `main`, Titel `<version>: <Titel>`, Label `pipeline`. Inhalt: worum es geht, welches Stück (`id`) und warum dieses (Bericht, Notiz), was sich für dich ändert, je geänderter Datei eine Zeile «was – warum (Integration oder welche Funktion)», wie getestet, was bewusst nicht gemacht ist. Dann einen Kommentar `@codex review` mit zwei Sätzen, worauf Codex achten soll (Sicherheitsregeln unten, Datenmigrationen, Grenzen des Stücks).

## Releasen (Montag Feature, Mittwoch Refactoring)

1. Die offenen PRs mit Label `pipeline` der Lane nehmen, Korrekturen zuerst.
2. **Review umsetzen:** Jeden Punkt von Codex umsetzen (eigener Commit «Review: …») oder im Thread begründen, warum nicht. Fehlt das Review, einmal `@codex review` nachfragen und bis 30 Minuten warten; danach ohne, und das im PR sagen.
3. **Prüfen** wie beim Bauen, dazu CI auf dem PR grün (`gh pr checks --watch`).
4. **Mergen** (Merge-Commit, kein Squash, damit die Commits je Kriterium bleiben). Der Ablauf «Auto-Tag» setzt den Tag, «Release» baut die Launcher. Auf das Release warten, `docs/roadmap.json` auf `done` setzen (eigener kleiner Commit auf `main`).
5. **Melden:** kurzer Kommentar im PR mit Link zum Release und dem, was du prüfen solltest; dieselbe Zusammenfassung als Ergebnis des Laufs.
6. **Nicht mergen, sondern stehen lassen und melden**, wenn: Tests, Selbsttest oder CI rot; ein Review-Punkt mit Gewicht (Sicherheit, Datenverlust, Migration) offen; eine Sicherheitsregel unten berührt wird; das Stück eine Entscheidung braucht, die nur du treffen kannst.

## Regeln, die jeder Lauf einhält

- Ein Thema je Release. Refactoring ändert kein Verhalten (Abnahme aus der Wartungsroadmap).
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
