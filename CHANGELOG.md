# Changelog

Seit 2026.49.3 (Entscheid E18): **Jahr.Kalenderwoche.Laufnummer** (ISO-Woche, ohne führende Null). Je Woche ein Feature und ein Refactoring; Korrekturen und Dringendes bekommen die nächste Laufnummer und stehen hier als «Korrektur» oder «Dringend».
Bis 0.49.1 galt Semantic Versioning (minor für neue Funktionen, patch für Korrekturen). 2026.49.3 gilt für Starter und Update als neuer als 0.49.1.
Die Version steht in `server.py` (`VERSION`), im Git-Tag `vX.Y.Z`, im Docker-Tag und oben rechts im Panel.
Die frühere Zählung (1.0 bis 2.6) endet hier; **0.7.0 ist der neue Anfang** und enthält alles davon.

## [2026.53.13]

**Korrektur** zur Rolle Koordinator (2026.53.12, `e-coordinator`), aus dem nicht mehr gepushten Rest der Review-Runden vom 30.12. Ein Koordinator-Lauf liess sich über den Dialog als Grundlage für Review oder Test wählen. Dann prüfte ein zweiter Agent den Branch des Koordinators, auf dem es nichts zu prüfen gibt.

### Behoben
- Review und Test eines Koordinator-Laufs lehnt tinyops jetzt ab, mit dem Hinweis «Der Koordinator hat keinen Code. Zuerst planen oder entwickeln lassen.», wie schon bei einem Plan. Der Ablauf hat das nie getan; es ging nur von Hand über den Auftragsdialog.

### Intern
- Regel `coordinator.no_code` im Fachbereich Agentenläufe. `area_agents` reicht nur durch: beim Auftrag (`_phase_prompt`) und beim Start (`start`), damit auch ein direkter Start über die API nicht durchkommt. Keine Migration, keine neue Route.
- Tests: `test_v5310.InApp.test_no_review_or_test_of_coordinator` (Auftrag und Start), `.test_no_code_rule`.

## [2026.53.12]

**Endspurt A, achter und letzter Teil** (Stück `e-coordinator`, E27), gebaut von der Pipeline im zusätzlichen Feature-Lauf vom 30.12. (Lauf G). Es gab keine offene Korrektur und keinen offenen PR der Pipeline; das private Repo mit dem Wochenbericht war für diesen Lauf nicht freigegeben, darum gilt die Reihenfolge aus `docs/roadmap.json`, und oben steht weiter `e-coordinator`. Dieser Teil bringt die **Rolle Koordinator** (`/coordinator`), die die Werkzeuge der letzten Teile (`tinyops-branch`, `tinyops-env anlegen`, `tinyops-env starten`) zusammen nutzt.

### Neu
- **Rolle Koordinator:** In der Weiche gibt es unter «Rollen» als erste Rolle den Koordinator (ein Haupt-Agent, bis zu zwei als Ersatz). Er richtet die Aufgabe ein: Branch-Karte ansehen, Universum anlegen und die Umsysteme starten lassen, wenn nötig weitere `agent/…`-Branches. Code ändert er nicht. Im Bericht steht, was steht, was fehlt und womit der nächste Schritt anfängt.
- **Im Auftragsdialog** heisst die neue Phase «Koordinieren», neben «Planen» und «Entwickeln». Die Vorlage «Koordinieren» lässt sich wie die anderen bearbeiten (`agent-coordinate`). Bei einem Agenten mit eigenen Rollenbefehlen beginnt der Auftrag mit `/coordinator` (in den Einstellungen `coordinate=/coordinator` oder kurz `coordinator`).
- **Ablauf nach dem Koordinator:** Mit eingeschaltetem Ablauf startet tinyops nach einem fertigen Koordinator-Lauf den ersten Arbeitsschritt von selbst: Planen, wenn ein Planer besetzt ist, sonst Entwickeln. Er läuft auf Projekt und Branch des Koordinators, und dessen Bericht steht als Zitat im Auftrag. Ohne Ablauf geht es nach deiner Freigabe mit «Planen vorbereiten …» weiter.
- **Der Koordinator ändert keinen Code:** Hat sein Lauf Commits oder nicht committete Dateien, hält der Ablauf an und sagt, wie viele. Was damit passiert, entscheidest du; hast du die Änderungen übernommen oder verworfen, liest «Weiter» seinen Worktree neu ein. Als Änderung zählt auch ein Baum, der ohne neuen Commit anders ist als der Ausgangsstand (z. B. nach einem Wechsel auf einen älteren Commit). Arbeitet er im gemeinsamen Ordner, oder konnte Git nach dem Lauf Ausgangsstand, HEAD und Status nicht lesen, kann tinyops das nicht prüfen; auch dann hält der Ablauf an, und den nächsten Schritt startest du im Dialog. Er arbeitet wie Planer und Reviewer in einem Worktree nur zum Lesen und pusht nie.
- **In den vier Ansichten** steht der Koordinator in «Planen»: wer einrichtet, wie es steht und sein Bericht.
- **Gespräche mit dem Koordinator:** `tinyops-say koordinator` geht wie bei den anderen Rollen, zum Beispiel wenn ein Umsystem fehlt.

### Behoben
- Fragt eine frühere Rolle eine spätere (z. B. der Planer den Entwickler), beantwortet diese es in ihrem eigenen Lauf. Bisher ging die Antwort danach zurück, und der Ablauf hätte Entwickeln ein zweites Mal gestartet.
- Ein Gespräch mit Planer oder Koordinator nach dem Entwickeln wirft den Ablauf nicht mehr zurück.

### Intern
- Neues Modul `coordinator.py` (Fachbereich Agentenläufe), nur Regeln ohne App: Phase, Befehl, Vorlage, `changed` (Commits und offene Dateien), `next_role`, `decide` (nächster Schritt im Ablauf), `follows` (welcher Schritt auf den Koordinator folgt) und `handoff` (Bericht als Zitat, der Ticketblock lässt sich nicht schliessen).
- `ablauf.decide` gibt nach einem Koordinator-Lauf an `coordinator.decide` ab; `ablauf.norm` zählt neu die Commits eines Laufs. `agent_rules`, `crew` und `handover.READ` kennen die Phase `coordinate`. `area_agents` reicht nur durch: Es holt den Vorgänger-Lauf, die Regel steht in `coordinator.follows`. Der Selbsttest liest die neue Vorlage mit. Keine Migration, keine neue Route, keine neuen App-Attribute.
- Das Ergebnis eines Laufs (`agent_scripts.result_script`) sagt neu mit `git`, ob Git Ausgangsstand, HEAD und Status lesen konnte. Ältere Ergebnisse ohne dieses Feld gelten beim Koordinator nicht als Nachweis; für die anderen Rollen ändert sich nichts.
- Tests: `test_v5310` (Regeln, Ablauf, Ergebnis mit echtem Git, Auftrag in der App, Oberfläche), `test_v31.Templates` mit der neuen Vorlage.

### Grenzen
- Den ersten Lauf, den des Koordinators, startest du weiter im Dialog (Projekt und Branch wählst du dort). Den Feature-Branch aus dem Ticket legst du an (E33). Kubernetes-Universen kommen mit `f-k8s`.
- Auf einem Agenten-Rechner kann der Koordinator kein Universum anlegen oder starten lassen; das hängt an der offenen Frage `q-env-remote`. Er schreibt dann in den Bericht, was fehlt.
- Sind mehrere Planer besetzt, startet der Ablauf nach dem Koordinator den ersten freien; weitere startest du im Dialog. Mehrere fertige Pläne gleicht der Ablauf ab (2026.53.11).
- Weiterführen geht beim Koordinator nur in seiner eigenen Sitzung. Ohne Sitzung startest du ihn im Dialog neu als «Koordinieren», denn der Ersatzweg wäre ein Entwickeln-Auftrag. Antwortet er nach der Übergabe noch einmal, steuert das den Ablauf nicht mehr.
- Kein Feinschliff aus der Nutzung in diesem Release: ohne Zugriff auf den Bericht fehlen die Beobachtungen dafür.

## [2026.53.11]

Direkt gewünscht am 30.12.: Die Agenten sollen richtig miteinander reden, und was dabei oder sonst nicht läuft, soll in den Bericht für Verbesserungen.

### Neu
- **Gespräche zwischen Agenten:** `tinyops-say` kennt drei Arten. Eine **Frage** braucht eine Antwort, ein **Einwand** eine Zustimmung oder einen Grund dagegen, ein **Hinweis** geht mit der nächsten Übergabe mit und startet nie einen Lauf. Jede Nachricht hat eine Nummer, Antworten beziehen sich darauf (`--antwort`, `--einig`).
- **Im Ablauf stellt tinyops selbst zu (E31):** zuerst wird geklärt, dann geht es zur nächsten Rolle. Mehrere Nachrichten an denselben Agenten gehen gebündelt, nur an Agenten, die gerade nicht arbeiten und Kontingent haben, höchstens sechs je Runde. Die Antwort kommt in die Sitzung zurück, aus der die Frage kam. Ohne Ablauf stellst du mit einem Klick zu.
- **Was sich nicht klärt, wird deine Entscheidung:** nach vier Beiträgen, ohne Antwort, ohne besetzte Rolle, ohne Kontingent oder bei erreichter Grenze. Es steht bei «Du bist dran»; dein Satz geht an den Absender.
- **Geklärtes gilt weiter:** Rollen, die später starten, bekommen offene Nachrichten und bereits Geklärtes mit in den Auftrag.
- **Zwei Planer gleichen ihre Pläne im Ablauf einmal ab;** echte Streitpunkte kommen als Frage mit beiden Ansätzen zu dir.
- **Runde:** zeigt die Gespräche als Ganzes, mit Art, Stand und Verlauf. Erledigtes ist zugeklappt.
- **«Was nicht lief, wie es sollte» im Nutzungsbericht:** gescheiterte Läufe, fehlende Berichte und Belege, rote Belege, nicht Committetes, verlorene Sitzungen, viele Runden, Halte im Ablauf, Fragen an dich mit langer Wartezeit, Gespräche ohne Antwort oder Einigung, falsche Aufrufe, fehlgeschlagene Aktionen. Je Zeile Anzahl, Vergleich mit dem Zeitraum davor, Rolle und Agent sowie die häufigste Meldung, ohne Ticket-Keys, Titel und Nachrichten. Der Sonntagslauf macht daraus Korrekturen.

### Geändert
- Ein Lauf, der nur antwortet, zählt nicht als Schritt oder Runde, ausser er ändert Code oder meldet Befunde.
- Der Halt im Ablauf steht mit Grund im Verlauf.

### Intern
- `talk.py` (Regeln der Gespräche) und `friction.py` (Auswertung) ohne App; gespeichert wird weiter in der Spalte `says` der Läufe, ohne neue Tabelle. Neue Aktion `/api/agents/talk`; `/api/ablauf` liefert zusätzlich `talks`.
- Tests: `test_talk`, `test_ui.ReviewTeam.test_talks_of_agents`.

### Grenzen
- Das Kontingent ist der zuletzt abgefragte Stand; ohne Stand wird zugestellt.
- Stimmt der Planer einem Einwand zu, arbeitet der Absender mit dem angepassten Plan weiter, auch wenn du den alten freigegeben hattest. Der neue steht in «Planen» als noch nicht freigegeben.
- Antwortet ein Agent nur im Text statt mit `tinyops-say --antwort`, nimmt der Ablauf seinen Text als Antwort. Das zählt im Bericht.

## [2026.53.9]

Direkt gewünscht am 30.12.: Gespräche der Agenten gerendert statt als Rohtext, und eine Aufgabe in vier Ansichten: Planen, Entwickeln und Review im Kreislauf, Testen.

### Neu
- **Vier Ansichten je eigener Aufgabe in der Weiche:** Planen → Entwickeln ⇄ Review → Testen, danach **Kollegen**. Die Leiste zeigt je Ansicht, wer dran ist, wie es steht und in welcher Runde der Kreislauf ist. Offen ist beim Wählen der Aufgabe die Ansicht, in der sie gerade steht; danach springt nichts von selbst.
  - **Planen:** Pläne zum Lesen und Freigeben, dazu die Aufstellung.
  - **Entwickeln:** was gemacht wurde, Ablauf, Kriterien.
  - **Review:** Befunde je Reviewer zum jetzigen Stand. Hat der Entwickler weitergearbeitet, steht da, dass der neue Stand noch nicht geprüft ist.
  - **Testen:** Testumgebung, Kriterien, Schritte von Hand, Bericht des Testers.
- **Branches in jeder der vier Ansichten:** Feature-Branch, Agent-Branches und jeder Worktree mit Ort und Zustand (nicht gepusht, geändert, lange unberührt, falscher Branch), dazu MR und Sonar-Gate. tinyops liest das beim Öffnen der Aufgabe, neu wenn sich ihre Läufe ändern, sonst alle zehn Minuten; «Gegen git prüfen» liest sofort.
- **Review von Kollegen:** Reviewer, Freigaben und offene Kommentare am MR stehen in der Station «Kollegen», mit einem Klick zum Auswählen und Weitergeben an einen Agenten. Sind neue Punkte da, sagt es «Du bist dran». Die Station folgt auf deinen eigenen Test: Erst nach «Selbst getestet» schlägt tinyops vor, den MR freizugeben und Reviewer einzutragen.
- **Sonar-Findings:** im Review je MR oder Branch, zum Auswählen und Zurückgeben an den Entwickler. Bisher gab es sie nur als kopierbaren Report.
- **Reviews für Kollegen** stehen links als eigene Gruppe, statt unter «Weitere» zu verschwinden.
- **Markdown überall, wo Agenten schreiben:** Gespräche (auch untereinander), Berichte, Fragen, Befunde, Notizen und Schritte von Hand. Neu mit Tabellen, verschachtelten Listen, Haken und Links. Langes ist gekürzt und klappt auf.

### Geändert
- «Du bist dran» nennt zuerst, worauf ein Agent wartet (Frage, Plan, Befunde), dann erst den Stand aus Jira und GitLab. Freigeben und Zurückgeben stehen nur noch dort.
- Branch-Karte und «Wer arbeitet wo» sind eine Tabelle, «Branches».
- Die Leiste mit acht Stationen entfällt bei eigenen Aufgaben. In der Liste links bleibt sie.
- Wählst du eine Ansicht, wechselt das Gespräch zum Agenten dieser Rolle.

### Behoben
- Zeilen unter «Weitere» in der Weiche sind wieder gleich breit.

### Intern
- `static/js/extern.js`: Branches, Kollegen, Sonar. `/api/sonar/report` liefert die Findings zusätzlich als Zeilen; keine neue Route, kein neuer Aufruf nach aussen.
- `static/js/stages.js` teilt ein, die Bausteine bleiben in `weiche.js` (Rollen-Platz und Testumgebung sind dort einzeln). Der Markdown-Baustein in `core.js` escaped zuerst alles; HTML und Bilder gibt es nicht, Links nur mit http oder https.
- Tests: `test_ui.ReviewTeam` (vier Ansichten, gerenderte Gespräche).

## [2026.53.8]

Dein Wunsch vom 29.12.: den eigenen Platz auf dem Agenten-Rechner zum Testen benutzen, fürs Review und für die Entwicklung, mit einer Einstellung für den Kubernetes-Kontext. Dazu vom 30.12.: mit Maven bauen, Images mit Ticketnummer und SNAPSHOT, dann Harbor und Kubernetes oder Compose ohne Pushen. Erster Teil von `f-k8s`.

### Neu
- **Kubernetes je Rechner:** Kontext und Namespace stehen bei jeder Agenten-Verbindung und für diesen Rechner (Einstellungen → Coding-Agenten). «Kubernetes prüfen» zeigt Programme, Kontext und Rechte im Namespace und warnt, wenn der Zugang auch ausserhalb etwas ändern darf. Der Zugang selbst bleibt auf jenem Rechner.
- **Testen je Projekt:** Starten, Stoppen, Logs und Adresse, vorbefüllt für Helm oder Docker Compose, oder eigene Befehle. `{helm}` und `{kubectl}` tragen Kontext und Namespace immer mit.
- **Bauplan für Maven-Projekte:** Maven baut, Docker macht daraus die Images mit dem Tag `<Ticket>-SNAPSHOT`, dann entweder pushen und mit Helm ausrollen, oder ohne Pushen mit Docker Compose starten. Beide Ziele stehen als Knopf beim Lauf; der Agent nimmt `tinyops-env test start k8s` oder `start compose`.
  - Im Cluster zeigt `{pin:…}` auf Tag und Digest, damit trotz gleichem Tag sicher das eben Gebaute läuft.
  - Teilen sich mehrere Images im Chart einen Tag, gibt `{build}` jedem Bau einen eigenen (`<Ticket>-SNAPSHOT-<Zeit>`).
  - `files` legt vor dem Docker-Bau bereit, was sonst die CI umkopiert oder auspackt, in einer Kopie des Kontexts.
  - Charts: Maven-Eigenschaften aus dem POM daneben und lokale Abhängigkeiten setzt tinyops ein. Schreibt ein Chart fest in einen anderen Namespace, bricht der Lauf ab, bevor etwas startet.
  - Repos daneben (Parent, Framework, Charts) nimmt tinyops vom Branch mit derselben Ticketnummer, sonst vom Standard-Branch, als eigene Worktrees. Deine Checkouts und `~/.m2` bleiben, wie sie sind.
  - Compose bekommt eigene Ports auf 127.0.0.1 und keine festen Containernamen, damit mehrere Stände nebeneinander laufen.
- **Prompt für die Analyse** (Einstellungen → Coding-Agenten → Testen): kopieren, einem Agenten bei deinen Repos geben, Antwort einfügen, ansehen, übernehmen. Die Antwort enthält nur Namen, Pfade und Werte; die Befehle schreibt tinyops. Zugangsdaten lehnt es ab.
- **Image bauen und pushen mit eigenen Befehlen** (E37): Trägst du je Projekt einen Image-Namen ein, baut der Agenten-Rechner das Image aus dem Worktree, pusht es in eure Registry und startet es dann. Den Tag setzt tinyops je Stand (`ti-<ticket>-<lauf>-<commit>`), `latest` und Versionen bleiben unberührt. Angemeldet ist der Agenten-Rechner selbst (`docker login`). Ohne Registry im Namen wird nicht gepusht, damit nichts aus Versehen auf Docker Hub landet. Nach dem Stoppen verschwinden die lokalen Images.
- **Der Agent testet selbst:** `tinyops-env test start|status|logs|stop` startet seinen Stand auf seinem Rechner, beim Entwickeln, Testen und im Review mit ganzem Repository.
- **Du siehst denselben Stand:** in der Weiche, im Lauf, in den Review-Befunden und im Diff. Starten, neu ausrollen, stoppen, Logs und öffnen gehen mit einem Klick, nur am Rechner. Es ist dieselbe Testumgebung wie die des Agenten; eine Fortsetzung in derselben Sitzung behält sie.
- Mehrere Stände stehen nebeneinander, je Sitzung mit eigenem Namen `ti-<ticket>-<lauf>`.

### Geändert
- Die Kubernetes-Vorlage der Review-Umgebung nimmt Helm in deinem festen Namespace, statt je Lauf einen Namespace anzulegen und zu löschen. Schon eingetragene Befehle bleiben, wie sie sind.
- Ein Lauf lässt sich erst entfernen, wenn seine Testumgebung gestoppt ist. Mit «Trotzdem entfernen» geht es weiterhin.

### Intern
- `testspot.py` (Fachbereich Agentenläufe): Regeln, Skript je Lauf (`<nr>.testenv`) und Ablauf mit übergebenen Ports, ohne App; `buildplan.py`: Prüfung des Bauplans und die Befehle daraus. `area_ide` reicht durch. Neue Routen `GET` und `POST /api/testenv` und `/api/testenv/plan`. Keine Migration.
- Tests: `test_buildplan` (echte Git-Repos, Ersatz für Maven, Docker, Helm), `test_v5308` (mit echtem Worktree, Login-Shell und SSH-Ersatz), `test_ui.TestSpot`.

### Grenzen
- In der Registry löscht tinyops nichts. Eine Aufräumregel für Tags `*-SNAPSHOT` und `ti-*` hält sie klein.
- Zwei Läufe desselben Tickets teilen sich den Tag `<Ticket>-SNAPSHOT`. Sie bauen darum nacheinander, und im Cluster trennt sie der Digest.
- Abhängigkeiten mit eigenem Ticket-Branch und das Ziel `install` brauchen Maven 3.9, Compose braucht 2.24.4. Mit echtem Harbor und Cluster ist das noch nicht geprüft.
- Der Cluster muss im Namespace auf die Registry zugreifen dürfen (Pull-Secret); das richtet tinyops nicht ein.
- Reviews mit «Nur die Änderungen» haben kein Repository und deshalb keine Testumgebung.
- Port-Forward und Remote Debug folgen. Testumgebungen abgeschlossener Tickets stoppst du selbst.

## [2026.53.7]

Refactoring der Woche: **Slot 4 · GitLab-Entwürfe als eigener Ablauf** (Wartungsroadmap). Gebaut von der Pipeline im Dienstagslauf; das Stück ist das oberste offene der Lane «refactoring» in `docs/roadmap.json`, es gab keinen offenen PR dieser Lane. Die Laufnummer 6 trägt der offene PR für das Testen auf dem Agenten-Rechner. Für dich ändert sich nichts: «Entwürfe in GitLab» legt dieselben Entwürfe an derselben Stelle an, ersetzt nur die eigenen und zeigt dieselbe Rückmeldung.

### Intern
- **Ersetzen der Entwürfe als Ablauf** (neues Modul `draftflow.py`, Fachbereich Review): Diff-Version und Plan, eigene Entwürfe in GitLab löschen, lokale Zuordnung vergessen, neu anlegen und vermerken, je Lauf festhalten, wo die Befunde gelandet sind, Log und Audit stehen in dieser Reihenfolge in `draftflow.replace`. GitLab-Client, Store, Läufe und Audit kommen als Adapter (`draftflow.Ports`) aus `area_review.py`, das nur noch Auswahl, Token, Demo und Adapter übernimmt. Der Rückfall Bereich → erste Zeile → allgemein heisst jetzt `draftflow.create_one`. Warum: bisher lag der Ablauf mitten in der App; jetzt lässt er sich mit Ersatzclient und Ersatz-Store ohne App und GitLab prüfen.
- **Vertrag festgehalten** (`tests/test_draftflow.py`, `Contract` vor dem Umbau gegen den alten Code geschrieben): Reihenfolge der Aufrufe an GitLab und Store, Antwort, Hinweis auf eine ältere Fassung, fremde, unmarkierte und nicht vermerkte Entwürfe bleiben in GitLab, Audit, Rückfall bei abgelehnter Position und der Ist-Stand nach einem Teilfehler. `Flow` prüft den Ablauf ohne App, `Progress` nennt die abgeschlossenen Schritte und den, an dem ein Fehler kam.

### Grenzen
- Kein Verhalten geändert, auch nicht bei einem Teilfehler: Bricht GitLab mitten im Anlegen ab, sind die alten eigenen Entwürfe weg und die schon neu angelegten vermerkt, die Liste in tinyops und das Audit fehlen. Ein anderes Verfahren ist die eigene Fix-Entscheidung AUD-05.
- Die Grenze für GitLab (`gitlab_review.ALLOWED`, nie abschicken) ist unverändert.

## [2026.53.5]

Dein Wunsch vom 29.12.: Reviews mit mehreren Agenten, klar getrennt zwischen Review-Aufgaben und eigenen Aufgaben, mit klaren Rechten und Übergängen zwischen den Arbeitsbäumen.

### Neu
- **Mehrere Reviewer:** Bei «Review mit Agent» wählst du bis zu drei Agenten. Alle prüfen denselben Commit, jeder in seinem Ordner. Startet einer nicht, laufen die anderen, und tinyops sagt warum. Die Befunde stehen zusammen; was am selben Ort liegt, steht beieinander, und davon ist nur einer für GitLab angehakt. Ein Klick legt die Entwürfe aus allen Reviews an. Im Diff steht je Befund, von wem er ist.
- **In der Weiche** steht beim Reviewer «Alle prüfen» oder «Einer prüft, die anderen sind Ersatz». Der zweite Reviewer, den du dazuziehst, prüft mit; bestehende Besetzungen bleiben beim Ersatz.
- **Eigene Aufgabe:** Der Ablauf startet alle Reviewer auf demselben Stand, wartet auf alle, gibt die Befunde gemeinsam an den Entwickler zurück und lässt danach wieder alle prüfen. Arbeitet ein Reviewer gerade woanders, folgt er später. Endet einer mit Fehler, hält der Ablauf an; «Weiter» startet nur ihn neu. Ohne Ablauf gibt es dieselben Schritte als Knöpfe.
- **Review-Aufgabe** (Arbeit von anderen) und **eigene Aufgabe** sind oben in der Weiche benannt. Befunde aus einem MR-Review gehen nie an einen Entwickler.
- **Wer arbeitet wo:** je Agent, ob er liest oder schreibt, sein Arbeitsbaum, der Ausgangsstand, das Ergebnis und Hinweise. Ersetzt die kurze Liste der Worktrees unter «Ticket und Branch».

### Behoben
- **Co-Review im falschen Ablauf:** Das Review deines eigenen MR konnte als Schritt der Aufgabe zählen, wenn beide am selben Schlüssel hängen.
- **Falscher Stand:** Fand der Reviewer oder Tester den Branch des Entwicklers nicht (z. B. auf einem anderen Rechner), prüfte er still den HEAD des Ordners. Jetzt holt tinyops den Branch einmal vom Remote; fehlt er oder der Commit weiter, startet nichts, mit Grund.
- **Nicht Committetes:** Lässt der Entwickler etwas offen, geht es im Ablauf zuerst zum Committen zurück (zählt als Runde), in seiner Sitzung und seinem Worktree. Kann er sie nicht fortsetzen, hält der Ablauf an und nennt den Ordner; nach deinem Commit geht es mit «Weiter» weiter. Vorher prüften Reviewer und Tester einen unvollständigen Stand.
- **Widerspruch im Auftrag:** Planer und Reviewer mit Push-Recht lasen «committe dort, am Ende pushst du». Sie bekommen jetzt einen Arbeitsbaum «nur zum Lesen».
- Beim MR-Review mit ganzem Repository steht der Worktree schon beim Start auf dem Commit des MR, wenn er sich holen lässt.

### Intern
- `reviewteam.py` (Fachbereich Review) und `handover.py` (Fachbereich Agentenläufe): Regeln ohne App. `ablauf.decide` bekommt die beschäftigten Agenten übergeben und kennt den Schritt `reviewers`. `prepare_script(need=…)` verlangt den Stand (Exit 50), das Holen ist auf 40 Sekunden begrenzt.
- `/api/review/start` nimmt `agents`, `/api/review/drafts` und `copy` nehmen `picks`; `agent` und `run` gelten weiter. Keine Migration, keine neue Route.
- Tests: `test_v5305` (mit einem ganzen Durchlauf auf echtem Git), `test_ui.ReviewTeam`.

### Grenzen
- «Nur lesen» ist ein Auftrag mit eigenem Ordner, keine technische Sperre: Der Agent hat die Rechte seines Kontos. Was er trotzdem ändert, übernimmt der Ablauf nicht und steht als Hinweis da.
- Mehrere Reviewer kosten entsprechend mehr Tokens.

## [2026.53.4]

Korrektur nach deiner Meldung vom 29.12.: Bei «Nur die Änderungen» liess sich kein Agent wählen, wenn das Projekt in tinyops nicht eingerichtet ist. Genau dafür war es gedacht.

### Behoben
- **Review ohne eingerichtetes Projekt:** Lokale Agenten sind direkt wählbar. Die Sperre «Projekt fehlt.» galt bisher für jeden Agenten, auch wenn er gar kein Repository braucht. «Ganzes Repository» bleibt dort aus, bis das Projekt eingerichtet ist.
- **Cloud-Agenten mit deinem Haken:** Ein unbekanntes Projekt gilt weiter als restricted (Entscheid vom 01.12.). «Dieses eine Review für Cloud-Agenten freigeben» gilt nur für dieses Review, nur am Rechner, und steht im Verlauf. Bei eingerichteten Projekten zählt immer deren Datenklasse.
- **Name statt Nummer:** Ein MR aus einem unbekannten Projekt heisst nach dem Projekt in GitLab statt «Projekt 123».
- Der Ordner eines solchen Reviews wird beim Entfernen des Laufs gelöscht, auch wenn das Projekt nicht (mehr) eingerichtet ist. Nachfragen in derselben Sitzung gehen.

### Intern
- `outside.py` (Fachbereich Review): Regeln ohne App. `agents.allowed`, `assign` und `prompt_info` nehmen den Ersatz ausdrücklich entgegen; ohne ihn bleibt jede bisherige Sperre. Er steht in `kv` bei genau dem Lauf, für den du ihn gegeben hast, und wird nie über frühere Läufe gesucht. `start` nimmt ihn nur mit Dateien über die API oder in einer Sitzung, die schon so begann, nie mit einem Repository. Keine Migration, keine neue Route.
- Tests: `test_v5304`, `test_ui.ReviewUnknownProject`.

## [2026.53.3]

**Endspurt A, siebter Teil** (Stück `e-coordinator`, E27), gebaut von der Pipeline im zusätzlichen Feature-Lauf vom 28.12. Im Endspurt baut jeder Feature-Lauf nach den Korrekturen das oberste offene Stück `e-…`; das ist weiter `e-coordinator`. Es gab keine offene Korrektur und keinen offenen PR; das private Repo mit dem Wochenbericht war für diesen Lauf nicht freigegeben (der Bericht 2026-52 ist seit dem Sonntagslauf eingearbeitet). Dieser Teil bringt **`tinyops-env anlegen`**: Ein Agent kann das Universum seiner Aufgabe anlegen lassen, statt dich mit `tinyops-ask` darum zu bitten. Zusammen mit `tinyops-env starten` richtet ein Lauf sein Universum ohne Handarbeit ein, das braucht der Koordinator.

### Neu
- **`tinyops-env anlegen ["Grund"]`** bittet tinyops, das Universum dieser Aufgabe anzulegen, und wartet auf die Antwort. tinyops sieht alle 30 Sekunden nach und legt es an wie «Anlegen» unter Universen: mit deiner Vorlage (bei mehreren nennt der Agent sie mit `-v VORLAGE`; die Antwort listet sie), der Lauf ist die Quelle für sein Repo (der letzte Commit auf seinem Branch, auch während er noch läuft; nach dem Lauf zieht das Universum wie bisher nach), die anderen Repos wie im Dialog vorgewählt, Name aus dem Ticket. IntelliJ öffnet nicht, die Umsysteme startet es nicht (dafür `tinyops-env starten`). Danach zeigt `tinyops-env` das neue Universum.
- **Grenzen, die tinyops prüft:** nur Agenten auf deinem Rechner (auf einem Agenten-Rechner sagt das Skript das sofort), nur solange die Aufgabe noch kein Universum hat, höchstens einmal je Lauf, nicht während ein anderer Lauf derselben Aufgabe gerade anlegt, nicht über die drei Universen hinaus.
- **Ergebnis gegen den Zustand geprüft:** «ok» erst, wenn das Universum mit dem Ticket der Aufgabe dasteht. Schlägt das Anlegen fehl, nimmt tinyops zurück, was es angelegt hat. Scheitert es, bevor etwas geschrieben war (keine Vorlage, Name belegt, kein Aggregator), antwortet es «fehler» mit Grund, und der Versuch zählt nicht. Scheitert es später (dabei können Worktrees, ein Checkout des Laufs oder ein halber Ordner liegen bleiben) oder weiss tinyops nicht, ob es geklappt hat (z. B. neu gestartet), heisst die Antwort «unklar» (Exit 4): der Agent legt nicht nochmals an, und du siehst unter Universen und Worktrees nach.
- Im Audit steht die Bitte als `universe.create_request` mit «agent», Nummer des Laufs, Vorlage und Grund, dazu wie bisher `universe.create`. Die Werkzeug-Hinweise für Agenten nennen `tinyops-env anlegen`.

### Intern
- Neues Modul `unicreate.py` (Fachbereich Universen): Regeln (`accept`, `resolve`, `name_for`, `pick_variant`, `body`) ohne App, Dateien und git; der Auftrag (`work`) mit übergebenen Adaptern (`Ports`: Vorwahl, Anlegen, Aufträge, Audit). Mit Ersatzadaptern geprüft.
- `unienv.handle` verteilt eine Bitte auf Starten oder Anlegen (gemeinsame Nummern und Dateien `<nr>.envreq`/`<nr>.envres.<K>`); `unienv.step` bleibt für Starten. Der Stand je Lauf in `kv` (`unienv.starten`) zählt neu `creates`.
- `area_universe` reicht nur durch: Vorwahl (`universe_prepare`) und Anlegen (`universe_create`) als Adapter, Auftrag im eigenen Thread, eingetragen vor dem Start des Threads. Nach «ok» schreibt es `<nr>.universe` neu, bevor es antwortet. Lokale Läufe bekommen beim Start `<nr>.envlocal`. Keine Migration, keine neue Route, keine neuen App-Attribute.
- `unibuild.Progress.rollback` nimmt zurück und meldet, ob das bestätigt vollständig ist (kein Fehler, kein Exit-Code ungleich 0, eigener Ordner weg); `_uni_build` hängt `undo_ok` an den Fehler: wahr nur, wenn noch kein Schritt nach aussen geschrieben hatte (`Progress.wrote_nothing`) und die Rücknahme nichts meldet. Für «Anlegen» unter Universen ändert sich nichts. `run_checkout(active=True)` erlaubt nur für das Anlegen aus dem Lauf einen laufenden Lauf als Quelle.
- Tests: `test_v5303` (Regeln, Skript mit tinyops als Ersatz, Wächter in der App mit Ersatz fürs Anlegen, Rücknahme, laufender Lauf als Quelle).

### Grenzen
- **Siebter Teil von `e-coordinator`.** Noch nicht dabei: die Rolle Koordinator (`/coordinator`), die den ersten Lauf von selbst startet und diese Werkzeuge nutzt. Das Stück bleibt offen.
- Wegräumen, Stoppen und Bearbeiten aus dem Lauf gibt es bewusst nicht: Entfernen und Stoppen löschen die Daten der Umsysteme (E27). Ob Agenten-Rechner anlegen und starten dürfen, hängt an `q-env-remote`.
- Kein Feinschliff aus der Nutzung in diesem Release: ohne Zugriff auf den Bericht fehlen die Beobachtungen dafür.

## [2026.53.2]

Direkt beauftragt am 28.12.: Review nur mit den Änderungen, und tinyops war vom Handy über WireGuard nicht erreichbar.

### Neu
- **Review «Nur die Änderungen»:** Beim Start wählst du, womit der Agent prüft. tinyops holt Diff und geänderte Dateien über die GitLab-API und schickt nur sie; der Agent kennt den Rest des Codes nicht, ein Klon ist nicht nötig. Das ist die Vorgabe. «Ganzes Repository» bleibt für Reviews mit Bauen und Testen. tinyops merkt sich die Wahl und sagt beim Ergebnis, womit geprüft wurde.
- **Oberfläche fürs Handy von aussen:** «Für dich» mit Fragen der Agenten (antworten mit einem Tipp oder in eigenen Worten), offenen Reviews, deinen nächsten Schritten und laufenden Agenten. Reviews und Diff wie am Rechner. Am Rechner ändert sich nichts.
- **Zugriff aus dem Netz zeigt den wirklichen Stand:** je Adresse «lauscht», «wartet» oder «geht nicht» mit Grund, ob seit dem Start schon jemand von aussen ankam, und was zu prüfen ist (Firewall, WireGuard, WSL).

### Behoben
- **VPN-Adresse fehlte in der Liste:** tinyops zeigte höchstens sechs Adressen; viele Docker-Netze verdrängten die VPN-Adresse, und Link und QR-Code nannten eine Docker-Adresse. Jetzt stehen alle da, VPN zuerst, zum Anklicken; Docker-Netze kommen nie in den Link. Der Link nennt auch eine eingetragene, noch nicht gespeicherte Adresse.
- **Anmeldeseite statt roher Fehlermeldung:** Wer von aussen ohne Zugangsschlüssel kommt, kann ihn eingeben oder das Gerät koppeln.
- **Neustart wird angesagt:** Die Leiste unten sagte «ohne Neustart», auch wenn eine neue Adresse erst danach gilt. Jetzt steht dort «Jetzt neu starten».

### Intern
- `listen.py`: Stand je Adresse, Ordnen der Schnittstellen, letzte Anfrage von aussen (nur Zeit und eigene Adresse, kein Absender). `devices.py` liest `ip -j addr`, sonst wie bisher. `static/js/mobil.js` nutzt die Daten des Fokus; `/api/overview` sagt mit `remote`, ob die Anfrage von aussen kommt. Keine Migration, keine neue Route, keine neuen Rechte für Geräte.
- Tests: `test_v5302`, `test_access` (Anmeldeseite), `test_ui.ReviewScope`, `PhoneOutside`, `AccessPage`.

### Grenzen
- Erster Teil von `e-mobile`: Wischen zwischen Tickets, Reiter je Ticket und der Schalter je Gerät (E36) folgen. Was ein Gerät darf, ist unverändert.
- Ob eine Firewall blockiert, kann tinyops nicht selbst sehen; es zeigt nur, dass nichts ankommt.

## [2026.53.1]

Direkt beauftragt am 28.12.: ein einfacher Reiter für Reviews, die nicht deine Arbeit sind, mit der Zahl der offenen. Dazu lauscht tinyops fürs Handy auf Wunsch nur auf der VPN-Adresse.

### Neu
- **Reiter «Reviews»**: am Reiter und gross oben steht, wie viele Reviews offen sind, darunter die MRs und PRs von anderen, die auf dich warten, das älteste zuerst, mit «Diff ansehen» und «Review mit Agent». Was beim Autor liegt (Entwurf, von dir kommentiert, freigegeben oder zurückgeschickt), steht eingeklappt darunter und zählt nicht. Eigene MRs erscheinen nie. Auch in der unteren Leiste am Handy und in der Befehlsleiste.
- **Die Zahl sagt, wenn sie unsicher ist:** Ist GitLab oder GitHub nicht vollständig gelesen, steht «?» daran und der Grund im Reiter, statt «nichts offen».
- **Diff in tinyops:** «Diff ansehen» zeigt die Änderungen wie in Git, Dateien links, Zeilen mit alter und neuer Nummer, untereinander oder nebeneinander, für GitLab und GitHub. Es braucht kein geklontes Repository. Was zu gross oder binär ist, steht mit Grund da.
- **Dateien nach Art:** Fachlogik, Oberfläche, Datenbank, Tests, Konfiguration, Dokumentation, Abhängigkeiten und Generiertes, Bilder. Abhängigkeiten und Generiertes sind zugeklappt.
- **Tests in Worten:** über dem Diff steht je Testfall ein lesbarer Satz, ob er neu, geändert oder entfernt ist und was er erwartet (JUnit, Jest/Jasmine, Playwright, pytest/unittest, Go). Der Reviewer beschreibt dazu im Bericht, was die Tests absichern und was fehlt. Es ist gelesen, nicht ausgeführt.
- **Befunde und offene Kommentare an der Zeile.** Passt die Zeile nicht zum Diff, stehen sie über der Datei, nie nirgends.
- **Bewertung:** Die Vorprüfung bekommt eine Einstufung («bereit zum Mergen», «mit kleinen Punkten», «noch nicht») aus dem Urteil des Agenten und der Schwere der Befunde; das Strengere gilt. Jeden Befund bewertest du mit «Nützlich» oder «Daneben». «Daneben» zählt nicht für die Einstufung und ist beim Übernehmen nach GitLab abgewählt. Dazu steht, wie oft dieser Agent bisher richtig lag.
- **Review-Art nach dem Autor:** Senior, Junior oder Apprentice, einmal je Autor gewählt. Der Reviewer schreibt danach knapp, erklärend oder als Lernschritt; Fehler und Sicherheit nennt er bei allen gleich streng. Die Art bleibt in tinyops, der Agent erfährt keinen Namen und erwähnt sie nicht.
- **Praktisch testen** direkt am Diff: Review-App, IntelliJ, Universum, «Ausprobieren». Fehlt das Repository, gibt es den Befehl für einen schlanken Klon (`--filter=blob:none`).
- **Nur im VPN erreichbar:** Einstellungen → App und Handy → «Nur auf diesen Adressen». tinyops lauscht auf 127.0.0.1 und nur auf den eingetragenen Adressen; bisher ging nur eine Adresse oder alle (0.0.0.0). Ist das VPN beim Start aus, startet tinyops trotzdem und versucht es alle 15 Sekunden wieder. Link und QR-Code des Zugangsschlüssels nennen dann diese Adressen. Setzt die Leitplanke aus E30 um.

### Geändert
- Kopfzeile bis 2000 px enger und ohne «Stand …», bis 1600 px auch ohne Titel; bei 1280 px scrollte die Seite schon bisher seitlich.

### Intern
- `mrdiff.py` (Diff lesen, kürzen, gleicher Stand), `mrgroup.py` (Art der Datei, Testfälle) und `review_level.py` (Art, Einstufung, Bewertung) ohne App; `area_review` holt nur. Neue Routen `/api/review/diff`, `/level` (nur am Rechner) und `/rate`. Die Review-Art liegt in `kv`, die Bewertung beim Lauf.
- Regel für den Reiter in `flow.review_panel` (Fachbereich Review), Anzeige in `static/js/reviews.js`. Adressen in `listen.py` ohne App, Server und Threads als Adapter. Keine Migration.
- Tests: `test_v5301`, `test_v5301b`, `test_ui.ReviewsTab`, `test_ui.Screens` neu auch mit 1440 und 1280 px.

### Grenzen
- «Review mit Agent» gibt es weiter nur für GitLab; bei GitHub zeigt der Diff die Kommentare. Eigene Kommentare schreibst du nicht im Diff, sondern wie bisher als Entwürfe in GitLab.
- GitLab liefert je Liste höchstens 50 MRs; darüber zählt der Reiter nur diese.
- Der Fokus zeigt Reviews weiter unter «Andere warten auf dich». Endspurt D (`e-leitstand`) baut auf diesem Reiter auf.

## [2026.52.4]

**Endspurt A, sechster Teil** (Stück `e-coordinator`, E27), gebaut von der Pipeline im Sonntagslauf vom 27.12. Im Endspurt baut jeder Feature-Lauf nach den Korrekturen das oberste offene Stück `e-…`; das ist weiter `e-coordinator`, auch `next.feature` in deinem Bericht 2026-52. Der Bericht ist eingearbeitet (deine drei Antworten, eine neue Frage), es gab keine Korrektur und keinen offenen PR. Dieser Teil bringt **`tinyops-env starten`**: Ein Agent kann die Umsysteme des Universums seiner Aufgabe starten lassen, etwa für Integrationstests. Bisher musste er dich mit `tinyops-ask` darum bitten und warten, bis du unter Universen auf «Starten» klickst.

### Neu
- **`tinyops-env starten ["Grund"]`** bittet tinyops, die Umsysteme des Universums dieser Aufgabe zu starten (`-u NAME` bei mehreren), und wartet auf die Antwort: «ok … Umsysteme laufen» (Exit 0), «abgelehnt» oder «fehler» mit Grund (Exit 1). tinyops sieht alle 30 Sekunden nach und startet wie dein Klick auf «Starten» (`docker compose up -d --wait`); die Karte des Universums zeigt «startet», dann «läuft». Kommt nach 15 Minuten keine Antwort, sagt das Skript, wie es weiter wartet (`tinyops-env starten --wait K`, Exit 3).
- **Grenzen, die tinyops prüft:** nur Universen der eigenen Aufgabe, nur mit Umsystemen, nur starten, höchstens drei Starts je Lauf (danach entscheidest du), keine zweite Bitte, solange eine offen ist. Läuft es schon, ist die Antwort sofort «ok».
- **Nur für Agenten auf deinem Rechner.** Das Universum liegt dort; ein lokaler Agent könnte docker ohnehin selbst aufrufen, so bleibt nur der Zustand bei tinyops. Ein Lauf auf einem Agenten-Rechner bekommt «liegt nicht auf diesem Rechner» und den Hinweis auf `tinyops-ask`. Ob das später auch Agenten-Rechner dürfen, fragt `q-env-remote` (Tab Roadmap).
- Im Audit steht der Start als `universe.up` mit «agent», Nummer des Laufs und Grund. Die Werkzeug-Hinweise für Agenten (`prompts/agent-tools.md`) nennen `tinyops-env starten`.

### Feinschliff (aus der Nutzung)
- **Frage der Pipeline anklicken:** ein toter Klick auf eine Fragekarte in Prüfen → Roadmap (Bericht 2026-52). Ein Klick auf den Text einer Frage setzt jetzt den Cursor in ihr Antwortfeld; die Karte zeigt dafür den Textcursor.

### Intern
- Regeln in `unienv.py` (Fachbereich Universen): `parse_request` (nur «starten», Nummer 1–999, gültiger Name), `pick` (welches Universum), `step` (ein Schritt je Lauf: starten, warten, antworten; der Auftrag in `jobs` zählt vor dem Eintrag im Universum, weil «läuft» dort einen Moment früher steht) und `start_failed` (Start liess sich nicht auslösen: sicherer Fehlschlag, zählt nicht als Start). Ohne App, Dateien und docker mit Ersatzdaten geprüft.
- `area_universe.universe_request_tick` liest nur die Datei des Laufs, ruft `step` und das bestehende «Starten» (`_uni_compose`, neu mit `actor` und Angaben fürs Audit) und schreibt die Antwort; der Wächter ruft es alle 30 Sekunden auf, ohne Bitte tut es nichts. Der Stand je Lauf liegt in `kv` (`unienv.starten`), der fertiger Läufe wird vergessen. Keine Migration, keine neue Route, keine neuen App-Attribute.
- Dateien des Laufs: `<nr>.envreq` (Bitte, JSON, vom Skript als .tmp geschrieben und umbenannt), `<nr>.envres.<K>` (Antwort, erste Zeile ok|abgelehnt|fehler, von tinyops ebenso), `<nr>.envn` (letzte Nummer). `agent_scripts.read_run_file` und `write_run_reply`; die Namen sind für Dateien zum Start gesperrt. `agents.py` ist unverändert (999 Zeilen).
- Nach dem Codex-Review vom 27.12.: Die Regel «nur Agenten auf deinem Rechner» entscheidet `unienv.step` (der Adapter liest nur aus der Konfiguration, ob der Agent lokal ist); ein entfernter Lauf bekommt «abgelehnt». Start und ausstehende Bitte stehen dauerhaft in `kv`, bevor docker aufgerufen wird; schlägt das Speichern fehl, startet nichts, und dieselbe Bitte startet nie ein zweites Mal. Nur ein sicher nicht ausgelöster Start gibt die Reservierung zurück.
- Nach der zweiten Codex-Runde vom 27.12.: Lässt sich die Bitte im Skript nicht schreiben, setzt es die Nummer zurück; sonst hiess es danach immer «Bitte K ist noch offen», obwohl tinyops sie nie bekommen hat. Ein sehr langer Grund wird vor dem Escapen auf 300 Zeichen gekürzt, damit tinyops die Bitte immer lesen kann. Lässt sich ein Start nicht auslösen, steht das in `kv`, bevor die Antwort geschrieben wird.
- Nach der dritten Codex-Runde vom 27.12. (auf deinen Entscheid mit einer vierten Runde): Die Antwort auf einen nicht auslösbaren Start steht mit in `kv` (`unsent`) und geht bei jedem Tick raus, bis sie geschrieben ist. Endet tinyops dazwischen, kommt sie nach dem Neustart trotzdem an, ohne Start.
- Tests: `test_v5204` (Regeln, Dateien, Skript mit tinyops als Ersatz, Wächter in der App); `test_v5203.Helper` prüft `starten` nicht mehr als falsche Eingabe, dafür `stoppen`.

### Grenzen
- **Sechster Teil von `e-coordinator`.** Noch nicht dabei: die Rolle Koordinator (`/coordinator`), die den ersten Lauf, Branch, Worktrees und Universum von selbst anlegt, und Universum anlegen und wegräumen aus dem Lauf. Das Stück bleibt offen.
- Stoppen und Entfernen gehen weiter nur über dich: sie fahren mit `docker compose down -v` und löschen die Daten der Umsysteme. Was `tinyops-env` zeigt, ist weiter der Stand beim Start des Laufs; nach einem Start sagt die Antwort, dass die Umsysteme laufen.

## [2026.52.3]

**Endspurt A, fünfter Teil** (Stück `e-coordinator`, E27), gebaut von der Pipeline im zusätzlichen Feature-Lauf vom 23.12. Im Endspurt baut jeder Feature-Lauf nach den Korrekturen das oberste offene Stück `e-…`; das ist weiter `e-coordinator`. Es gab keine offene Korrektur und keinen offenen PR. Dieser Teil bringt **`tinyops-env` im Lauf**, das Werkzeug, mit dem ein Agent (später der Koordinator) das Universum seiner Aufgabe sieht. Bisher wusste ein Agent nicht, ob und wo es ein Universum gibt, welche Ports es hat und ob die Umsysteme laufen; Integrationstests gegen das Universum musste er raten oder du sie ihm in den Auftrag schreiben.

### Neu
- **`tinyops-env`** zeigt im Lauf das Universum der Aufgabe: Name und Titel, Umsysteme (läuft, gestoppt, startet, stoppt, Fehler, keine), Ordner, `source …/universe.env` für Ports und Adressen im Terminal, Repos mit ihrer Quelle (Lauf, Checkout, Branch), Ports und ob es nach dem Entwickeln nachgezogen ist. Es ist der Stand beim Start des Laufs; gibt es mehrere Universen zur Aufgabe, stehen die neuesten drei da.
- **`tinyops-env logs [DIENST]`** zeigt die letzten 200 Zeilen der Umsysteme (`-n 500` für mehr, höchstens 2000; `-u NAME` bei mehreren Universen). Das geht nur auf dem Rechner, auf dem das Universum liegt; ein Lauf auf einem Agenten-Rechner bekommt «liegt nicht auf diesem Rechner» und den Hinweis auf tinyops.
- Die Werkzeug-Hinweise für Agenten (`prompts/agent-tools.md`) nennen `tinyops-env`; starten, stoppen und entfernen macht weiter tinyops, ein Agent fragt dafür mit `tinyops-ask`.

### Intern
- Regeln und Text in `unienv.py` (Fachbereich Universen): welche Universen zur Aufgabe gehören (`of_task`, Schlüssel = Ticket des Laufs), Zustand der Umsysteme (`state`), der Text (`text`, Freitext ohne Steuerzeichen, nie eine Zeile für das Skript), Namen für Dienste und Universen und die Grenzen für `-n`, die ins Skript eingesetzt werden. Ohne App mit Ersatzdaten geprüft.
- **Port «Dateien zum Lauf»** (`agents.Service.run_files`): Beim Start fragt der Dienst die App nach `{Name: Text}` und legt jede Datei als `<nr>.<Name>` in den Ordner des Laufs, lokal direkt, auf einem Agenten-Rechner als Heredoc im Startskript (`agent_scripts.run_files`, `run_files_script`, `write_run_files`). Nur eigene Namen, nie Dateien des Laufs (Befehl, Prompt, Exit); ein Fehler hält keinen Start auf. Die App verdrahtet ihn mit `universe_run_files` (`area_universe`, holt nur die Daten). Keine neuen App-Attribute, keine Mixins, keine neue Route, keine Migration. `agents.py` bleibt unter 1'000 Zeilen (zwei Importzeilen zusammengelegt).
- Das Skript ruft nur `docker compose -p tinyops-<name> -f <Ordner>/compose.yaml logs --no-color --tail N [DIENST …]` auf, mit den Rechten des Agenten; Namen und Zeilenzahl sind vorher geprüft, sonst ruft es docker nie auf.

### Grenzen
- **Fünfter Teil von `e-coordinator`.** Noch nicht dabei: die Rolle Koordinator (`/coordinator`), die den ersten Lauf, Branch, Worktrees und Universum von selbst anlegt, und Universum anlegen, starten und wegräumen aus dem Lauf. Das braucht einen Rückkanal während des Laufs (wie bei `tinyops-ask`) im Abfragen der Läufe; `agents.py` steht dafür an der Grenze von 1'000 Zeilen und muss vorher geteilt werden. Das Stück bleibt offen.
- `tinyops-env` liest nur; es startet, stoppt und entfernt nichts und gibt dem Agenten keine Zugangsdaten. Was es zeigt, ist der Stand beim Start des Laufs.
- Kein Feinschliff aus der Nutzung: Der Lauf konnte den Wochenbericht nicht lesen (siehe PR).

## [2026.52.2]

Refactoring der Woche: **Slot 3 · Universumserstellung aufteilen** (Wartungsroadmap). Gebaut von der Pipeline im Dienstagslauf; das Stück ist das oberste offene der Lane «refactoring» in `docs/roadmap.json`, es gab keinen offenen PR dieser Lane. Für dich ändert sich nichts: «Universum anlegen» und «Bearbeiten» legen dieselben Worktrees und Dateien an, mit denselben Ports, Warnungen und Meldungen.

### Intern
- **Anlegen und Bearbeiten in Schritten** (neues Modul `unibuild.py`, Fachbereich Universen): Auswahl prüfen, Quellen je Repo, Ordner vorbereiten, Dateiplan, Schreiben, Registrieren, Melden stehen als eigene Funktionen in dieser Reihenfolge in `unibuild.build`. Git, Store, IntelliJ und Audit kommen als Adapter (`unibuild.Ports`) aus `area_universe.py`, das nur noch Demo, Adapter und das Zurücknehmen übernimmt. Warum: bisher lag alles in einer Methode von 120 Zeilen mitten in der App; jetzt lässt sich jeder Schritt mit Ersatzadaptern ohne App, Git oder IntelliJ prüfen.
- **Welche Schritte fertig waren:** `unibuild.Progress` hält die abgeschlossenen Schritte und was zurückzunehmen ist. Schlägt ein Schritt fehl, nimmt tinyops wie seit 2026.50.2 zurück, was dieser Versuch angelegt hat, und schreibt zusätzlich ins Log, bei welchem Schritt es abbrach.
- **Vertrag festgehalten** (`tests/test_unibuild.py`, `Contract` vor dem Umbau gegen den alten Code geschrieben): alte Eingabeform (Variante und Quelle MR oder Lauf) und neue (Auswahl je Repo), Beschriftungen der Quellen, Portblock je Slot, Warnungen, geschriebene Dateien, gespeicherter Datensatz, Audit, Zurücknehmen des neuen Worktrees, Bearbeiten im selben Ordner und Slot. `Steps` prüft Reihenfolge der Nebenwirkungen und Fehlerfälle ohne App.

### Grenzen
- Kein Verhalten geändert. Name und Slot werden weiter nicht atomar reserviert; das ist die eigene Fix-Entscheidung AUD-03.
- Compose, IntelliJ öffnen und Entfernen bleiben in `area_universe.py`; der Umzug in einen eigenen Dienst ist Slot 8.

## [2026.52.1]

**Endspurt A, vierter Teil** (Stück `e-coordinator`, E27), gebaut von der Pipeline im zusätzlichen Feature-Lauf vom 21.12. Im Endspurt baut jeder Feature-Lauf nach den Korrekturen das oberste offene Stück `e-…`; das ist weiter `e-coordinator`. Es gab keine offene Korrektur und keinen offenen PR. Dieser Teil bringt **Agent-Branch anlegen über `tinyops-branch`**, das Werkzeug, mit dem der Koordinator später Branches anlegt. Bisher konnte ein Agent einen weiteren Branch nur mit git selbst anlegen; die Branch-Karte kannte ihn nicht und meldete «falscher Branch», sobald der Lauf darauf wechselte.

### Neu
- **`tinyops-branch anlegen NAME "Grund"`** legt im Lauf einen Branch `agent/NAME` beim aktuellen Commit an (`agent/` kommt davor, wenn es fehlt). Der Agent bleibt, wo er war. Mit **`--wechseln`** steht er danach auf dem neuen Branch, offene Änderungen wandern mit; das geht nur von seinem Agent-Branch aus, nie von deinem Feature-Branch oder `main`.
- **Auf der Branch-Karte** steht der neue Branch beim Lauf: «im Lauf angelegt bei `ab12cd34` von `agent/T-1-5`», mit «beim Anlegen darauf gewechselt», wenn gewechselt (welcher Branch heute ausgecheckt ist, zeigt der Worktree darunter); der Grund steht im Tooltip. Ein Worktree auf einem so gewechselten Branch gilt nicht mehr als «falscher Branch». Schlägt der Agent danach diesen Branch zum Übernehmen vor, steht dort «(im Lauf angelegt)».
- Die Werkzeug-Hinweise für Agenten (`prompts/agent-tools.md`) sagen: einen weiteren Branch nur mit `tinyops-branch anlegen`, nicht mit git selbst; keine Branches löschen.

### Intern
- Regeln in `branchmap.py` (Fachbereich Agentenläufe und Worktrees): `agent_branch_ok` (nur `agent/…`, Name ohne `..`, `//`, `.lock`, Punkt am Anfang eines Teils), `parse_created` (je Branch der jüngste Eintrag, höchstens 20), `created_of` (aus dem Lauf, nochmals geprüft) und `collected` (was aus `<nr>.branch` in den Lauf geht). Die Karte (`build`, `warnings`, `proposal_of`) nutzt sie; alles ohne App mit Ersatzdaten geprüft. `agents.collect` reicht nur noch durch (Datei bei 998 Zeilen, keine neue Zeile).
- Das Skript erhebt die Fakten und prüft den Namen mit `git check-ref-format`; es legt mit `git branch --no-track` oder `git checkout -b` an, ohne `--force`, und überschreibt keinen bestehenden Branch. Die Zeile «angelegt» steht in derselben Datei wie der Vorschlag (`<nr>.branch`) und gilt dort nicht als Vorschlag. Der Bericht vom Agenten-Rechner liest die letzten 60 statt 20 Zeilen dieser Datei.
- Migration 8: neue Spalte `branches` in `agent_runs` (Text, leer bei bestehenden Läufen).
- Nach dem Codex-Review vom 21.12.: Die Regeln für Name und Wechsel stehen nur in `branchmap.py` (`AGENT_BRANCH_ERE`, `AGENT_BRANCH_BAD`, `SWITCH_FROM`) und werden ins Skript eingesetzt; ein Test prüft, dass Skript und Fachregel für dieselben Namen gleich entscheiden (vorher galt `agent/-x` nur beim Einsammeln). Lässt sich der Eintrag in `<nr>.branch` nicht schreiben, meldet das Skript «angelegt, aber nicht bei tinyops eingetragen» mit Exit 4 statt Erfolg. Die Karte sagt «beim Anlegen darauf gewechselt» statt «Lauf steht darauf», weil ein späterer Wechsel das sonst falsch macht.
- Nach der zweiten Codex-Runde vom 21.12.: Meldet git beim Anlegen einen Fehler (z. B. ein `post-checkout`-Hook), prüft das Skript, was tatsächlich da ist: ohne Branch ein sicherer Fehlschlag (Exit 1, «es ist nichts angelegt»), mit Branch ein Eintrag, wie es steht (ausgecheckt oder nicht), und Exit 4. Der Herkunftsbranch (`from`) darf jeder Name sein, den git angenommen hat (z. B. mit `+`); nur Steuerzeichen bleiben draussen.

### Grenzen
- **Vierter Teil von `e-coordinator`.** Noch nicht dabei: die Rolle Koordinator (`/coordinator`), die den ersten Lauf, Branch, Worktrees und Universum von selbst anlegt, und `tinyops-env`. Das Stück bleibt offen.
- `tinyops-branch anlegen` pusht nicht, löscht nichts und legt keine Feature-Branches an; einen Branch aus dem Ticket legst du weiter über «Branch anlegen» an (E33). Ein Branch, den ein Agent mit git selbst anlegt, steht weiter nicht auf der Karte.
- Kein Feinschliff aus der Nutzung: Der Lauf konnte den Wochenbericht nicht lesen (siehe PR).

## [2026.51.11]

**Endspurt A, dritter Teil** (Stück `e-coordinator`, E27), gebaut von der Pipeline im Feature-Lauf vom 20.12. Im Endspurt baut jeder Feature-Lauf nach den Korrekturen das oberste offene Stück `e-…`; das ist weiter `e-coordinator`. Dein Bericht 2026-51 war schon eingearbeitet, es gab keine Korrektur. Dieser Teil bringt deinen Wunsch vom 11.12.: **Das Universum der Aufgabe zieht nach jedem Entwickeln-Lauf nach.** Bisher zeigte ein Universum mit «Lauf» als Quelle den Stand von damals; nach jeder Runde Entwickeln musstest du es neu anlegen oder den Lauf von Hand auschecken.

### Neu
- **Universum zieht nach.** Kommt ein Repo im Universum aus einem Lauf, holt tinyops nach jedem fertigen Entwickeln-Lauf derselben Aufgabe im selben Repo dessen Stand in denselben Worktree, spätestens 30 Sekunden nach «fertig». IntelliJ und die Run-Configs zeigen so den neuesten Stand; Ordner, Ports und Umsysteme bleiben. Die Karte des Universums sagt je Repo «Lauf 12 `ab12cd34` nachgezogen 19:40».
- **Was es nicht anfasst:** Repos aus deinem Checkout, einem Branch oder einem MR; einen Worktree mit geänderten Dateien (dann steht dort «nicht nachgezogen: 2 geänderte Dateien», deine Änderungen bleiben); einen Ordner, der kein Worktree deines Checkouts ist, und deinen Checkout selbst. Es verschiebt keinen Branch und pusht nichts (nur `checkout --detach` auf den Commit des Laufs). Läuft gerade ein Entwickeln-Lauf in diesem Repo, wartet es, bis er fertig ist.
- Lässt sich der Branch nicht holen (Agenten-Rechner aus, SSH weg), steht der Grund am Universum; tinyops versucht es nach einer Stunde noch einmal, höchstens dreimal. Der nächste Lauf versucht es wieder.

### Feinschliff (aus der Nutzung)
- **Agentenname in den Rollen der Weiche:** 4 tote Klicks auf den Namen (Bericht 2026-51). Ein Klick öffnet jetzt seinen Lauf in dieser Rolle; hat er noch keinen, öffnet er den Auftrag wie «Starten».

### Intern
- Regeln in `unifollow.py` (Fachbereich Universen): welche Repos aus einem Lauf kommen (`run_repos`), was fällig ist (`due`), Versuche festhalten (`record`), Daten des Universums danach (`apply`), ohne App mit Ersatzdaten geprüft. `area_universe` liest nur ein, holt den Branch (`git fetch` nach `refs/tinyops/run-<Nr>`, wie «Auschecken» beim Lauf) und checkt aus; der Wächter ruft es alle 30 Sekunden auf und tut ohne fälligen Lauf nichts. Neuer Audit-Eintrag `universe.follow`.
- Ein Universum merkt sich, aus welchem Lauf ein Repo kommt (Feld `runs` in den Daten des Universums, auch nach «Bearbeiten»). Ältere Universen lesen die Nummer aus der Beschriftung «Lauf N». Keine Migration; der Stand der Versuche liegt in `kv` (Schlüssel `nachziehen`).
- Nach dem Codex-Review vom 20.12.: Nachgezogen wird nur in der Wurzel eines eigenen, zusätzlichen Worktrees deines Checkouts (`git worktree list`); ein Unterordner des Checkouts, auch über einen Symlink, bleibt unberührt. Eine ignorierte lokale Datei, die der Agent versioniert hat, wird nicht überschrieben (`--no-overwrite-ignore`); das Nachziehen bricht dann mit Grund ab.

### Grenzen
- **Dritter Teil von `e-coordinator`.** Noch nicht dabei: die Rolle Koordinator (`/coordinator`), die den ersten Lauf, Branch, Worktrees und Universum von selbst anlegt; `tinyops-env`; Agent-Branch anlegen über `tinyops-branch`. Das Stück bleibt offen.
- Nachgezogen wird nur ein Repo, das du im Dialog mit «Lauf» geladen hast. Ein Universum, das noch keinen Lauf zeigt, legt es nicht an; das macht später der Koordinator.
- Umsysteme startet es nicht neu; Anwendungen aus IntelliJ startest du nach dem Nachziehen selbst neu.

## [2026.51.10]

Direkt beauftragt, deine Rückmeldung vom 19.12.: «Mein 4K-Screen ist 43 Zoll, mit 100 % perfekt», also wie vier Full-HD-Bildschirme, zwei neben- und zwei übereinander. 2026.51.8 ging bei 4K noch von einer kleinen Schrift aus; dein Fall ist 3840 Pixel bei normaler Schrift.

### Geändert
- **Weiche bei 4K (ab 3200 Pixeln) in zwei Spalten.** Kopf, Phasenleiste und die Entscheidung stehen über die ganze Breite. Darunter links die Aufstellung (Ticket und Branch, Testumgebung, Rollen), rechts Ablauf, Branch-Karte und Kriterien. Ein Gespräch steht wie bei 2300 Pixeln als dritte Spalte daneben, über die volle Höhe. Vorher endete die Mitte bei 1100 Pixeln, rund zwei Drittel des Bildschirms blieben leer.
- Die Hinweise zu 4K in README und Entscheid E34 gehen jetzt von 100 % Skalierung aus (43 Zoll); Windows-Skalierung oder Browser-Zoom braucht es dafür nicht.

### Intern
- `static/css/screens.css`: Raster für `.wcol` ab 3200 Pixeln. Browser-Test `test_ui.Screens4K`.
- Nach dem Codex-Review vom 19.12.: Nur die Aufstellung (eigene Klasse `wauf`) kommt nach links; «Aufräumen» bei fertigen Aufgaben und der Review-Abschnitt von Review-Aufgaben bleiben über die ganze Breite.

## [2026.51.9]

**Endspurt A, zweiter Teil** (Stück `e-coordinator`, E27), gebaut von der Pipeline im zusätzlichen Feature-Lauf vom 19.12. Im Endspurt baut jeder Feature-Lauf nach den Korrekturen das oberste offene Stück `e-…`; das ist weiter `e-coordinator`. Dieser Teil bringt das Werkzeug **`tinyops-branch`** in jeden Lauf: Der Agent sieht selbst, auf welchem Branch er steht und was gepusht ist, und schlägt dir das Übernehmen seines Branches vor, statt es im Bericht zu verstecken. Das ist das Werkzeug, mit dem der Koordinator später Branches in Ordnung hält.

### Neu
- **`tinyops-branch` im Lauf.** Ohne Argument zeigt es den Ort, den Arbeitsordner, Branch und Commit, den Ausgangsstand mit der Zahl der Commits darüber, ob der Commit auf einem Remote liegt, offene Änderungen, die Worktrees dieses Repos und die Agent-Branches am Ort. Nur lesend.
- **Übernehmen vorschlagen.** `tinyops-branch übernehmen "Grund"` hält fest, dass der Agent seinen Branch für fertig hält: Branch, Commit, Zahl der Commits, offene Änderungen und Grund. tinyops sammelt den Vorschlag mit dem Bericht ein (hier und auf den Agenten-Rechnern) und zeigt ihn auf der **Branch-Karte** am Agent-Branch: «Übernehmen vorgeschlagen» mit Commit und Grund, bei einem anderen Branch als dem des Laufs mit dessen Namen. Übernehmbar ist nur ein Agent-Branch (`agent/…`) ohne offene Änderungen mit mindestens einem Commit über dem Ausgangsstand; sonst steht dort «nicht übernehmbar» mit dem Grund (z. B. «2 geänderte Dateien, nicht committet»). Der jüngste Vorschlag gilt; nach «Übernehmen» beim Lauf steht dort wieder nur «übernommen».
- Die Werkzeug-Hinweise für Agenten (`prompts/agent-tools.md`) nennen `tinyops-branch`.

### Intern
- Regeln für den Vorschlag in `branchmap.py` (Fachbereich Agentenläufe und Worktrees): `parse_proposal` (jüngster gültiger Eintrag: Agent-Branch ohne `..`, Commit als Hex, Grund) und `proposal_of` (offen nur, solange nicht übernommen), ohne App geprüft. Das Skript ist reines POSIX-sh wie die anderen Hilfsbefehle und wird gegen ein echtes git-Repository getestet.
- Nach dem Codex-Review vom 19.12.: Ob ein Vorschlag übernehmbar ist, entscheidet nur `branchmap.problems`; das Skript erhebt die Fakten (Branch, Commit, Commits über dem Ausgangsstand, offene Änderungen) und gibt sie weiter. Ein langer Grund wird vor dem Escaping gekürzt (ein Anführungszeichen an der Grenze zerbrach sonst die Zeile). Zahlen wie `1e999` in `<nr>.branch` gelten als ungültig, statt das Einsammeln abzubrechen. Die Abschnitte des Berichts von einem Agenten-Rechner beginnen jetzt immer auf einer eigenen Zeile und zählen nur als ganze Zeile; ein Grund mit «@@SESSION» zerlegt den Bericht nicht mehr.
- Migration 7: neue Spalte `adopt` in `agent_runs` (Text, leer bei bestehenden Läufen). Der Lauf-Ordner räumt `<nr>.branch` beim Start weg.
- Der Bericht von einem Agenten-Rechner bekommt den Abschnitt `@@BRANCH`. Das Zerlegen der Ausgabe steht jetzt in `agent_scripts.parse_report` statt in `agents.collect` (dort war die Grenze von 1'000 Zeilen erreicht).

### Grenzen
- **Zweiter Teil von `e-coordinator`.** Noch nicht dabei: die Rolle Koordinator (`/coordinator`), die den ersten Lauf, Branch, Worktrees und Universum anlegt; `tinyops-env`; Agent-Branch anlegen über `tinyops-branch` (kommt mit der Rolle, damit Branch-Karte und Übernehmen den Branch des Laufs nicht verlieren); das Universum, das nach jedem Entwickeln-Lauf nachzieht. Das Stück bleibt offen.
- `tinyops-branch` sieht nur den eigenen Ort. Die ganze Karte über alle Rechner steht weiter in der Weiche.
- Es legt keinen Branch an, merged nichts und pusht nichts. Übernehmen machst du wie bisher beim Lauf, nur lokal.
- Kein Feinschliff aus der Nutzung: Der Lauf konnte den Wochenbericht nicht lesen (siehe PR).

## [2026.51.8]

Direkt beauftragt, dein Wunsch vom 19.12.: die Oberfläche für deine drei Bildschirme optimieren (Full HD, 2300×1440, 4K), dazu das Handy. Gemessen habe ich in der Demo jede Ansicht bei 1920×1080, 2300×1440 und 4K, einmal mit 100 % Skalierung (3840×2160) und einmal mit 150 % (2560×1440, die übliche Einstellung unter Windows), dazu ein iPhone.

### Behoben
- **Handy: die Weiche scrollte seitlich.** Die Mitte stand seit 2026.51.2 fest in der zweiten Spalte, auch auf dem Handy; die Seite war 511 statt 390 Pixel breit. Jetzt ist die Weiche auf dem Handy einspaltig, auch mit offenen «Details».

### Geändert
- **4K:** Mit der Windows-Skalierung 150 % (bei 4K voreingestellt) meldet der Browser 2560 Pixel; dafür gilt das breite Layout unten. Bei 100 % Skalierung (3840 Pixel) nutzen die Ansichten jetzt auch diese Breite: Fokus bis 3200, Prüfen, Zeit und Workspaces bis 2400 Pixel; vorher nutzte Fokus dort 44 % der Breite. Die Schrift vergrössert tinyops nicht selbst; dafür Windows-Skalierung oder Browser-Zoom 150 % (Chrome merkt sich den Zoom je Seite).
- **Breite Bildschirme nutzen die Breite.** Ab 2200 Pixeln (2300×1440, 4K) ist Fokus bis 2480 Pixel breit statt 1760, mit breiteren Seitenspalten (340 und 380 Pixel); Einstellungen bis 1240 statt 1060. Prüfen, Zeit und Workspaces sind ab 1800 Pixeln bis 1520 breit (bei Full HD vorher 59 % der Breite, jetzt 77 %), ab 2200 bis 1760.
- **Weiche ab 2000 Pixeln:** Das Gespräch steht rechts neben der Aufgabe statt unter allem, über die ganze Höhe und beim Scrollen im Blick. Vorher endete die Mitte bei 1100 Pixeln, rechts blieb ein Drittel leer. Bei Full HD und kleiner bleibt es wie bisher unten.

### Intern
- Neue Stile in `static/css/screens.css`, als letzte Stildatei geladen. Die Mitte der Weiche hat eine eigene linke Spalte (`.wcol`), damit das Gespräch daneben stehen kann.
- Browser-Tests `test_ui.Screens` (vier Bildschirmgrössen, alle Hauptansichten: kein seitlicher Scrollbalken, genutzte Breite, Höhen aus `100vh` passen auf den Bildschirm, Gespräch daneben) und `test_ui.ScreensPhone`. Ohne die neuen Stile schlagen sie fehl.
- Nach dem Codex-Review vom 19.12.: Eine automatische 1,5-fache Vergrösserung bei 4K mit 100 % (CSS `zoom`) ist wieder draussen. Sie vergrösserte auch alle Höhen aus `100vh`, sodass Listen und Panels unter den Bildschirm ragten.
- Entscheid: Zielbildschirme sind Full HD, 2300×1440, 4K und das Handy (`docs/DECISIONS.md`).

### Grenzen
- Bei 4K mit 100 % Skalierung bleibt die Schrift klein; lesbar wird es mit Windows-Skalierung oder Browser-Zoom 150 %.
- Board und Listen nutzten die Breite schon; sie sind unverändert.

## [2026.51.7]

**Endspurt A, erster Teil** (Stück `e-coordinator`, E27), gebaut von der Pipeline im Feature-Lauf vom 18.12., gemergt am 19.12. als 2026.51.7 (nach drei Codex-Runden ohne sauberes Ergebnis hat er weitere Runden freigegeben) Im Endspurt baut jeder Feature-Lauf nach den Korrekturen das oberste offene Stück `e-…`; davor lief die Korrektur 2026.51.5. Dein Wunsch vom 18.12. war: «Überblick über die Worktrees verloren». Dieser Teil liefert die **Branch-Karte** je Aufgabe und das **Aufräumen beim Abschluss von selbst**. Koordinator-Agent, `tinyops-env`/`tinyops-branch` und das Nachziehen des Universums folgen (siehe Grenzen).

### Neu
- **Branch-Karte je Aufgabe.** In der Weiche unter «Branch-Karte» steht je Repo der Feature-Branch, der MR, die Agent-Branches (mit Lauf, Stand, «übernommen») und jeder Worktree mit Ort (dieser Rechner oder Agenten-Rechner), Branch und ob er gepusht ist. Dazu die Universen der Aufgabe. tinyops prüft das gegen git, an jedem Ort. Was nicht stimmt, steht als Warnung am Worktree: falscher oder kein Branch, Ordner fehlt, Commit auf keinem Branch, nicht gepusht, geändert und liegen gelassen, seit Tagen unberührt. Gelesen wird erst beim Aufklappen (SSH zu den Agenten-Rechnern), danach eine Minute gemerkt; «Neu prüfen» liest frisch.
- **Aufräumen beim Abschluss von selbst** (E27, ersetzt «auf deinen Klick» vom 09.12.). Steht eine Aufgabe auf «Fertig», entfernt tinyops ihre Worktrees hier und auf den Agenten-Rechnern einmal von selbst. Es entfernt nur saubere Worktrees, deren Commit auf einem Branch liegt; geprüft wird am Ort noch einmal, ohne `--force`. Geänderte bleiben mit Grund, Branches bleiben, laufende Agenten fasst es nicht an. Ist ein Ort nicht erreichbar, versucht es tinyops nach einer Stunde noch einmal (höchstens dreimal). Was passiert ist, steht auf der Branch-Karte und im Verlauf (`worktree.auto`). Öffnest du die Aufgabe wieder, gilt beim nächsten Abschluss alles neu.

### Feinschliff (aus der Nutzung)
- **Aufgabe links in der Weiche:** Die Zeilen wurden 11-mal lange angesehen und nicht geklickt (Median 1,9 s). Sie zeigen jetzt beim Darüberfahren Schlüssel und Titel und sagen, dass ein Klick die Aufgabe in der Mitte öffnet und ob du dran bist.
- **«nicht laden» im Universum-Dialog:** 3 Wutklicks, die Zeile wechselt ohne Rückmeldung. Jetzt bestätigt eine kurze Meldung, dass das Modul nicht geladen wird und Maven das Release nimmt.

### Intern
- `branchmap.py` (Fachbereich Agentenläufe und Worktrees): Karte (`build`, `warnings`) und Regeln fürs Aufräumen (`cleanup_due`, `reopened`, `record`) ohne App, mit Ersatzdaten geprüft. `area_workspaces` liest nur ein (Worktree-Scan), entfernt über den bestehenden Weg `worktrees_clean` und speichert den Stand in `kv` (Schlüssel `aufraeumen`, keine Migration).
- Der Worktree-Scan (`wtclean`) meldet zusätzlich, ob der Commit auf einem Remote liegt. Ältere Ausgaben ohne das Feld bleiben lesbar.
- Neue Route `GET /api/branchmap?task=…` (lesend). Der Wächter ruft das Aufräumen alle 10 Minuten auf; ohne fertige Aufgabe liest er nichts ein.
- Nach dem Codex-Review vom 18.12.: Ein Worktree, in dem eine Fortsetzung arbeitet oder gleich startet (sie nutzt den Ordner ihres Vorgängers), gilt als belegt und wird nicht entfernt, auch nicht beim Aufräumen von Hand. Bricht SSH beim Entfernen ab, zählt das als fehlgeschlagener Versuch (nächster in einer Stunde) statt den Wächter alle 10 Minuten neu starten zu lassen. Ein Agenten-Worktree ohne ausgecheckten Branch (detached HEAD) zeigt jetzt eine Warnung.
- Ebenfalls nach dem Review: Das Skript am Ort meldet je Pfad «entfernt», «bleibt» (mit Grund, z. B. geändert) oder «fehlgeschlagen». Fehlgeschlagen, ohne Antwort vom Ort oder beim Einlesen abgebrochen heisst beim Aufräumen von selbst: nicht erledigt, nächster Versuch in einer Stunde. Nur «bleibt mit Grund» gilt als erledigt. Bricht das Einlesen an einem Ort mittendrin ab oder lässt sich die Worktree-Liste eines Repos nicht lesen, steht das als Fehler am Ort («Einlesen unvollständig»), und der Versuch gilt nicht als erledigt.
- Nach den Review-Runden vom 19.12.: Entfernen (von selbst und von Hand) läuft unter derselben Sperre wie der Start eines Laufs und liest die laufenden Läufe direkt davor neu. Eine Fortsetzung, die seit dem Einlesen gestartet ist, verliert ihren Ordner also nicht. Ein vorhandenes, aber nicht lesbares Repo und jede Prüfung, die am Ort selbst scheitert (Status, Commit, Branches, beim Einlesen wie beim Entfernen), zählen als Fehler, ebenso ein Eintrag, den `git worktree prune` stehen lässt (gesperrt). Viele Worktrees an einem Ort werden in Paketen zu 500 entfernt, und der Scan endet mit einer Abschlusszeile: Kommt seine Ausgabe gekürzt an (SSH begrenzt sie), gilt das Einlesen als unvollständig; nur echte Gründe wie «geändert» lassen einen Worktree mit «bleibt» stehen. Ist ein Worktree beim Aufräumen von einem laufenden Lauf belegt, bleibt der Versuch offen, und tinyops versucht es nach einer Stunde noch einmal.

### Grenzen
- **Erster Teil von `e-coordinator`.** Noch nicht dabei: die Rolle Koordinator (`/coordinator`), die ersten Lauf, Branch, Worktrees und Universum anlegt; die Werkzeuge `tinyops-env` und `tinyops-branch` im Lauf; das Universum, das nach jedem Entwickeln-Lauf nachzieht. Das Stück bleibt offen.
- Universen räumt der automatische Weg nicht auf, weil dabei die Daten der Umsysteme verloren gehen. Sie stehen auf der Karte; «Aufräumen» bei einer fertigen Aufgabe nimmt sie wie bisher auf deinen Klick mit.
- «Fertig» heisst: die Aufgabe steht in tinyops auf «Fertig». Kennt tinyops eine Aufgabe nicht mehr (z. B. nach einem fehlgeschlagenen Abgleich), räumt es nicht von selbst auf.
- «nicht gepusht» heisst: der Commit liegt auf keinem Remote-Branch, den git am Ort kennt. Ohne `git fetch` am Ort kann das veraltet sein.

## [2026.51.6]

Klein (Stück `f-sidebar`), gebaut von der Pipeline im zusätzlichen Endspurt-Lauf vom 18.12. abends. Eigentlich war `e-coordinator` dran. Dessen erster Teil liegt aber blockiert in PR #13 (drei Review-Runden ohne sauberes Ergebnis, wartet auf dich), und alle weiteren `e-…`-Stücke bauen darauf auf. Darum kommt das oberste Stück, das nicht davon abhängt: dein Wunsch vom 07.12. zur Seitenleiste. Dazu ist der Wochenbericht 2026-51 eingearbeitet.

### Behoben
- **Seitenleisten im Fokus brechen um statt Scrollbalken zu zeigen.** Rechts war die Leiste breiter als ihre Spalte: Lange Branch-Namen und die Hinweise bei den Werkzeugen schoben sie um bis zu 48 Pixel hinaus, rechts wurde abgeschnitten. Links wurden Aufgabentitel trotz Platz auf einer Zeile abgeschnitten, und im Helpdesk-Block blieben vom Titel nur ein paar Buchstaben («Druc…»). Jetzt bleibt alles in seiner Spalte. Titel brechen auf bis zu zwei Zeilen um, im Helpdesk-Block steht der Titel unter Kennung und Stand.

### Geändert
- **Agenten oben.** Die Karte «Agenten» mit dem Stand und den Agenten zum Ziehen steht jetzt ganz oben in der rechten Leiste, vor den Werkzeugen. Vorher war sie die achte Karte und erst nach langem Scrollen zu sehen.

### Feinschliff (aus der Nutzung)
- **Version oben rechts:** 10 tote Klicks im Bericht 2026-51. Ein Klick zeigt jetzt, was in dieser Version neu ist (der Abschnitt aus dem Changelog).
- **Code in der Weiche:** 10 tote Klicks auf Code (Branch, Pfad, Kennung), dazu markierter Text. Ein Klick kopiert ihn jetzt, wie schon im Detail-Panel; der Mauszeiger zeigt das an.

### Intern
- Neue Stile in `static/css/rail.css` (Grid-Elemente mit `min-width: 0`, Umbruch langer Wörter). Die Agenten-Karte rendert in `#fRailAgents`.
- Browser-Test `test_ui.Sidebar` misst bei 1600 und 1300 Pixeln, dass keine Leiste und kein Titel überläuft und die Agenten oben stehen; ohne die neuen Stile schlägt er fehl.
- Nach dem Codex-Review vom 19.12.: Zwischen 961 und 1360 Pixeln bleibt die rechte Leiste ein mehrspaltiges Raster unter der Mitte, wie bisher. Gekürzt angezeigte Branch-Namen und der Stand (SHA) eines Reviews in der Weiche kopieren den vollen Wert.
- **Bericht 2026-51 eingearbeitet** (eigener Commit auf `main`): Deine Antworten vom 18.12. sind als E32 (tinyops baut Images selbst, für Kubernetes als Artefakt, kein Push in eine Registry) und E33 (ein neu angelegter Branch darf beim Anlegen gepusht werden, mit Haken im Dialog) festgehalten. `f-k8s` und `f-branch-push` sind damit entsperrt. Dein Wunsch vom 14.12. (Entwickeln und Review spielen sich selbst hin und her) steht bei `e-flow`.

### Grenzen
- Die Leiste rechts scrollt weiter mit der Seite. Ein fester Platz, der beim Scrollen stehen bleibt, hätte bei vielen Karten den Rest verdeckt. Darum steht «Agenten» jetzt oben.
- PR #13 (Branch-Karte und Aufräumen beim Abschluss) nutzte bisher ebenfalls die Nummer 2026.51.6. Er kommt als 2026.51.7.

## [2026.51.5]

**Korrektur** (Stück `fix-review-range`), gebaut von der Pipeline im Feature-Lauf vom 18.12.: Deine Antwort vom 11.12. zu den Zeilen der Review-Befunde. Zeilenangaben waren teils falsch oder kamen nicht an die Zeile. Ursachen im Code: Ein Befund konnte nur eine Zeile der neuen Fassung nennen, also weder einen Bereich noch eine Zeile, die der MR entfernt. Der Auftrag sagte nicht, wie gezählt wird (in der Datei, nicht im Diff). Und ob ein Befund an der Zeile gelandet war, stand nur als Zahl in der Meldung.

### Behoben
- **Bereiche.** Ein Befund kann von–bis nennen (`tinyops-finding Datei 42-48 …`, im Bericht `pfad:42-48` oder «Zeilen 42–48»). In GitLab wird daraus ein Entwurf über mehrere Zeilen, wie wenn du im Diff einen Bereich markierst. Lehnt GitLab den Bereich ab, sitzt der Entwurf an der ersten Zeile, und der Bereich steht im Text.
- **Seite des Diffs.** Meint ein Befund eine Zeile, die der MR entfernt, nennt der Reviewer die alte Fassung (`alt:17`, im Bericht `pfad:alt:17`). Der Entwurf sitzt dann links im Diff an der entfernten Zeile, statt allgemein oder an einer falschen Zeile zu landen. Auch Befunde an einer gelöschten Datei landen so an der Zeile.
- **tinyops sagt, wenn die Zeile nicht passt.** Nach dem Anlegen steht bei jedem Befund, wo er gelandet ist: an der Zeile, als Bereich, alte Fassung oder allgemein mit Grund. Gründe sind etwa «nicht im Diff», «Zeile nach dem Dateiende», «neue Datei hat keine alte Fassung» oder «von GitLab abgelehnt». Die Angabe bleibt beim Lauf gespeichert.
- **Zählen in der Datei.** Beide Review-Vorlagen sagen jetzt, dass die Zeile in der Datei selbst gezählt wird (wie im Editor), nicht in `git diff`, nicht in `MR.diff` und nicht ab dem Anfang eines Hunks. Das ist eine wahrscheinliche Quelle falscher Zeilen bei Agenten, die nur den Diff lesen.

### Geändert
- «Bearbeiten» in der Befundliste hat neben «Zeile» ein Feld «bis» und die Wahl neu/alt. «Kopieren» gibt den Ort in derselben Form zurück (`pfad:42-48`, `pfad:alt:17`). tinyops liest diese Form wieder ein.

### Intern
- `review_findings.spec`/`loc`/`where`: ein Ort mit `line`, optional `end` und `side: old`. Befunde ohne diese Angaben sehen aus wie bisher, ohne Migration. `gitlab_review.old_map`, `anchor` und `line_code` sind die Gegenrichtung zu `line_map`, mit der Kennung der Diff-Zeile, die GitLab für `line_range` verlangt. Der Diff-Leser zählt jetzt auch Hunks mit `+0,0` (gelöschte Datei).
- `ReviewArea._rv_create` versucht nacheinander Bereich, erste Zeile und allgemein. Nur 400/422 führen zum nächsten Versuch, andere Fehler brechen weiter ab. Wo jeder Befund gelandet ist, steht unter `mr.placed` am Lauf.
- Nach dem Codex-Review vom 18.12.: In einem Bereich tragen nur hinzugefügte (`new`) und entfernte Zeilen (`old`) einen Typ; unveränderte Zeilen am Anfang oder Ende eines Bereichs gehen ohne Typ an GitLab, wie es der Vertrag für mehrzeilige Kommentare verlangt. Sonst zeigte GitLab das Ende eines Bereichs mit der alten Zeilennummer.

### Grenzen
- Ob die Zeile inhaltlich die richtige ist, prüft tinyops nicht. Es prüft nur, ob sie im Diff liegt. Eine Zeile ausserhalb der Hunks einer geänderten Datei gilt als unverändert und landet an der Zeile.
- Ein Bereich liegt ganz auf einer Seite, neu oder alt. Liegt sein Ende nicht im Diff, sitzt der Entwurf an der ersten Zeile, und der Bereich steht im Text.
- Agenten, die vor diesem Update gestartet wurden, kennen `42-48` und `alt:17` im Hilfsprogramm noch nicht.

## [2026.51.4]

Direkt beauftragt, dein Wunsch vom 16.12. abends: Review-Aufgaben in der Weiche mit eigenen Schritten statt der Ticket-Schritte, an den Ablauf gekoppelt, auch ohne geklontes Repository nur über die API und mit einem Klick zum Testen von Hand vorbereitet.

### Neu
- **Review ohne geklontes Repository.** tinyops holt über die GitLab-API (nur lesend) die Diffs des MR und jede geänderte Datei im Stand des MR. Das kommt als kleiner Ordner zum Agenten: `MR.diff`, `CHANGES.txt` und `files/…`. Der Agent braucht dafür kein Repository und keinen eigenen Worktree. Unter «Stand holen» wählst du «automatisch» (über die API, wenn das Repo beim Agenten fehlt oder er keinen eigenen Worktree hat), «Repo beim Agenten» oder «nur über die API». Agenten ohne eigenen Worktree waren für Reviews bisher gesperrt; jetzt prüfen sie über die API. Im Export-Modus (Cloud-Agent, freigegebene Pfade) gehen nur Dateien unter den freigegebenen Pfaden mit.
- **Testen mit einem Klick.** «Zum Testen vorbereiten» legt das Universum `mr-<nr>` aus dem MR an, mit der zuletzt benutzten Vorlage und nur dem Repo des MR geladen, und öffnet IntelliJ. Fehlt etwas, öffnet der Dialog mit allem vorbereitet. Der Reviewer beschreibt jetzt 1–5 Schritte zum Testen von Hand (`tinyops-manual`); du hakst sie in der Weiche ab.
- **Ablauf bei Reviews.** «Ablauf: bei jedem neuen Stand von selbst vorprüfen» startet die Vorprüfung, sobald ein Reviewer besetzt ist. Schiebt der Autor nach, prüft er den neuen Stand. Liegt der MR beim Autor (dein Review ist abgegeben, Entwurf), wartet der Ablauf. Danach bist du dran.

### Geändert
- **Eigene Schritte für Reviews.** Statt Planen → Branch → … → Fertig zeigt eine Review-Aufgabe: Ansehen → Vorprüfung → Befunde sichten → Von Hand testen (wenn der Reviewer Schritte vorschlägt) → Entscheiden → Beim Autor. Abgeleitet aus MR, Läufen und deinen Entwürfen; auch der Streifen links folgt diesen Schritten.
- **Oben steht, was jetzt zu tun ist,** je Schritt mit einem Knopf: Vorprüfung starten (oder Reviewer besetzen), Befunde sichten, Zum Testen vorbereiten, In GitLab entscheiden. Hat der Autor nachgeschoben, heisst es «Neuen Stand vorprüfen».
- **Aufstellung eines Reviews:** der MR mit Autor, Wartezeit, Pipeline und Stand; Vorprüfung mit Reviewer, Ziel, «Stand holen» und Ablauf; Von Hand testen mit Universum und Schritten.

### Intern
- `mrfiles.py` (Auswahl und Verpacken, ohne GitLab prüfbar), `gitlab_client.mr_changes`/`file_at` (nur GET, `/diffs` mit Rückfall auf `/changes`), `Http.get_raw`, Laufmodus `api` mit `api_prepare_script` (Exit 49; der Stand kommt über stdin, nicht im Skript) und Aufräumen wie beim Export. Eigene Vorlage `agent-mr-review-api` (unter Einstellungen bearbeitbar). Neue API-Aufrufe stehen in `apicalls`.
- `ablauf.decide_review`; ein angehaltener Ablauf wartet jetzt immer auf «Weiter», auch bei Reviews.
- Nach dem Codex-Review vom 18.12.: Im Export-Modus geht bei einer Umbenennung über die Grenze der freigegebenen Pfade nur die freigegebene Seite mit, ohne Diff und ohne den anderen Pfad. Diffs und Dateien kommen aus demselben Commit (Head vor und nach dem Abruf gelesen; bei einem Push dazwischen einmal neu). Ob ein Review wartet, entscheidet `ablauf.review_now`; ein MR, der nicht mehr in deinen Listen ist, hält den Ablauf nicht mehr an. Die Weiche merkt angelegte Entwürfe ohne Neuladen.

### Grenzen
- Ohne Repository kann der Reviewer nicht bauen und keine Tests laufen lassen. Er sieht nur die geänderten Dateien, keine anderen. Grosse MRs werden gekürzt (höchstens 80 Dateien, 400 kB je Datei, 3 MB zusammen); was fehlt, steht mit Grund in `CHANGES.txt`.
- Ob das Repo beim Agenten liegt, prüft tinyops beim Start über SSH (eine Minute gemerkt).
- «Zum Testen vorbereiten» nutzt die zuletzt benutzte Vorlage. Hast du noch nie ein Universum angelegt, öffnet der Dialog.

## [2026.51.3]

Direkt beauftragt, dein Wunsch vom 16.12.: «momentan sprechen sie nicht einfach miteinander, ein Workflow wäre nicht schlecht … die Resultate werden nicht wirklich übergeben». Nachgesehen: Review und Test bekamen den Bericht des Entwicklers, aber in der Weiche fehlten zwei Übergaben. Der Entwickler startete ohne den Plan, und die Befunde des Reviews gingen nicht zurück.

### Neu
- **Ablauf je Aufgabe.** Unter «Ablauf» in der Weiche einschalten. tinyops reicht dann jeden fertigen Lauf an die nächste besetzte Rolle weiter, mit dem, was sie braucht. Freigegebener Plan → Entwickeln (mit dem Plan). Entwickeln → Review (Bericht, Commits, Kriterien). Befunde → zurück in die Sitzung des Entwicklers, danach prüft derselbe Reviewer erneut. Keine Befunde → Test. Nicht bestätigte Kriterien → zurück ans Entwickeln, danach erneut testen. Ist alles bestätigt, nimmst du ab.
- **Du bleibst im Loop.** Ohne dich geht es nicht weiter bei der Plan-Freigabe, bei einer Rückfrage eines Agenten, wenn ein Lauf nicht «fertig» endet, nach höchstens zwei Runden zurück ans Entwickeln (einstellbar 0 bis 3) und bei der Abnahme. Hält der Ablauf an, steht der Grund da; «Weiter» geht weiter. Den ersten Lauf startest du wie bisher im Dialog. Projekt und Branch kommen danach aus den Läufen.
- **Kette der Läufe.** Unter «Ablauf» steht jeder Lauf der Aufgabe mit Ergebnis (freigegeben, 3 Befunde, alles bestätigt …) und zwischen den Läufen, was übergeben wurde. Dazu der nächste Schritt und ein kurzer Verlauf.

### Geändert
- **«Starten» beim Entwickler nimmt den freigegebenen Plan mit.** Ist der Plan noch nicht freigegeben, fragt die Weiche, ob ohne Plan entwickelt werden soll. «Plan freigeben» gibt es jetzt direkt in der Weiche.
- **Übergaben von Hand**, wenn der Ablauf aus ist: «Befunde an den Entwickler», «Nicht Bestätigtes an den Entwickler» und «Reviewer prüft erneut» stehen unter «Ablauf», sobald sie passen.

### Intern
- `ablauf.py` (Fachbereich Agentenläufe): Regeln (`decide`) und Ablauf (`tick`) ohne App. Starten, Zurückgeben und erneut Prüfen kommen als Funktionen herein. Gestartet wird mit denselben Bausteinen wie im Dialog (`prompt`, `assign`, `start`, `back`, `again`), also mit denselben Sperren. Der Stand liegt in `kv` (Schlüssel `ablauf`), keine Migration.
- Neue Route `GET`/`POST /api/ablauf`. Der Wächter (alle 30 s) und «Freigeben» stossen den Ablauf an. Eine Sperre verhindert, dass derselbe Schritt doppelt ausgelöst wird.

### Grenzen
- Als Befund zählt, was «hoch» oder «mittel» ist; nur kleine Befunde gehen nicht zurück.
- Mehrere Planer: weiter geht es mit dem Plan, den du freigibst. Ein Abgleich der Pläne untereinander fehlt noch.
- Der Ablauf startet keinen ersten Lauf und legt keinen Branch an.
- Ob ein Agent noch Tokens hat, sieht tinyops beim Weiterreichen nicht; arbeitet der Haupt-Agent, springt der Ersatz ein.

## [2026.51.2]

Direkt beauftragt, dein Wunsch vom 16.12. zur Weiche: «Details» in der Mitte, links höchstens drei Aufgaben, je Agent ein eigener Gesprächsreiter, und Agenten sprechen über tinyops miteinander.

### Neu
- **Agenten sprechen über tinyops miteinander.** Neues Werkzeug im Lauf: `tinyops-say planer|entwickler|reviewer|tester|alle "Nachricht"`. tinyops sammelt die Nachricht mit dem Bericht ein; in der Weiche steht sie im Reiter «Runde» mit dem Knopf «an … zustellen». Ein Klick führt den Empfänger (der Agent mit dem jüngsten Lauf in dieser Rolle) in seiner Sitzung weiter; im Text steht, von wem sie kommt. Arbeitet der Empfänger gerade, sagt tinyops das und stellt nichts zu. Jede Nachricht geht nur einmal.
- **Weitergeben und an alle.** Im Reiter eines Agenten gibt «Letzte Antwort weitergeben an …» seine letzte Antwort an eine andere Rolle; in der «Runde» geht deine Nachricht an alle Agenten der Aufgabe, die gerade nicht arbeiten.

### Geändert
- **Gespräch je Agent.** Statt eines gemischten Verlaufs hat jeder Agent einen eigenen Reiter mit seinen Nachrichten und einem Eingabefeld nur für ihn (die Auswahl «an …» fällt weg). Der Reiter «Runde» zeigt nur, was zwischen Agenten läuft, und deine Nachrichten an alle. Geöffnet wird der Reiter des Agenten, der dich etwas fragt, sonst die Runde, wenn etwas aufs Zustellen wartet, sonst der Agent, der gerade arbeitet.
- **«Details» in der Mitte.** In der Weiche öffnen die Details nicht mehr als Panel über der Seite: sie stehen in der Mitte, die Übersicht der Aufgabe rutscht schmal nach rechts. Ein Klick auf die Übersicht oder Escape schliesst die Details; wählst du links eine andere Aufgabe, wechseln sie mit. In schmalen Fenstern und in den anderen Ansichten bleibt das Panel wie bisher.
- **Links höchstens drei Aufgaben.** Zuerst die, bei denen du dran bist, dann die, an denen jemand arbeitet; was noch in «Planen» steht, rückt erst nach, wenn sonst weniger als drei da sind. Der Rest liegt eingeklappt unter «Weitere» (mit der Zahl der geplanten). Innerhalb einer Stufe bleibt die feste Reihenfolge.

### Intern
- `relay.py` (Fachbereich Agentenläufe): Regeln und Ablauf fürs Zustellen ohne App; das Weiterführen kommt als Funktion herein und ist mit Ersatzspeicher geprüft. `area_agents` reicht nur durch (Aktion `relay` unter `/api/agents/`, keine neue Route).
- Neue Spalte `says` an `agent_runs` über Migration 6; bestehende Läufe behalten alles, die Spalte ist leer.
- Die Gesprächsdaten der Weiche (`wChatData`) und die Auswahl der drei Aufgaben (`wSplit`) sind eigene Funktionen und in node mit Ersatzdaten geprüft.

### Grenzen
- Ein Agent sieht Nachrichten erst, wenn sein Lauf fertig ist und du zustellst; mitten in einen laufenden Lauf schreibt tinyops nichts. Er liest `tinyops-say`-Nachrichten anderer nicht selbst ab.
- Zugestellt wird nur auf deinen Klick. Ein automatisches Zustellen gibt es bewusst nicht (Mensch im Loop, keine Token-Kaskade zwischen Agenten).
- Agenten, die vor diesem Update gestartet wurden, kennen `tinyops-say` noch nicht.

## [2026.51.1]

Refactoring der Woche: **Slot 2 · Review-Prozessauftrag kapseln** (Wartungsroadmap). Gebaut von der Pipeline im Dienstagslauf; das Stück ist das oberste offene der Lane «refactoring» in `docs/roadmap.json`. Für dich ändert sich nichts: «Starten» und «Stoppen» der Review-Umgebung führen dieselben Befehle im selben Ordner aus, mit denselben Meldungen.

### Intern
- **Ein Auftrag je Befehl der Review-Umgebung:** Befehl, Arbeitsordner, zusätzliche Umgebung (`REVIEW_NAME`, `REVIEW_PORT`, `COMPOSE_PROJECT_NAME`) und Timeout (30 Minuten) stehen jetzt in `reviewproc.Job`; `reviewproc.run()` führt ihn mit `sh -c` aus und gibt Exit-Code und Ausgabe zurück. Warum: bisher lag der Prozessstart mitten in `IdeArea._env_worker`; Start, Stop, Exit-Code und Timeout lassen sich so mit einem Ersatzprozess ohne App prüfen. Was aus dem Ergebnis wird (Zustand, Log-Auszug, Audit), entscheidet weiter der Aufrufer.
- **Prozessvertrag festgehalten** (`tests/test_reviewproc.py`, vor dem Umbau gegen den alten Code geschrieben): Zustände nach Start und Stop, Exit-Code, Timeout, fehlendes `sh`, Startfehler, Arbeitsordner, leeres stdin, letzte 40 Zeilen höchstens 4000 Zeichen, geschwärzte Secrets, Audit, Demo-Betrieb. Die Secret-Filterung aus 2026.49.3 (AUD-02) bleibt Teil des Auftrags und ist eigens geprüft.

### Grenzen
- Kein Verhalten geändert. Ein laufender Befehl lässt sich weiter nicht abbrechen; «Stoppen» ist wie bisher ein eigener Befehl.
- Compose-Plan und erzeugte Datei (`_renv_vals`) und der Start von IntelliJ sind nicht Teil dieses Slots.

## [2026.50.4]

Feature der Woche aus deinem Bericht 2026-50: **Änderungen je Aufgabe, erster Teil** (`f-changes`; dein Wunsch vom 02. und 03.12.: «ich weiss nicht mehr, was geändert wurde und wieso», je Kriterium die Commits). Dazu klein dein Wunsch vom 11.12. zur Weiche und Feinschliff aus der Nutzung.

### Neu
- **Kriterien mit ihren Commits.** Im Lauf (Reiter «Kriterien») steht unter jedem Akzeptanzkriterium, welche Commits es umsetzen; ein Kriterium ohne Commit fällt mit «kein Commit» auf. Commits ohne Kriterium stehen gesammelt darunter. Erkannt wird die erste Zeile der Commit-Nachricht: `AK2: …`, `AK1-3: …`, `AK1, AK3: …` und `Refs: DLP-124 AK2`; `Vorbereitung:`, `Aufräumen:`, `Review:` und `Doku:` gelten als bewusst ohne Kriterium. Für deine eigenen Commits gilt dieselbe Form freiwillig.
- **In der Weiche** zeigt «Kriterien» dieselben Commits je Zeile, gesammelt aus allen Entwickeln-Läufen der Aufgabe (auch nach «Weiterführen» oder «Zurück ans Entwickeln»).
- **Hinweise im Freigabe-Kasten** und in der Weiche: Commit ohne Kriterium, Commit mit einem Kriterium, das es im Auftrag nicht gibt, Kriterium ohne Commit, Datei ohne Begründung im Bericht. Hinweise sperren nichts; sie zeigen, wo Bericht und Code nicht zusammenpassen.

### Geändert
- **Regel in den Vorlagen** (Entwickeln, Nachbessern, Weiterführen): ein Commit je Kriterium oder Teilschritt, die Nachricht beginnt mit dem Kriterium; was zu keinem gehört, mit «Vorbereitung:» oder «Aufräumen:». Im Bericht sagt jede Datei, ob sie nur verdrahtet (Integration, Konfiguration, Tests) oder welche Funktion sie ändert. Grund: Nur so lässt sich nach dem Lauf zeigen, wo genau ein Kriterium umgesetzt ist. Hast du eine Vorlage selbst angepasst, bleibt deine Fassung; die Regel steht dann nicht drin.
- **Weiche: fertige Aufgaben nur noch im Archiv** (dein Wunsch vom 11.12.: «fertige Tickets sollten nicht mehr angezeigt werden, oder nur im Archiv»). Sie stehen eingeklappt unter «Archiv» und lassen sich dort weiter öffnen, etwa zum Aufräumen.

### Feinschliff (aus der Nutzung)
- **Gespräch in der Weiche springt zum Neuesten:** In der Liste der Nachrichten wurde 21-mal fast ganz nach unten gescrollt; das Neueste steht unten. Jetzt steht es beim Wechsel der Aufgabe und bei neuen Nachrichten im Blick; scrollst du selbst, bleibt deine Position, bis etwas Neues kommt.
- **Prüfpunkt kopieren:** Unter Prüfen wurde der Text eines Punkts 10-mal markiert und 24-mal ins Leere geklickt. Die Kennung rechts (z. B. `r5004-02`) ist jetzt ein Knopf, der Kennung, Aufgabe und Erwartung kopiert. Der Klick auf den Text öffnet weiter die Notiz.

### Grenzen
- Erster Teil von `f-changes`: Das Bild der Branches aller Repos und der Kommentar ins Jira-Ticket zum Abschluss (E16, entschieden am 11.12.) kommen in einem nächsten Release.
- tinyops sieht die Commits, die ein Agenten-Lauf seit seinem Ausgangsstand gemacht hat (höchstens 30 je Lauf). Deine eigenen Commits auf dem Branch ohne Agenten-Lauf zeigt es noch nicht.
- Nur die erste Zeile der Nachricht zählt; «Refs:» in weiteren Zeilen erkennt tinyops nicht.

## [2026.50.3]

Korrektur, auf deinen Wunsch vom 08.12. («Agent-Sitzungen vermischen sich, … checke auch eindeutige IDs»).

### Behoben
- **Gespräche mit Agenten vermischen sich nicht mehr.** Kannte tinyops die Kennung der Sitzung eines Laufs nicht (Vibe oder Codex hatten sie nicht im Log genannt), setzte «Weiterführen» die *letzte* Sitzung des Agenten fort (`--continue`, `resume --last`). Die konnte einem anderen Lauf gehören, etwa einem Test zu einem anderen Ticket. Jetzt führt tinyops nur mit der eigenen Kennung des Laufs weiter; sonst startet ein neuer Lauf mit Zusammenfassung, und das Gespräch sagt, warum.
- **Goose-Sitzungen haben eindeutige Namen** (`tinyops-<Lauf>-<Zufall>`). Bisher hiess eine Sitzung nur `tinyops-<Lauf>`; nach einer neuen Datenbank oder mit einer zweiten Instanz auf demselben Agenten-Rechner traf ein neuer Lauf auf die alte Sitzung.

### Grenzen
- opencode kann eine Sitzung nur als «letzte» fortsetzen; mit opencode ist «Weiterführen» deshalb immer ein neuer Lauf mit Zusammenfassung. Dasselbe bei Vibe und Codex, wenn sie ihre Kennung nicht nennen.
- Läufe zweier Instanzen auf demselben Agenten-Rechner teilen sich weiter den Ordner `~/.tinyops/runs` mit Laufnummern; das trennt erst der zweite Bereich (E7).

## [2026.50.2]

Dringend, auf deine Wünsche vom 08. und 09.12.: das Design «Die Weiche» als **eigener Tab** (Fokus bleibt, wie er ist), erst alles parat machen und dann kontrolliert durchlaufen; dazu die **Universen neu**, weil das Anlegen nicht so war, wie es sein sollte («das Universum liess sich nicht öffnen, was eigentlich das Hauptziel ist»), reine Review-Jobs und das Aufräumen, wenn ein Ticket abgeschlossen ist.

### Neu
- **Tab «Weiche»** neben Fokus (ein Experiment):
  - **Links die Aufgaben in fester Reihenfolge:** einmal gesehen, behält eine Aufgabe ihren Platz; neue kommen unten dazu. Je Aufgabe ein Streifen mit den Stationen. Orange («du») heisst: du bist dran; Blau: ein Agent arbeitet; sonst bleibt es still. Ideen und Geplantes eingeklappt darunter. Oben ein Feld für einen Ticket-Key oder eine Idee.
  - **In der Mitte genau eine Entscheidung:** der nächste Schritt mit seinem Knopf, oder ausdrücklich «Nichts für dich», wenn CI, andere oder ein Agent dran sind.
  - **Darunter die Aufstellung, in dieser Reihenfolge:** 1. Ticket und Branches, mit allen Branches und Worktrees der Agenten (Ort, Phase, übernommen?) und «Branch in weiterem Repo»; 2. Testumgebung (Universum); 3. Rollen: **Planer (1 bis 3), Entwickler, Reviewer, Tester**, je Rolle bis zu zwei **Ersatz-Agenten**. «Starten» nimmt den ersten, der frei ist und Tokens hat, und sagt, wenn ein Ersatz einspringt; Review und Test nehmen den letzten fertigen Entwickeln-Lauf.
  - **Unten alle Agenten** mit Stand und **Token-Stand** (freier Anteil im knappsten Fenster, lokal «ohne Kontingent»). **Ziehen** auf eine Rolle besetzt sie; ohne Maus: Agent anklicken, dann die Rolle.
  - **Kriterien mit drei Haken:** was der Entwickler gemeldet hat (ein Test zeigt es grün), was der Tester im laufenden System bestätigt oder widerlegt hat, und dein Haken (✓ abnehmen, ✗ mit einem Satz; derselbe wie in der Prüfliste). Widerspricht der Tester, ist die Zeile orange; «Widerspruch zurück an …» schickt seine Gründe in die Sitzung des Entwicklers.
  - **Gespräch:** alle Läufe der Aufgabe in einem Verlauf, je Sprecher mit Rolle. Eine offene Rückfrage steht oben zum Beantworten; «an …» schickt eine Frage oder einen Auftrag in die Sitzung eines Agenten.
  - **Reine Review-Jobs** (MR eines Kollegen, Co-Review deines MR ohne Agenten-Lauf): der MR, optional ein Universum aus genau diesem Stand, der Reviewer mit Ersatz und einem Ziel; die Befunde legst du wie bisher als deine Entwürfe in GitLab an.
  - **Ticket abgeschlossen → aufräumen:** Steht eine Aufgabe auf «Fertig» (oder kennt tinyops das Ticket nicht mehr als offen), zeigt die Weiche, was davon übrig ist: Universen und die Worktrees der Agenten hier und auf den Agenten-Rechnern. Ein Klick räumt auf: Universen mit ihren Umsystemen, saubere Worktrees; Geändertes bleibt mit Grund, Branches bleiben. Unten links «Abgeschlossenes aufräumen» für alle Tickets.
- **Rollen je Aufgabe** werden in tinyops gespeichert (`/api/crew`), gelten also nach dem Neuladen und vom Handy aus. Im Verlauf: «Rollen besetzt».
- **Universum bearbeiten:** «Bearbeiten» an jedem Universum öffnet den Dialog mit deiner Auswahl von damals; weitere Repos dazunehmen, Branches oder Run-Configs ändern, «Universum aktualisieren». Gleicher Ordner, gleicher Port-Block.

### Geändert
- **Universum = Worktree deines Aggregators.** Ist dein Aggregator (das Universe-Projekt) ein eigenes Git-Repo, legt tinyops `.tinyops-wt/u-<name>` als Worktree davon an, mit allem, was darin liegt, und biegt nur um, was nötig ist: Module und Run-Configs zeigen auf die Worktrees der gewählten Repos, nicht gewählte Run-Configs fallen weg. `git status` bleibt sauber (die umgebogenen Dateien sind mit skip-worktree markiert, nur in diesem Worktree); dein Aggregator bleibt unberührt. Ohne eigenes Git-Repo kopiert tinyops wie bisher.
- **Standard: kein Repo laden.** Im Dialog stehen alle Repos des Aggregators zum Hinzufügen bereit; was zum Ticket passt, ist hervorgehoben («alle mit passendem Branch»), aber nicht gewählt. Was du nicht lädst, fällt aus dem Projekt; Maven nimmt das Release. Vorlagen merken sich, welche Repos sie laden; ältere Vorlagen laden wie bisher alles ausser «als Release».
- **«In IntelliJ öffnen» öffnet das Universum der Aufgabe**, wenn es eines gibt (Fokus, Werkzeuge rechts); sonst wie bisher den Commit des MR.
- **Mehr Mut beim Abhaken** (Vorlagen): Mit einem grünen Test über `tinyops-check` meldet der Entwickler «erfüllt»; ohne Test «offen» mit dem fehlenden Test. Der Tester bekommt die Meldungen des Entwicklers und soll mit Grund widersprechen.

### Behoben
- **Universum anlegen ist jetzt ganz oder gar nicht:** Schlug etwas fehl (z. B. nach «gibt es schon» und einem zweiten Versuch), blieben Worktrees oder ein halber Ordner liegen, und das Universum liess sich nicht öffnen. Jetzt nimmt tinyops zurück, was der Versuch angelegt hat.
- «Als Vorlage merken» speichert erst, wenn das Universum steht, und ersetzt eine Vorlage mit gleichem Namen, statt eine zweite anzulegen.
- Die Auswahl je Repo ging nach «Branches abholen» oder dem Ändern des Tickets verloren; jetzt bleibt sie.
- Profile und Compose-Dienste eines Universums wurden nicht gespeichert; jetzt schon (Voraussetzung für «Bearbeiten»).

### Grenzen
- Die Weiche ist ein Experiment: Board, Listen und die Seitenleiste im Fokus bleiben, bis du entscheidest, was wegfällt.
- Ein Ersatz springt beim Starten ein, nicht mitten im Lauf. Mehrere Planer werden gespeichert; gestartet wird vorerst der erste.
- Beim Bearbeiten können sich Ports verschieben, wenn Run-Configs dazukommen. Ein Universum zieht bei einer neuen Runde nicht von selbst nach.
- Liegt der Aggregator in einem Unterordner eines grösseren Repos, kopiert tinyops wie bisher.
- Kubernetes als Testumgebung kommt mit Universen II.

### Intern
- Neu: `crew.py` (Regeln der Besetzung, Speicher und Protokoll hineingereicht; nach AGENTS.md), `static/js/weiche.js`, `static/css/weiche.css`, Routen `GET`/`POST /api/crew`, `POST /api/universes/update`, `GET`/`POST /api/worktrees/closed` (POST nur am Rechner).
- `universe.py`: `default_picks`, `plan(…, inplace)`; `wtclean.py`: `ticket_closed`, `closed_plan`, Universen-Worktrees erkannt; `area_test.test_list` liefert je Kriterium die Meldungen von Entwickler und Tester; `briefing.test_brief` nennt sie als eigene Liste.
- Tests: `test_weiche`, `test_universe_wt` (echtes git), `test_closed`; Anpassungen in `test_v49` und `test_ui` an den neuen Standard.

## [2026.50.1]

Refactoring der Woche: **Slot 1 · HTTP-Zugriffsentscheidungen bündeln** (Wartungsroadmap). Gebaut von der Pipeline im Dienstagslauf; das Stück ist das oberste offene der Lane «refactoring» in `docs/roadmap.json`. Für dich ändert sich nichts: gleiche Antworten, gleiche Sperren, gleiche Meldungen.

### Intern
- **Eine Entscheidung je Anfrage:** Wer fragt (dieser Rechner, gekoppeltes Gerät, Sitzung mit Zugangsschlüssel, niemand) und was gilt, entscheidet jetzt die Funktion `routes.decide()`; welche Schreibaktionen nur am Rechner gehen, steht in `routes.machine_only()`, die erlaubten Host-Namen in `routes.allowed_hosts()`. Warum: bisher lagen diese Regeln verteilt in `_gate`, `_pair_route` und `_route`; eine Änderung an einer Zugriffsregel (z. B. die Soll-Policy zu AUD-01) ist so an einer Stelle und ohne Server testbar.
- **HTTP-Verträge je Herkunft** (`tests/test_access.py`, vor dem Umbau gegen den alten Code geschrieben): Statuscodes, Meldungen und Antwortheader für dieser Rechner, gekoppeltes Gerät (Cookie und Bearer), Zugangsschlüssel (Tausch gegen Cookie, falscher Schlüssel) und von aussen ohne Anmeldung; dazu Healthcheck, Host-Prüfung, App-Hülle, Koppeln und Gerätewiderruf.

### Grenzen
- Kein Verhalten geändert. Die Soll-Policy für AUD-01 (was ein Zugangsschlüssel je Betriebsart darf) bleibt eine eigene Entscheidung; die Tests halten nur fest, was heute gilt.
- Die CORS-Vorabfrage (`OPTIONS`) und der Live-Strom (`/api/events`) laufen weiter über dieselben Wege wie bisher; nur ein Fall der Vorabfrage ist neu getestet.

## [2026.49.9]

Feature der Woche, klein: **Branch aus dem Ticket** (dein Wunsch vom 04.12.). Gebaut von der Pipeline. Der Wochenbericht war für diesen Lauf nicht lesbar; die Reihenfolge kam aus `docs/roadmap.json` (nach den Korrekturen in 2026.49.8 das oberste offene, nicht blockierte Stück der Lane «feature»).

### Neu
- **«Branch anlegen»** bei jeder Aufgabe mit Ticket-Key, im Detail-Panel oben und in der Mitte unter den Werkzeugen. Name nach Muster (Standard `feature/{key}`), Repos zum Anhaken: das Repo des MR (vorgewählt), die Module deines Aggregators, die Checkouts deiner Projekte. Je Repo der Ziel-Branch (vorgewählt aus `origin/HEAD`, sonst develop, main, master). Warum: bisher hiess ein neues Ticket, in jedem Repo von Hand denselben Branch anzulegen.
- Angelegt wird **lokal** vom frisch abgeholten Ziel-Branch; dein Checkout wird nicht umgeschaltet. Gibt es den Branch schon auf origin, wird er übernommen und verfolgt origin. **Gepusht wird nicht**: der Push-Befehl für alle Repos steht danach zum Kopieren da.
- **Muster für neue Branches** unter Workspaces → Universen → Varianten, neben «Branches vorwählen»: beides gehört zusammen, damit das Universum den neuen Branch gleich vorwählt.

### Sicherheit
- Neuer schreibender Weg nur im lokalen git: `git branch` (und `git fetch origin <ziel>`, nur lesend). Kein Push, kein Checkout, kein Ändern bestehender Branches. Namen wie main, master, develop, `release/*`, `hotfix/*` und `HEAD` lehnt tinyops ab. Name und Ziel-Branch nur aus Buchstaben, Ziffern und `. _ / -`, geprüft, bevor git sie sieht; geholt wird nur `refs/heads/<ziel>` nach `origin/<ziel>`; der Push-Befehl ist für die Shell gequotet (Review von Codex). Es gehen nur Repos aus der Liste, die tinyops selbst anbietet. Nur am Rechner (`/api/branch/` ist für gekoppelte Geräte und Sitzungen mit Zugangsschlüssel gesperrt), mit Eintrag im Verlauf (`branch.new`).

### Intern
- Neuer Bereich `area_newbranch.py`, Skriptteil `newbranch.js`, Dialog `nbDlg`; Routen `GET/POST /api/branch/new`. Einstellung `universes.new_branch_pattern`.

### Grenzen
- **Feinschliff aus der Nutzung** fehlt in diesem Release: ohne Wochenbericht gab es keine Nutzungsdaten, aus denen er abgeleitet werden dürfte.
- Welche Repos zu einem Ticket gehören, weiss tinyops nur über den MR; ohne MR hakst du sie beim ersten Mal selbst an, danach merkt sich der Browser die Wahl je Jira-Projekt.
- Ein Aggregator: es gilt der der ersten Variante, sonst der erste gefundene.

## [2026.49.8]

Korrektur, zuerst aus der Roadmap für KW 50: zwei Fehler aus deinem Wunsch vom 01.12. und dem Bericht 2026-49. Gebaut von der Pipeline; der Wochenbericht war für diesen Lauf nicht lesbar, die Reihenfolge kam aus `docs/roadmap.json`.

### Behoben
- **Review-Entwürfe an der Zeile:** Nennt der Reviewer-Agent den Pfad mit seinem Worktree davor (`/home/…/.tinyops-wt/…/src/Foo.java`), mit `a/`/`b/` aus `git diff` oder nur ab einem Unterordner, fand tinyops die Datei im Diff nicht und legte einen allgemeinen Kommentar an. Jetzt zählt jeder eindeutige Treffer am Ende des Pfads. Warum: so kamen deine Entwürfe als allgemeine Kommentare statt an der Zeile.
- **Auch unveränderte Zeilen:** Liegt die Zeile in einer geänderten Datei, aber ausserhalb der sichtbaren Hunks, rechnet tinyops die alte Zeilennummer aus dem Diff aus und setzt den Entwurf trotzdem an die Zeile (wie beim Aufklappen in GitLab). Lehnt GitLab eine Position ab, wird der Befund ein allgemeiner Entwurf, statt dass das Anlegen mittendrin abbricht.
- **Grund für «allgemein»:** Die Meldung nach dem Anlegen sagt, warum ein Entwurf allgemein wurde (z. B. «1× nicht im Diff»); dasselbe steht im Log und im Verlauf. Warum: der Fall lässt sich ohne dein Beispiel nicht sicher nachbauen; so zeigt der nächste Lauf, ob noch etwas fehlt.
- **Environments-Warnungen:** Lehnt GitLab die Abfrage der Environments eines Projekts ab (z. B. 403, Environments aus), fragt tinyops dieses Projekt eine Stunde nicht mehr und schreibt eine Warnung, statt jede Minute eine. Bei vorübergehenden Fehlern (5xx, 408, 429) oder wenn GitLab gar nicht erreichbar ist, bleibt es beim Nachfragen (das melden schon die anderen Abfragen). Warum: im Bericht 2026-49 waren es Hunderte gleiche Warnungen je Woche.

### Neu
- **Sprache der Review-Entwürfe** (Einstellungen → GitLab, Standard **Englisch**): Der Reviewer-Agent schreibt seine Befunde in dieser Sprache, und die Marken in GitLab passen dazu («**Important:**», «*Nit:*», «reviewed at …»). Sein Bericht an dich bleibt Deutsch. Warum: dein Wunsch vom 01.12., Review-Kommentare in GitLab auf Englisch.

### Intern
- `gitlab_review.match_path`, `line_map`, `lang_of`; `Http.get(..., quiet=True)` loggt Fehler nur als debug, der Aufrufer meldet sie selbst.
- Neue Einstellung `gitlab_review_language` (`en`, `de`).

### Grenzen
- Befunde älterer Läufe sind schon auf Deutsch geschrieben; die neue Sprache gilt für neue Review-Läufe.
- Ob die Pfade der eigentliche Grund waren, zeigt erst dein nächstes Review mit Agent; die Frage nach einem Beispiel bleibt offen, bis die Meldung keine allgemeinen Entwürfe mehr nennt, die an die Zeile gehören.
- Ist der Diff einer Datei in GitLab zu gross (eingeklappt), bleibt ein Befund ausserhalb der Hunks allgemein: ohne Diff-Text lässt sich die alte Zeile nicht sicher ableiten.

## [2026.49.7]

Dringend, nach deinem Wunsch vom 04.12.: Wünsche aus dem Bericht kommen schnell in die Roadmap, offene Fragen kommen von tinyops zu dir, die Nutzung führt zu kleinen Verbesserungen.

### Neu
- **Fragen der Pipeline:** oben in Prüfen → Roadmap, meist mit Antworten zum Anklicken oder in eigenen Worten; Karte im Fokus, Zahl am Reiter «Prüfen». Deine Antwort geht mit dem nächsten Wochenbericht mit (Abschnitt «Deine Antworten auf offene Fragen»). Damit es nicht wartet: antworten geht auch vom Handy.
- **Roadmap von GitHub:** tinyops liest `docs/roadmap.json` vom öffentlichen Repo (höchstens alle 6 Stunden, «neu holen» sofort). Neue Punkte und Fragen erscheinen so ohne Update. Ohne Netz gilt die mitgelieferte Datei.
- **Wünsche mit Kennung im Bericht** (30 Tage, `bericht.json → wishes`): die Pipeline weiss, welche sie schon eingebaut hat. In der Roadmap steht «aus deinem Wunsch», «klein, kommt gleich mit» und «Korrektur».

### Geändert
- **Pipeline** (`docs/PIPELINE.md`): jeder Bau beginnt mit «Bericht einarbeiten»: Wünsche beim passenden Stück einbauen, kleine sofort einplanen (höchstens drei je Release), Korrekturen zuerst, Antworten übernehmen, neue Fragen stellen. Jedes Feature-Release bringt 1–3 kleine Verbesserungen aus der Nutzung (`### Feinschliff (aus der Nutzung)` mit Beleg).
- **Roadmap:** neue kleine Stücke und Korrekturen stehen oben, bis du sie selbst einsortierst.
- **Deine vier Wünsche aus dem Bericht 2026-49 sind eingebaut:** Review-Entwürfe an der Zeile und auf Englisch (Korrektur, KW 50), Branch aus dem Ticket (klein, KW 50), Schritt-für-Schritt «Heute» (KW 51, nach «Änderungen je Aufgabe»), zugewiesenes Review automatisch mit freiem Agenten (bei «Reviews»). Dazu die Korrektur für die vielen gleichen Environments-Warnungen und die drei Kubernetes-Fragen als Fragen an dich.
- Wochenbericht: eingebettete Überschriften (Prüfliste, Nutzung) eine Ebene tiefer, damit die Gliederung stimmt.

## [2026.49.6]

Korrektur nach deiner Meldung vom 04.12.: «Speichern» unter Prüfen → Wochenbericht ergab «404 Not Found».

### Behoben
- **Wochenbericht speichern:** Die Route lag in der Routentabelle, aber alles unter `/api/settings/` geht an einem eigenen Zweig vorbei, der sie nicht kannte. Jetzt steht sie dort. Meine Tests hatten das Speichern nur direkt aufgerufen, nicht über HTTP; jetzt prüfen ein HTTP-Test und der Oberflächentest auch diesen Weg.

## [2026.49.5]

Korrektur: Gleicher Inhalt wie 2026.49.4. Für 2026.49.4 gab es kein Release: Der neue Test der Release-Prüfung fand seinen eigenen Beispielnamen in sich selbst, sobald die Datei im Repo lag. Der Tag v2026.49.4 bleibt stehen, das Release ist dieses.

### Behoben
- Test der Release-Prüfung setzt den Beispielnamen zusammen, statt ihn als Text zu enthalten.

## [2026.49.4]

Dringend, für die Pipeline ab dieser Woche (dein Wunsch vom 03.12.): Claude baut sonntags ein Feature und dienstags ein Refactoring, Codex prüft, montags und mittwochs morgens kommt das Release. Damit die Pipeline weiss, was du willst, gibt es die Roadmap zum Sortieren und den Wochenbericht.

### Neu
- **Prüfen → Roadmap:** zwei Spalten, Feature und Refactoring, in deiner Reihenfolge. Ziehen oder ↑↓ sortiert, «später» stellt zurück, «Notiz» sagt der Pipeline, worauf sie achten soll, «Eigener Punkt» fügt etwas hinzu. «als Nächstes» zeigt, was die Pipeline als Nächstes baut; blockierte Punkte (z. B. Kubernetes, solange Antworten fehlen) überspringt sie. Geht auch vom Handy.
- **Prüfen → Wochenbericht:** einmal je Woche (Standard Freitag 18 Uhr; ist der Rechner aus, beim nächsten Start) legt tinyops einen Bericht als Commit auf `bericht/<jahr>-<kw>` in dein privates Repo: deine Roadmap mit Notizen, die Prüfliste mit Fehlern, Warnungen und Fehler aus dem Log (zusammengefasst), Nutzung und deine Wünsche. «Vorschau» zeigt ihn vorher, «Jetzt senden» schickt ihn sofort. Was mitgeht, wählst du.
- **`docs/PIPELINE.md`:** der Ablauf der geplanten Läufe, Schritt für Schritt, mit den Regeln, die jeder Lauf einhält.
- **`tools/release.py`:** `next` nennt die nächste Versionsnummer, `check` prüft Version, Changelog, Prüfliste und private Namen, `check --full` dazu alle Tests und den Selbsttest. Läuft jetzt auch in CI; die Liste der privaten Namen kommt dort aus dem GitHub-Secret `TINYOPS_FORBIDDEN`.

### Sicherheit
- **Erster schreibender Weg von tinyops selbst** (Entscheid E19, dein Entscheid vom 03.12.): nur der Wochenbericht, nur in das eingetragene Repo, nur Branch `bericht/…`, ohne `--force`. Vor jedem Senden fragt tinyops GitHub, ob das Repo privat ist; ein öffentliches lehnt es ab. Das Token (`feedback_token`, fein eingeschränkt auf dieses eine Repo) geht nur über Umgebungsvariablen an git, nie in die Befehlszeile; der Bericht ist geschwärzt wie das Log. Einrichten nur am Rechner; Einstellungen → Aufrufe nach aussen zeigt die drei Aufrufe.
- Code pusht tinyops weiter nie.

### Intern
- Neue Module `pipeline.py`, `area_pipeline.py`, Skriptteil `roadmap.js`, Stile `static/css/roadmap.css`; `docs/roadmap.json` ist die Roadmap für Maschinen.
- Datenbank: Migration 5 (`kv`).

### Grenzen
- Ob `@codex review` aus dem Lauf heraus ein Review auslöst, hängt davon ab, unter welchem Konto der Lauf kommentiert; das zeigt der erste Sonntag.
- Dein Wochenbericht kann interne Namen enthalten (Wünsche, Log). Darum nur in ein privates Repo; die Pipeline übernimmt daraus nichts wörtlich ins öffentliche Repo.

## [2026.49.3]

Korrektur aus dem Audit vom 03.12. (`docs/reviews/codebase-audit-0.49.0.md`), die zwei Befunde zur Sicherheit, AUD-01 und AUD-02. Erstes Release mit der neuen Version Jahr.Kalenderwoche.Laufnummer (0.49.0 und 0.49.1 wären 2026.49.1 und 2026.49.2).

### Geändert
- **Mit dem Zugangsschlüssel von aussen gelten dieselben Grenzen wie für gekoppelte Geräte** (AUD-01, dein Entscheid vom 03.12.): Einstellungen ändern, Update, Dienst, Universen, Worktrees aufräumen, Branch übernehmen, Jetzt testen, Vorlagen, Sprache einrichten, Geräte koppeln und entfernen gehen nur am Rechner selbst. Lesen und die normale Arbeit (Fokus, Zeit, Agenten zuweisen und starten, Prüfliste) gehen weiter vom Handy. Bisher galt die Sperre nur für gekoppelte Geräte; «nur am Rechner» im Changelog stimmte für den Schlüssel nicht.
- **Versionsnummer** jetzt Jahr.Kalenderwoche.Laufnummer (E18). Die Prüfliste hat je Release einen Abschnitt.

### Sicherheit
- **Review-Umgebung und Universen erben keine Zugangsdaten mehr** (AUD-02): Befehle der Review-Umgebung und `docker compose` laufen ohne `TINYOPS_<NAME>` der Secrets und ohne die Variablen, aus denen tinyops ein Secret gelesen hat, wie Agenten seit 0.42. Betroffen war, wer Tokens als Umgebungsvariable setzt; mit dem Schlüsselbund war nichts zu sehen.

### Grenzen
- AUD-03 bis AUD-05 (Universen ohne gemeinsame Reservierung, SSH-Start ohne Prüfung von tmux, Reihenfolge beim Ersetzen von GitLab-Entwürfen) stimmen ebenfalls; sie kommen mit ihren Slots der Wartungsroadmap (KW 52, KW 53, KW 2/2027).

## [0.49.1]

Nach deinem ersten Test von 0.49.0 («noch keine klaren Universen», Run-Configs vermisst, Knopf vielleicht nicht gefunden). «Universum» gab es nur bei einer Aufgabe mit MR oder bei einem Agent-Lauf, und ohne eingerichtete Variante zeigte der Dialog weder Run-Configs noch Umsysteme.

### Geändert
- **Ein Dialog mit allem drin:** Aggregator, Run-Configs zum Ankreuzen, zusätzliche Spring-Profile, Compose-Dienste, und **je Repo ein Branch-Wähler** (dein Wunsch vom 03.12.): dein Checkout, ein Branch (lokal oder von origin), der Stand des MR oder Laufs, oder «als Release aus Maven».
  - **Vorwahl nach Ticket:** In allen Repos des Aggregators sind die Branches vorgewählt, die zum Ticket passen; standardmässig `*{key}*`, also z. B. `feature/DLP-124`, `bugfix/DLP-124-x`. Das Muster stellst du unter Universen → Varianten ein (mehrere mit Komma).
  - Ein gewählter Branch kommt als Worktree ins Universum. Steht dein Checkout schon darauf, nimmt es ihn direkt; gibt es den Branch nur auf origin, legt tinyops einen lokalen Branch an, der ihn verfolgt. Gepusht wird nichts.
  - «Branches abholen» holt vorher in allen Repos die Branches (`git fetch --prune`, nur lesend).
  - Die Varianten sind jetzt Vorlagen: «Vorlage» füllt die Auswahl, «Als Vorlage merken» speichert sie. Ohne Vorlage geht es auch.
  - Der Aggregator lässt sich als Pfad eintippen, falls tinyops ihn nicht findet; gesucht wird jetzt drei Ebenen tief.
- **«Universum» bei jeder Aufgabe mit Ticket:** rechts unter Werkzeuge, oben im Detail-Panel, mit Ctrl+K («Universum anlegen», «Neues Universum»), und in Workspaces → Universen → «Neues Universum» mit Ticket-Feld.
- **Compose aus dem gewählten Branch:** Liegt die Compose-Datei in einem eingetauschten Repo, nimmt tinyops sie aus dem Worktree, ebenso die Build-Kontexte.
- **Entfernen** räumt auch die Worktrees weg, die das Universum angelegt hat, wenn sie sauber sind. Geänderte bleiben stehen und werden genannt; Branches bleiben immer.

### Grenzen
- Kubernetes kommt mit 0.50; die Auswahl je Repo gilt dort genauso.
- Ein Branch kann nur in einem Worktree ausgecheckt sein (Regel von git). Ist er schon irgendwo ausgecheckt, nimmt das Universum diesen Ordner.

## [0.49.0]

Universen I aus dem Testkonzept vom 02.12. («worktree based IntelliJ universes, mit guter run config»), mit deinen drei Varianten: Backend und Frontend mit H2, Oracle oder MSSQL (dein persönliches Profil); Mailhandler mit PostgreSQL, Redis, ActiveMQ und Scanner-Mock; Synctools mit ActiveMQ. Dazu «Was sich für dich ändert» nach einem Update und dein Wunsch vom 02.12. nach einem Design-Umschalter.

### Neu
- **Universen:** ein Ticket-Stand mit seinen Anwendungen und Umsystemen, in IntelliJ unter einem Namen. «Universum» steht neben «In IntelliJ öffnen» (Mitte, Werkzeuge, Details, «Ausprobieren», Lauf eines Agenten). tinyops legt neben deinen Repos `.tinyops-wt/u-<name>` an:
  - das Aggregator-POM deines Vorbilds (z. B. das bestehende Universe-Projekt) mit dem Repo des Tickets als Worktree; die übrigen Module zeigen auf deine Checkouts, abgewählte kommen als Release aus Maven,
  - die Projekteinstellungen aus `.idea` ohne `workspace.xml` und Module, Fenstername = Name des Universums,
  - nur die Run-Configs der Variante, umgeschrieben: Pfade, **eigener Port je Anwendung** (`SERVER_PORT`, npm `--port`, Proxy-Datei, Ports in Konfigurationsordnern wie dem von Apache James), zusätzliche Profile, zuletzt das Profil **`tinyops`**, das Adressen auf die Umsysteme dieses Universums biegt, «Umsysteme hoch» vor jedem Start und «tinyops · Universum starten» für alle zusammen,
  - `compose.yaml` mit den gewählten Diensten aus den Compose-Dateien der Repos und dem, was sie brauchen: ohne feste Containernamen, Ports aus dem Block des Universums, nur auf 127.0.0.1, eigenes Compose-Projekt `tinyops-<name>`,
  - `universe.env` mit allen Ports für das Terminal.
  Jedes Universum hat einen eigenen Block von 40 Ports ab 21000; zwei Universen und deine normale Umgebung laufen nebeneinander. Höchstens drei gleichzeitig.
- **Varianten** (Workspaces → Universen → Varianten): Aggregator wählen (tinyops findet sie in deinen Workspaces), Run-Configs ankreuzen, zusätzliche Spring-Profile, Compose-Dienste, Repos «als Release». Steht in der config.json unter `universes`.
- **Universen in Workspaces und rechts im Fokus:** Stand der Umsysteme, Starten und Stoppen (nur auf Klick, `docker compose up -d --wait` bzw. `down -v`), IntelliJ öffnen, Terminal-Befehl kopieren, Entfernen.
- **Darstellung wählen** (Knopf ◐ oben, oder Ctrl+K «Darstellung»): wie das System, Hell (bisher), Dunkel, **Bahnhof**. Bahnhof ist eine Abfahrtstafel als Arbeitsplatz, nach «Leave Now» (24times26): Papier und Tinte, eine schwere Linie statt Kästen, die Schrift Zuricc, Rauten statt Punkte, Farbe nur, wo sie etwas sagt. Gilt je Gerät, auch auf dem Handy.

### Geändert
- **Nach einem Update steht oben «Was sich für dich ändert»:** nur die Abschnitte «Geändert» der neuen Versionen, mit dem Grund dahinter, statt nur «neue Version». Dein Wunsch vom 02.12.: «ich weiss nicht mehr, was geändert wurde und wieso».
- Dunkel gilt jetzt auch, wenn du es wählst, nicht nur, wenn das System dunkel ist.

### Sicherheit
- Universen gehen nur am Rechner selbst; ein gekoppeltes Gerät sieht sie, kann aber nichts anlegen, starten oder löschen (`/api/universes/` steht bei den gesperrten Pfaden).
- tinyops pusht nichts und baut oder lädt keine Images hoch. Compose baut lokal, wenn eine Datei das so verlangt.
- Entfernen löscht nur Ordner mit der Markierung `.tinyops-universe.json` und nur unter `.tinyops-wt`. Der Worktree des Tickets bleibt; ihn räumt «Worktrees aufräumen» wie bisher.
- Die gerenderte `compose.yaml` enthält die Werte aus den Repos (auch Passwörter aus `.env`), so wie Docker sie liest. Sie bleibt im Ordner des Universums; tinyops schreibt sie in kein Log und keinen Bericht.

### Intern
- Neue Module `universe.py` (rein: Vorbilder lesen, Ports, Dateien des Universums) und `area_universe.py`, Skriptteile `universes.js`, `theme.js`, Stile in `static/css/` (app.css hatte die Grenze erreicht).
- Datenbank: Migration 4 (`universes`).
- Schrift Zuricc (aus Inter Tight, SIL Open Font License) in `static/fonts/` mit Lizenz.

### Grenzen
- Spring-Werte liest tinyops vereinfacht (application.yml und Profile, ohne Platzhalter und ohne Profilgruppen). Steht eine Adresse anders da, trägst du sie selbst in `spring/application-tinyops.properties` ein.
- Haben zwei Anwendungen denselben ursprünglichen Port, zeigen Adressen auf diesen Port zur ersten.
- Datenbanken im Dev-Schema und K8s-Namespaces kommen mit den nächsten Universen (0.50).

## [0.48.0]

Dein Dashboard-Konzept vom 01.12. («Tickets links gestapelt, in der Mitte gross die Aktion, bereits offen, mit Timeline, wann macht welcher Agent was, was steht an, rechts die Toolbox und Gamification»), dazu Befehlsleiste und Aktualisieren ohne Neuladen.

### Neu
- **Fokus in drei Spalten:**
  - **Links die Aufgaben**, gestapelt nach «Wartet auf deinen Test», «Du bist dran», «Andere warten auf dich», Helpdesk, «Läuft gerade», «Geplant». Je Karte Key, dein Name, Stand («du bist dran», «Claude arbeitet», «blockiert»), die Strecke und der nächste Schritt. Oben: wie viele auf dich warten.
  - **Klick links holt die Aufgabe in die Mitte**, ein zweiter Klick öffnet die Details. j und k wählen links, die Mitte folgt. «Zurück zu …» holt wieder die Aufgabe, die tinyops selbst gewählt hätte.
  - **In der Mitte die offene Aktion:** nächster Schritt mit Knöpfen wie bisher. Wartet ein Lauf auf dich, steht er hier mit «Kurz», den Review-Punkten und den Kriterien, und ein Knopf öffnet den passenden Reiter im Agentenpanel.
  - **Timeline «Heute»** unter der Aktion: eine Zeile je Agent und eine für dich, mit Uhrzeit. Fertig, läuft (gestreift), geschätzt (gestrichelt, aus den letzten Läufen desselben Agenten in derselben Phase), wartet auf dich (orange), nicht fertig geworden (rot), dazu eine Linie für jetzt. Die gewählte Aufgabe ist hervorgehoben, ein Klick auf einen Block öffnet den Lauf. Darunter «Als Nächstes» mit Uhrzeit.
  - **Rechts die Werkzeuge** der Aufgabe in der Mitte: Branch kopieren, In IntelliJ öffnen, Jetzt testen, Review mit Agent, Zeit starten, Fokus-Sitzung, Details, Idee, Befehl suchen. Darunter **dein Tag**: Tagesziel, Serie, Woche wie bisher, neu **Fokuszeit heute** und **wie lange fertige Agenten heute auf dich warteten** (Median, mit gestern). Die zweite Zahl soll sinken.
- **Befehlsleiste (Ctrl+K, Mac Cmd+K):** jede Aufgabe, jeder Lauf, jede Ansicht und die Aktionen der Aufgabe in der Mitte (nächster Schritt, Details, Branch, IntelliJ, Review, Zeit, Agent zuweisen). Tippen filtert, Pfeile wählen, Enter führt aus. Auch oben als «Befehl».
- **Aktualisieren ohne Neuladen:** Der Server meldet über `/api/events` (Server-Sent Events), wenn sich ein Lauf ändert; erst dann holt die Seite den Stand. Solange ein Agent läuft und jemand zuschaut, fragt der Server selbst dessen Stand ab. Bisher fragte die Seite dafür alle 5 s alles neu an. Bricht die Verbindung ab, gilt wieder das alte Nachfragen.
- **Prompt-Daten je Lauf** (für den Prompt-Verlauf in 0.51): tinyops speichert beim Start, aus welcher Vorlage und welcher Fassung davon der Auftrag kam und was es vorgeschlagen hat; hast du nichts geändert, nur «=». Nur in der Datenbank von tinyops. Zu sehen ist das erst in 0.51.

### Geändert
- **Ein Klick auf eine Aufgabe im Fokus öffnet nicht mehr sofort die Details**, sondern holt sie in die Mitte. Details: zweiter Klick, Klick in die Mitte, Enter oder «Details».
- Die Taste «a» führt den nächsten Schritt der Aufgabe in der Mitte aus.
- Workspaces: Klick auf einen Branch, Pfad oder Ordner kopiert ihn (Bericht 0.46: tote Klicks).
- Verlauf: Einträge zu einem Agenten-Lauf öffnen ihn beim Klick (Bericht 0.46: tote Klicks im Detail-Panel).

### Behoben
- Die Piktogramme «plus» und «suchen» fehlten; Knöpfe wie «Jira-Ticket daraus anlegen» standen ohne Symbol da.

### Intern
- Neue Module `timeline.py`, `events.py`, `prompt_log.py`, Skriptteile `dashboard.js`, `cmdbar.js`, `live.js`.
- Datenbank: Migration 3 (`agent_runs`: `tpl`, `tpl_ver`, `prompt_default`).
- Ein Lauf meldet eine Änderung nur, wenn sich wirklich etwas geändert hat; gleiche Werte schreibt der Speicher nicht mehr.

### Grenzen
- Die Schätzung braucht mindestens zwei fertige Läufe derselben Phase; vorher steht «arbeitet seit …». Sie ist ein Median, keine Zusage.
- Die Timeline zeigt nur heute. Zeit, die du ohne angeheftete Aufgabe arbeitest, kennt tinyops nicht.
- Live-Aktualisierung gibt es für Läufe der Agenten. GitLab, Jira und Helpdesk gleicht tinyops weiter im bisherigen Takt ab.

## [0.47.0]

Agentenpanel neu aus der Roadmap (deine Wünsche vom 25.11.) und dein Wunsch vom 01.12.: mehr Daten im Nutzungsbericht, damit die nächsten Schritte auf Messungen stehen.

### Neu
- **Agentenpanel mit «Jetzt» und Reitern** («sehr kompliziert und unübersichtlich»): oben, was jetzt dran ist (Frage, Freigabe, laufender Agent mit letzter Log-Zeile); darunter Gespräch, Kriterien, Review-Punkte, Änderungen und Log. Die Reiter zeigen, wie viel darin steht. Offen ist, was gerade zählt; nach dem Abschicken bleibt das Gespräch offen.
- **Log lesbar:** Werkzeugaufrufe, Befehle, Fehler und Meldungen des Agenten als eigene Zeilen mit Symbol; lange Ausgaben zugeklappt; Suche im Log.
- **Review-Punkte für diese Runde wählen** («genau auswählen, welche Review-Punkte jetzt umgesetzt werden»): Haken im Reiter «Review-Punkte», dann «Angehakte zurück ans Entwickeln». Die anderen gehen als «Nicht in dieser Runde» mit.
- **Vorlagen der Agenten bearbeiten** («klarer Zugriff auf alle default prompts»): Einstellungen → Agenten → «Vorlagen», oder im Auftragsdialog. Je Phase ansehen, ändern, zurücksetzen; gilt für alle Tickets. Fehlende Platzhalter werden angezeigt. Im Verlauf: «Vorlage geändert». Gekoppelte Geräte dürfen das nicht.
- **Rückmeldung auf jeden Klick:** Knöpfe, die etwas abschicken, zeigen sofort einen Kreisel und nehmen bis zur Antwort keinen zweiten Klick (Bericht: Wutklicks im Agentenfenster).
- **Nutzungsbericht mit mehr Daten** (dein Wunsch: «bau das tracking doch soweit aus, dass du weitere Daten erhältst»):
  - lange angesehen und nicht geklickt (ab 1.2 s), Scrollen je Bereich (wie oft, wie tief), markierter Text (nur wo und wie lang, nie der Text), Kopieren (Knopf oder Ctrl+C);
  - das Detail-Panel zählt wie ein Dialog; je Dialog die Zeit bis zur ersten Aktion;
  - aus tinyops selbst: Agenten-Läufe je Phase (Anzahl, Dauer, Fehlschläge, wie lange ein fertiger Lauf auf dich wartete) und welche Funktionen du laut Verlauf benutzt hast;
  - neue Hinweise unter «Auffällig» aus diesen Daten.

### Geändert
- «Übernehmen in …»: Ein Haken an einem Commit stellt auf «Cherry-Pick» um und übernimmt nur die angehakten (Bericht: Wutklicks auf die bisher gesperrten Haken).
- «Kurz vorab» steht jetzt im Reiter «Änderungen», die Prüfpunkte von Hand im Reiter «Kriterien». Die Freigabe oben verlinkt beide.

### Intern
- Neues Skriptteil `static/js/runpanel.js`; `agents.js` wird kürzer.
- Neue Aufrufe `GET /api/prompts/templates` und `POST /api/prompts/template`.

### Grenzen
- Nicht gemacht aus der Roadmap: Kriterien schon beim Auftrag (Planen, Entwickeln) einzeln anhaken. Das kommt mit «Commits einzeln» (jetzt 0.50), wo es um Runden geht.
- Die Vorlagen sind je Phase, nicht je Agent. Was du im Auftragsdialog änderst, gilt wie bisher nur für diesen einen Lauf.

## [0.46.0]

Aufräumen und Zugang aus der Roadmap (deine Wünsche vom 25.11.), dazu dein Wunsch vom 30.11.: «mehr Ordnung auf der Übersicht», mit eigenen Namen für Aufgaben.

### Neu
- **Eigene Namen für Aufgaben:** Im Detail-Panel neben dem Titel ein Stift: kurzen Namen eingeben, Enter. Er steht im Fokus (Liste und Hero), im Board und im Agenten-Dialog; der Titel aus Jira, GitLab oder Helpdesk klein daneben oder darunter. Gilt für Aufgaben, fremde MRs und Helpdesk-Tickets. Nur in tinyops gespeichert; Jira und GitLab bleiben unverändert, der Auftrag an einen Agenten nimmt weiter den Titel aus dem Ticket. «Eigenen Namen entfernen» zeigt wieder den Titel. Im Verlauf: «Aufgabe benannt».
- **Worktrees aufräumen, hier und auf den Agenten-Rechnern** (Wunsch: «cleanup von work trees muss funktionieren»): Workspaces → «Worktrees aufräumen».
  - Je Ort (dieser Rechner, jede SSH-Verbindung eines Agenten) alle Worktrees unter `.tinyops-wt`: Agenten-Lauf mit Ticket und deinem Namen, IntelliJ, «Jetzt testen», «Übernehmen»; Branch, Alter, ob sauber.
  - «Angehakte entfernen» nimmt nur, was beim Entfernen noch sauber ist und dessen Commit auf einem Branch oder Remote liegt (`git worktree remove` ohne --force). Fehlt der Ordner, räumt `git worktree prune` den Eintrag weg. Branches bleiben.
  - Geänderte, losgelöste ohne Branch und Worktrees laufender Agenten bleiben stehen, mit Grund. Gekoppelte Geräte dürfen das nicht.
- **Zugriff aus dem Netz** (Wunsch: «alles, was nicht 127.0.0.1 ist, vorerst nur mit Accesskey»): Einstellungen → App und Handy → «Zugriff aus dem Netz».
  - «Schlüssel erzeugen» speichert einen Zugangsschlüssel und zeigt ihn einmal, mit Link und QR-Code für das Handy.
  - «Aus dem Netz erreichbar» lässt tinyops auf allen Adressen lauschen, nur mit Schlüssel; ohne Schlüssel lässt es sich nicht speichern.
  - «Jetzt neu starten» übernimmt Adresse und Schlüssel; die Seite verbindet sich danach von selbst wieder.
  - Bisher ging das nur über die `config.json` und `--set-secret access_token`.

### Geändert
- **Der Zugangsschlüssel gilt nur für Anfragen von aussen.** Bisher brauchte mit gesetztem `access_token` auch der Browser auf diesem Rechner einmal `?token=…`.
- Die Adresse, über die eine Anfrage kommt (z. B. `http://192.168.1.20:8765` vom Handy), gilt von selbst als erlaubter Host. Fremde Namen bleiben abgewiesen (Schutz vor DNS-Rebinding).
- «Review mit Agent»: Liegt das Projekt beim gewählten Agenten nicht, steht im Start «Jetzt klonen», und «Review starten» wartet, bis es da ist (Bericht: 8× «Arbeitsverzeichnis gibt es nicht»).

### Behoben
- **Lauf entfernen:** Blieb sein Worktree liegen (z. B. weil git ihn nicht entfernen konnte), verschwand der Lauf trotzdem still aus der Liste. Jetzt sagt tinyops, dass der Worktree liegen blieb, und «Worktrees aufräumen» zeigt ihn.
- Sprachbefehle: Der Rückfall auf das lokale Modell bricht nach 15 s ab (Bericht: einmal 75 s).
- «Als Dienst einrichten»: Läuft für deinen Benutzer kein systemd (Sitzung nur über SSH, WSL ohne systemd), sagt die Meldung jetzt, was zu tun ist, statt «Process org.freedesktop.systemd1 exited».

### Intern
- Datenbank: Migration 2 (`task_names`).
- Prüfliste: `r35-01` geht in `r46-02` auf, `r29-11` in `r29-10`, `r28-09` in `r28-08`.

### Grenzen
- Gegen echte Agenten-Rechner über SSH ist «Worktrees aufräumen» hier nicht gelaufen. Geprüft habe ich mit echtem git lokal; das Skript ist dasselbe, nur per SSH ausgeführt.
- Zugriff aus dem Netz geht über http. Fürs Installieren als App auf dem Handy braucht es weiter https (Tailscale serve oder ein Proxy).
- Die eigenen Namen nutzen die Sprachbefehle noch nicht («Export Umlaute an Qwen» kennt tinyops nicht).

## [0.45.1]

Dein Wunsch vom 27.11.: «Review mit Agent» auch für deine eigenen MRs, auch als Draft, damit ein anderer Agent eine zweite Meinung zu deinem KI-Gebastel gibt.

### Neu
- **Co-Review deines eigenen MR:** Im Detail-Panel deiner Aufgabe steht unter «MRs und Branches» der Abschnitt «Co-Review mit Agent», oben im Fokus der Knopf «Co-Review». Es gilt für jeden offenen GitLab-MR der Aufgabe, auch als Draft; hat sie mehrere, wählst du einen. Sonst alles wie beim Review fremder MRs (0.42 bis 0.44.1): Agent, Ticket und Ziel wählen, Befunde mit Datei und Zeile, bearbeiten, «als Entwürfe in GitLab» (die siehst nur du, bis du sie abschickst) oder «Kopieren».
- **Ein anderer Agent prüft:** Wer am MR mitgebaut hat (Läufe am Ticket oder auf dem Branch des MR), steht zuletzt in der Auswahl, mit «hat mitgebaut». Vorgewählt ist ein anderer, auch vor einem Agenten mit der Rolle Review. Wählst du trotzdem einen, der mitgebaut hat, sagt das Formular, dass es dann keine echte zweite Meinung ist; erlaubt bleibt es.
- Der Reviewer erfährt, dass es dein eigener MR ist, zum Teil mit KI-Agenten gebaut, und dass er genauso streng prüfen soll wie bei einem Kollegen. Bei einem Draft: Unfertiges ist erwartet, er nennt es trotzdem, wenn es so nicht bleiben darf. Im Lauf und im Verlauf steht «mine».

### Grenzen
- Die Befunde gehen noch nicht mit einem Klick an den Entwickler-Agenten; dafür «Kopieren» und «Nachricht an …» im Lauf. Das kommt mit «Commits einzeln» (0.48), wo Review-Punkte zurück ans Entwickeln gehen.
- Nur GitLab, wie bisher. GitHub-PRs haben kein Review mit Agent.

## [0.45.0]

Einstellungen und Datenbank, auf deinen Vorschlag vom 25.11. («maybe first start up with refactoring») vor deinen neuen Wünschen. Ein Refactoring: Für dich ändert sich wenig, die nächsten Releases (0.46 bis 0.48) bauen darauf auf.

### Geändert
- **Zahlenfelder in den Einstellungen** nennen unter dem Feld ihren Bereich und den Standard («1 bis 200, Standard 40.»), und der Browser lässt nur diesen Bereich zu. Die Grenzen kommen vom Server (`settings_schema.py`), dieselben, mit denen er prüft.
- Ein falscher Wert ergibt überall denselben Hinweis, «Ganze Zahl von … bis ….». Bisher gab es drei verschiedene Texte.
- **Veraltete Einstellungen** (`kube_context`, `namespace_prefix`, `deploy_command`, `teardown_command`, `job_timeout`, `agent_command` aus der alten Testumgebung, `time.mcp_url` und Verwandte aus dem Projectron-Export, `features.testenv`) ignoriert tinyops beim Laden, mit einer Zeile im Log. Beim nächsten Speichern sind sie aus der `config.json` verschwunden.

### Behoben
- KI-Kontingent: Ein falscher Wert bei «Zwischenspeicher in Sekunden» zeigte keinen Hinweis am Feld (der Fehler lief unter einem anderen Namen als das Feld).
- Leitplanken der Agenten: Fehlte beim Speichern eine der beiden Zahlen, gab es einen Fehler; jetzt bleibt der bisherige Wert.

### Intern
- **Datenbank mit Version:** Alle Tabellen stehen in `dbschema.py`, als nummerierte Migrationen; die Version steht in der Datei (`pragma user_version`). Bisher legten sechs Module ihre Tabellen selbst an, `links.Store` sogar bei jeder Verbindung, auch beim Lesen. Jetzt passiert das einmal je Prozess, in einer Transaktion: Zwei Threads oder Prozesse beim ersten Start warten aufeinander, und eine fehlgeschlagene Migration nimmt alles zurück.
  - Migration 1 ist der Stand von 0.44. Sie ergänzt nur, was fehlt; ein Test bringt eine Datenbank aus 0.25 damit auf den heutigen Stand, ohne Daten zu verlieren.
  - Eine neuere Datei (nach einem Rückfall von `start.py` auf die vorige Version) läuft weiter; Neues bleibt ungenutzt, mit einer Warnung im Log.
  - Der Selbsttest zeigt die Version: «Schema 1 von 1».
- **`settings.py` geteilt** (1'630 → 600 Zeilen): Die Verbindungstests stehen in `conntest.py` und `conntest_jira.py`, die Zahlenfelder in `settings_schema.py`. Die bisherigen Namen (`settings.test_gitlab` …) bleiben erreichbar.
- Tests: `test_dbschema` (frische Datei gleich dem Schnappschuss von 0.44, Upgrade aus 0.25, neuere Datei, Rückfall, paralleler Start, kein Modul legt mehr Tabellen an), `test_v45` (jedes Zahlenfeld der Oberfläche steht im Schema und umgekehrt, gleiche Grenzen in Prüfung und Anzeige, veraltete Schlüssel liest kein Code mehr).

### Nicht gemacht
- Die Oberfläche baut die Felder noch nicht aus dem Schema; sie liest daraus nur Grenzen, Standard und Hilfe. Eine neue Zahl ist darum eine Zeile im Schema, ein Aufruf in `build_config` und ein `field()` in `settings.js`, nicht nur eine Zeile. Texte, Listen und die Abschnitte mit eigenen Regeln (Projekte, Agenten, Fokusbereiche) prüfen weiter ihre eigenen Funktionen.

## [0.44.1]

Korrektur nach deiner Rückmeldung: Mit einem anderen Agenten kam das Review an, aber nicht in einer Form, die tinyops als Entwürfe in GitLab anlegen konnte.

### Behoben
- **Befunde aus dem Bericht:** Meldet ein Agent seine Befunde nicht über `tinyops-finding` (Befehl fehlt in seiner Umgebung, oder er schreibt sie einfach in den Text), liest tinyops sie aus seinem Bericht oder seiner letzten Antwort: aus einem Block ```` ```findings ```` (`pfad:zeile | schwere | text`), aus JSON, aus einer Markdown-Tabelle (Datei, Zeile, Befund, Schwere) oder aus Aufzählungspunkten mit `pfad:zeile`. Das gilt auch für Läufe, die schon fertig sind.
- Im Abschnitt «Review mit Agent» steht dann, dass die Befunde aus dem Bericht gelesen sind; prüf Ort und Text vor dem Anlegen.
- Der Auftrag an den Reviewer nennt den Block ```` ```findings ```` als Ausweg, wenn `tinyops-finding` nicht geht.

### Neu
- **Befunde bearbeiten:** «Bearbeiten» unter der Liste: Datei, Zeile, Schwere und Text ändern, Befunde löschen oder selbst hinzufügen, «Speichern». Auch ohne erkannte Befunde gibt es «Befund hinzufügen». Deine Liste bleibt, auch wenn der Bericht neu eingelesen wird; «Liste von … wiederherstellen» holt die des Agenten zurück. Das ändert nur tinyops, nichts in GitLab, bis du «als Entwürfe in GitLab» klickst.

### Grenzen
- Das Lesen aus freiem Text ist eine Schätzung: Ein Befund ohne Dateipfad wird nicht erkannt, und die Schwere errät tinyops aus Wörtern wie «kritisch» oder «nit» (sonst «mittel»). Schick mir gerne ein Beispiel eines Berichts, dann stimme ich das ab.

## [0.44.0]

Eingebautes Whisper, auf deinen Wunsch: Spracherkennung ohne eigenen Server und ohne Grafikkarte, eingerichtet von tinyops.

### Neu
- **Einstellungen → Sprache → «Eingebaut»** (neuer Standard): ein Klick «Einrichten», und tinyops
  1. holt whisper.cpp in einer festen Version (v1.9.5, `git clone`, nur lesend) und baut `whisper-server` mit cmake für genau deinen Prozessor (AVX2/AVX-512 werden genutzt). Das dauert einmal ein bis fünf Minuten; danach bleibt nur das Programm (etwa 4 MB), der Quelltext wird gelöscht.
  2. lädt das Modell von Hugging Face und prüft es gegen die SHA1 aus der Modellkarte. Stimmt sie nicht, wird es nicht benutzt.
  3. startet den Server beim ersten Diktieren selbst, nur auf 127.0.0.1, und beendet ihn nach 20 Minuten ohne Nutzung und wenn tinyops endet.
- **Modelle:** «small» (181 MB, Standard, gut für Deutsch), «base» (57 MB, für schwache Rechner), «turbo» (547 MB, am genauesten, auf dem Prozessor langsamer). Wechseln lädt nur das neue Modell.
- Fortschritt, Ausgabe des Bauens und «Erkennung testen» stehen im Abschnitt. «Entfernen» löscht Programm und Modelle.
- Fehlen cmake oder ein C++-Compiler, sagt tinyops, wie du sie einmal installierst (Ubuntu: `sudo apt install build-essential cmake git`). tinyops selbst nutzt nie sudo.
- Liegt schon ein `whisper-server` im PATH oder trägst du eines ein (Fortgeschritten), baut tinyops nichts.
- «Aufrufe nach aussen» nennt das Holen des Quelltexts und des Modells; beides passiert nur auf «Einrichten».

### Grenzen
- Hier geprüft: echtes Holen und Bauen von whisper.cpp v1.9.5 unter Linux und Erkennung mit dessen kleinem Testmodell. Die Modelle von Hugging Face konnte ich hier nicht laden; ihre Prüfsummen stammen aus der Modellkarte.
- Unter Windows braucht das Bauen Visual Studio Build Tools und CMake, das habe ich nicht geprüft. Einfacher dort: ein fertiges `whisper-server.exe` als Programm eintragen.
- Ein Modell braucht im Speicher etwa so viel wie die Datei, «small» also rund 300 MB, solange der Server läuft.

## [0.43.0]

Voice Prompting Wednesday, auf deinen Wunsch: diktieren statt tippen und Agenten per Sprachbefehl beauftragen. Erkannt wird auf einem Server in deinem Netz (dein Wunsch: «gerne lokal»).

### Neu
- **Spracherkennung, lokal** (Einstellungen → Sprache): tinyops spricht mit zwei Arten von Servern.
  - **whisper.cpp-Server** (`whisper-server`, läuft auch ohne Grafikkarte)
  - **OpenAI-kompatibel** (`/v1/audio/transcriptions`): vLLM mit **Voxtral Mini** von Mistral, speaches, faster-whisper-server.
  - Wie beim KI-Entwurf gehen nur Adressen im eigenen Netz, andere nur mit Haken. «Erkennung testen» schickt eine Sekunde Stille und misst die Zeit.
  - Der Browser nimmt auf und schickt WAV (16 kHz, mono). Die Aufnahme wird nirgends gespeichert; im Log stehen nur Länge und Dauer.
- **Diktieren:** In den Prompt-Feldern erscheint oben rechts ein Mikrofon: Auftrag an den Agenten, «Nachricht an …», Freigabe-Notiz, Antwort auf eine Rückfrage, Review-Ziel, Idee, Prüfliste, Ticket-Beschreibung. Klick oder <kbd>Alt</kbd>+<kbd>M</kbd> startet, nochmal beendet, <kbd>Esc</kbd> verwirft. Der Text kommt an die Cursorstelle.
- **Sprachbefehle an Agenten:** Taste <kbd>v</kbd> oder das Mikrofon oben.
  - Zum Beispiel: «DLP-123 an Qwen zum Entwickeln», «DLP-123 an Claude planen, nur zuweisen», «DLP-123 Review mit Qwen», «Review für MR 47 mit Claude».
  - tinyops zeigt, was es verstanden hat: Ticket oder MR, Agent, Rolle, ob gleich gestartet wird. Alles davon ist änderbar. Was nicht erlaubt ist (Cloud-Agent an restricted, kein Worktree, Review ohne fertigen Entwickeln-Lauf), steht mit Grund da, und «Starten» ist gesperrt.
  - Ausgeführt wird erst auf «Starten», über dieselben Wege wie die Knöpfe. «Im Dialog öffnen» bringt den gewohnten Agenten-Dialog oder den Review-Start, vorausgefüllt.
  - Was du gesagt hast, geht wörtlich als «Dein gesprochener Auftrag» an den Agenten. Im Verlauf steht die Aktion (`voice.run`), nicht der Wortlaut.
  - Verstanden wird mit festen Regeln (Ticket-Key, «MR 47», Agentenname, Stichworte für die Rolle, «nur zuweisen»). Nur wenn die kein Ticket finden, fragt tinyops das lokale KI-Modell, falls eingerichtet; auch dann gelten nur Tickets und MRs, die in tinyops stehen.
- Einstellungen → «Aufrufe nach aussen» listet die Spracherkennung.

### Geändert
- Prüfliste: `r28-04` bis `r28-06` und `r29-03`, `r29-04`, `r29-07` sind zu je einem Punkt zusammengelegt, damit es unter 60 Punkten von Hand bleibt.

### Grenzen
- Gegen whisper.cpp und Voxtral selbst habe ich das nicht laufen lassen, nur gegen einen Nachbau ihrer Schnittstellen. Die Aufnahme im Browser ist mit dem Test-Mikrofon von Chromium geprüft.
- Das Mikrofon geht im Browser nur am Rechner (`localhost`) oder über `https`. Auf dem Handy über `http` gibt es kein Mikrofon.
- Ticket-Keys erkennt whisper.cpp meist als «DLP-123» oder «DLP 123»; beides geht. Zahlen in Worten («hundertdreiundzwanzig») versteht tinyops nicht.
- whisper.cpp nimmt die Sprache aus dem Start (`-l de`); die Einstellung «Sprache» schickt tinyops mit, ob dein Server sie beachtet, hängt von seiner Version ab.

## [0.42.1]

Deine Rückmeldung vom 24.11. zu den Reviews: Der Agent liess sich nicht wählen, und ihm fehlte, worum es im MR geht.

### Geändert
- **«▶ Review mit Agent» öffnet zuerst einen kurzen Start** im Detail-Panel, unter «Review mit Agent»:
  - **Agent:** alle Agenten mit Rolle und Kontingent. Wer nicht darf, steht ausgegraut mit Grund da, zum Beispiel «restricted: nur Agenten ohne Cloud» oder «kein eigener Worktree». Vorgewählt ist der zuletzt gewählte.
  - **Ticket:** erkannt aus Branch, Titel und Beschreibung des MR, änderbar. Darunter Titel, Status und wie viele Akzeptanzkriterien es hat. Der Reviewer bekommt Beschreibung und Kriterien und prüft je Kriterium, ob der MR es erfüllt.
  - **Ziel:** ein Satz von dir, worum es geht oder worauf er achten soll. Er geht wörtlich an den Reviewer.
  - Die Beschreibung des MR geht wie bisher mit, jetzt als Daten markiert und mit geschwärzten Geheimnissen. Hat der MR weder Beschreibung noch Ticket, soll der Agent sagen, was er angenommen hat.
- Der Bericht des Reviewers sagt jetzt auch, ob der MR sein Ziel erreicht und welches Kriterium offen ist.

## [0.42.0]

Deine Schwerpunkte vom 20.11.: schneller zum Testen von Hand und Reviews in GitLab, dazu jeder Aufruf nach aussen sichtbar. Und deine Rückmeldung vom 23.11. (Prüfbericht 0.40 ohne Fehler, Nutzungsbericht). Der Plan hatte das auf 0.42 und 0.43 verteilt; es kommt zusammen.

### Neu
- **Testen von Hand im Detail-Panel** (ab der Station «Prüfen»): eine **Prüfliste je Ticket**, zusammengestellt aus dem, was schon da ist:
  - die Akzeptanzkriterien (mit dem, was der Agent dazu gemeldet hat; ohne Agent direkt aus dem Jira-Ticket),
  - die Testschritte von Entwickler und Test-Agent (`tinyops-manual`),
  - ein fester Schlusspunkt «aus Sicht eines Nutzers erreicht», und eigene Punkte.
  - Je Punkt ✓ oder ✗; bei ✗ ein Satz, was nicht ging. Der Stand bleibt, auch nach einem neuen Lauf.
- **«Jetzt testen»**: ein Klick holt genau den Commit des MR (oder den Branch des Agenten) in einen eigenen Worktree, öffnet IntelliJ darauf und startet die Review-Umgebung, wenn eine eingetragen ist. Was ging und was nicht, steht über der Liste. Nur am Rechner, nicht vom gekoppelten Gerät.
- **«↺ N Fehler zurück an …»**: die Punkte mit ✗ und deine Sätze gehen in die Sitzung des Entwicklers (Kreislauf aus 0.40). Danach sind sie wieder offen, mit «zurück an Lauf N».
- **«Alles ok: Getestet»** nimmt am Commit ab, wie bisher, mit der Prüfliste als Notiz. Mit offenen Punkten heisst der Knopf «Trotzdem abnehmen»; mit Fehlern geht es nicht.
- Im Fokus steht **«Wartet auf deinen Test»** über «Du bist dran». «Manuell testen» in der Liste öffnet jetzt die Prüfliste, statt sofort abzunehmen.
- **Review mit Agent (E14)**: «▶ Review mit Agent» an jedem MR unter «Andere warten auf dich» und im Detail-Panel. Ein Klick startet den Reviewer (Agent mit Review-Rolle, eigener Worktree) auf genau dem Commit des MR. Er holt den Stand selbst, ändert nichts und hält jeden Punkt mit Datei, Zeile und Schwere fest (`tinyops-finding`).
  - Die Befunde stehen im Detail-Panel zum Abwählen. **«N als Entwürfe in GitLab»** legt sie als deine Entwürfe am MR an: an der Zeile, wenn sie im Diff liegt, sonst als allgemeiner Entwurf mit Datei und Zeile im Text. Positioniert wird auf dem Stand, den der Agent geprüft hat, auch wenn der MR inzwischen weiter ist.
  - Abschicken machst du in GitLab. tinyops ruft nie `publish`, Approve, Merge oder Threads auflösen auf; erlaubt sind nur die Pfade in `gitlab_review.ALLOWED`, ein Test hält das fest.
  - Ein zweites Mal ersetzt nur die Entwürfe, die tinyops selbst angelegt hat (in der Datenbank vermerkt und unsichtbar markiert). Deine eigenen bleiben.
  - Dafür gibt es das eigene Token **«Token für Review-Entwürfe»** (Einstellungen → GitLab, Scope `api`). Ohne das: «Kopieren».
- **Einstellungen → «Aufrufe nach aussen»**: jeder Aufruf je Dienst mit Methode, Pfad, wozu, wann und welchem Zugang, schreibende markiert, mit Zähler seit dem Start. Die Liste steht in `apicalls.py`; jede Stelle, die eine Verbindung öffnet, zählt dort mit. Ein Test prüft, dass keine daran vorbeigeht und jeder Pfad im Code in der Liste steht. Ein unbekannter Aufruf erscheint rot.

### Geändert
- **Agenten erben keine Zugangsdaten von tinyops mehr**: Umgebungsvariablen wie `TINYOPS_GITLAB_TOKEN` werden für jeden lokalen Lauf entfernt. Vorher hätte ein Agent ein Token gesehen, das du als Umgebungsvariable gesetzt hattest.
- Die Station «Mergen» heisst «In GitLab mergen» und sagt, dass tinyops dort nur liest (zu deinem Wunsch «wenn auf testen und click auf mergen scheint was nicht zu klappen»: ich vermute, das war gemeint; sonst bitte kurz schreiben, was passiert ist).
- BCS-Middleware aus: Nach jedem weiteren Fehlversuch wartet tinyops doppelt so lange, bis 10 Minuten, statt jede Minute 8 s zu warten (Bericht: 28× im Median 8 s).

### Behoben
- Klick neben das Agenten-Seitenpanel (in den Fokus) schliesst es (Bericht: 40 tote Klicks auf den Hintergrund, 27 schnelle Klicks im Agentenfenster). Ungesendeter Text bleibt geschützt.
- Klick auf einen Agenten-Chip öffnet den Agenten der Aufgabe; Chips im Detail-Panel (Draft, Mergestatus, Agent) erklären sich beim Klick.
- Auf dem Handy lag die Abschnittsliste der Einstellungen über dem Text (die Regel zum Ausblenden stand vor der Grundregel).

### Nicht gemacht
- Beim Review prüft tinyops noch nicht, ob es einen Punkt schon als Thread gibt, und gibt dem Agenten die offenen Threads nicht mit.
- Ein MR aus einem Fork lässt sich reviewen (der Agent holt `refs/merge-requests/N/head`), ist aber nicht gegen ein echtes GitLab geprüft.

## [0.41.1]

Gleicher Inhalt wie 0.41.0. Für v0.41.0 gab es kein Release: Auf GitHub ist kein git-Name eingetragen, und vier Tests zum Übernehmen brauchten einen. Der Tag v0.41.0 bleibt stehen, das Release ist dieses.

### Behoben
- Merge, Rebase und Cherry-Pick: Kennt git deinen Namen für Commits nicht, sagt tinyops jetzt, wie du ihn einmal einträgst, statt der rohen git-Meldung.
- Die Tests zum Übernehmen tragen in ihrem Test-Repo einen eigenen Namen ein und prüfen die Meldung ohne Namen.

## [0.41.0]

Auf deinen Wunsch vom 23.11.: den Branch eines Agenten in den Feature-Branch des Tickets übernehmen, direkt aus dem Detail-Panel.

### Neu
- **«Übernehmen in …»** am Branch eines Agenten (und an jedem Branch ohne MR, wenn die Aufgabe weitere Branches hat). Das Ziel ist vorgewählt: der Branch des MR, sonst der nächste Branch der Aufgabe.
  - **Vorschau:** die Commits, die dazukommen (älteste zuerst, schon übernommene markiert), Umfang, ob Konflikte zu erwarten sind (`git merge-tree`), ob Fast-Forward geht.
  - **Vier Wege:** Fast-Forward (nur wenn der Ziel-Branch nichts Eigenes hat), Rebase (die Commits obendrauf, gerade Geschichte), Merge (mit Merge-Commit), Cherry-Pick (nur die angehakten Commits).
  - **Sicher:** Vorher holt tinyops beide Branches (`git fetch`, nur lesend). Gearbeitet wird in einem eigenen Worktree, dein Arbeitsordner wird nicht umgeschaltet. Der Ziel-Branch rückt nur vor, er wird nie umgeschrieben. Ist er bei dir ausgecheckt, wird er dort nachgezogen. Hat er dort geänderte Dateien oder ist dein lokaler Stand von GitLab abgewichen, passiert nichts, mit Grund.
  - **Konflikt:** Entweder wird alles zurückgenommen, oder der Worktree bleibt stehen und öffnet sich in IntelliJ. Nach dem Lösen «Abschliessen», oder «Abbrechen».
  - **Push:** macht tinyops nie. Das Ergebnis nennt, wie weit dein Branch vor GitLab ist, mit dem Push-Befehl zum Kopieren.
  - Jede Übernahme steht im Verlauf. Gekoppelte Geräte können das nicht.

### Behoben
- Auf Handy-Breite liess sich die Seite Einstellungen um ein paar Pixel seitlich schieben, wenn der Pfad zur Dienst-Datei lang ist (unter «Update und Dienst»). Er bricht jetzt um. Der Test dafür nennt bei einem Fehler, was übersteht.

### Grenzen
- Getestet mit echtem git gegen ein lokales Test-Repo, nicht gegen dein GitLab.
- Liegt der Agent-Branch nur auf dem Agenten-Rechner, muss der Agent ihn erst pushen (Einstellungen → Agenten → «pusht seinen Branch»). tinyops sagt das dann.
- Cherry-Pick eines Commits, der schon drin ist, bricht ab. Solche Commits sind in der Vorschau markiert und nicht angehakt.

## [0.40.0]

Agenten: weiterführen in derselben Sitzung, vier Rollen mit Kreislauf zurück ans Entwickeln. Dazu, auf deinen Wunsch vom 23.11., Update aus dem Panel und tinyops als Dienst unter Linux.

### Neu
- **Gespräch mit dem Agenten in derselben Sitzung** (Wunsch vom 18.11., Klärung zu `r36-01`): Unten im Lauf «Nachricht an …». Der Agent setzt seine Sitzung fort, im selben Ordner auf demselben Branch, mit allem, was er vorher gelesen und getan hat. Nachfragen («Warum so?») gehen genauso wie Aufträge. Über dem Ergebnis steht das «Gespräch»: dein Auftrag, deine Nachrichten, Rückfragen und die Antworten des Agenten, Runde für Runde.
  - Claude Code startet mit `--session-id` und macht mit `--resume` weiter. Codex: `codex exec resume`. Vibe: `--resume` oder `--continue`. Goose: `--name … --resume`. opencode: `--continue`.
  - Geht das nicht (anderer Agent, eigener Befehl, Ordner weg, Lauf vor 0.40), startet wie bisher ein neuer Lauf mit Zusammenfassung. Der Grund steht neben dem Eingabefeld («neue Sitzung»).
- **Vier Rollen und der Kreislauf** (Schwerpunkt 2 vom 20.11.): Oben im Lauf stehen Planen, Entwickeln, Review und Test mit eigener Farbe, ihrem Agenten und dem Stand, dazu die Runde.
  - Aus Review und Test: «↺ Zurück ans Entwickeln» schickt den Befund mit deiner Notiz in die Sitzung des Entwicklers. Ein Klick, kein Kopieren, kein Dialog.
  - Aus Entwickeln: «Zurück ans Entwickeln» mit einem Satz geht direkt an ihn zurück (bisher: Dialog «Nachbessern lassen»).
  - Nach dem Nachbessern: «Erneut prüfen lassen». Derselbe Reviewer prüft in seiner Sitzung, sein Ordner wird auf den neuen Stand des Entwicklers vorgespult. Geht das nicht (anderer Rechner, andere Isolation), öffnet sich der gewohnte Dialog.
- **Git-Benutzer je Agent** (Wunsch vom 18.11.): Einstellungen → Agenten → Git-Name und Git-E-Mail. Die Commits des Agenten tragen sie, auch auf entfernten Rechnern.
- **Update aus dem Panel** (Wunsch vom 23.11.): tinyops sieht alle 6 Stunden nach, ob es ein neueres Release gibt (nur lesend). Oben steht dann «tinyops … ist da», mit «Was ist neu?» und «Jetzt aktualisieren». Das Update läuft wie beim Start über `start.py` (holen, Selbsttest, bei Fehlern zurück). Danach startet tinyops neu und die Seite lädt von selbst. Nicht aktualisiert wird mit geänderten Dateien oder auf einem Branch, mit Grund. Gekoppelte Geräte dürfen das nicht.
- **tinyops als Dienst unter Linux** (Wunsch vom 23.11.): Einstellungen → Update und Dienst → «Als Dienst einrichten und neu starten», oder `python3 server.py --install-service`. Ein Benutzer-Dienst (`systemctl --user`, kein sudo) startet tinyops bei der Anmeldung und nach einem Absturz. Ohne Anmeldung erst nach `loginctl enable-linger $USER`; das steht dabei.

### Geändert
- «Umsetzen» heisst jetzt «Entwickeln», wie die Rolle.
- «Weiterführen» heisst «Nachricht an …» mit «Senden».
- Der Freigabe-Kasten bei Review und Test fragt jetzt: Gibt es etwas zu verbessern? Dann zurück ans Entwickeln, sonst freigeben.

### Entfernt
- Der alte Anfrage-Parameter `prereview` (Vorprüfen aus 0.27). Review geht seit 0.31 über die Phase, mit `parent`. Die Antwort nennt den geprüften Lauf jetzt `review_of`.

### Intern
- **`agents.py` aufgeteilt** (1'787 → 925 Zeilen): `agent_rules.py` (Konfiguration, Rollen, Phasen, Leitplanken), `agent_cmd.py` (Aufruf der Programme, Sitzungen, Git-Benutzer), `agent_scripts.py` (Shell-Skripte eines Laufs), `agent_ssh.py` (Verbindung, Prüfen), `agent_talk.py` (Gespräch). `agents` gibt alle Namen weiter.
- Lauf-Tabelle: neue Spalten für Sitzung, Kette und Gespräch (`session`, `resume_of`, `next_run`, `ask`, `reply`, `fresh`).
- Tests: `test_v40` spielt Gespräch, Zurück ans Entwickeln und Erneut prüfen mit einem Ersatz für Claude Code durch, mit echtem git. `test_updater` prüft Update, Rückfall und Dienst mit einem Mini-Repo und einem Ersatz für `systemctl`.

### Grenzen
- Fortsetzen ist gegen Nachbauten der Programme geprüft, nicht gegen Claude Code, Codex oder Vibe selbst. Ob Vibe seine Sitzungskennung im Streaming nennt, ist nicht dokumentiert. Ohne Kennung nimmt tinyops `--continue`, die letzte Sitzung im Ordner.
- «Jetzt aktualisieren» gibt es ab dieser Version. Der erste echte Durchlauf ist also das Update auf 0.41.
- Den Dienst habe ich mit einem Ersatz für `systemctl` getestet, nicht auf einem echten Ubuntu.
- Doppelte Stile und Dialog-Muster sind weiter nicht zusammengeführt.

## [0.39.0]

Oberfläche zerlegen, dazu drei Korrekturen aus deinen Berichten vom 20.11.

### Neu
- **QR-Code beim Koppeln** (Prüfbericht `r36-05`): Einstellungen → App und Handy → «Code erzeugen» zeigt neben dem Code einen QR-Code. Die Handy-Kamera öffnet damit die Kopplungsseite, der Code steht schon im Feld; du tippst nur noch «Koppeln». Der Code steht hinter `#` in der Adresse: Er geht nicht übers Netz und landet in keinem Log, und die Seite nimmt ihn gleich wieder aus der Adresse. Erzeugt ohne Fremdbibliothek (`qr.py`). Ohne eingetragene Adresse fürs Handy gibt es keinen QR-Code.

### Geändert
- **Agentenfenster als Seitenpanel** (Nutzungsbericht: 182 Klicks, 24 Wutklicks im Dialog): Zuweisen und Lauf öffnen sich rechts. Fokus und Listen bleiben daneben bedienbar, ein Klick daneben schliesst nichts mehr. × oder Esc schliessen. Ab 2'300 px Breite steht es neben dem Detail-Panel statt darüber. Kommt es aus einem anderen Dialog (z. B. Workspaces), öffnet es wie bisher darüber.
- **Klicks im Detail-Panel tun etwas** (30 tote Klicks): Branch-Code und Namen von Repo und Branch kopieren beim Klick, Chips mit Erklärung zeigen sie, der Titel eines MR öffnet ihn.

### Intern
- **Oberfläche zerlegt:** `static/index.html` (5'155 Zeilen) ist jetzt `index.html` (nur HTML), `app.css` und 16 Dateien in `static/js/`, je Ansicht eine, dazu Bausteine (`core.js`: API, Meldungen, Kopieren, Speicher, Felder, Dialoge, Markdown, Piktogramme; `help.js`: Hilfe). Keine Datei hat mehr als 900 Zeilen.
- Ohne Build-Schritt: `ui.py` setzt die Teile beim Start wieder zu einer Seite mit einem Skript zusammen, genau wie bis 0.38. Darum bleibt das Verhalten gleich, und der Offline-Cache der App braucht nichts Neues.
- Ein Test prüft, dass jede Datei in `ui.py` steht, keine 1'200 Zeilen erreicht und das Skript fehlerfrei ist.
- Ein Zeit-Test schlug kurz vor Mitternacht fehl (die Fokus-Sitzung endete am nächsten Tag). Er startet jetzt um 10 Uhr.

### Prüfliste
- `r37-01` und `r38-01` (Arbeitstag nach dem Umbau) gehen in `r39-01` auf, `r36-05` (Koppeln) in `r39-02`.

### Nicht gemacht
- Doppelte Stile und Dialog-Muster sind noch nicht zusammengeführt. Das hätte sichtbare Unterschiede gebracht; es kommt mit den Oberflächen-Änderungen in 0.40 und 0.41, wo die Dialoge ohnehin neu gebaut werden.

## [0.38.0]

Server zerlegen II. Ein reines Refactoring: Für dich ändert sich nichts. `server.py` hat noch 743 Zeilen (vor 0.37: 5'301).

### Geändert
- **App in neun Bereiche geteilt**, je ein Modul `area_*.py`:
  - Übersicht und Sync
  - Tickets, Board und Ideen
  - Agenten-Anbindung
  - Zeit und BCS
  - Fokus
  - Prüfen
  - Workspaces
  - Microsoft 365
  - IntelliJ und Review-Umgebung
- `server.py` behält nur den Kern: Config anwenden, Clients, Speicher, Audit, Start. Standardwerte und Config-Hilfen liegen in `config.py`.
- **Grenzen sichtbar:** Jeder Bereich nennt in `USES`, welche Methoden anderer Bereiche er aufruft. `tests/test_areas.py` prüft, dass es genau diese sind, dass keine Methode doppelt steht und dass die Grössen eingehalten sind (`server.py` unter 1'500, jeder Bereich unter 1'000 Zeilen).
- Ehrlich: Die Bereiche teilen sich weiter `self` (Config, Speicher, Audit, Cache). Sie sind Mixins, keine Dienste mit eigenem Zustand. Die Querzugriffe sind jetzt aber aufgeschrieben und geprüft; die Übersicht (Sync) braucht als einzige fast alle anderen.
- `agents.py` und `settings.py` sind noch grösser als 1'000 Zeilen. Sie kommen mit 0.40 und 0.41 dran.

### Prüfliste
- `r21-06` (Windows-Start) ist in `r211-03` aufgegangen.

## [0.37.1]

### Behoben
- **Linux-Launcher startete tinyops nicht** (auf einem neuen PC mit Python 3.14): «`import ssl` … version `OPENSSL_3.3.0` not found». Der gepackte Launcher gab den Pfad zu seinen mitgepackten Bibliotheken (`LD_LIBRARY_PATH`) an das System-Python weiter, das dann eine ältere OpenSSL lud. Jetzt setzt er den Pfad für alle Kindprozesse (Python, git, Browser) zurück; unter macOS ebenso `DYLD_LIBRARY_PATH`.
- Ausweg mit älteren Launchern: `python3 ~/.local/share/tinyops/app/start.py` oder `python3 tinyops-launcher.pyz`.

## [0.37.0]

Server zerlegen I. Ein reines Refactoring: Für dich ändert sich nichts. `server.py` ist um 1'500 Zeilen kürzer (5'301 → 3'794).

### Geändert
- **Eigene Module statt einer grossen Datei:**
  - `routes.py`: der HTTP-Teil mit Zugang (Host, Token, gekoppelte Geräte) und einer **Routentabelle** statt der langen if-Kette. Eine neue Route ist eine Zeile.
  - `gitlab_client.py`, `jira_client.py`, `httpclient.py`: die Clients.
  - `demo.py`: die Demo-Daten.
  - `ideas.py`: die Ideenbox.
  - `common.py`: was alle brauchen (Fehlerarten, Zeit, Jira-Keys, Secrets).
- Die Namen bleiben über `server` erreichbar, damit Werkzeuge und Tests nicht brechen.
- Verbindungstests in den Einstellungen laufen über eine kleine Tabelle statt sieben gleicher Blöcke.

### Neu (für die Entwicklung)
- **Sicherheitsnetz für das Zerlegen:** `tests/test_routes.py` ruft 74 Routen auf und vergleicht Status, Typ und Form der Antwort mit einem Schnappschuss von vor dem Umbau. Ein zweiter Test passt auf, dass `server.py` nicht wieder wächst.

### Behoben
- Zwei UI-Tests waren wackelig, wenn die Liste beim Abgleich neu gezeichnet wurde.

## [0.36.3]

### Behoben
- **Detail-Panel, «MRs und Branches»:** Die Knöpfe (MR, Pipeline, IntelliJ, Offene Punkte …) lagen über den Chips und verdeckten sie. Sie stehen jetzt in einer eigenen Zeile darunter.
- «Draft» stand bei Draft-MRs doppelt (Draft-Markierung und Merge-Status von GitLab). Jetzt nur einmal.

## [0.36.2]

### Neu
- **Kopplung für die eigene App** (Entscheide E9–E11 vom 16.11.): Die React-PWA aus dem eigenen Repo koppelt sich mit demselben Einmal-Code wie das Handy. Sie bekommt ein Geräte-Token und schickt es als `Authorization: Bearer …`. tinyops beantwortet ihre Anfragen über CORS, aber nur für die Adressen unter Einstellungen → App und Handy → «Adressen der eigenen App». Je Instanz eigene Geräte und Tokens.

### Geändert
- Entscheide zusammengeführt: Die Einträge vom 16.11. (E5–E11) stehen wieder vollständig drin. Meine neuen vom 17.11. heissen **E12** (Agenten pushen ihren Branch) und **E13** (Kopplung je Gerät), statt mit E9/E10 zu kollidieren.

## [0.36.1]

### Behoben
- **Handy: Fokus liess sich seitlich verschieben** (im CI 409 statt 390 px, seit 0.35.1). Die Aufgabe oben und die Liste machen die Spalte nicht mehr breiter als den Bildschirm.
- Der UI-Test für den Verbindungshinweis war wackelig, wenn andere Anfragen dazwischen gelangen.

## [0.36.0]

Noch eine Version vor dem Umbau, auf deinen Wunsch: deine Wünsche und der Nutzungsbericht vom 17.11., dazu tinyops als App mit Handy-Kopplung. Der Plan ab «Server zerlegen» rückt um eine Version nach hinten.

### Neu
- **Lauf weiterführen** (Wunsch): Unten im Lauf schreibst du, wie es weitergehen soll, und «Weiterführen» startet sofort einen neuen Lauf auf demselben Branch. Offene Kriterien und fehlgeschlagene Belege gehen automatisch mit. «Mit Vorschau …» zeigt vorher den ganzen Prompt.
- **Entscheidungen** (Wunsch):
  - Der Agent fragt mit `tinyops-ask -d` und wartet, statt zu raten.
  - Schreibt er «Offene Entscheidungen» in den Bericht, stehen sie im Lauf mit Antwortfeldern; deine Antworten gehen mit dem nächsten Lauf an ihn.
  - Getroffene Entscheidungen stehen im Review und in der MR-Beschreibung.
- **Agenten** (Wunsch):
  - **Rollen** je Phase als Befehl am Anfang des Prompts, z. B. `/planner`, `/developer`, `/reviewer`, `/tester` für eigene Slash-Befehle auf dem Agenten-Rechner. «Weiter mit …» wählt den Agenten mit passender Rolle vor.
  - **Push:** je Agent einschaltbar. Er pusht am Ende genau seinen Lauf-Branch, nie main, master, develop oder release/*. tinyops selbst pusht weiter nie.
  - **Kontingent:** Jeder Agent hängt an einem Abo (Claude, Codex, Mistral). Die Auswahl zeigt, wie viel davon noch frei ist.
  - **Ziehen:** Agenten stehen in der Seitenleiste und lassen sich auf eine Aufgabe im Fokus oder im Board ziehen.
- **Fokus-Aufgabe als Arbeitsfläche** (Wunsch): Die oberste Aufgabe zeigt «Worum es geht» und «Fertig, wenn» aus dem Ticket, rechts Teilschritte zum Abhaken und die Agenten. Bei Helpdesk-Tickets die Beschreibung.
- **Helpdesk → Jira** (Wunsch): «Jira-Ticket daraus anlegen» im Fokus und im Panel. Entwurf mit Link, Problem und Kriterien, Hinweis auf Kundendaten, Anlegen nur mit Bestätigung. Das Helpdesk-Ticket bleibt unverändert; tinyops merkt sich den neuen Key.
- **tinyops als App:** «Als App installieren» unter Einstellungen → App und Handy. Am Rechner ein eigenes Fenster, auf dem Handy über eine eigene Adresse (z. B. Tailscale) und **Kopplung je Gerät** mit Einmal-Code. Von aussen sieht tinyops nur, wer gekoppelt ist; gekoppelte Geräte ändern keine Einstellungen und lassen sich jederzeit entfernen.

### Behoben
- **Agentenfenster:**
  - Es baute sich bei laufenden Agenten alle 4 s neu auf, Klicks gingen verloren (20 Wutklicks im Bericht). Jetzt läuft nur das Log nach.
  - Jeder Dialog hat oben rechts ein ×, das beim Scrollen sichtbar bleibt (Wunsch: «Agenten-Fenster braucht einen Close-Button»). Ein Klick daneben schliesst ihn, ausser etwas Eingetipptes ginge verloren.
- **BCS nicht erreichbar:** Bisher wartete die Zeit-Ansicht bis über eine Minute (35× im Bericht, Median 73 s). Jetzt höchstens 8 s, danach eine Minute Pause mit klarer Meldung und «nächster Versuch in …». Die Tagesansicht wird 30 s zwischengespeichert.
- **Fetch «kennt der letzte Scan nicht»** (7× im Bericht): tinyops liest Workspaces in diesem Fall selbst neu ein.
- **Zurückgeschickte Reviews** (Wunsch): Hast du in GitLab Änderungen angefordert, kommentiert oder freigegeben, oder ist der MR wieder Entwurf, steht er unter «Wartet» statt bei deinen Reviews. Fordert der Autor das Review neu an, ist er wieder da.
- War tinyops kurz weg, holt das Panel nach dem Wiederverbinden gleich den ganzen Stand.

### Geändert
- Nachbessern heisst jetzt «Weiterführen». Dein Text geht als eigener Abschnitt «Auftrag des Menschen» an den Agenten, mit Zeilenumbrüchen.
- Prüfliste: `r20-07`, `r20-08`, `r24-01`, `r24-02` und `r21-01` sind abgelöst, weil neuere Punkte dasselbe prüfen.

## [0.35.1]

Korrekturen nach deinem Test am 16.11.

### Behoben
- **Spielstand fehlte im Fokus:** Eine Config, die vor 0.35 gespeichert wurde, kennt den Schalter «score» nicht. Der Server las das als «aus», die Einstellungen zeigten «an». Jetzt gilt ein fehlender Schalter als Standard, der Spielstand ist wieder da.
- **BCS-Token liess sich nicht speichern** (seit 0.29): Der Secret-Speicher kannte den Namen `bcs_token` nicht und hatte stattdessen noch das alte `mcp_token`.

### Neu
- **Zugänge auf einen Blick:** Ganz oben in den Einstellungen, zugeklappt, eine Zeile mit allen gespeicherten Tokens. Fehler und Fehler beim letzten Abgleich sind rot. Aufgeklappt siehst du je Token den Zustand, woher es kommt (Schlüsselbund, Datei, Umgebung) und «Ändern» oder «Eintragen».
- **BCS-Middleware im eigenen Netz:** Mit dem Haken «Middleware im eigenen Netz» geht auch eine private Adresse, z. B. der Windows-Host deiner VM. Öffentliche Adressen bleiben gesperrt. Die Hilfe zeigt zwei Wege, bei denen 127.0.0.1 bleibt: WSL mit `networkingMode=mirrored` oder ein SSH-Tunnel.

### Geändert
- Der Schalter für den Spielstand steht jetzt unter Einstellungen → **Fokus** (bisher «Weiteres»). Der Abschnitt heisst «Fokus: Bereiche, Wochenziel, Spielstand».

## [0.35.0]

Weniger Begriffe (E3, E4) aus dem Plan, dazu tote Klicks, Fehler und der Worktree-Wunsch aus deinem Nutzungsbericht und dem Verlauf vom 16.11.

### Behoben
- **«Panel nicht erreichbar»** (5× im Nutzungsbericht): Ist tinyops kurz weg, kommt keine Fehlermeldung mehr bei jedem Abgleich. Oben steht ein Hinweis mit Countdown, das Panel verbindet sich selbst wieder (2, 3, 5, 10, 20, dann alle 30 s) und hat «Jetzt verbinden».
- **Board: Aufgabe aus der letzten Kategorie nehmen** endete im Verlauf mit einem Fehler. Jetzt fragt tinyops, ob ein tiny-Ticket zurück in den Ideenpool soll. Nein ändert nichts.
- **Workspaces: «Fetch» fehlgeschlagen** zeigte die rohe git-Ausgabe. Jetzt steht dort kurz, was fehlt: SSH-Schlüssel, Netz oder Rechte.
- **Prüfen: doppelte Häkchen** (im Verlauf zweimal derselbe Eintrag): Ein Doppelklick auf ok oder Fehler sendet nur einmal, die Anzeige wechselt sofort.
- Ein Speichern ohne Änderung landet nicht mehr als leerer Eintrag im Verlauf.

### Neu
- **Worktrees in Workspaces** (dein Wunsch: «AI creates worktrees»): Zahl oben, Filter «Worktrees», alte und saubere Worktrees sind markiert. «Entfernen» geht nur, wenn der Worktree sauber ist und sein Commit noch auf einem Branch oder Remote liegt.
- **Tote Klicks weg** (Nutzungsbericht):
  - Prüfen: Klick auf den Text eines Punkts öffnet eine Notiz, Klick auf einen Befehl kopiert ihn (27 tote Klicks auf Text und «erwartet»).
  - KI-Tempo in der Seitenleiste öffnet die Details zum Kontingent (16 tote Klicks, 3 Wutklicks).
  - Bereiche in der Seitenleiste starten eine Sitzung dafür.
  - Die Zahlen oben in Workspaces filtern die Liste.

### Geändert
- **E3 Spielstand:** eine Karte im Fokus, ohne Level-Balken. Neu abschaltbar unter Einstellungen → Weiteres → «Spielstand»; dann auch keine XP-Meldungen.
- **E4 Begriffe:** «Fokus» (woran du bist, mit Sitzung) und «Bereiche» (Wochenziel). Aus «Fokusbereiche» wird «Bereiche und Wochenziel», aus «Fokus-Modus» der Knopf «Vollbild», die Leiste heisst nicht mehr eigens.
- Ungenutzte Ansichten bleiben vorerst sichtbar: sieben Tage Nutzung reichen dafür nicht (siehe Roadmap, «Auswertung 16.11.»).

## [0.34.0]

Doppelungen I aus dem Plan, dazu Korrekturen und Wünsche aus deinem Prüf- und Nutzungsbericht vom 16.11.

### Behoben
- **Helpdesk-Ticket anheften** (Prüfpunkt r23-04, «öffnen sich nur im neuen Tab»): Tickets aus der Queue und aus «Ich beobachte» liessen sich nicht anheften, im Panel gab es nur «Im Helpdesk öffnen». Jetzt gehen Anheften, Zeit und Fokus-Sitzung für jedes Helpdesk-Ticket, das tinyops kennt. Zuweisen bleibt im Helpdesk.

### Neu
- **«Ausprobieren …» am MR** (im Fokus-Detail, beim Testen neben «In IntelliJ öffnen», in den Listen):
  - Prompts kopieren (Review-Brief, Smoke-Test, Repro-Test)
  - git-Befehle kopieren
  - In IntelliJ öffnen
  - Review-Umgebung starten, stoppen und öffnen, oder ihre Befehle kopieren

  So geht es auch ohne eingerichteten Agenten (Entscheid E2).
- **Review-Umgebung vorbefüllt:** tinyops erkennt Compose-Dateien und Dockerfile in deinem Checkout und schlägt «Docker Compose mit …» vor. Die Befehle sind vorbefüllt und bleiben anpassbar.
- **Umsysteme zusammenklicken:**
  - Wählbar sind PostgreSQL, MariaDB, Redis, ActiveMQ Artemis, RabbitMQ, Mailpit und andere Repos aus Workspaces mit Dockerfile.
  - tinyops schreibt daraus eine Compose-Datei in seinen Datenordner, nie ins Repo, und gibt sie mit `-f` dazu (neuer Platzhalter `{compose_files}`).
  - Umsysteme bekommen keine Ports nach aussen und sind unter ihrem Namen erreichbar.
- **Checkout automatisch aus Workspaces:** Ist bei einem Projekt kein Pfad eingetragen, nimmt «In IntelliJ öffnen» den Checkout aus Workspaces, dessen Remote passt. Worktrees zählen dabei nicht.

### Geändert
- Die Review-Umgebung von Agenten-Läufen und MRs läuft über denselben Weg. Ihr Zustand steht in einer eigenen Tabelle, Läufe aus 0.32/0.33 werden weiter gelesen.
- `usage.py` heisst jetzt `aiquota.py` (Rest-Kontingent der KI-Abos), damit es nicht mit der UI-Nutzung (`ux.py`) verwechselt wird.
- Der Smoke-Test-Prompt prüft die Review-Umgebung statt eines Kubernetes-Namespaces.

### Entfernt
- **Projectron-Export** (E1, gebucht wird nur über BCS): Wrapper-URL, Token, «Senden», «Beim Bestätigen sofort senden», `GET /api/time/export`, `POST /api/time/result` und der Verbindungstest. Der Verbindungstest war mit 8 s die langsamste Antwort im Nutzungsbericht. Bisherige Entwürfe bleiben lesbar, alte Einstellungen werden beim Speichern entfernt.
- **Alte Testumgebung je MR** (E2):
  - Weg sind Helm-Deploy und Abbau, die Test-Jobs, die alten Agenten-Knöpfe pro MR und der Schalter «Testumgebungen» unter Weiteres.
  - Ebenso die Einstellungen `kube_context`, `namespace_prefix`, `deploy_command`, `teardown_command`, `job_timeout` und `agent_command`.
  - Der Fehler «kube_context fehlt» aus dem Nutzungsbericht kann nicht mehr auftreten.
  - `deploy/` bleibt: Damit betreibst du tinyops selbst in Kubernetes, das hat mit der Testumgebung nichts zu tun.

## [0.33.0]

Das erste Release des Plans 0.33–0.45: absichern, bevor aufgeräumt wird. Keine neuen Funktionen.

### Neu
- **UI-Tests im Repo** (`tests/test_ui.py`): Playwright spielt die Oberfläche im echten Browser gegen den Demo-Server durch. Dazu gehören:
  - alle Ansichten
  - Handy-Breite ohne seitliches Scrollen
  - Tasten j/k/Enter/n/i/Esc
  - Detail öffnen und schliessen (auch per Klick daneben)
  - Anheften mit Zeit und Pause
  - Fokus-Sitzung mit Parken, Klein machen und Wieder öffnen
  - Agenten-Zyklus von Planen bis zur Freigabe mit «Kurz vorab»
  - Testsitzung in Prüfen
  - Hilfe in jedem Einstellungsabschnitt

  Jeder JavaScript-Fehler lässt den Test scheitern. Sie laufen auf GitHub bei jedem Push mit. Ohne Playwright werden sie übersprungen.
- **Prüfliste mit `[auto: …]`:** Punkte, die ein automatischer Test prüft, sind so markiert. Sie zählen nicht als offen, kommen nicht in «Als Nächstes testen» und stehen je Abschnitt zugeklappt unter «… prüft ein automatischer Test». Ein Test stellt sicher, dass jede Markierung auf einen echten Test zeigt.
- **`docs/DECISIONS.md`:** getroffene und offene Entscheide (E1–E8) mit Empfehlung und Termin.

### Geändert
- **Prüfliste: 187 statt 198 Punkte, davon nur noch 59 von Hand:**
  - 128 Punkte prüft jetzt ein automatischer Test.
  - Verbindungstests, BCS-Buchen, Microsoft-365-Anmeldung, die Windows-Punkte und das KI-Kontingent sind je zu einem Punkt zusammengefasst.
  - Zwei Punkte zur Oberfläche vor 0.31 («Vorprüfen lassen», «Ergebnis des Agenten prüfen») sind entfernt.
  - Ebenso entfernt sind die Prüfung von GitHub Actions und Release: Ohne grüne Tests entsteht kein Release.
- Einstellungen → Weiteres hat jetzt auch eine Hilfe. Der neue UI-Test hatte sie als fehlend gemeldet.

## [0.32.1]

Gleicher Inhalt wie 0.32.0. Der Tag v0.32.0 zeigt auf einen Stand, dessen Zeit-Tests kurz nach Mitternacht fehlschlugen. Deshalb gab es dafür kein Release.

### Behoben
- Selbsttest und Zeit-Tests prüfen den Zeitentwurf an einem festen Tag (gestern) und hängen nicht mehr von der Uhrzeit ab.
- Prüfen: Bei einem Patch-Release gilt der Abschnitt derselben Minor-Version als aktuell (zuerst in «Als Nächstes testen»).

## [0.32.0]

### Neu
- **Begründen im Bericht, nicht im Code.** Neue Leitplanke in jedem Umsetzen-Prompt: Jede geänderte Datei bekommt im Bericht eine Zeile «Datei – was – warum». Keine Kommentare nur fürs Review, keine auskommentierten Zeilen. Der Bericht hat jetzt feste Abschnitte: Kurz, Was und warum, Zuerst ansehen, Getestet, Bewusst nicht gemacht.
- **Hinweis bei Kommentar-Rauschen.** tinyops zählt neue Kommentarzeilen je Datei im Diff. Ab fünf zeigt der Freigabe-Kasten einen Hinweis.
- **«Kurz vorab» im Lauf.** Oben im Ergebnis, in zwei Minuten lesbar: was jetzt anders ist, jede Datei mit +/− und der Begründung aus dem Bericht (oder «Keine Begründung»), wo anfangen, Kriterien und Belege auf einen Blick. Der ganze Bericht ist aufklappbar.
- **Als MR-Beschreibung kopieren.** Für Reviewer im Team: Worum es geht, Was und warum je Datei, Zuerst ansehen, So testest du (Schritte und Belege), Akzeptanzkriterien als Checkliste. tinyops erstellt keinen MR und pusht nicht.
- **Ausprobieren.** Im Lauf:
  - «In IntelliJ öffnen» holt den Branch des Agenten (lokal oder per SSH vom Agenten-Rechner) in deinen Checkout und legt daneben einen eigenen Worktree an. Dein Arbeitsstand bleibt unberührt.
  - «Befehle kopieren» gibt dir `git fetch`/`git switch` zum Selbermachen, dazu den Push-Befehl für das Team.
  - **Review-Umgebung** je Projekt (Docker Compose, Kubernetes oder eigene Befehle): starten, stoppen und öffnen per Klick, mit Name und Port je Lauf. Nur auf deinen Klick, auf diesem Rechner. Einstellungen → IntelliJ und Review-Umgebung.
- **Piktogramme für Repo und Branch.** Jedes Repo hat ein eigenes Muster, jeder Branch einen kleinen Git-Graphen in eigener Farbe. Die Form der Commits zeigt die Art: Kreis für feature, Raute für fix/bug/hotfix, Quadrat für agent. Gleicher Name heisst überall gleiches Bild: im Fokus, in den Listen und im Lauf.
- **Fokus klarer.** Titel grösser, darunter Repo und Branch als Piktogramm mit Namen.

## [0.31.0]

### Neu
- **Agenten-Zyklus: Planen → Umsetzen → Review → Test.** Jede Phase ist ein eigener Lauf mit eigener Vorlage und endet mit deiner Freigabe. Die Leiste oben im Agenten-Dialog zeigt, wo das Ticket steht.
  - **Planen:** Der Agent liest nur und schreibt einen Plan (Ziel, Schritte mit Dateien, Tests, Umfang, Risiken). Erst wenn du ihn freigibst, kann umgesetzt werden. Der Plan geht als Zitat in den Umsetzen-Auftrag.
  - **Umsetzen** wie bisher, bei kleinen Aufgaben auch ohne Plan.
  - **Review:** Ein zweiter Agent liest das Ergebnis auf demselben Branch und ändert nichts. Ersetzt «Vorprüfen lassen».
  - **Test:** Tests ausführen, fehlende ergänzen, Schritte für deinen Test von Hand beschreiben. Produktionscode bleibt unberührt.
  - **Freigeben** geht erst, wenn alle Prüfpunkte abgehakt sind. **Zurückgeben** braucht einen Satz, was anders werden soll. Er geht direkt in «Nachbessern lassen».
  - Der nächste Schritt im Fokus kennt die Phasen: «Umsetzen prüfen und freigeben (Prüfpunkte 2 von 6)», «Review starten», «Nachbessern lassen».
- **Prüfpunkte von Hand je Lauf.** Fürs Review: Diff ganz gelesen, Umfang passt, Tests passen, jedes Akzeptanzkriterium. Für den Test: die Schritte, die der Agent mit dem neuen `tinyops-manual "Schritt" "Erwartet"` beschreibt, plus «Im laufenden System ausprobiert». Abhaken mit optionaler Notiz.
- **Leitplanken in jedem Prompt.** Klein halten (Standard: höchstens 8 Dateien, etwa 300 Zeilen), nur was die Aufgabe verlangt, einfach vor clever, Test zu jeder Verhaltensänderung, kleine Commits, Bericht für das Review. In Planen und Review zusätzlich: nichts ändern. Werte und eine eigene Team-Regel unter Einstellungen → Coding-Agenten → Leitplanken. Geht ein Ergebnis darüber, zeigt der Lauf einen Hinweis.
- **Prompts lesbar und kopierbar.** Alle Vorlagen sind jetzt Markdown mit klaren Abschnitten. Im Dialog «Ansehen» (gerendert) oder «Bearbeiten» (Text), dazu «Kopieren». Den gesendeten Prompt eines Laufs gibt es ebenso; Bericht, Plan und Befund des Agenten werden gerendert.
- **Testsitzung in Prüfen.** Oben «Als Nächstes testen»: die nächsten fünf offenen Punkte, dieses Release zuerst. Ältere Releases ruhen, bis du den Haken «ältere Releases ruhen lassen» löst.

### Geändert
- «Vorprüfen lassen» heisst jetzt Review und ist Teil des Zyklus. Der Aufruf mit `prereview` geht weiter.
- Läufe aus früheren Versionen gelten als «Umsetzen».

## [0.30.0]

### Neu
- **Tickets zu Tasks gruppieren.** «Stories in Arbeit» heisst jetzt «Tasks in Arbeit». Gehören mehrere Jira-Tickets in Arbeit zusammen, erscheinen sie als ein Task: im Panel, auf dem Board, im Fokus und in der Detailansicht, mit allen MRs und Branches.
  - **Bug mit Begleitticket:** Der Bug ist der Task, das Begleitticket hängt darunter («+ DLP-132 Aufgabe»).
  - **Story mit Unteraufgaben:** Die Story ist der Task.
  - Zusammen gehören Tickets in Arbeit, die in Jira verknüpft sind. Unter Einstellungen → Jira kannst du die Link-Typen einschränken (z. B. «Relates»). Leer heisst: jeder Link zählt.
  - **Von Hand:** «Gruppieren …» am Task oder in der Detailansicht: einem Task zuordnen, eigenständig machen oder zurück auf automatisch. Von Hand gilt immer vor der Erkennung.
  - Ein Task zählt einmal zum Limit.
- **Wunsch an tinyops:** Im Ideen-Dialog (Taste i) der Haken «Wunsch an tinyops», oder im Ideenfeld mit «tinyops:» beginnen. Der Wunsch landet nicht in der Ideenbox, sondern wörtlich im Nutzungsbericht, mit Ansicht, Version und den letzten Klicks davor. Er wird gespeichert, auch wenn die Erfassung aus ist.
- **Mehr im Nutzungsbericht:**
  - **Version je Sitzung.** «Auffällig» zählt nur noch die neueste Version, damit alte Probleme nicht wieder auftauchen.
  - **Fehlermeldungen**, die das Panel gezeigt hat, als Vorlage: Ticket-Keys, Zahlen und Zitate werden ersetzt. Bei Einstellungen nur die Feldnamen.
  - **Langsame Antworten** über 1,5 s je Endpunkt.
  - **Welche Hilfe** aufgeklappt wurde.
  - **Welche Ansichten** im Zeitraum nie geöffnet wurden.

### Geändert
- **Bugs und andere Typen bleiben sichtbar.** Bisher verschwanden Tickets, deren Typ nicht unter «Vorgangstypen, die beim Limit zählen» stand. Jetzt bleiben sie im Panel und auf dem Board, mit dem Hinweis «zählt nicht».

### Korrigiert
- Ein Klick auf eine Board-Karte öffnete die Details und schloss sie im selben Moment wieder. Jetzt bleiben sie offen.

### Grenzen
- Die Gruppierung ist nur gegen nachgebaute Jira-Daten getestet. Welchen Link-Typ ihr für Begleittickets nutzt, zeigt erst euer Jira.
- Gruppiert werden nur Tickets, die in Arbeit sind. Ein Begleitticket in «Offen» bleibt ausserhalb.
- Ein Agent bekommt den Auftrag aus dem Task-Ticket. Die Beschreibung der Begleittickets geht noch nicht mit.

## [0.29.0]

### Neu
- **In BCS buchen über deine Middleware** (Workflow-API `/api/v1`, nur auf diesem Rechner). Der Ablauf folgt der Middleware:
  1. Entwürfe wie bisher **bestätigen**. Das bucht noch nichts.
  2. Je Entwurf einmal **«BCS-Aufgabe wählen»**: Suche in BCS und «oft gebucht». Mit «für alle DLP-… merken» gilt die Zuordnung fürs ganze Projekt; Fokusbereiche wie «Berufsbildung» bekommen ihre eigene.
  3. **«In BCS prüfen»**: Alle bestätigten Buchungen des Tages gehen gemeinsam in die Vorschau. Warnungen, Kandidaten und ein Probelauf der Middleware stehen im Dialog.
  4. **«In BCS buchen»**: genau ein Versuch, nur mit der Vorschau, die tinyops selbst geprüft hat, und nur, wenn sich seither kein Entwurf geändert hat. Nur «committed» gilt als gebucht.
- **Nie doppelt buchen:** Bricht die Verbindung beim Buchen ab, werden die Entwürfe **«unklar»** und gesperrt. tinyops wiederholt nie von selbst. «Mit BCS abgleichen» liest den Tag: Was dort steht, gilt als gebucht, der Rest geht zurück auf «bestätigt».
- **BCS in der Zeit-Ansicht:** Anwesenheit, in BCS gebucht, nicht verteilt, Wochenstand, Warnungen der Middleware und die Einträge des Tages.
- **Lernende** (nur lesen): Wochen- und Jahressaldo sowie Ferien übrig für die Lernenden, die BCS dir zeigt.
- **Texte vorschlagen:** Das eingestellte Sprachmodell (z. B. Qwen lokal) schlägt kurze Buchungstexte vor. Übernommen wird nur, was du anklickst.
- Selbsttest prüft den BCS-Ablauf gegen die Demo-Middleware.

### Sicherheit
- Nur Adressen auf 127.0.0.1 oder localhost, ohne Proxy. Mitgeschickt wird höchstens das `BCS_API_TOKEN` der Middleware, nie BCS-Zugangsdaten.
- Löschungen schlägt tinyops nie vor. Würde eine Vorschau etwas löschen, bucht tinyops nicht.
- Jeder Schritt steht im Protokoll: Zuordnung, Prüfen, Buchen, Abgleich.

### Grenzen
- Gegen deine echte Middleware ist das nicht gelaufen, nur gegen einen Nachbau nach der Spezifikation 0.7.7 und gegen die Demo.
- tinyops bucht Arbeit als Dauer, ohne Von–bis. Braucht BCS Zeiten, meldet das die Vorschau.
- Der Abgleich erkennt eine Buchung an Aufgabe, Dauer und Text. Wurde sie in BCS inzwischen geändert, gilt sie als nicht gefunden.
- Der MCP-Zwilling der Middleware (`/mcp/v1`) wird nicht benutzt; er wäre der Weg für Agenten wie Goose.

## [0.28.0]

### Neu
- **Microsoft 365 (Mail, Kalender, Teams) über Graph.** Anmeldung als du selbst im Browser mit 2FA (OAuth mit PKCE, Rückleitung auf `http://localhost`), ersatzweise mit Gerätecode. Gespeichert wird nur das Refresh-Token; neu anmelden musst du erst, wenn Microsoft es verlangt.
  - **Heute** im Fokus: deine Termine, der nächste mit «In 8 min», «Beitreten» kurz vor Beginn. Abgesagte und abgelehnte Termine fehlen.
  - **Wartet auf dich:** Mails direkt an dich, nicht von dir, nicht von no-reply und noch nicht beantwortet (Exchange merkt sich die letzte Antwort), dazu alles mit Fähnchen und ungelesene Teams-Chats. Ein Klick öffnet Outlook bzw. Teams.
  - **Termin als Zeit:** Vergangene Termine von heute mit «als Zeit» in die Zeiterfassung übernehmen, auf ein Ticket oder einen Fokusbereich. Gebucht wird wie immer erst nach deiner Bestätigung des Entwurfs.
  - **Fokuszeit im Kalender:** Beim Start einer Fokus-Sitzung «Im Kalender als beschäftigt eintragen». Nur wenn in den Einstellungen erlaubt; dann fragt tinyops `Calendars.ReadWrite` statt `Calendars.Read` an.
  - Die Fokus-Leiste sagt «Termin in 8 min: …», wenn während einer Sitzung ein Termin naht.
- **Review gibt XP:** Gibst du einen MR aus deiner Review-Liste frei, gibt es einmal 20 XP.
- **Agenten mitlesen:** Claude Code läuft mit `--output-format stream-json --verbose`, Mistral Vibe mit `--output streaming`. Der Lauf-Dialog zeigt daraus lesbar, was der Agent tut (Werkzeug, Befehl, Datei, Fehler, Ergebnis). Python-Programme laufen ungepuffert.
- **Vibe-Hinweis:** Ohne `--auto-approve` lehnt Vibe Werkzeugaufrufe ab. Der Dialog warnt, wie bei Claude Code und Codex.
- **Mistral-Abo direkt öffnen:** Link auf admin.mistral.ai/subscription im KI-Kontingent und beim Lesezeichen.

### Korrigiert
- Fehlende Logos wurden alle fünf Sekunden neu angefragt (`/logo/jira`, `/logo/gl` → 404 im Log). Jetzt einmal je Seitenaufruf; `gl` zeigt auf das GitLab-Logo.
- Tote Klicks aus dem Nutzungsbericht: Fundstellen des Geheimnis-Scans kopieren auf Klick «Datei:Zeile»; die Hilfe zu festen Wochenblöcken nennt das Format.

### Grenzen
- Microsoft 365 ist nur gegen einen nachgebauten Graph-Server getestet. Ob eure Richtlinien (Conditional Access, Zustimmung durch Admin) die Anmeldung zulassen, zeigt erst der erste echte Versuch.
- «Wartet auf dich» ist eine Faustregel: Antworten aus einem anderen Programm oder vom Handy erkennt Exchange nicht immer.
- Teams: nur ob ein Chat ungelesen ist, keine Erwähnungen in Kanälen (dafür bräuchte es weitere Rechte).
- Das Streaming-Format von Vibe ist nicht dokumentiert. tinyops zeigt bekannte Felder lesbar, Unbekanntes gekürzt als JSON.
- Wer im tmux mitliest, sieht bei Claude Code und Vibe jetzt JSON-Zeilen statt Text.

## [0.27.0]

### Neu
- **Projekte beim Agenten:** Der Zuweisen-Dialog sieht nach, ob das Projekt im Arbeitsordner des Agenten liegt (lokal oder über SSH). Die Projektauswahl zeigt «fehlt beim Agenten».
  - **Jetzt klonen:** Fehlt ein Projekt, klont tinyops es auf deinen Klick beim Agenten, über SSH oder HTTPS (je Agent einstellbar: «Klonen über»). Der Klon läuft im Hintergrund, Start und Ergebnis stehen im Protokoll (`agent.clone.start`, `agent.clone`).
  - Geklont wird mit den Git-Zugangsdaten des Zielrechners. tinyops gibt kein Token weiter und überschreibt keinen vorhandenen Ordner. Fehlermeldungen nennen den nächsten Schritt (Host-Schlüssel, Deploy-Key, Credential Helper).
  - Liegt im Ordner ein anderes Repository als erwartet, steht das im Dialog.
- **Goose mit Anbieter und Modell je Agent:** Neues Feld «Anbieter» (`GOOSE_PROVIDER`). Leer heisst: Goose nimmt seine eigene Konfiguration, tinyops setzt nur `GOOSE_MODEL`. So gehen mehrere Modelle über denselben Proxy: je Modell ein Agent.
  - Ob ein Modell lokal ist, sagst du je Agent mit dem Haken «sendet Daten an einen Cloud-Anbieter». Nur Agenten ohne Haken dürfen an `restricted`-Projekte.
  - Sieht der Modellname eines «lokalen» Agenten nach einem Cloud-Modell aus (claude, gpt, gemini …), warnt der Dialog, und `restricted`-Projekte bleiben gesperrt.
- **Geheimnis-Scan vor dem Push:** Workspaces prüft ungepushte Commits und offene Änderungen auf Passwörter, Tokens und Schlüssel. Funde stehen am Repo («1 Geheimnis?»), in der Karte «Nicht gepusht» und im Ergebnis eines Agenten-Laufs. Gezeigt werden Datei, Zeile, Regel und Länge, nie der Wert.
- **Vorprüfen lassen:** Aus einem beendeten Lauf startest du einen zweiten Agenten (gut: das lokale Modell), der das Ergebnis nur liest, die Akzeptanzkriterien selbst beurteilt und einen Befund schreibt.
- **Hilfe in den Einstellungen:** Jeder Abschnitt hat eine aufklappbare Anleitung, darunter SSH für Agenten Schritt für Schritt mit den häufigen Fehlern.

### Geändert
- **Fokus-Leiste nur bei laufender Sitzung.** Ohne Fokus-Sitzung gibt es keine Leiste mehr («Jetzt wäre …» und «Zeit läuft» sind weg).
- **Eine Fokus-Sitzung endet von selbst:** zehn Minuten nach der Zeitbox (die Zeit auf der Aufgabe läuft weiter), wenn die Zeit auf eine andere Aufgabe wechselt, oder wenn das Panel länger als die Leerlauf-Minuten nicht erreichbar war. Das Panel sagt dann, warum.
- Ist die Zeitbox vorbei, zählt die Uhr nicht mehr ins Minus: Die Leiste zeigt «vorbei», «+15 min» und «Abschliessen».
- Eine laufende Sitzung gilt als Lebenszeichen: Die Zeit zählt auch, wenn du im Editor arbeitest und das Panel nicht anfasst.

### Grenzen
- Klonen ist nur gegen ein lokales Test-Repository geprüft, nicht gegen dein GitLab und nicht über deine SSH-Verbindung.
- Goose ist nicht mit dem echten Programm gestartet. Welche Anbieternamen dein Goose kennt, zeigt `goose configure`.
- Der Geheimnis-Scan erkennt Muster. Ein Fund kann falsch sein, kein Fund ist kein Freibrief. Neue, noch nicht versionierte Dateien sieht er erst nach `git add`.
- Die Cloud-Erkennung am Modellnamen ist ein Netz für Tippfehler, keine Garantie: Massgeblich bleibt dein Haken je Agent.
- Die Vorprüfung ist ein zweiter Agentenlauf, kein Ersatz für dein Review.

## [0.26.0]

### Neu
- **Auftrag aus dem Ticket:** Weist du einem Ticket einen Agenten zu, liest tinyops Beschreibung, Akzeptanzkriterien und die letzten Kommentare und baut daraus den Prompt.
  - Akzeptanzkriterien kommen aus dem Abschnitt «Akzeptanzkriterien», «Abnahmekriterien», «Acceptance Criteria» oder «Definition of Done» (Jira-Markup oder Markdown) und werden nummeriert: AK1, AK2 …
  - Im Dialog wählst du per Haken, was mitgeht: Beschreibung, Kommentare, jedes Kriterium einzeln. Der Prompt bleibt lesbar und änderbar.
  - Lokale Aufgaben: die offenen Teilschritte sind die Kriterien. Helpdesk-Tickets gehen genauso.
- **Meldung je Kriterium:** Der Agent meldet mit dem neuen `tinyops-ak <Nr> erfüllt|offen|unklar "Beleg"` den Stand jedes Kriteriums. Im Lauf steht je Kriterium Stand und Beleg, auf der Karte «2/3 AK».
- **Änderungen des Laufs:** Commits, geänderte Dateien, Umfang und nicht committete Dateien gegenüber dem Ausgangsstand (Worktree und Export).
- **Nachbessern:** Aus einem beendeten Lauf startest du einen neuen mit den offenen Kriterien, den fehlgeschlagenen Belegen und deiner Anmerkung. Er baut auf dem Branch des ersten Laufs auf.
- **Als Ticket-Kommentar kopieren:** Ergebnis als Entwurf in Jira-Markup in die Zwischenablage. tinyops schreibt nichts ins Ticket.
- **Hinweis zu Schreibrechten:** Fehlt bei Claude Code `--permission-mode …` oder bei Codex `--full-auto` in den zusätzlichen Argumenten, steht das vor dem Start im Dialog.
- Der nächste Schritt im Fokus nennt bei einem fertigen Lauf, wie viele Kriterien als erfüllt gemeldet sind.

### Sicherheit
- Tickettext steht im Prompt in einem markierten Datenblock; der Agent bekommt gesagt, dass darin keine Anweisungen stehen. Kriterien liest tinyops nie aus diesem Block.
- Offensichtliche Geheimnisse im Tickettext (Passwörter, Tokens, Schlüssel, Zugangsdaten in URLs) werden vor dem Prompt geschwärzt, die Zahl steht im Dialog.
- Helpdesk-Beschreibungen gehen an einen Cloud-Agenten erst nach deinem Haken. Kommentare gehen nie ungefragt mit.
- Jira wird dafür nur gelesen (ein GET je Ticket, zwei Minuten gemerkt).

### Grenzen
- «Erfüllt» ist die Angabe des Agenten. Belegt ist nur, was über `tinyops-check` lief.
- Die Schwärzung erkennt Muster, nicht jedes Geheimnis. Lies den Prompt vor dem Start bei Cloud-Agenten durch.
- Die Aufrufe von Claude Code, Codex und Mistral Vibe sind nicht gegen die echten Programme getestet; der Hinweis zu den Schreibrechten folgt deren Dokumentation.
- Im Modus «gemeinsamer Ordner» gibt es keine Änderungsübersicht (kein Ausgangsstand).

## [0.25.0]

### Neu
- **Workspaces** (neuer Tab): Was liegt lokal und ist noch nicht gepusht?
  - Ein Workspace ist ein Ordner, dessen Unterordner deine Projekte sind. tinyops durchsucht ihn bis zur eingestellten Tiefe (Standard 3) nach Git-Repos.
  - Je Repo: Commits, die auf keinem Remote liegen, Branches ohne Upstream, offene Dateien (geändert, vorgemerkt, neu), Stashes mit Alter und «hinter Upstream».
  - Repos mit lokaler Arbeit stehen oben, das älteste zuerst. Ab dem eingestellten Alter (Standard 2 Tage) sind sie rot, und der Tab zeigt ihre Zahl.
  - Aufgeklappt: alle Branches mit Upstream, voraus/hinter und Alter, dazu der `git push`-Befehl zum Kopieren.
  - Im Fokus meldet die Karte «Nicht gepusht» in der Seitenleiste, wo etwas liegt.
- **Herkunft je Repo:** GitLab, GitHub, anderer Host oder kein Remote. Repos, die tinyops nicht als Projekt kennt, sind mit «nicht in tinyops» markiert und haben einen eigenen Filter.
- **Projekte ohne Git:** Ordner mit `package.json`, `pom.xml`, `pyproject.toml`, `go.mod` und Ähnlichem, aber ohne Git, stehen als «nicht versioniert, nicht gesichert» in einer eigenen Liste.
- **Worktrees der Agenten:** Je Repo siehst du die Worktrees mit Branch, offenen Dateien und dem zugehörigen Lauf. Ein Klick auf den Lauf öffnet ihn.
- **Agent direkt zuweisen:** In der Repo-Zeile einen Agenten wählen, einen Satz zum Auftrag schreiben, Basis-Branch wählen. tinyops legt die lokale Aufgabe an und öffnet den gewohnten Auftragsdialog.
  - Das geht nur für eingerichtete Projekte, damit Datenklasse und Agenten-Regeln gelten. Cloud-Agenten sind bei `restricted` gesperrt.
- **Abholen:** `git fetch --prune` je Repo auf Knopfdruck, im Verlauf festgehalten.
- **Einstellungen → Workspaces:** Ordner, Suchtiefe, Meldealter, Abstand der Scans. Die Arbeitsordner lokaler Agenten und die Ordner über deinen lokalen Klonen kommen von selbst dazu.

### Sicherheit
- tinyops liest die Repos nur: ohne Index-Lock, ohne Netz. Es pusht, committet und wechselt nie einen Branch. Ein Test prüft das.
- Zugangsdaten in Remote-Adressen (`https://user:token@host/…`) werden weder gezeigt noch geloggt.

### Grenzen
- «Voraus» und «hinter» gelten für den Stand des letzten Abholens.
- Workspaces auf anderen Rechnern (Agenten über SSH) werden noch nicht durchsucht.

## [0.24.0]

### Neu
- **Helpdesk-Tickets im Panel lesen.** «Ticket ansehen» öffnet die Details in tinyops statt in einem neuen Tab: Beschreibung und die letzten fünf Kommentare, nur lesend. «Im Helpdesk öffnen» führt weiterhin zu Jira, dort antwortest du.
- **Ich beobachte (Watcher).** Eine dritte Liste zeigt Tickets, bei denen du Beobachter bist, die aber jemand anderes bearbeitet.
  - Ein Ticket ist fett, wenn es sich seit deinem letzten Blick geändert hat. Öffnen oder «Alle gesehen» nimmt das Fett weg.
  - Die Abfrage steht in Einstellungen → Helpdesk und ist ab Werk an. Leer heisst aus.
  - Auch Queue-Tickets lassen sich jetzt im Panel lesen.
- **Fokus-Leiste.** Unter der Kopfzeile steht in jeder Ansicht ein breiter Balken, der sagt, woran du bist oder sein solltest. Er ersetzt die kleine Uhr und das Block-Band im Fokus.
  - Sitzung klein gemacht: Bereich, Aufgabe, Tätigkeit, Restzeit und Fortschritt. Ein Klick öffnet den Fokus-Modus.
  - Fester Block ohne Sitzung: «Jetzt wäre: Berufsbildung-Block bis 17:00» mit «Block starten», dazu woran du stattdessen bist.
  - Zeit läuft ohne Zeitbox: Aufgabe, Bereich und die Zeit von heute, mit «Fokus-Sitzung».
  - Passt die Sitzung nicht zum laufenden Block, steht das Soll daneben.
- **Vorschläge für die Helpdesk-Abfragen.** Unter jedem der drei JQL-Felder setzen Knöpfe eine fertige Abfrage ein. Die Felder heissen jetzt «Meine Tickets», «Queue» und «Ich beobachte».

### Geändert (aus dem Nutzungsbericht)
- Ein Klick neben das Detail-Panel schliesst es.
- Die Tempo-Zeile im KI-Kontingent erklärt sich beim Klick. Der Spielstand klappt beim Klick den Verlauf auf.
- Der Nutzungsbericht nennt bei toten Klicks den Ort (z. B. «span in focus / rcard.score»).
- Klicks auf die grosse Fokus-Karte zählten im Bericht fälschlich als tote Klicks. Sie öffnen die Details und werden jetzt richtig gezählt.

### Behoben
- Beim allerersten Start konnte der Abgleich mit «duplicate column name» abbrechen, wenn zwei Abläufe die Datenbank gleichzeitig anlegten. Der Stand blieb dann bis zum nächsten Abgleich leer.

## [0.23.0]

### Neu
- **Helpdesk-Jira** (Einstellungen → Helpdesk), eine zweite Jira-Instanz, nur lesend. Gedacht für Jira 8.5: Anmeldung mit Benutzername und Passwort, Bearer-Token ab 8.14.
  - **Dir zugewiesene Tickets** stehen im Fokus in einer eigenen Gruppe. Sortiert wird nach Priorität, SLA und Alter. Über dem SLA steigt ein Ticket nach oben und ist rot markiert, «Waiting for customer» heisst «Antwort prüfen».
  - **Queue:** Eine eigene JQL (z. B. nicht zugewiesene Tickets) meldet Neues fett, bis du «Alle gesehen» drückst.
  - **Zeit:** Ein angeheftetes Helpdesk-Ticket startet die Zeit auf dieses Ticket, im Bereich Helpdesk. Es erscheint in den Zeitentwürfen wie jedes andere Ticket.
  - «Verbindung testen» liest Serverinfo, Anmeldung und beide JQL. Nach einem Fehlversuch pausiert der Test 30 Sekunden, damit das Konto nicht gesperrt wird.
  - `python3 server.py --check` prüft den Helpdesk mit.
- **Fokusbereiche mit Wochenziel** (Einstellungen → Fokusbereiche). Standard: Entwicklung, Helpdesk, Berufsbildung 30 % von 42 Stunden.
  - Je Bereich: Ziel in Prozent, Tätigkeiten, Kategorien im Board, feste Wochenblöcke («Di 13:30-17:00») und ein Buchungsziel.
  - Zeit gehört zu einem Bereich, wenn sie dort gestartet wurde, wenn das Vorhaben in einer seiner Kategorien liegt oder wenn es ein Helpdesk-Ticket ist. Alles andere ist Entwicklung.
  - **Fokuszeit diese Woche** in der Seitenleiste: Ist je Bereich, Ziel, ein Strich für «Soll bis jetzt» und «x h hinter Plan». Das Soll wird anteilig auf die vergangene Arbeitszeit gerechnet (Arbeitstage 08–17 Uhr).
  - Läuft gerade ein fester Block, zeigt der Fokus oben ein Band «Berufsbildung-Block bis 17:00» mit «Block starten».
- **Fokus-Sitzung und Fokus-Modus** («Fokus» im Hero, in den Details oder in der Seitenleiste):
  - Du wählst die Aufgabe (oder einen Bereich), eine Tätigkeit (z. B. «Aufgaben reviewen») und 25, 50 oder 90 Minuten.
  - Der Fokus-Modus zeigt nur noch Uhr, Aufgabe, Tätigkeit und ein Feld «Gedanken parken» (landet in der Ideenbox). Tastenkürzel des Panels sind aus.
  - «Klein machen» lässt die Sitzung als Uhr in der Kopfzeile weiterlaufen.
  - Abschluss mit «Erledigt», «Beenden, Zeit läuft weiter», «Abgelenkt worden» oder «Abbrechen». Ab 20 Minuten gibt es +15 XP.
  - Die Tätigkeiten landen im Text der Zeitentwürfe. Start und Ende stehen im Verlauf.
- **Releases ohne Tag-Push:** Der neue Workflow «Auto-Tag» setzt nach einem Push auf `main` den Tag `vX.Y.Z` aus `VERSION` selbst, wenn es ihn noch nicht gibt und das CHANGELOG den Abschnitt hat, und baut gleich das Release. `git push origin main` reicht.

### Geändert
- Zeitabschnitte merken sich Bereich und Tätigkeit. Ein Wechsel der Tätigkeit beginnt einen neuen Abschnitt beim selben Ticket.

### Grenzen
- Mail, Kalender und Teams kommen nicht in diese Version. Geplant für 0.24 ohne Graph-App: Kalender als ICS-Abo, Termine buchen über Outlook- und Teams-Links.
- Das Helpdesk bleibt nur lesend: Kommentare und Statuswechsel machst du im Helpdesk selbst.

## [0.22.0]

### Neu
- **KI-Kontingent mit Zeitmarke:** Jeder Balken hat jetzt einen senkrechten Strich. Er zeigt, wie viel Zeit im Fenster (5 h, Woche, Monat) noch übrig ist; die Füllung zeigt, wie viel Kontingent frei ist.
  - Liegt die Füllung rechts vom Strich, hast du Vorsprung: Es bleibt etwas übrig, das beim Reset verfällt.
  - Liegt sie links davon, verbrauchst du zu schnell.
  - Derselbe Strich steht klein in den Chips der Kopfzeile.
- **Tempo-Zeile darunter:**
  - «Vorsprung: Bei diesem Tempo verfallen etwa 78 %. Du kannst mehr nutzen.»
  - «Zu schnell: Bei diesem Tempo leer in 2 h, 2 h 30 min vor dem Reset.»
  - «Im Plan.»
  - Gerechnet wird mit dem bisherigen Tempo im Fenster, eine Hochrechnung gibt es erst ab 5 % vergangener Zeit.
  - Fensterlängen: Claude 5 h und Woche, Codex aus `limit_window_seconds`, Mistral der Monat vor dem Reset.
- **UI-Nutzung lokal erfassen** (Einstellungen → Weiteres, Standard an, 30 Tage aufbewahrt):
  - Erfasst werden Klicks mit einer Beschreibung des Elements: Art, id, data-Attribut, Beschriftung von Knöpfen, Ziffern als `#`.
  - Dazu Position, Zögern vom Hovern bis zum Klick, Ansicht und Bereich, tote Klicks und Tasten ausserhalb von Feldern.
  - Dazu Dialoge auf/zu, Ansichtswechsel, Mausweg und eine grobe Verteilung (12 × 8) je Ansicht, Fenstergrösse und JavaScript-Fehler.
  - **Nie** erfasst: Text aus Eingabefeldern (nur die Anzahl Tasten), Titel von Zeilen und Karten. Bekannte Token-Formen werden geschwärzt.
- **Bericht im Tab «Prüfen»** (heute, 7 oder 30 Tage), mit «Bericht kopieren» und «Daten löschen». Ausgewertet werden:
  - Sitzungen und aktive Minuten, Anteil je Ansicht, häufige Wechsel
  - Aktionen mit Median des Zögerns, tote Klicks, Wutklicks (3+ in 1,5 s)
  - Tasten, Eingaben, Dialoge (wie oft ohne Aktion wieder zu), Maus-Verteilung als Textbild, Fehler
  - «Auffällig» fasst die stärksten Signale zusammen
  - Gedacht zum Kopieren in den nächsten Auftrag an mich, für die UI-Optimierung. Sonst verlässt nichts den Rechner.

### Grenzen
- Das Zögern misst vom Hovern bis zum Klick. Wer mit der Tastatur arbeitet, erscheint dort nicht, die Tasten aber schon.
- Gesendet wird alle 15 s und beim Verlassen der Seite. Ein Absturz des Browsers verliert höchstens diese 15 s.
- Das Tempo setzt gleichmässige Nutzung voraus. Ein Arbeitstag mit Pausen verzerrt die Hochrechnung im Wochenfenster.

## [0.21.1]

### Neu
- **Launcher zum Herunterladen:** `tinyops-launcher` für Linux, macOS und Windows (`.exe`), dazu `tinyops-launcher.pyz` für jedes Python.
  - Beim ersten Start klont er https://github.com/AdBuch/tinyops (ohne die Blobs der alten Historie) auf das neueste Release. Der Ordner ist `~/.local/share/tinyops/app`, unter Windows `%LOCALAPPDATA%\tinyops\app`, oder was du mit `--dir` angibst.
  - Danach übernimmt `start.py`: neue Releases holen, Selbsttest, bei Fehlern zurück.
  - Er öffnet den Browser, sobald tinyops antwortet. Optionen wie `--demo` gehen an tinyops durch.
  - `--where` zeigt Ordner, Repo, Version und Python. Fehlen git oder Python 3.10+, sagt er, wie man sie installiert (winget, brew, apt).
  - Einen fremden, nicht leeren Ordner fasst er nicht an.
- **GitHub Actions:**
  - `tests.yml` lässt bei jedem Push auf `main` und bei Pull Requests die Tests und den Selbsttest laufen.
  - `release.yml` baut bei jedem Tag `vX.Y.Z` nach den Tests die Launcher mit PyInstaller auf Linux, macOS und Windows. Dann veröffentlicht es sie mit der Zipapp und dem CHANGELOG-Abschnitt als GitHub-Release.
- `python3 launcher/build.py` baut die Zipapp lokal nach `dist/`.

### Geändert
- Eine interne IP-Adresse in MANUAL-TESTS und im NetworkPolicy-Beispiel durch eine Beispieladresse ersetzt (das Repo ist öffentlich).

### Grenzen
- tinyops selbst läuft mit dem Python des Rechners, auch wenn der Launcher eine .exe ist. Ein Rechner ohne Python braucht es also zuerst.
- Die nativen Programme entstehen erst in der GitHub Action. Hier geprüft sind der Launcher als Skript und als Zipapp, nicht die PyInstaller-Builds.
- Die Programme sind nicht signiert. Windows SmartScreen und macOS Gatekeeper warnen beim ersten Start (macOS: Rechtsklick → Öffnen).

## [0.21.0]

### Neu
- **Starter mit Update:** `python3 start.py` (Windows `start.cmd`). Der Starter holt die Tags von der Remote (`origin` oder `git config tinyops.remote`) und wechselt auf das neueste Release `vX.Y.Z`. Dann prüft er es mit `server.py --selftest` und startet tinyops; Optionen gehen an `server.py` durch.
  - Schlägt der Selbsttest fehl, geht es automatisch zurück auf die vorige Version, mit den fehlgeschlagenen Prüfungen in der Konsole.
  - Kein Update bei geänderten Dateien im Checkout, auf einem Branch (dort wird entwickelt), ohne Release-Tags oder ohne Netz. In jedem Fall startet die vorhandene Version, mit einem Hinweis, warum.
  - Ignorierte Dateien wie `config.json` stören nicht.
  - `--check` zeigt nur, ob es Neues gibt. `--no-update` startet ohne Netz. `--channel main` spult `main` vor (für Entwicklung). `--verify` verlangt signierte Tags.
  - Nur Standardbibliothek, ohne Import aus tinyops, damit ein kaputtes Update den Starter nicht trifft. Nimmt `.venv`, wenn vorhanden.
- **Hinweis im Panel nach einem Update:** einmal «Aktualisiert auf vX.Y.Z (vorher …) · N neue Prüfpunkte», mit «Jetzt prüfen» (Tab «Prüfen») und «Was ist neu?» (CHANGELOG seit der alten Version).
  - Ein fehlgeschlagenes Update steht dort mit dem Grund.
  - Der Hinweis verschwindet nach «×» oder nach 7 Tagen.

### Grenzen
- Der Starter aktualisiert nur beim Start. Ein laufendes tinyops merkt nichts von neuen Releases.
- Die Datenbank wird nur erweitert (neue Spalten und Tabellen). Ein Zurück auf eine ältere Version funktioniert deshalb, neue Daten bleiben dabei ungenutzt.
- Ohne `--verify` vertraut der Starter jedem Tag in der Remote. Wer dort pushen darf, bestimmt, was bei dir läuft.

## [0.20.0]

### Neu
- **Ideen bewerten:** «Mit dem lokalen Modell bewerten» oder «Selbst bewerten». Die Bewertung wird an der Idee gespeichert: Empfehlung (jetzt/später/verwerfen), Kategorie, Nutzen 1–3, Aufwand S/M/L mit Begründung, Dubletten.
  - «Ähnlich» findet tinyops ohne Modell, über gemeinsame Wörter mit anderen offenen Ideen und laufenden Vorhaben.
  - Das Modell bekommt den Text der Idee, die anderen offenen Ideen und die Titel der laufenden Vorhaben, und nur Modelle im eigenen Netz.
  - Die Antwort wird geprüft (erlaubte Werte, Dubletten nur aus der Liste). Jede Bewertung steht im Verlauf, auch fehlgeschlagene.
  - Sichtbar im Detail-Panel der Idee und als Kurzzeile unter Listen → Ideen.
- **Ticket aus Idee:** «Ticket daraus» nutzt den Ticket-Dialog. Vorlage oder lokales Modell, mit den Abschnitten Story, Akzeptanzkriterien, Risiken, Tests, Abhängigkeiten, offene Fragen.
  - «In Jira anlegen» wie bisher (nur mit `allow_create`, Rückfrage, Doppelt-Schutz) oder «Als tiny-Ticket» mit Kategorie.
  - Die Akzeptanzkriterien werden auf Wunsch Teilschritte; Platzhalter zählen nicht.
  - Die Idee wird erledigt und merkt sich Ticket und Entwurf. Verlauf: «Ticket aus Idee».
- **IntelliJ auf dem MR-Commit:** Bei jedem MR mit eingetragenem lokalem Checkout gibt es «IntelliJ», beim Testen auch im Fokus.
  - Fehlt der Commit, holt tinyops die MR-Ref (`git fetch`, nie push). Dann ein detached Worktree neben dem Checkout (`../.tinyops-wt/<repo>-mr<iid>-<sha8>`) und der IDE-Befehl.
  - Der Befehl ist einstellbar, Standard `idea {path}`. Startet er nicht, kopiert tinyops den Pfad und sagt, wie es weitergeht.
  - «Getestet» bindet die Abnahme an den Commit im Worktree.
  - Ist der MR weiter, zeigt der Chip «veraltet», und der nächste Schritt sagt «neu öffnen».
  - Beim «Fertig» räumt tinyops saubere Worktrees weg. Geänderte bleiben stehen; entfernen nur nach Rückfrage.
  - Neuer Abschnitt Einstellungen → IntelliJ mit Befehl und Pfad je GitLab-Projekt und GitHub-Repo (`repo_path`).
- **Review-App-Link:** Die URL des GitLab-Environments zum MR steht im Panel und beim Testen als «Review-App».
  - Erkannt über den Namen (`…/<branch-slug>`) oder die letzte Bereitstellung.
  - Ein GET je Projekt und Minute, nur lesend.
- Der Selbsttest prüft zusätzlich «Idee bewerten und Ticket-Entwurf». Die Prüfliste hat den Abschnitt 0.20.0 mit 13 Aufgaben.

### Grenzen
- Review-Apps nur für GitLab. GitHub-Deployments sind noch nicht drin.
- Der Fetch der MR-Ref braucht Lesezugriff deines lokalen git auf das Repo (deine üblichen Zugangsdaten). tinyops gibt dafür kein Token weiter.
- `idea` muss im PATH sein (IntelliJ → Tools → Create Command-line Launcher). Den echten Start von IntelliJ unter macOS und Windows habe ich nicht getestet, nur einen Ersatzbefehl.
- Die Ähnlichkeitssuche ist einfach (gemeinsame Wörter). Umformulierte Dubletten findet eher das Modell.

## [0.19.0]

### Neu
- **Fokus-Zeit:** «Als Fokus anheften» startet die Zeit für dieses Vorhaben, ein Wechsel stoppt sie. «Pause» und «Weiter» stehen im Fokus-Kopf.
  - Das Panel meldet sich jede Minute, solange es sichtbar ist und du in den letzten 5 Minuten etwas getan hast.
  - Nach `idle_minutes` (Standard 15) ohne Lebenszeichen endet der Abschnitt beim letzten Lebenszeichen. Die Pause wird als **Lücke** vorgeschlagen («Zählen» oder «Verwerfen») und nie still mitgezählt.
  - Ist der Browser zu, zählt nichts weiter.
  - Agentenlaufzeit zählt nicht. Abschnitte über Mitternacht werden auf die Tage verteilt.
- **Tab «Zeit»:** Entwürfe je Tag und Ticket, auf 15 Minuten gerundet (kaufmännisch, unter 5 Minuten kein Entwurf; beides einstellbar).
  - Text aus Titel und erledigten Teilschritten, Belege aus Stationen, Teilschritten und Abnahmen mit Commit.
  - Bearbeiten (bleibt beim Neuladen, gemessene Zeit steht daneben), zusammenlegen, verwerfen, wiederherstellen, von Hand hinzufügen, «Alle offenen bestätigen».
  - Branches ohne Ticket lassen sich erst nach dem Eintragen eines Tickets bestätigen. Ein Hinweis zeigt offene Entwürfe an früheren Tagen.
- **Übergabe an deinen MCP**, Vertrag `tinyops.time-entry/1` (der Vorschlag aus der Roadmap, siehe README 4w):
  - «Bestätigen» sendet per `POST` an die Wrapper-API, mit `Idempotency-Key` aus dem Inhalt und optional `Authorization: Bearer` (`mcp_token`).
  - Nur `status: booked` gilt als gebucht. `rejected` ergibt «abgelehnt». Fehler, Zeitüberschreitung, kein JSON oder kein Status ergeben «fehlgeschlagen» (bestätigt, nicht gebucht), mit «Erneut senden». Gebuchtes sendet tinyops nie ein zweites Mal.
  - Abholen statt Schieben: `GET /api/time/export`, Rückmeldung über `POST /api/time/result`.
  - Nur Adressen im eigenen Netz, ausser «Externe Adresse erlauben». «Verbindung testen» prüft mit GET und bucht nichts.
  - Jede Bestätigung, Sendung, Rückmeldung, Änderung und Lücke steht im Verlauf.
- **Qualität: Tab «Prüfen».**
  - **Prüfliste** aus `QA-CHECKLIST.md`: Die Grundprüfung deckt mit 44 kurzen Aufgaben alle Funktionen ab, dazu kommt je Release ein Abschnitt nur mit dem, was sich geändert hat (hier 13 Aufgaben).
    - Abhaken mit ok, Fehler mit Notiz oder übersprungen. Der Stand liegt in der Datenbank. Ändert sich der Text einer Aufgabe, ist sie wieder offen.
    - «Ergebnis kopieren» liefert Fehler mit Notizen als Markdown. Fehler lassen sich als Aufgabe ins Board legen.
    - Ein Test stellt sicher, dass jedes Release einen eigenen Abschnitt hat.
  - **Selbsttest** (Knopf oder `python3 server.py --selftest`): Oberfläche, Prompt-Vorlagen, Syntax der Hilfsskripte, Prüfliste, Datenbank (`integrity_check`), Kette des Verlaufs. Dazu ein Durchlauf der Kernfunktionen mit Demo-Daten in einem leeren Ordner: Station, «Schritt erledigt», Verlauf, Zeitentwurf, Review-Punkte. Deine Daten bleiben unberührt.

### Grenzen
- Der Vertrag mit deinem MCP ist mein Vorschlag. Bis dein MCP ihn umsetzt, ist «Senden» nur gegen einen Test-MCP geprüft. Weicht deine Wrapper-API ab, bleibt die Anpassung klein, weil sie in `timesheet.payload()` und `App.time_send()` steckt.
- Gemessen wird nur, was im Panel passiert. Arbeit in IntelliJ ohne Panel-Aktivität zählt nach dem Leerlauf als Lücke, die du annimmst.
- Das Lebenszeichen hängt am offenen Tab. Mehrere Tabs schaden nicht, zählen aber auch nicht doppelt.

## [0.18.0]

### Neu
- **Agenten fragen statt raten:** Jeder Lauf hat drei Hilfsskripte im PATH (reines `sh`, lokal und auf SSH-Zielen):
  - `tinyops-ask "Frage" "Option A" "Option B"` schreibt `<nr>.question.json` und wartet auf die Antwort.
    - Nach `-t` Sekunden (Standard 100) endet es mit Exit 3 und dem Hinweis `tinyops-ask --wait <nr>`. So reisst das Werkzeug-Zeitlimit von Claude Code oder Codex nichts ab, und es entsteht keine neue Frage.
    - `-n` fragt, ohne zu warten.
  - `tinyops-check <Befehl>` führt Tests oder Builds aus und hält Befehl, Exit-Code und Dauer in `<nr>.checks` fest.
  - `tinyops-report` speichert den Ergebnisbericht als `<nr>.summary.md`.
  - Die Prompt-Vorlagen erklären die drei Werkzeuge (`prompts/agent-tools.md` wird an jeden Agenten-Prompt angehängt).
- **«Agent fragt»** steht als nächster Schritt unter «Du bist dran», genau einmal je Frage.
  - Antworten geht im Lauf-Dialog über die Optionen als Knöpfe oder per Freitext (Ctrl+Enter).
  - Die Antwort landet als `<nr>.answer.<id>` beim Agenten. Frage und Antwort stehen im Verlauf.
  - Ohne Antwort greift das Zeitlimit des Agenten: Der Lauf wird «abgelaufen» mit dem Hinweis «Eine Frage war noch offen».
- **Ergebnis ohne Log-Lesen:** Nach dem Ende liest tinyops Bericht und Belege ein (lokal oder per SSH) und zeigt sie im Lauf-Dialog.
  - **Belege** sind die Befehle, die über `tinyops-check` liefen, mit Exit-Code. Der **Bericht** ist ausdrücklich «seine Angaben, nicht geprüft».
  - Der nächste Schritt sagt zum Beispiel «2 Belege, 1 mit Fehler. Bericht liegt vor».
  - «Ergebnis prüfen» erscheint jetzt auch bei MRs (früher nur vor dem MR), bis du den Lauf einmal geöffnet hast.
- **Offene Review-Punkte exportieren:** «Offene Punkte» bei jedem MR/PR im Detail-Panel, bei Reviews anderer und als Aktion von «Kommentare klären».
  - GitLab: offene, auflösbare Threads aus `/merge_requests/:iid/discussions`, nur GET. Systemnotizen, erledigte Threads und reine Kommentare zählen nicht.
  - GitHub: Review-Kommentare als Threads samt Antworten, dazu «Änderungen angefordert» mit Text. Ob ein Thread erledigt ist, liefert die REST-API nicht; tinyops zeigt dort «Status?» und alles zum Abwählen.
  - Jeder Punkt hat sein Ziel: Datei, Zeile oder Bereich, alte oder neue Fassung, Commit des Kommentars, Hinweis «älterer Stand», Link zum Kommentar. Für den MR: Branch, Zielbranch, aktueller Commit, Datenklasse.
  - **Als Prompt kopieren:** Markdown aus `prompts/review-topics.md`. Kommentare stehen als Zitat und gelten ausdrücklich als Daten, nicht als Anweisungen.
  - **JSON** (`tinyops.review-topics/1`) mit allen Zielangaben, zum Weiterverarbeiten.
  - **Agent beauftragen:** Der Agent bekommt die gewählten Punkte als Prompt, mit Rückfrage- und Berichtsweg, und arbeitet im Worktree des MR-Branches.
  - Export-Modus (internal mit Cloud-Pfaden): Punkte zu Dateien ausserhalb der Pfade und allgemeine Punkte gehen nicht an den Cloud-Agenten. Der Dialog nennt, was weggelassen wurde.
  - Kein Code aus dem Diff im Export (GitHubs `diff_hunk` bleibt draussen). Den Code liest der Agent im Repository.
  - Jeder Export steht im Verlauf (Format, Anzahl, Datenklasse).

### Grenzen
- `tinyops-check` ist eine Konvention. Ein Agent kann die Datei `<nr>.checks` auch selbst schreiben. Gegen einen böswilligen Agenten schützt das nicht, gegen «hab getestet» ohne Test schon.
- Ob ein Cloud-Agent die Hilfsskripte aufrufen darf, entscheidet dessen eigene Freigabe für Shell-Befehle (z. B. `--allowedTools` bei Claude Code). Lokal unter Windows laufen die `sh`-Skripte nur mit Git for Windows.
- Die Aufrufe gegen die echten GitLab-19.2- und GitHub-APIs sind aus der Doku gebaut und gegen Mocks getestet, nicht gegen deine Instanzen.

## [0.17.0]

### Neu
- **Verlauf (Audit-Trail):** Tabelle `audit` in `tinyops.db`, nur anhängend. Trigger in SQLite sperren UPDATE und DELETE.
  - Jeder Eintrag trägt den Hash des vorigen (SHA-256-Kette) und eine Instanz-Kennung, damit später mehrere Instanzen oder eine zentrale Datenbank unterscheidbar bleiben.
  - Erfasst werden:
    - Jira-Ticket anlegen, auch abgelehnte Versuche
    - Station setzen und zurücksetzen, «Schritt erledigt» (mit Zielstation), tiny-Ticket (Ziel ist das neue Ticket, der Branch steht in den Details), Aufgabe anlegen oder löschen, Idee einplanen, Kategorien
    - Branch verknüpfen und lösen
    - Abnahme mit den Commits (`ref@sha`), Notiz und Umgebung
    - Fokus anheften
    - Agent zuweisen, starten, stoppen, fertig, abgelaufen, entfernen und übernehmen, jeweils mit Datenklasse, Ort, Modus und dem **Prompt nur als Hash**; gesperrte Zuweisungen und Übernahmen mit Pfaden ausserhalb der Freigabe auch
    - Einstellungen gespeichert: welche Bereiche sich geändert haben und welche Zugangsdaten neu gespeichert wurden, nie Werte
    - Testumgebung deployen und abbauen
  - Abgelehnte Aktionen stehen als Fehler im Verlauf.
  - Verschachtelte Aktionen schreiben genau einen Eintrag. Beispiel: «Schritt erledigt» setzt intern eine Station, im Verlauf steht trotzdem nur «Schritt erledigt».
  - Schreibt der Verlauf nicht (Platte voll), läuft die Aktion trotzdem und der Fehler steht im Log.
- **Verlauf im Detail-Panel** je Vorhaben: Ticket plus alle Branches der Karte, die letzten 30 Einträge.
- **«Log» hat zwei Ansichten:** «Verlauf» (Standard) mit «Kette prüfen» und «Export (JSON)», daneben das technische Log wie bisher.
- **Kommandozeile:**
  - `python3 server.py --verify-audit` prüft die Kette (Exit-Code 1, wenn sie gebrochen ist) und zeigt den letzten Hash.
  - `--export-audit DATEI` schreibt den Verlauf als JSON (`-` für die Standardausgabe).
  - Erkannt werden geänderte Einträge, gelöschte Einträge in der Mitte und fehlende letzte Einträge.
- **Doppelt-Schutz beim Jira-Anlegen:** Gleicher Titel (ohne Gross/klein und Leerzeichen) im selben Projekt innerhalb von 10 Minuten fragt nach und nennt das schon angelegte Ticket. Ein zweites gibt es nur auf ausdrücklichen Wunsch.
- **Aufbewahrung der Agenten-Dateien:** `agent_log_days` (Standard 30, 0 = nie), einstellbar unter Einstellungen → Coding-Agenten.
  - Der Wächter löscht einmal am Tag Logs, Prompts und Patches älterer Läufe lokal und auf jedem SSH-Ziel.
  - Laufende Läufe bleiben unangetastet, die Einträge in der Liste auch. Gelöschtes steht im Verlauf.
- Die Token-Schwärzung (bekannte Formen wie `glpat-…`, `ghp_…`, `Bearer …`) liegt jetzt zentral in `secretstore` und gilt für Agenten-Logs und den Verlauf.

### Grenzen
- Die Kette zeigt Änderungen an, verhindert sie aber nicht. Wer Schreibrechte auf `tinyops.db` hat, kann die ganze Kette neu berechnen. Auffallen tut das nur, wenn der letzte Hash ausserhalb liegt, zum Beispiel in einem regelmässigen Export oder in der Ausgabe von `--verify-audit`.
- Teilschritte (Haken in der Checkliste) stehen nicht im Verlauf, sondern nur im Spielstand.
- Der Verlauf wird nicht automatisch gekürzt; bei normaler Nutzung sind das wenige MB im Jahr.

## [0.16.0]

### Neu
- **Datenklasse je Projekt und GitHub-Repo:** `restricted` (Standard), `internal`, `public`. Sie ersetzt «Cloud-Agent erlaubt»: Wo das gesetzt war, wird `internal`, sonst `restricted`.
  - `restricted`: nur Agenten ohne Cloud. Die Sperre greift schon beim Zuweisen, serverseitig; in der Auswahl sind solche Agenten ausgegraut.
  - `internal`: Cloud-Agenten erlaubt, optional nur für **Cloud-Pfade** (siehe Export).
  - `public`: ohne Einschränkung.
- **Worktree je Lauf** (Standard): Jeder Lauf arbeitet in `<Arbeitsordner>/.tinyops-wt/<Nr>` auf einem eigenen Branch `agent/<key>-<nr>`.
  - Abgezweigt wird vom Branch des Tickets (lokal oder `origin/…`), sonst vom aktuellen Stand.
  - Dein Checkout bleibt unberührt, mehrere Läufe im selben Repo laufen parallel.
  - «Entfernen» sichert offene Änderungen als Commit auf dem Agenten-Branch und entfernt den Worktree; der Branch bleibt.
  - «Gemeinsamer Ordner» (wie bis 0.15) bleibt als Option je Agent.
- **Export für Cloud-Agenten bei `internal` mit Cloud-Pfaden:**
  - Der Agent bekommt einen Ordner nur mit diesen Pfaden und einem eigenen, frischen Git. Weder die übrigen Dateien noch die Git-Objekte des echten Repos sind erreichbar. Getestet: `git cat-file` auf eine fremde Datei schlägt fehl.
  - «Übernehmen» prüft, dass nur Dateien innerhalb der Pfade geändert wurden, und legt sie als Commit auf `agent/<key>-<nr>` im echten Repo an. Pushen und MR erstellen machst du.
  - Nicht übernommene Änderungen schützt «Entfernen» mit einer Rückfrage.
- **Lokale Agenten:** neue Arten **Goose** (`goose run -i <Prompt-Datei>` mit `GOOSE_PROVIDER=ollama`, `GOOSE_MODEL=<Modell>`) und **opencode** (`opencode run --model ollama/<Modell>`), mit Modellfeld. Beide gelten als lokal, solange «sendet Daten an einen Cloud-Anbieter» aus ist. Die Aufrufe sind aus der Doku abgeleitet und nicht gegen die echten CLIs getestet. LangGraph und Ähnliches laufen über «Eigener Befehl».
- **Rechte-Check im Agenten-Test:**
  - Remote warnt der Test bei root, bei sudo ohne Passwort und bei Zugriff auf den Docker-Socket.
  - Lokal weist er darauf hin, dass der Agent mit deinen Rechten läuft.
  - Neuer Schritt «Isolation» prüft, ob git vorhanden ist.
- Der Agenten-Prompt (`prompts/agent-task.md`) beschreibt jetzt den Arbeitsplatz: Worktree mit Agenten-Branch, Export-Ausschnitt oder gemeinsamer Ordner.

### Geändert gegenüber der Roadmap
- Statt eines Sparse-Checkouts gibt es den **Export**: Ein Sparse-Checkout verbirgt nur Dateien. Über die gemeinsamen Git-Objekte (`git show main:pfad`) bleibt alles lesbar, also wäre es keine echte Grenze.

### Grenzen
- Netz und Dateisystem ausserhalb des Arbeitsordners sichert tinyops nicht; das ist Sache des Hosts (eigener Agent-Benutzer, Firewall).
- Pushen auf geschützte Branches verhindert GitLab (Protected Branches), nicht tinyops.
- Lokal unter Windows braucht die Isolation `sh` aus Git for Windows im PATH; der Export ist dort ungetestet.

## [0.15.0]

### Neu
- **Abnahme am Commit:** «Getestet» speichert je MR/PR den Head-Commit, die Zeit und optional Notiz und Umgebung (Felder im Detail-Panel).
  - Kommen danach neue Commits, fällt das Vorhaben zurück auf «Testen» mit «Erneut testen» und zeigt «getestet a1b2c3d4, jetzt e5f6a7b8».
  - Auch «Fertig» mit noch offenem MR braucht eine gültige Abnahme; Punkte gibt es erst danach.
  - Vor 0.15 gesetztes «Getestet» hat keinen Commit-Bezug und wird einmal zur Bestätigung vorgelegt.
  - Das Panel zeigt je MR, auf welchem Stand abgenommen wurde.
- **Unbekannt statt grün:**
  - Sind Freigaben eines MR/PR nicht lesbar, steht «Freigabe prüfen» da, statt dass die Review-Prüfung entfällt; nach eigener Prüfung geht es mit ✓ weiter.
  - Im Fokus-Kopf steht je Quelle (GitLab, GitHub, Jira, Sonar) der Stand oder der Fehler mit dem Alter des letzten guten Stands.
  - Fällt GitLab oder GitHub ganz oder für ein Projekt/Repo aus, bleiben die letzten Einträge stehen, markiert als «veraltet», statt zu verschwinden.
- **Zeitlimit für Agenten:** `max_minutes` je Agent (Standard 60, 0 = aus), einstellbar unter Einstellungen → Coding-Agenten.
  - Danach beendet tinyops den Lauf samt Prozessen (remote die Prozessgruppen der tmux-Sitzung, lokal den Prozessbaum) und setzt «abgelaufen», ein Blocker in Fokus.
  - Ein Wächter prüft alle 30 s, auch wenn das Panel nicht offen ist.
- **Fokus anheften:** «Als Fokus anheften» im Detail-Panel; es gibt höchstens einen.
  - «Jetzt dran» zeigt dann immer dieses Vorhaben, auch wenn es wartet. Blocker anderswo erscheinen als kleiner Hinweis («3 Blocker anderswo»), statt den Fokus zu wechseln.
  - «Fokus lösen» gibt die automatische Auswahl zurück.
- **Selbsttest der Review-Felder:** Der GitLab-Verbindungstest (und damit auch `--preflight`) prüft an einem offenen MR, ob `detailed_merge_status`, `reviewers`, `upvotes` und `/approvals` geliefert werden.

### Korrekturen
- Mehrere Meldungen gleichzeitig liegen übereinander statt aufeinander.

## [0.14.0]

### Neu
- **GitHub als Quelle** (github.com oder GitHub Enterprise, nur lesend): Einstellungen → GitHub mit Token, Verbindungstest (Anmeldung, Anfragelimit,
  Zugriff je Repo, Warnung bei Tokens mit Schreibrechten) und Repo-Suche. Aus den gewählten Repos kommen deine PRs und Branches, aus allen sichtbaren Repos
  die Review-Anfragen und dir zugewiesenen PRs. PRs bringen Checks/Status (als Pipeline), Mergezustand (Konflikt, hinter main), angefragte Reviewer,
  Approves und Daumen hoch mit. Sie fahren denselben Ablauf wie GitLab-MRs, tragen die Quelle «GitHub» und heissen «PR #N».
  Agenten lassen sich auch GitHub-Repos zuweisen (Agent-Ordner und Cloud-Freigabe je Repo). Auch ohne GitLab nutzbar.
- **Review vor dem Merge:** Ein MR ohne Reviewer hat als Schritt «Reviewer zuweisen». Mit Reviewer, aber ohne Approve und ohne 👍 heisst er «Review abwarten»
  (unter «Läuft gerade», mit Namen der Reviewer). Weiter zu Testen und Mergen geht es erst mit Approve oder 👍. Verlangen die Regeln im GitLab-Projekt noch Freigaben,
  reicht der Daumen nicht. Auch von Hand auf «Getestet» gesetzt bleibt «Mergen» blockiert, bis die Freigabe da ist. Im Detail-Panel stehen Reviewer, Approves und Daumen.
  GitLab: Reviewer und Daumen kommen aus der MR-Liste, die Freigaben aus einem zusätzlichen GET je eigenem MR.
- **Schritt erledigt:** Ein ✓ neben dem Knopf jeder Zeile (und gross in «Jetzt dran» und im Panel) schliesst die aktuelle Station ab und setzt die nächste
  von Hand. Zählt im Spielstand wie jeder Fortschritt; «Automatisch» im Panel nimmt es zurück.
- **Ein Branch braucht ein Ticket:** Branches und MRs ohne Jira- oder tiny-Ticket haben als Schritt «Ticket zuordnen» (blockiert, rot). Ein Klick legt ein tiny-Ticket an:
  Titel aus dem Branch, Station «Umsetzung», Kategorie = Projekt (wird bei Bedarf angelegt), der Branch hängt daran. «Schritt erledigt» geht vorher nicht.
  tiny-Keys (LOC-…) im Branchnamen werden auch mit gesetzten Jira-Projektschlüsseln erkannt, und auch ganz ohne Jira.

### Korrekturen
- Ein eigener MR, dessen Key Jira nicht kennt (Tippfehler, kein Zugriff), verschwand aus Board und Fokus. Er erscheint jetzt als eigene Karte mit dem Titel des MR.

## [0.13.0]

### Neu
- **Fokus ist die neue Startansicht.** Jedes Vorhaben fährt dieselbe Strecke **Planen → Branch → Code → MR → Prüfen → Testen → Mergen → Fertig**,
  egal ob es aus Jira, GitLab oder dem eigenen Board kommt. Tickets, Branches und MRs mit demselben Key sind ein Vorhaben; ein Branch ohne Ticket fährt trotzdem mit.
  Die Station ergibt sich aus den Daten (Branch da? MR? Draft? Pipeline? Sonar? Konflikt? Freigabe?), jede Zeile zeigt **genau einen nächsten Schritt**,
  wer dran ist (du, CI, andere, Agent) und einen Knopf, der genau das tut (MR erstellen, Pipeline öffnen, Report kopieren, Branch-Befehl kopieren, als getestet markieren ...).
- **Jetzt dran:** Oben steht gross die eine wichtigste Sache: erst Blocker, dann Reviews, auf die jemand wartet, dann was am weitesten ist («fertig machen vor anfangen»).
  «Nicht jetzt» zeigt die nächste. Darunter: Du bist dran / Andere warten auf dich / Läuft gerade / Geplant und Ideen (eingeklappt).
- **Detail-Panel auf der halben Seite** statt eines eingebetteten Browsers: Strecke zum Übersteuern (Klick auf eine Station), alle MRs und Branches mit Pipeline, Sonar,
  Mergestatus und Links, Ticket anlegen/zuordnen, Testumgebung, Agent zuweisen, Teilschritte.
- **Teilschritte:** eine Checkliste je Vorhaben. Der nächste offene Haken wird zum nächsten Schritt; jeder Haken zählt.
- **Spielstand:** Tagesziel (3 Schritte, `flow.daily_goal`), XP, Level, Serie in Tagen, Wochenbalken, letzte Erfolge, kurze Feier bei neuem Fortschritt (aus bei «weniger Bewegung»).
  Gezählt wird nur eine Station, die ein Vorhaben **noch nie** erreicht hatte, und nur mit vollständigen Daten: Zurückfallen und wieder Vorrücken bringt nichts.
- **Tastatur:** j/k auswählen, Enter Details, a nächsten Schritt ausführen, n neue Aufgabe, i Idee, Esc schliessen.
- **Board:** Spalten heissen wie die Stationen und Karten stehen dort, wo der Ablauf sie sieht (solange nicht von Hand verschoben). Karten zeigen nur noch Key, Titel,
  MR/Branch und den nächsten Schritt; Klick öffnet das Detail-Panel. Pfeile, Agent-Auswahl und Löschen sind ins Panel gewandert.
- GitLab-Mergestatus (`detailed_merge_status`: Konflikt, Rebase nötig, Freigabe fehlt, Diskussionen offen) fliesst in den nächsten Schritt ein, ohne zusätzliche Anfrage.
- Die bisherige Übersicht bleibt unter «Listen».

### Korrekturen
- Die Kopfzeile scrollte auf langen Seiten (Einstellungen) nach einer Bildschirmhöhe mit weg. Sie bleibt jetzt stehen; die Einstellungs-Navigation markiert beim Scrollen den Abschnitt.
- Projekte in den Einstellungen als ausgerichtete Tabelle (ID, Name, Sonar, Agent-Ordner, Cloud-Agent); vorher stand das Häkchen weit weg von seiner Beschriftung.
- Sonar unterscheidet jetzt 401 (Token ungültig oder abgelaufen) von 403 (Token gültig, aber ohne «Browse»; oft ein Projekt-Analyse-Token statt User-Token).
- Mobile Leiste unten: vier Einträge passen nebeneinander.

## [0.12.0]

### Neu
- **Coding-Agenten an Tickets:** Einstellungen → Coding-Agenten. Du legst **Verbindungen** an (SSH-Ziel mit Benutzer, Port, Schlüsseldatei; «lokal» gibt es immer)
  und **Agenten** (Claude Code, Codex, Mistral Vibe oder eigener Befehl) mit Verbindung und **Arbeitsordner**. Unter dem Arbeitsordner liegt je Projekt ein Repository
  (Ordnername = Projektname oder das neue Feld «Agent-Ordner» beim Projekt). «Testen» prüft Verbindung, tmux, Ordner und Programm.
- **Zuweisen auf der Karte:** Auf jeder Board-Karte und jeder Story im Jira-Panel steht «Agent zuweisen …». Der Dialog zeigt Ziel, Ordner, Anbieter und den Prompt
  (aus Key, Titel, Projekt, Branch, Link; Vorlage `prompts/agent-task.md`, vor dem Start änderbar). «Zuweisen & starten» oder «Nur zuweisen».
  Auf der Karte steht je Lauf ein Chip mit dem Status **zugewiesen, läuft, fertig, fehlgeschlagen, abgebrochen, verloren**. Klick öffnet das Log (alle 4 s aktualisiert),
  «Stoppen», «Entfernen» und einen kopierbaren `ssh -t … tmux attach`-Befehl zum Mitlesen und Eingreifen.
- **Remote per SSH und tmux:** pro Lauf eine Sitzung `tinyops-<Nr>` auf dem Zielhost; Prompt, Befehl, Log und Exit-Code liegen in `~/.tinyops/runs/`.
  Der Lauf überlebt einen Neustart von tinyops und eine getrennte SSH-Verbindung. **Lokal** startet ein losgelöster Prozess (`agentwrap.py`, auch unter Windows).
- Ein Agent führt je Ordner höchstens einen Lauf gleichzeitig aus.

### Sicherheit
- **Cloud-Agenten (Claude, Codex, Vibe) starten nur für Projekte mit «Cloud-Agent erlaubt»** (Standard: aus), weil Prompt und Code an den Anbieter gehen.
  Ohne Freigabe wird nicht einmal SSH aufgerufen. Eigene Befehle gelten standardmässig auch als Cloud; lokale Modelle lassen sich per `cloud: false` freigeben.
- Der **Befehl** kommt aus eingebauten Vorlagen. Nur beim Typ «custom» steht er in der `config.json` (`command`, mit `{prompt_file}`); die Oberfläche kann ihn nicht setzen oder ändern.
- Der Prompt wird als Datei übertragen (Heredoc mit eindeutigem Ende) und als ein einziges Argument gelesen, nie in eine Shell-Zeile eingebettet; getestet mit feindlichem Prompt.
- Host, Benutzer, Argumente und Ordner werden streng geprüft (kein führender `-`, keine Shell-Zeichen). SSH läuft mit `BatchMode`, strenger Host-Schlüsselprüfung
  (oder bewusst «beim ersten Mal vertrauen») und ohne Passwortabfrage. Ausgaben im Log werden von bekannten Secrets und Token-Formen (GitLab, GitHub, `sk-…`, Bearer, Private Keys) bereinigt.

### Hinweis
- Das Docker-Image enthält keinen SSH-Client; für Remote-Agenten aus dem Container ein Image mit `openssh-client` und die Schlüssel als Volume bereitstellen.

## [0.11.0]

### Neu
- **Sonar-Trend:** An jedem MR und Branch mit Analyse steht neben dem Gate eine kleine Kurve der Findings mit der Änderung seit der ersten Analyse
  (▼ weniger = grün, ▲ mehr = rot). Quelle ist Sonars eigener Verlauf (`api/measures/search_history`, ab zwei Analysen). Liefert Sonar keinen Verlauf,
  nutzt tinyops lokale Schnappschüsse der Gate-Werte (ohne zusätzliche Anfrage, gespeichert nur bei Änderung, 120 Tage). Der Report enthält eine Verlaufstabelle.
- **SonarQube 2026.1 (Multi-Quality-Rule-Modus):** Findings werden nach Auswirkung (`impacts`: Sicherheit, Zuverlässigkeit, Wartbarkeit; hoch/mittel/gering)
  statt nach alter Schwere/Art ausgewertet und im Report so benannt; die neuen Metriknamen der Gate-Bedingungen (`new_software_quality_*`) sind übersetzt.
  Ältere Versionen funktionieren weiter (Rückfall auf Schwere/Art).
- **Verbindungstest Sonar:** neuer Schritt «Pull-Request-Analyse» zeigt je Projekt, wie viele Pull Requests analysiert sind und welcher der letzte ist
  (`api/project_pull_requests/list`), und warnt, wenn die Edition keine MR-Analyse kennt.

### Hinweis
- Alle Sonar-Abfragen nutzen die Web API v1 (`/api/...`). Für Gate, Findings, Hotspots, Verlauf und Pull Requests gibt es nach Sonars Dokumentation
  noch keinen v2-Ersatz, die neue API ersetzt v1 «schrittweise»; die Endpunkt-Liste steht in Sonar unter Hilfe → Web API v2.
- Sonar speichert für `new_*`-Kennzahlen keinen Verlauf. Der Trend zählt deshalb die Findings des MR (`violations`), nicht «neue Findings».

## [0.10.0]

### Neu
- **KI-Kontingent unter der Ideenbox:** eine eingeklappte Box mit einer Zeile pro Fenster (Claude 5 h und Woche, Codex, Mistral Vibe und API).
  Sie klappt nur per Klick auf und nach jedem Reload wieder zu; das Neuladen im Hintergrund lässt eine geöffnete Box offen. Details (Reset, Dollarwerte, Alter) stehen
  in der aufgeklappten Box und, wenn aktiviert, auch in den Einstellungen unter KI-Kontingent. Die Kachel im Raster entfällt.
- **Links an MRs und Branches:** «MR öffnen» bzw. «Branch öffnen», «Sonar» und «Findings» an jedem Eintrag; **«MR erstellen»** an Branches ohne MR
  (öffnet in GitLab das Formular für einen neuen Merge Request mit dem Branch als Quelle), auch an den Branch-Chips in Stories und Board.

### Geändert
- **Abgleich seltener:** GitLab und Jira werden höchstens alle 5 Minuten abgeglichen (vorher 30 s), die Oberfläche fragt alle 5 Minuten nach (vorher 60 s),
  das Kontingent wird 5 Minuten zwischengespeichert. «Neu laden» erzwingt weiterhin einen frischen Abgleich. Steht `cache_seconds` in deiner `config.json`, gilt dieser Wert.

## [0.9.0]

### Neu
- **Sonar-Links und Findings-Report:** Hinter jedem MR und Branch mit Analyse stehen «Sonar» (Dashboard), «Findings» (offene Findings in Sonar) und
  «Report kopieren». Der Report ist Markdown für die Zwischenablage: Gate-Bedingungen, Zähler nach Schwere und Art, Findings je Datei
  (Zeile, Regel, Meldung), Security Hotspots zur Prüfung. Er enthält Pfade und Sonar-Meldungen, keinen Quelltext. Gelesen wird nur auf Knopfdruck
  (GET), höchstens `sonar.report_max` Findings (Standard 200, nach Schwere sortiert).
- **Mistral im KI-Kontingent:** Das Monatsbudget (Vibe und API, Prozent, Dollar, Reset) kommt per Lesezeichen aus dem eingeloggten Browser auf
  `admin.mistral.ai`. Das Lesezeichen liest dort nur die Budgetzahlen und öffnet tinyops mit diesen Zahlen; Cookies und Zugangsdaten sehen nur
  Browser und Mistral. tinyops prüft die Zahlen streng, markiert alte Stände («veraltet» nach 36 h, abgelaufener Monat).

### Bekannte Grenzen
- Das Mistral-Lesezeichen hängt am Seitenaufbau von `admin.mistral.ai` und ist ein Klick pro Aktualisierung. Es wurde nur gegen den Seitentext aus deinem HAR geprüft.
- Der Report wurde nur gegen den Fake-Server geprüft; Felder wie `severity` und `type` der Issues nutzt Sonar auch in neueren Versionen, die neuen «Impacts» liest tinyops nicht.

## [0.8.0]

### Neu
- **KI-Kontingent (nur lesend, standardmässig aus):** Kachel mit dem freien Rest im 5-Stunden- und Wochenfenster von **Claude** und **Codex**.
  Gelesen über die inoffiziellen Schnittstellen, die auch die CLIs nutzen (`api.anthropic.com/api/oauth/usage`, `chatgpt.com/backend-api/wham/usage`),
  mit dem Token aus der Anmeldedatei des jeweiligen CLI. Das Token wird nur gelesen, nie erneuert, gespeichert oder geloggt.
  Jeder Fehler erscheint als «nicht abrufbar» mit Grund, nie als geratene Zahl. Einstellungen mit Test, Preflight-Zeile, Zwischenspeicher.
- Mistral Vibe hat keine Abfrage und bleibt bei den von Hand gepflegten KI-Konten (Einstellungen → Weiteres).

### Bekannte Grenzen
- Beide Schnittstellen sind undokumentiert und können sich ändern; sie wurden nur gegen einen Fake-Server getestet, nicht gegen echte Konten.

## [0.7.0]

### Neu
- **SonarQube-Anbindung (nur lesend):** Quality Gate je Merge Request und je Branch als Chip in Übersicht, Board und Stories.
  Ein rotes Gate zählt bei «Braucht dich». Je GitLab-Projekt ein Sonar-Schlüssel, Token als Secret `sonar_token`
  (`TINYOPS_SONAR_TOKEN`), Verbindungstest und Preflight-Prüfung. Zwischenspeicher und Limit je Abgleich einstellbar.
  Aus per Voreinstellung. Es werden ausschliesslich GET-Anfragen gestellt.
- Versionierung nach SemVer: `server.py --version`, Version in `/healthz`, im Panel, im Docker-Image (Label und Tag), `CHANGELOG.md`.

### Enthalten aus der früheren Zählung
- Sync-Status mit Teilergebnissen, Board mit Workflow und Kategorien, Ideenbox, KI-Konten (aus), Ticketentwurf mit lokalem Modell,
  Jira-Ticket anlegen (nur mit Opt-in), Preflight, Docker/Kubernetes-Deployment, IntelliJ-Run-Configs, Liste manueller Tests.

### Bekannte Grenzen
- Sonar, Jira, GitLab und das Cluster wurden nur gegen Fake-Server und Stubs getestet, nicht gegen echte Instanzen.
- Quality Gates je MR gibt es in SonarQube erst ab Developer Edition.
