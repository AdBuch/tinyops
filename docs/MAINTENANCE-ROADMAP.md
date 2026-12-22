# TinyOps · Wartungsroadmap

**Ziel:** Eine Änderung an einer Zugriffsregel, einem Agentenlauf oder einer Universen-Variante soll in wenigen Modulen verständlich und mit kleinen Tests überprüfbar sein. Dieses Dokument ist der Einstieg für die technische Wartung. Die [Produktroadmap](ROADMAP.md) führt Features und Releases. Der [Codebase-Audit 0.49.0](reviews/codebase-audit-0.49.0.md) enthält die Evidenz und die ausführliche Bewertung.

**Stand 3. Dezember 2026.** Der Audit hat den Commit [`8d093a3`](https://github.com/AdBuch/tinyops/commit/8d093a301c7645071736dd2a6ca44a4094feaa08) inventarisiert. Die Umsetzungseinstiege unten orientieren sich an [`919bd88` · 0.49.1](https://github.com/AdBuch/tinyops/commit/919bd8801f4fb89f7f632fd2f8e3346257b0e068). Der [CI-Lauf für 0.49.1](https://github.com/AdBuch/tinyops/actions/runs/47058917136/job/144089176506) ist grün. Die Dokumentation ist angelegt. **Slot 1 (2026.50.1), Slot 2 (2026.51.1) und Slot 3 (2026.52.2) sind umgesetzt, die übrigen Slots sind offen.**

## Zielarchitektur

Die gemeinsamen Regeln in [AGENTS.md](../AGENTS.md) beschreiben den modularen Monolithen mit Ports & Adapters. Die Slots bereiten explizite Abhängigkeiten und isoliert testbare Fachabläufe vor. Für neue Features gilt dieses Zielbild bereits während des schrittweisen Umbaus.

## Wochenrhythmus

- Höchstens **ein Refactoring pro Woche**, mit einem Thema und einem PR. Braucht es länger, läuft derselbe Slot in der folgenden Woche weiter. Es gibt keine festen Kalender- oder Release-Termine.
- Ein genehmigter Sicherheits- oder Stabilitätsfix kann den aktuellen Slot ersetzen. Der verdrängte Slot wird verschoben. Fix und strukturelle Änderungen werden in getrennten PRs nachvollziehbar.
- Ein Refactoring prüft die vorhandenen API-Antworten, UI-Abläufe, gespeicherten Daten und Fehlermeldungen. Eine gewünschte Änderung an Berechtigungen, Nebenwirkungen oder Fehlerergebnissen gehört zur betreffenden Fix-Entscheidung.
- **Seit 03.12.:** Die Slots haben je eine Woche im [Wochenplan der Produktroadmap](ROADMAP.md#wochenplan-ab-kw-502026) (Slot 1 in KW 50, Slot 12 in KW 8/2027); Versionen heissen Jahr.KW.Laufnummer (E18). Die Regeln oben gelten weiter: braucht ein Slot länger, rückt der Rest nach.
- Nach Slot 4 und Slot 8 kurz prüfen, wie viele Stellen eine fachliche Änderung berührt und ob sie isoliert testbar ist. Wenn ein Pfad weiter die gesamte App benötigt, hat dieser Pfad Vorrang vor späteren Aufräumarbeiten.

## Übersicht

| Slot | Welle | Ein PR | Aufwand | Status |
|---:|---|---|:---:|---|
| 1 | Risiken prüfbar machen | HTTP-Zugriffsentscheidungen bündeln | M | Umgesetzt (2026.50.1) |
| 2 | Risiken prüfbar machen | Review-Prozessauftrag kapseln | S–M | Umgesetzt (2026.51.1) |
| 3 | Risiken prüfbar machen | Universumserstellung in prüfbare Schritte aufteilen | M | Umgesetzt (2026.52.2) |
| 4 | Risiken prüfbar machen | Ersetzen von GitLab-Entwürfen als eigenen Ablauf ausdrücken | M | Offen |
| 5 | Architektur | Live-Ereignisse pro Store verdrahten | S | Offen |
| 6 | Architektur | Lokalen und SSH-Agentenstart hinter einer kleinen Schnittstelle bündeln | M | Offen |
| 7 | Architektur | Zustandsübergänge der Agentenläufe zentralisieren | M | Offen |
| 8 | Architektur | Universen aus der App-Vererbung in einen Dienst überführen | M–L | Offen |
| 9 | Architektur | Importzyklus zwischen `agent_cmd` und `agent_rules` auflösen | S | Offen |
| 10 | Testbarkeit und Erweiterbarkeit | Ein internes Modell für Universen-Einstellungen einführen | M | Offen |
| 11 | Testbarkeit und Erweiterbarkeit | Agenten- und Universen-Tests nach Fachthema ordnen | S–M | Offen |
| 12 | Performance | Lokale Agentenlog-Auszüge begrenzt lesen | S | Offen |

S, M und L bezeichnen den relativen Aufwand. Bei Slot 8 kann der erste PR mit der Erstellung enden, wenn Compose und Entfernen zu viel Umfang für eine Woche ergeben. Die verbleibenden Aktionen brauchen dann einen späteren Slot.

## Übergabe Stand 0.49.1

Die Branch-Auswahl pro Repo ist bereits geliefert. Bei Änderungen an Universen sowohl den alten Aufruf mit Variante und MR/Lauf als auch die neuere Repo-Auswahl prüfen. 0.49.1 kennt Checkout, Branch, MR, Lauf und Maven-Release. Compose kann aus dem gewählten Branch stammen. Beim Entfernen werden saubere, eigens für das Universum erzeugte Worktrees entfernt, während geänderte oder nicht entfernbare Worktrees gemeldet werden. [area_universe.py:254](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L254), [area_universe.py:375](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L375), [tests/test_v49.py:371](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/tests/test_v49.py#L371), [tests/test_v49.py:459](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/tests/test_v49.py#L459)

Die gezielte Nachprüfung auf 0.49.1 zeigt weiterhin getrennte Entscheidungen für Netz-Zugriff und Gerätesperren, eine nicht gemeinsam reservierte Universen-Slot-Auswahl und ein späteres Speichern durch den Compose-Worker. Die aktuelle Erstellung kann bereits Worktrees anlegen, bevor Plan, Dateien und DB-Registrierung vollständig vorliegen. Der funktionale Universen-Test ist breiter geworden. Der Berechtigungstest bleibt eine Quelltextprüfung. Der komplette Health-Score und die LOC-Metriken gehören weiterhin zum Audit-Commit. [routes.py:304](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/routes.py#L304), [routes.py:443](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/routes.py#L443), [area_universe.py:266](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L266), [area_universe.py:282](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L282), [area_universe.py:310](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L310), [area_universe.py:349](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L349), [tests/test_v49.py:341](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/tests/test_v49.py#L341)

### Slot 1 · HTTP-Zugriffsentscheidungen bündeln

- **Einstieg:** `routes.make_handler`, darin `_gate`, `_route` und `_pair_route`. `devices.is_remote` klassifiziert die Herkunft. Das LAN-Testgerüst steht in `tests/test_v46.py`. [routes.py:255](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/routes.py#L255), [routes.py:304](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/routes.py#L304), [routes.py:427](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/routes.py#L427), [devices.py:51](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/devices.py#L51), [tests/test_v46.py:177](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/tests/test_v46.py#L177)
- **PR:** Bestehende Aktionen und Zugriffsentscheidungen in einer kleinen prüfbaren Funktion zusammenführen. HTTP-Tests ergänzen, die lokale Sitzungen, gekoppelte Geräte, Netz-Schlüssel und fehlende Authentifizierung unterscheiden.
- **Abnahme:** Tests erfassen vorhandene Statuscodes und Antwortheader für repräsentative Lese- und Schreibaktionen. Healthcheck, Pairing und Gerätewiderruf haben eigene Fälle. Die in 2026.49.3 geschärfte Grenze für Netz-Zugriffsschlüssel bleibt Teil des bestehenden Vertrags.

### Slot 2 · Review-Prozessauftrag kapseln

- **Einstieg:** `IdeArea._renv_start` und `_env_worker`, Vorlagen in `reviewenv.py`, Vergleichspunkt `agentwrap.py`. [area_ide.py:269](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_ide.py#L269), [area_ide.py:287](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_ide.py#L287), [reviewenv.py:62](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/reviewenv.py#L62), [agentwrap.py:32](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/agentwrap.py#L32)
- **PR:** Befehl, Arbeitsordner, Timeout und Prozessumgebung als expliziten Auftrag übergeben. Die bestehende Fehler- und Ergebnisabbildung am Aufrufer behalten.
- **Abnahme:** Mit einem Ersatzprozess sind Start, Stop, Exit-Code und Timeout prüfbar. Die Secret-Filterung aus 2026.49.3 gehört zum bestehenden Prozessvertrag und bleibt beim Kapseln wirksam.

### Slot 3 · Universumserstellung aufteilen

- **Einstieg:** `UniverseArea.universe_create`, `_uni_branch_wt`, `universe.plan`, `universe.write` und `Store.uni_set`. [area_universe.py:232](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L232), [area_universe.py:254](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L254), [universe.py:450](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/universe.py#L450), [universe.py:615](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/universe.py#L615), [links.py:629](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/links.py#L629)
- **PR:** Quellenauswahl, Worktree-Vorbereitung, Dateiplan, Schreiben und Registrierung als unterscheidbare Schritte ausdrücken. Typ und Reihenfolge vorhandener Nebenwirkungen am Aufrufer sichtbar halten.
- **Abnahme:** Alte und neue Eingabeform bleiben in Tests erhalten. Fixtures prüfen Repo-Quellen, Portblock, Warnungen, generierte Dateien und Audit. Ein isolierter Fehlerfall zeigt, welche Schritte abgeschlossen waren. Atomare Reservierung und Bereinigung sind eine eigene Fix-Entscheidung.

### Slot 4 · GitLab-Entwürfe als eigenen Ablauf ausdrücken

- **Einstieg:** `ReviewArea.review_drafts`, GitLab-Adapter `Drafts`, lokale Zuordnung im Store und vorhandene Draft-Tests. [area_review.py:255](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_review.py#L255), [gitlab_review.py:41](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/gitlab_review.py#L41), [links.py:613](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/links.py#L613), [tests/test_v42.py:223](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/tests/test_v42.py#L223)
- **PR:** Diff-Version und Plan, externe Aufrufe, lokale Zuordnung und Audit als nachvollziehbaren Ablauf isolieren.
- **Abnahme:** Ersatzclient prüft Reihenfolge und Antworten. Fremde oder unmarkierte Entwürfe werden vom bestehenden Vertrag geschützt. Ein simulierter Teilfehler dokumentiert den Ist-Stand. Ein anderes Ersatzverfahren ist AUD-05.

### Slot 5 · Live-Ereignisse pro Store verdrahten

- **Einstieg:** `App.__init__`, `links.ON_RUNS`, Agenten-Persistenz und SSE-Tests. [server.py:148](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/server.py#L148), [links.py:257](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/links.py#L257), [links.py:308](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/links.py#L308), [tests/test_v48.py:171](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/tests/test_v48.py#L171)
- **PR:** Einen Publisher je Store injizieren. Ereignisse bleiben an erfolgreiche Änderungen gekoppelt.
- **Abnahme:** Zwei getrennte App-Objekte veröffentlichen in ihren eigenen Hub. Ein unveränderter Datensatz löst kein zusätzliches Update aus. Der HTTP-SSE-Test bleibt grün.

### Slot 6 · Lokalen und SSH-Agentenstart bündeln

- **Einstieg:** `agents.Service.start`, `_local_prepare`, `_local_start`, `agent_ssh.run_remote` und argv-Bau in `agent_cmd`. [agents.py:448](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/agents.py#L448), [agents.py:522](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/agents.py#L522), [agent_ssh.py:43](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/agent_ssh.py#L43), [agent_cmd.py:277](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/agent_cmd.py#L277), [tests/test_agents.py:203](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/tests/test_agents.py#L203)
- **PR:** Den bestehenden Startaufruf und seine Rückgabe hinter eine schmale Schnittstelle legen. Polling und Retention haben eigene Verantwortungen.
- **Abnahme:** Lokaler und SSH-Pfad sind mit Ersatzprozessen testbar. Worktree-, Export- und Shared-Parameter sowie Session-Resume werden im Test überprüft. Die Bewertung eines fehlgeschlagenen tmux-Starts gehört zu AUD-04.

### Slot 7 · Zustandsübergänge der Agentenläufe zentralisieren

- **Einstieg:** `Service.start`, `poll`, `stop` und Stored-Statusfelder. [agents.py:448](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/agents.py#L448), [agents.py:717](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/agents.py#L717), [agents.py:809](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/agents.py#L809), [links.py:269](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/links.py#L269)
- **PR:** Für Start, Abschluss und Abbruch einen Ort schaffen, an dem Vorbedingungen und bestehende Folgeaktionen lesbar sind. Review-Freigabe und Checklisten nur soweit einbeziehen, wie die ausgewählten Übergänge sie direkt verwenden.
- **Abnahme:** Tests zeigen erlaubte Übergänge, ablehnende Antworten und bestehende Audit-/Zeitstempel-Effekte. Vorhandene SQLite-Werte lassen sich unverändert einlesen.

### Slot 8 · Universen als eigenen Dienst verdrahten

- **Einstieg:** Vererbung in `App`, Einstiegsmethoden und Bedarfe in `UniverseArea`. Slot 3 liefert die isolierten Schritte. [server.py:131](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/server.py#L131), [area_universe.py:49](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L49), [area_universe.py:254](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L254), [routes.py:192](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/routes.py#L192)
- **PR:** Einen Dienst mit expliziten Abhängigkeiten zu Store, Workspace/Git, Dateiplan und Prozessausführung einführen. Die vorhandenen App-Einstiege können delegieren.
- **Abnahme:** Demo und Echtpfad lassen sich über ihre bestehenden Einstiege prüfen. Die Erstellung braucht im isolierten Test keine Jira-, GitLab- oder Agenten-Instanz. Bei einem Teil-PR im Fortschrittsprotokoll festhalten, welche Aktionen noch über die bisherige Klasse laufen.

### Slots 9–12 · Kleine, unabhängige PRs

| Slot | Einstieg und Abnahme |
|---:|---|
| 9 | Gemeinsame Agenten-Deklarationen an genau einen Ort legen. Der Importzyklus verschwindet. Tests für Model-Argumente, Provider und Sessions sichern die CLI-Verträge. [agent_cmd.py:14](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/agent_cmd.py#L14), [agent_rules.py:154](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/agent_rules.py#L154), [tests/test_v40.py:23](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/tests/test_v40.py#L23) |
| 10 | `clean_variants` und die Lesepfade für Universen als Ursprung eines internen Modells verwenden. Alte Varianten, Feldausnahmen und Defaults mit Fixtures prüfen. Die JSON-Schlüssel bleiben der Persistenzvertrag. [area_universe.py:26](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L26), [area_universe.py:87](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L87), [area_universe.py:254](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/area_universe.py#L254), [tests/test_v49.py:294](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/tests/test_v49.py#L294) |
| 11 | Bestehende Tests für Agentenlauf und Universen nach fachlicher Zuständigkeit auffindbar machen. Test-Discovery, Assertions und Plattform-Skips prüfen. [tests/test_agents.py:105](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/tests/test_agents.py#L105), [tests/test_v48.py:156](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/tests/test_v48.py#L156), [tests/test_v49.py:280](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/tests/test_v49.py#L280), [.github/workflows/tests.yml:25](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/.github/workflows/tests.yml#L25) |
| 12 | Lokale Log-Lesepfade für Bericht und Tail vergleichen. Auszug, Dekodierung, Kürzung und Session-Erkennung mit kleinen und grossen Fixtures prüfen. [agents.py:638](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/agents.py#L638), [agents.py:964](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/agents.py#L964) |

## Bilanz nach Slot 8

- **Quellenabgleich und Übersicht:** Prüfen, wie Abruf, pro Quelle ausgewiesene Aktualität und Erzeugung der Übersicht in aufeinander aufbauende Slots passen. Abnahme für den ersten Slot: Die Übersicht lässt sich aus vorgegebenen Quelldaten aufbauen, ohne externe Dienste abzufragen.
- **BCS und Persistenz:** Einen separaten Slot für Vorschau, Bestätigung und Abgleich mit einer schmalen Store-Schnittstelle zuschneiden. Abnahme: Der bestehende BCS-Ablauf und seine Fehlerzustände lassen sich mit Ersatzadapter und SQLite-Fixture prüfen. Änderungen an der Wiederaufnahme nach einem Absturz sind ein eigener Fix.

Die beiden Themen werden nach der Bilanz in kleine PRs geschnitten und erst dann in die ausführbare Wochenliste aufgenommen.

## Offene Fix-Entscheidungen

Wenn ein Fix vorgezogen wird, nimmt er den Wochenplatz ein. Die Akzeptanz wird im Fix-PR gegen den gewünschten Vertrag geprüft.

| Befund | Vor dem PR klären |
|---|---|
| AUD-03 · Universen | Reservierung, Verhalten bei gleichzeitigen Aktionen und Eigentum der Worktrees verbindlich definieren. Speziell festlegen, wann ein angefangener Aufbau als registriert gilt und was bei Abbruch bereinigt wird. |
| AUD-04 · SSH-Startstatus | Erfolg an den tatsächlichen Start der Remote-Sitzung binden. Fehlschlag als Ergebnis des Startaufrufs behandeln. |
| AUD-05 · GitLab-Entwürfe | Bei einem Ersatzverfahren Regeln für Teilfehler und Wiederaufnahme nach bereits erfolgten Schritten festlegen. Die Kontrolle über fremde oder manuell angelegte Entwürfe bleibt beim bestehenden GitLab-Vertrag. |

Weitere Themen für spätere Entscheidungen stehen im [Audit](reviews/codebase-audit-0.49.0.md#5-inventur-und-weitere-befunde). Dazu gehören MR-Checkout, Serialisierung von Shell-Dateien, Jira-Duplikate, Settings-Reload, Zeitlimits und Übersichtsschreibzugriffe. Coverage ohne Startschwelle, ein erster mypy-Bereich, Messung des BCS-Aufruffächers und der Abgleich des README-Kopfs sind mögliche Wartungsslots nach der ersten Bilanz. Neue Kubernetes-Universen, zusätzliche Schreibfunktionen und Feature-Ausbau folgen der [Produktroadmap](ROADMAP.md).

**Bereits geliefert:** [2026.49.3](https://github.com/AdBuch/tinyops/releases/tag/v2026.49.3) hat AUD-01 (Schreibgrenzen für Netz-Zugriffsschlüssel) und AUD-02 (Secret-Filterung für Review-Prozesse und Compose) umgesetzt.

## Fortschrittsprotokoll

| Datum | Slot | Status | PR oder Commit | Ergebnis und Übergabe |
|---|---|---|---|---|
| 2026-12-03 | Dokumentation | Erfasst | Dieser Dokumentationscommit | Audit archiviert, Wartungsroadmap verlinkt, 0.49.1 für die Universen-Einstiege nachgeprüft. Als Nächstes AUD-01 als möglicher Fix-Slot entscheiden oder Slot 1 mit einem verhaltensbewahrenden HTTP-Vertrag starten. |
| 2026-12-08 | Slot 1 | Umgesetzt | [#3](https://github.com/AdBuch/tinyops/pull/3), Release [v2026.50.1](https://github.com/AdBuch/tinyops/releases/tag/v2026.50.1) | **Geändert:** `routes.py` — neue reine Funktionen `decide()` (Host, öffentliche Pfade, gekoppeltes Gerät, Zugangsschlüssel, Custom-Header; Ergebnis `Access` mit `deny`, `redirect`, `log`, `other_device`), `machine_only()` (Sperrliste der Rechner-Aktionen) und `allowed_hosts()`; `_gate`, `_pair_route` und `_route` rufen sie nur noch auf. **Verträge:** `tests/test_access.py` — `WithoutKey` und `WithKey` über HTTP (vor dem Umbau gegen den alten Code grün): Statuscodes, Meldungen und Header je Herkunft (dieser Rechner, Gerät per Cookie und Bearer, Zugangsschlüssel, ohne Anmeldung), Healthcheck, Host-Prüfung, App-Hülle, Koppeln, Gerätewiderruf; `Decide` prüft die Funktionen ohne Server. **Offen:** Die Quelltextprüfungen in älteren Tests (z. B. `test_updater`, `test_v49`) bleiben, bis Slot 11 die Tests nach Fachthema ordnet. |
| 2026-12-15 | Slot 2 | Umgesetzt | [#8](https://github.com/AdBuch/tinyops/pull/8), Release [v2026.51.1](https://github.com/AdBuch/tinyops/releases/tag/v2026.51.1) | **Geändert:** neues Modul `reviewproc.py` — `Job` (Befehl, Arbeitsordner, zusätzliche Umgebung, Timeout 1800 s), `job_for()` aus Befehl und Werten der Umgebung, `run()` mit ersetzbarem Prozessstart (`runner`) und ersetzbarer `sh`-Suche (`which`), Ergebnis `(rc, ausgabe)` mit den bisherigen Ersatzcodes 127/124/126; Umgebung weiter über `secretstore.child_env` (AUD-02). `IdeArea._env_worker` baut nur noch den Auftrag und bildet Zustand, Log-Auszug, Schwärzung, Store und Audit wie bisher ab; Demo-Betrieb bleibt am Aufrufer. **Verträge:** `tests/test_reviewproc.py` — `Worker` (vor dem Umbau gegen den alten Code grün) über `_env_worker`: Zustände nach Start und Stop, Exit-Code, Timeout, fehlendes `sh`, Startfehler, Ordner, leeres stdin, Umgebung ohne Secrets, Log-Auszug (40 Zeilen, 4000 Zeichen, geschwärzt), Audit, Demo, Freigabe des Schlüssels auch bei Fehler; `Job` und `Run` prüfen den Auftrag ohne App mit Ersatzprozess und einem echten kurzen Prozess. **Offen:** Abbrechen eines laufenden Befehls gibt es weiter nicht (Verhalten unverändert); Compose-Plan (`_renv_vals`) und IntelliJ-Start bleiben in `area_ide.py`. Vergleichspunkt `agentwrap.py` bleibt getrennt, weil er losgelöst von tinyops läuft. |
| 2026-12-22 | Slot 3 | Umgesetzt | [#20](https://github.com/AdBuch/tinyops/pull/20), Release [v2026.52.2](https://github.com/AdBuch/tinyops/releases/tag/v2026.52.2) | **Geändert:** neues Modul `unibuild.py` — `build()` mit den Schritten `auswahl` (`selection`, `target_name`, `template_of`, `picks_of`), `quellen` (`sources` → `Sources` mit swap, drop, made, labels, kept, runs, key; `warnings`), `ordner` (`slot_for`, `folder_of`, `prepare_folder`), `plan` (`universe.plan`), `schreiben` (unwrite, `universe.write`, hide), `registrieren` (`record`, Store) und `melden` (IntelliJ, Audit), in derselben Reihenfolge wie vorher. `Ports` bündelt git, Store, IntelliJ und Audit; `UniverseArea._uni_build` baut sie in `_uni_ports`, behält Demo und das Zurücknehmen (`Progress.undo`, umgekehrte Reihenfolge) und loggt bei einem Fehler den Schritt (`Progress.failed_at`). `_uni_build_steps` entfällt; `_uni_branch_wt`, `_uni_hide`, `_uni_unwrite` und `_uni_tpl_git` bleiben als git-Adapter im Bereich. **Verträge:** `tests/test_unibuild.py` — `Contract` (vor dem Umbau gegen den alten Code grün) über `universe_create`/`universe_update`: neue Form mit Auswahl je Repo, alte Form mit Variante und Quelle MR oder Lauf (Ticket aus dem Lauf), Beschriftungen, `picks`, Portblock je Slot, Warnungen, geschriebene Dateien, Schlüssel des gespeicherten Datensatzes, Rückgabe, Audit (`universe.create`/`universe.update`), Prüfungen vor jeder Nebenwirkung, Zurücknehmen des neuen Worktrees bei vorhandenem Ordner, Bearbeiten im selben Ordner und Slot; `Steps` mit Ersatzadaptern ohne App: Reihenfolge der Nebenwirkungen (Kopie und Worktree-Modus), abgeschlossene Schritte bei Fehler in «quellen» und «schreiben», reine Regeln. Weiter grün: `test_universe_wt`, `test_v49`, `test_v5111`. **Offen:** Atomare Reservierung von Name und Slot und das Eigentum angefangener Aufbauten bleiben AUD-03. Compose, IntelliJ öffnen und Entfernen laufen weiter über `UniverseArea`; die Überführung in einen Dienst ist Slot 8, der `unibuild.Ports` dafür weiterverwenden kann. |

Für jeden umgesetzten Slot in dieser Tabelle festhalten, welche Codepfade geändert wurden, welche Verträge die Tests absichern und welche Arbeit offen blieb. Für die kombinierte Suite gilt der CI-Einstieg `TINYOPS_NO_WATCHDOG=1 python -m unittest discover -s . -p 'test_*.py'` aus `tests/`. Der Selbsttest läuft vom Repo-Root mit `TINYOPS_NO_WATCHDOG=1 python server.py --selftest`. [.github/workflows/tests.yml:19](https://github.com/AdBuch/tinyops/blob/919bd8801f4fb89f7f632fd2f8e3346257b0e068/.github/workflows/tests.yml#L19)
