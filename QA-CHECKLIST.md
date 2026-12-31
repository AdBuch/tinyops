# Prüfliste

Kurze Aufgaben zum Selbertesten, im Panel unter **Prüfen** zum Abhaken (ok, Fehler mit Notiz, übersprungen).
Die **Grundprüfung** deckt alle Funktionen ab. Danach kommt je Release ein Abschnitt mit nur dem, was sich geändert hat.
Format einer Zeile: `- [ ] \`id\` Aufgabe → erwartet`. Ändert sich der Text, gilt der Punkt wieder als offen.
Endet eine Zeile mit `[auto: test_modul.Klasse]`, prüft das ein automatischer Test bei jedem Release. Solche Punkte zählen nicht als offen und kommen nicht in «Als Nächstes testen».
«Ergebnis kopieren» gibt Fehler und Notizen als Markdown zurück, zum Einfügen in den nächsten Auftrag.

## Grundprüfung: Start und Einstellungen

- [ ] `b-01` `python3 server.py --preflight` mit deiner Config → alle Schritte OK oder klare Hinweise, kein Token in der Ausgabe
- [ ] `b-02` `python3 server.py --selftest` → «Selbsttest bestanden» [auto: test_qa.AppQa]
- [ ] `b-03` Panel öffnen, oben rechts die Version ansehen → stimmt mit dem Release überein [auto: test_version.Version]
- [ ] `b-04` Einstellungen → «Verbindung testen» bei GitLab, Jira, Sonar und (falls genutzt) GitHub → alles grün; GitLab erkennt die MR-Felder (Reviewer, Freigaben), Jira die Projekt-Keys, Sonar die Projektschlüssel, GitHub die Repos
- [ ] `b-08` Eine Einstellung ändern und speichern, dann `config.json` öffnen → geändert, kein Token im Klartext [auto: test_settings.BuildAndSave]
- [ ] `b-09` Seitenmenü der Einstellungen beim Scrollen → bleibt sichtbar [auto: test_ui.SettingsNav]

## Grundprüfung: Fokus und Ablauf

- [ ] `b-10` Fokus öffnen → «Du bist dran» zeigt Blocker zuerst, jedes Vorhaben mit genau einem nächsten Schritt [auto: test_flow.Derive]
- [ ] `b-11` Ein Vorhaben anklicken → Detail-Panel mit Stationen, nächstem Schritt, MRs und Branches [auto: test_ui.Detail]
- [ ] `b-12` «Schritt erledigt» bei einem Jira-Vorhaben → nächste Station, kleine Punkte-Meldung [auto: test_flow.AppFlow]
- [ ] `b-13` «Schritt erledigt» bei einem Branch ohne Ticket → abgelehnt mit «braucht zuerst ein Ticket» [auto: test_flow.AppFlow]
- [ ] `b-14` Branch ohne Ticket → «tiny-Ticket anlegen» → LOC-Ticket, Kategorie gleich Projekt, Branch hängt dran [auto: test_flow.AppFlow]
- [ ] `b-15` Teilschritt anlegen und abhaken → +3 XP einmal, ab- und wieder anhaken zählt nicht doppelt [auto: test_flow.AppFlow]
- [ ] `b-16` Vorhaben «Als Fokus anheften» → steht oben; Blocker anderswo nur als kleiner Hinweis [auto: test_flow.AppFlow]
- [ ] `b-17` Tasten j/k, Enter, n, i, Esc → wählen, öffnen, neue Aufgabe, Idee, schliessen [auto: test_ui.Detail]
- [ ] `b-18` Kopfzeile «GitLab vor X min» bei abgeschaltetem VPN → Quelle rot, alte Einträge «veraltet» statt verschwunden [auto: test_flow.Derive]

## Grundprüfung: MRs, Reviews, Abnahme

- [ ] `b-20` Eigener MR ohne Reviewer → nächster Schritt «Reviewer zuweisen» [auto: test_flow.Derive]
- [ ] `b-21` MR mit Freigabe oder Daumen → Chip mit Namen, «Mergen» erst danach [auto: test_flow.Derive]
- [ ] `b-22` MR bei «Testen»: Notiz und Umgebung eingeben, «Getestet» → Abnahme mit Commit-SHA [auto: test_flow.AppFlow]
- [ ] `b-23` Danach einen Commit pushen und neu laden → «Erneut testen», alte Abnahme veraltet [auto: test_flow.Derive]
- [ ] `b-24` Review-Queue «Andere warten auf dich» → MRs von Kollegen mit Wartezeit [auto: test_review.GitLabApp]
- [ ] `b-25` Pipeline rot → Blocker «Pipeline reparieren» mit Link [auto: test_flow.Derive]
- [ ] `b-26` Sonar-Gate rot → «Report kopieren» liefert Findings mit Pfaden, ohne Quelltext [auto: test_sonar.ReportTests]

## Grundprüfung: Board, Ideen, Jira

- [ ] `b-30` Board: Karte in eine andere Spalte ziehen → Station gesetzt, im Fokus gleich
- [ ] `b-31` Branch-Chip auf eine Karte ziehen → verknüpft; «Lösen» trennt wieder
- [ ] `b-32` Idee festhalten (Taste i), dann im Board mit Kategorie einplanen → Aufgabe in «Geplant» [auto: test_board.BoardApp]
- [ ] `b-33` Ticket-Entwurf für einen MR ohne Ticket (Vorlage, ohne KI) → Titel und Beschreibung aus MR und Commits [auto: test_ticket.AppTicketFlow]
- [ ] `b-34` Ticket in Jira anlegen (nur mit `allow_create`) → Rückfrage, dann Key mit Link [auto: test_ticket.JiraCreate]

## Grundprüfung: Agenten

- [ ] `b-41` restricted-Projekt: Cloud-Agent zuweisen → ausgegraut bzw. abgelehnt [auto: test_agents.Gate]
- [ ] `b-42` Lokalen Agenten zuweisen und starten → läuft im Worktree `.tinyops-wt/<nr>`, dein Checkout bleibt sauber [auto: test_agents.Isolation]
- [ ] `b-43` Lauf öffnen → Log live, «Befehl zum Mitlesen kopieren» funktioniert im Terminal
- [ ] `b-44` Lauf stoppen → Status «abgebrochen», Prozess weg [auto: test_agents.Local]
- [ ] `b-45` internal mit Cloud-Pfaden, Cloud-Agent → Export nur dieser Pfade; «Übernehmen» legt Branch `agent/<key>-<nr>` an [auto: test_agents.Isolation]
- [ ] `b-46` Agent fragt (`tinyops-ask`) → «Agent fragt» unter «Du bist dran», Antwort kommt an [auto: test_agents.Questions]
- [ ] `b-47` Nach dem Lauf → Belege (tinyops-check) und Bericht im Lauf-Dialog [auto: test_agents.Questions]

## Grundprüfung: Verlauf und Review-Punkte

- [ ] `b-50` Log → Verlauf → «Kette prüfen» → in Ordnung [auto: test_audit.Chain]
- [ ] `b-51` `python3 server.py --verify-audit` → in Ordnung, Exit 0 [auto: test_qa.AppQa]
- [ ] `b-52` Detail-Panel → Verlauf zeigt die eigenen Entscheidungen zum Vorhaben [auto: test_ui.Detail]
- [ ] `b-53` «Offene Punkte» bei einem MR mit Kommentaren → nur offene Threads, Datei:Zeile stimmt [auto: test_review.GitLabApp]
- [ ] `b-54` «Als Prompt kopieren» → Markdown mit Zielangaben, Kommentare als Zitat [auto: test_review.Unit]
- [ ] `b-55` Gleiches Jira-Ticket zweimal in 10 min anlegen → Rückfrage nennt das erste [auto: test_audit.JiraDuplicate]

## 0.19.0

- [ ] `r19-01` Vorhaben als Fokus anheften → Zeit läuft im Fokus-Kopf, «Pause» hält sie an [auto: test_ui.PinAndTime]
- [ ] `r19-02` 20 min nichts im Panel tun, dann zurück → Lücke vorgeschlagen, zählt erst nach «Zählen» [auto: test_time.Book]
- [ ] `r19-03` Fokus auf ein anderes Vorhaben wechseln → alte Zeit endet, neue beginnt [auto: test_time.Book]
- [ ] `r19-04` Tab «Zeit» → Entwurf je Ticket, auf 15 min gerundet, Text und Belege (Stationen, Abnahmen) [auto: test_time.AppTime]
- [ ] `r19-05` Entwurf ändern (Minuten, Text) → «bearbeitet», bleibt beim Neuladen so [auto: test_time.AppTime]
- [ ] `r19-06` Zwei Entwürfe zusammenlegen → einer mit der Summe, der andere verworfen [auto: test_time.AppTime]
- [ ] `r19-07` Zeile «Von Hand» mit Ticket und Minuten → neuer Entwurf [auto: test_time.AppTime]
- [ ] `r19-13` Tab «Prüfen»: Selbsttest ausführen, einen Punkt als Fehler mit Notiz markieren, «Ergebnis kopieren» → Selbsttest grün, das Markdown enthält den Fehler mit Notiz [auto: test_qa.AppQa]

## 0.20.0

- [ ] `r20-01` Idee festhalten, im Board öffnen, «Mit dem lokalen Modell bewerten» → Empfehlung, Kategorie, Nutzen, Aufwand; bei einer ähnlichen Idee erscheint «Ähnlich»; dann «Ticket daraus» → «Entwurf mit KI» → Text vom Modell, die Idee ist die Quelle (seit 0.48 mit `r20-04`)
- [ ] `r20-02` «Selbst bewerten» und speichern → Bewertung «von dir», auch ohne Modell [auto: test_v20.Ideas]
- [ ] `r20-03` «Ticket daraus» → Entwurf mit Story, Akzeptanzkriterien, Risiken, Tests, Abhängigkeiten [auto: test_v20.Ideas]
- [ ] `r20-05` «Als tiny-Ticket» mit Kategorie → LOC-Aufgabe in «Geplant», Akzeptanzkriterien als Teilschritte, Idee erledigt [auto: test_v20.Ideas]
- [ ] `r20-06` Mit `allow_create`: «In Jira anlegen» aus einer Idee → Jira-Ticket, Teilschritte am Ticket, Verlauf «Ticket aus Idee» [auto: test_v20.JiraFromIdea]
- [ ] `r20-09` Danach «Getestet» → Abnahme zeigt den SHA des Worktrees [auto: test_v20.Ide]
- [ ] `r20-10` Neuen Commit auf den MR pushen, neu laden → Chip «IntelliJ … (veraltet)», nächster Schritt sagt «neu öffnen» [auto: test_v20.Ide]
- [ ] `r20-11` Im Worktree eine Datei ändern, × am Chip → Rückfrage wegen geänderter Dateien [auto: test_v20.Ide]
- [ ] `r20-12` Vorhaben auf «Fertig» → saubere Worktrees sind weg (`git worktree list`) [auto: test_v20.Ide]
- [ ] `r20-13` MR mit Review-App (Environment `review/<branch-slug>`) → «Review-App» im Panel und beim Testen öffnet die URL [auto: test_v20.ReviewApp]

## 0.21.0

- [ ] `r21-02` Im Panel → Hinweis «Aktualisiert auf v0.21.0» mit neuen Prüfpunkten, «Was ist neu?» zeigt den CHANGELOG, × blendet ihn aus [auto: test_start.PanelNote]
- [ ] `r21-03` Nochmals `python3 start.py --check` → «Auf dem neuesten Stand» [auto: test_start.Starter]
- [ ] `r21-04` Eine Datei im Checkout ändern, `python3 start.py` → «Geänderte Dateien … kein Update», tinyops startet trotzdem [auto: test_start.Starter]
- [ ] `r21-05` VPN/Netz aus, `python3 start.py` → «Nicht erreichbar … Start mit dem, was da ist» [auto: test_start.Starter]

## 0.21.1

- [ ] `r211-03` Launcher für dein System herunterladen und starten (ohne bestehende Installation) → lädt nach `~/.local/share/tinyops/app` bzw. `%LOCALAPPDATA%\tinyops\app`, Browser geht auf; unter Windows auch Doppelklick auf `start.cmd`, SmartScreen mit «Weitere Informationen → Trotzdem ausführen» übergehen (früher `r21-06`)
- [ ] `r211-04` Launcher mit `--where` → zeigt Ordner, Repo `AdBuch/tinyops`, Version v0.21.1 und dein Python [auto: test_launcher.Launcher]
- [ ] `r211-06` `python3 tinyops-launcher.pyz --demo` → wie der Launcher, mit Demo-Daten [auto: test_launcher.Launcher]

## 2026.53.13

Korrektur: kein Review und kein Test auf einem Koordinator-Lauf.

- [ ] `r5313-01` Review und Test mit einem Koordinator-Lauf als Grundlage werden abgelehnt, mit Grund [auto: test_v5310.InApp]

## 2026.53.12

Endspurt A, achter Teil: die Rolle Koordinator (E27). `r5303-01` geht in `r5310-01` auf.

- [ ] `r5310-01` Unter Universen eine Vorlage speichern. In der Weiche für eine Aufgabe ohne Universum einen lokalen Agenten als Koordinator und einen als Entwickler besetzen, «Ablauf» einschalten, beim Koordinator «Starten» → im Dialog steht die Phase «Koordinieren», der Prompt beginnt mit «# Koordinieren» und sagt «Du änderst keinen Code». Starten → spätestens etwa eine Minute nach seiner Bitte steht unter Universen ein Universum mit dem Ticket als Namen (IntelliJ bleibt zu), im Audit `universe.create_request` und `universe.up` mit «agent»; ein zweites `tinyops-env anlegen` im selben Lauf wird abgelehnt. Ist er fertig, startet der Ablauf von selbst den Entwickler auf demselben Branch; in dessen Auftrag steht «Eingerichtet vom Koordinator» mit seinem Bericht. Einmal im Worktree des Koordinators eine Datei ändern und committen lassen → der Ablauf hält an mit «Der Koordinator ändert keinen Code … 1 Commit». Spätestens 30 s nach «fertig» des Entwicklers zeigt die Karte «<Repo>: Lauf <neu> … nachgezogen»
- [ ] `r5310-02` Rolle, Phase, Vorlage, Befehl `/coordinator`, Leitplanken «Nichts ändern», Besetzung mit Ersatz, «ändert keinen Code», Bericht als Zitat [auto: test_v5310.Rules]
- [ ] `r5310-03` Ablauf: danach Planen oder Entwickeln, Halt bei Commits oder offenen Dateien, Halt ohne Nachweis (gemeinsamer Ordner, kein gelesenes Git-Ergebnis), Halt ohne Planer und Entwickler, spätere Schritte unverändert [auto: test_v5310.Decide]
- [ ] `r5310-05` Ergebnis mit echtem Git: sauberer Lauf geht weiter, älterer Commit ohne neuen Commit hält an, Git oder Ausgangsstand nicht lesbar hält an [auto: test_v5310.GitProof]
- [ ] `r5310-06` Koordinator in den Ansichten und in Gesprächen, der Ablauf geht danach nicht zurück [auto: test_v5310.Talks]
- [ ] `r5310-04` In der App: Entwickler startet auf Projekt und Branch des Koordinators, sein Bericht im Auftrag [auto: test_v5310.InApp]

## 2026.53.11

- [ ] `r5311-01` Frage, Antwort, Einwand und Hinweis zwischen Agenten, Grenzen und Halt im Ablauf [auto: test_talk.Rules]
- [ ] `r5311-02` Runde zeigt Gespräche mit Stand; Ungeklärtes steht bei «Du bist dran» [auto: test_ui.ReviewTeam]
- [ ] `r5311-03` Nutzungsbericht mit «Was nicht lief, wie es sollte», ohne Ticket-Angaben [auto: test_talk.Friction]

## 2026.53.9

- [ ] `r5309-01` Weiche, eigene Aufgabe: vier Ansichten, offen ist die aktuelle, nichts springt [auto: test_ui.ReviewTeam]
- [ ] `r5309-02` Gespräche und Berichte der Agenten sind gerendert, HTML darin nicht [auto: test_ui.ReviewTeam]
- [ ] `r5309-03` Branches mit Worktrees in jeder Ansicht, Kommentare von Kollegen und Sonar-Findings im Review [auto: test_ui.ReviewTeam]

## 2026.53.8

- [ ] `r5308-01` Einstellungen → Agent «Testen» prüft Verbindung, tmux, Arbeitsordner und Programm (bisher `b-40`); bei der Verbindung Kontext und Namespace eintragen, «Kubernetes prüfen» ist grün, ein falscher Kontext rot. Analyse-Prompt laufen lassen, Bauplan übernehmen, dort einmal `docker login` → der Agent baut mit Maven, pusht (Tag `<Ticket>-SNAPSHOT`) und startet seinen Stand, du siehst, öffnest und stoppst ihn, im Namespace bleibt nichts liegen
- [ ] `r5308-03` Agent und tinyops steuern dieselbe Testumgebung, Fehler und Abbrüche sind sichtbar [auto: test_v5308.OnTheAgent]
- [ ] `r5308-04` Bauplan: Reihenfolge, Tag, Digest, Compose ohne Pushen, Fehler lassen den alten Stand laufen [auto: test_buildplan.Runs]

## 2026.53.7

Refactoring: Ersetzen der GitLab-Entwürfe als eigener Ablauf, Verhalten unverändert (von Hand weiter mit den Punkten zu Review-Entwürfen aus 0.42, 2026.49.8 und 2026.51.5).

- [ ] `r5307-01` Entwürfe ersetzen: Reihenfolge der Aufrufe, Antwort, fremde und unmarkierte Entwürfe bleiben, Audit, Rückfall, Ist-Stand nach einem Teilfehler [auto: test_draftflow.Contract]
- [ ] `r5307-02` Ablauf ohne App mit Ersatzclient und Ersatz-Store: Schritte, Fehler mit Schritt, Rückfall Bereich → Zeile → allgemein [auto: test_draftflow.Flow]

## 2026.53.5

- [ ] `r5305-01` MR mit zwei Reviewern: beide auf demselben Commit, Befunde zusammen, nur einer je Stelle angehakt [auto: test_ui.ReviewTeam]
- [ ] `r5305-02` Eigene Aufgabe: zwei Reviewer, Befunde gemeinsam zurück, beide prüfen erneut, jeder im eigenen Arbeitsbaum [auto: test_v5305.Loop]
- [ ] `r5305-03` Branch oder Commit des Entwicklers fehlt beim Reviewer: nichts startet [auto: test_v5305.Handover]

## 2026.53.4

- [ ] `r5304-01` Projekt nicht eingerichtet: lokaler Agent wählbar, Cloud erst mit dem Haken, der nur für dieses Review gilt [auto: test_ui.ReviewUnknownProject]
- [ ] `r5304-02` Start ohne Projekt: eigener Ordner, aufgeräumt, nie ein Repository, Haken nur am Rechner und nie bei eingerichteten Projekten [auto: test_v5304.Start]

## 2026.53.3

Endspurt A, siebter Teil: `tinyops-env anlegen` im Lauf (E27). `r5204-01` ging in `r5303-01` auf, das seit 2026.53.12 in `r5310-01` aufgeht.

- [ ] `r5303-02` Regeln: Bitte lesen (Vorlage), Name aus dem Ticket, welche Vorlage, abgelehnt (Agenten-Rechner, schon ein Universum, einmal je Lauf, gerade am Anlegen, drei Universen), ok erst mit Universum im Store, fehler nur, wenn noch nichts geschrieben war, sonst unklar, Auftrag mit Ersatzadaptern [auto: test_v5303.Rules]
- [ ] `r5303-03` Skript: Bitte mit gemeinsamer Nummer, Exit 0, 1, 3, 4, `--wait`, auf einem Agenten-Rechner keine Bitte, falsche Eingaben schreiben keine Bitte [auto: test_v5303.Helper]
- [ ] `r5303-04` In der App: festhalten vor dem Anlegen, Lauf als Quelle, `<nr>.universe` neu vor der Antwort, zweiter Lauf wartet, Fehler und Neustart, nur lokal [auto: test_v5303.InApp]

## 2026.53.2

Direkt beauftragt: Review nur mit den Änderungen, Zugriff über das VPN, Oberfläche fürs Handy.

- [ ] `r5302-01` «Nur die Änderungen» ohne Klon, «Ganzes Repository» mit Prüfung, ob es beim Agenten liegt [auto: test_ui.ReviewScope]
- [ ] `r5302-02` Handy von aussen: «Für dich», antworten, Review öffnen, kein seitliches Scrollen; am Rechner unverändert [auto: test_ui.PhoneOutside]
- [ ] `r5302-03` Zugriff aus dem Netz: Stand je Adresse, Hilfe, Neustart angesagt, keine Docker-Netze [auto: test_ui.AccessPage]
- [ ] `r5302-04` Adressen ordnen, Stand beim Lauschen, Link mit der richtigen Adresse, Anmeldeseite [auto: test_v5302.Status]

## 2026.53.1

Direkt beauftragt: Reiter «Reviews» und Lauschen nur im VPN.

- [ ] `r5301-01` Reiter «Reviews»: Zahl am Reiter und oben, älteste zuerst, eigene MRs nie, Entwürfe und Zurückgeschickte getrennt, «?» bei fehlender Quelle [auto: test_ui.ReviewsTab]
- [ ] `r5301-02` Regeln für offen, beim Autor und unvollständig [auto: test_v5301.Panel]
- [ ] `r5301-03` Adressen: mehrere, VPN beim Start aus, Port belegt, Eingabe in den Einstellungen [auto: test_v5301.Listen]
- [ ] `r5301-04` Echter Server auf zwei Adressen: lokal frei, die andere nur mit Schlüssel, sonst nirgends [auto: test_v5301.TwoAddresses]
- [ ] `r5301-05` Diff: Zeilennummern, Befunde und Kommentare an der Zeile, nebeneinander, bewerten, Review-Art, bleibt beim Abgleich offen [auto: test_ui.ReviewsTab]
- [ ] `r5301-06` Diff lesen und kürzen, nichts fehlt stillschweigend; Einstufung, Bewertung, Review-Art ohne Namen beim Agenten [auto: test_v5301b.InApp]
- [ ] `r5301-07` Dateien nach Art, Testfälle in Worten für Java, TypeScript, Python und Go: neu, geändert, entfernt [auto: test_v5301b.Groups]

## 2026.52.4

Endspurt A, sechster Teil: `tinyops-env starten` im Lauf (E27). `r5203-01` ging in `r5204-01` auf, das seit 2026.53.3 in `r5303-01` aufgeht.

- [ ] `r5204-02` Regeln: Bitte lesen (nur «starten», nur gültige Namen), welches Universum (nur das der Aufgabe, mit Umsystemen), warten bis «läuft», abgelehnt, fehlgeschlagen, nach 20 min aufgegeben, höchstens drei Starts je Lauf [auto: test_v5204.Rules]
- [ ] `r5204-03` Bitte lesen und Antwort schreiben (erst .tmp, dann umbenennen); die App schreibt beim Start nie Bitte oder Antwort [auto: test_v5204.Files]
- [ ] `r5204-04` Skript: Bitte mit Nummer, wartet auf die Antwort (Exit 0, 1, 3), keine zweite Bitte, solange eine offen ist, `--wait`, nur am Ort des Universums, falsche Eingaben schreiben keine Bitte [auto: test_v5204.Helper]
- [ ] `r5204-05` In der App: Wächter startet und antwortet, nur lokale Läufe und das eigene Universum, Audit mit «agent», Fehler halten den Wächter nicht auf [auto: test_v5204.InApp]

## 2026.52.3

Endspurt A, fünfter Teil: `tinyops-env` im Lauf (E27). `r5111-01` ging in `r5203-01` auf, das seit 2026.52.4 in `r5204-01` aufgeht.

- [ ] `r5203-02` Regeln: Universen der Aufgabe (neueste zuerst, höchstens drei), Zustand der Umsysteme, Text ohne fremde Zeilen, Namen von Diensten und Universen [auto: test_v5203.Rules]
- [ ] `r5203-03` Datei zum Lauf lokal und im Startskript gleich, als Heredoc, nur eigene Namen; ein Fehler hält keinen Start auf [auto: test_v5203.Files]
- [ ] `r5203-04` Skript mit Ersatz für docker: zeigen, Logs mit Zeilen und Diensten, nur am Ort des Universums, falsche Eingaben rufen docker nie auf, stoppt und entfernt nichts [auto: test_v5203.Helper]
- [ ] `r5203-05` In der App: Port verdrahtet, lokaler und entfernter Start bekommen die Datei, ohne Universum keine [auto: test_v5203.InApp]

## 2026.52.1

Endspurt A, vierter Teil: Agent-Branch anlegen über `tinyops-branch` (E27). `r5109-01` geht in `r5201-01` auf.

- [ ] `r5201-01` Weiche, Aufgabe mit Läufen in zwei Repos (einer auf einem Agenten-Rechner) → «Branch-Karte» aufklappen: je Repo Feature-Branch, MR, Agent-Branches und jeder Worktree mit Ort. Einen Entwickler-Lauf beauftragen, `tinyops-branch anlegen --wechseln teil-b "Grund"` aufzurufen, dort zu committen und mit `tinyops-branch übernehmen "Grund"` vorzuschlagen → nach dem Lauf steht `agent/teil-b` beim Lauf mit «im Lauf angelegt … beim Anlegen darauf gewechselt», der Worktree ohne «falscher Branch», der Vorschlag mit «(im Lauf angelegt)». In einem Agenten-Worktree von Hand `git switch -c anders` → «Neu prüfen» zeigt «falscher Branch»
- [ ] `r5201-02` Regeln: nur `agent/…` mit gültigem Namen, jüngster Eintrag je Branch, höchstens 20, «angelegt» ist kein Vorschlag, gewechselter Branch ist kein «falscher Branch» [auto: test_v5201.Rules]
- [ ] `r5201-03` Skript gegen echtes git: legt an ohne zu wechseln, wechselt nur von einem Agent-Branch aus, überschreibt nichts, lehnt schlechte Namen ab; Übernehmen vorschlagen geht weiter [auto: test_v5201.Helper]
- [ ] `r5201-04` Angelegte Branches eingesammelt, auf der Branch-Karte beim Lauf, eine leere Datei löscht den Stand nicht [auto: test_v5201.InApp]

## 2026.52.2

Refactoring: Universumserstellung in Schritte aufgeteilt, Verhalten unverändert (von Hand weiter mit den Punkten zu Universen aus 0.49 und 2026.50.2).

- [ ] `r5202-01` Universum anlegen und bearbeiten: alte und neue Eingabeform, Quellen, Portblock, Warnungen, Dateien, Datensatz, Audit, Zurücknehmen [auto: test_unibuild.Contract]
- [ ] `r5202-02` Schritte ohne App mit Ersatzadaptern: Reihenfolge der Nebenwirkungen, abgeschlossene Schritte bei einem Fehler [auto: test_unibuild.Steps]

## 2026.51.11

Endspurt A, dritter Teil: Das Universum zieht nach jedem Entwickeln-Lauf nach (E27). `r32-04` geht in `r34-02` auf, `r5111-01` in `r5203-01`.

- [ ] `r5111-02` Regeln: nur Repos aus einem Lauf, jüngster fertiger Entwickeln-Lauf derselben Aufgabe und desselben Repos, wartet auf laufende, höchstens drei Versuche im Stundentakt [auto: test_v5111.Rules]
- [ ] `r5111-03` Mit echtem git: zieht in denselben Worktree nach, ohne Branch zu verschieben; geänderter, fremder Ordner und dein Checkout bleiben [auto: test_v5111.Pull]

## 2026.51.10

4K mit 100 % auf 43 Zoll (Rückmeldung vom 19.12.). Von Hand in `r5108-01`.

- [ ] `r5110-02` Weiche bei 3840 px in zwei Spalten, Entscheidung über die ganze Breite [auto: test_ui.Screens4K]

## 2026.51.9

Endspurt A, zweiter Teil: `tinyops-branch` im Lauf, Übernehmen vorschlagen auf der Branch-Karte (E27). `r5107-01` geht in `r5109-01` auf, das in `r5201-01`.

- [ ] `r5109-02` Skript gegen echtes git: zeigen, Vorschlag mit Fakten, langer Grund bleibt gültig, legt keinen Branch an; übernehmbar nur sauberer Agent-Branch mit Commits [auto: test_v5109.Helper]
- [ ] `r5109-03` Vorschlag eingesammelt (hier und über SSH), jüngster gilt, nach dem Übernehmen weg, auf der Branch-Karte [auto: test_v5109.InApp]

## 2026.51.8

Deine drei Bildschirme und das Handy (Wunsch vom 19.12.). `r5106-01` geht in `r5108-01` auf.

- [ ] `r5108-01` Auf jedem deiner Bildschirme (Full HD, 2300×1440, 4K) Fokus, Weiche, Prüfen und Workspaces ansehen → nirgends ein seitlicher Scrollbalken, die Ansichten nutzen die Breite, keine Liste ragt unter den Bildschirm; in der Weiche steht bei 2300×1440 und 4K das Gespräch rechts neben der Aufgabe (bei Full HD darunter); bei 4K mit 100 % liegen dazu Aufstellung links und Ablauf, Branch-Karte und Kriterien rechts nebeneinander (seit 2026.51.10). Fokus: «Agenten» ist die oberste Karte rechts, lange Titel links brechen um. Auf dem Handy die Weiche öffnen → einspaltig, nichts ragt rechts hinaus
- [ ] `r5108-02` Vier Bildschirmgrössen, alle Hauptansichten ohne seitliches Scrollen, genutzte Breite, Höhen passen, Gespräch neben der Aufgabe [auto: test_ui.Screens]
- [ ] `r5108-03` Handy: Weiche einspaltig, kein seitliches Scrollen [auto: test_ui.ScreensPhone]

## 2026.51.7

Endspurt A, erster Teil: Branch-Karte je Aufgabe, Aufräumen beim Abschluss von selbst (E27). `r5002-06` und `r46-02` gehen in `r5107-02` auf, `r5107-01` in `r5109-01`.

- [ ] `r5107-02` Dieselbe Aufgabe (mit Universum) auf «Fertig» setzen, in einem Worktree vorher eine Datei ändern → spätestens nach 10 Minuten sind die sauberen Worktrees hier und auf dem Agenten-Rechner weg (`git worktree list` dort), der geänderte bleibt; die Branch-Karte sagt «Von selbst aufgeräumt … bleiben: … geänderte Dateien», die Branches `agent/…` sind noch da. Das Universum steht noch; «Aufräumen» bei der Aufgabe nimmt es mit, unten links «Abgeschlossenes aufräumen» zeigt danach nichts mehr. Workspaces → «Worktrees aufräumen» zeigt beide Orte mit Lauf und Ticket
- [ ] `r5107-03` Warnungen je Worktree, Karte aus Läufen, Karte der Aufgabe und Universen, nicht erreichbare Orte [auto: test_v5107.Build]
- [ ] `r5107-04` Aufräumen nur bei «Fertig», einmal, nach Fehler später, wieder geöffnet neu; nur was weg darf [auto: test_v5107.InApp]
- [ ] `r5107-05` Scan meldet «gepusht» (echtes git), alte Ausgaben lesbar; Regeln fürs Aufräumen [auto: test_v5107.Scan]
- [ ] `r5107-06` Oberfläche, Route, Wächter, Feinschliff verdrahtet [auto: test_v5107.Wiring]

## 2026.51.6

Seitenleiste (Wunsch vom 07.12.), Feinschliff aus dem Bericht 2026-51. `r48-03` geht in `r5106-01` auf, `r5106-01` seit 2026.51.8 in `r5108-01`.

- [ ] `r5106-02` Leisten ohne Überlauf bei 1600 und 1300 Pixeln, Agenten oben, Version zeigt Neues [auto: test_ui.Sidebar]

## 2026.51.5

Korrektur: Review-Befunde an der richtigen Zeile, mit Bereich und Seite des Diffs. `r4908-01` geht in `r5105-01` auf.

- [ ] `r5105-01` Review mit Agent an einem MR, der Zeilen entfernt und hinzufügt. Unter «Bearbeiten» einen Befund auf einen Bereich setzen (Zeile und «bis»), einen auf «alt» an einer entfernten Zeile und einen auf eine Zeile hinter dem Dateiende einer neuen Datei; dann «als Entwürfe in GitLab» → in GitLab überspannt der erste Entwurf den Bereich, der zweite sitzt links an der entfernten Zeile. In tinyops steht bei jedem Befund «als Bereich», «alte Fassung», «an der Zeile» oder «allgemein» mit Grund (hier: Zeile nach dem Dateiende); Text auf Englisch
- [ ] `r5105-02` Bereich und alte Fassung aus Hilfsprogramm, Block, JSON, Tabelle und Aufzählung; rückwärts genannt; alte Läufe unverändert [auto: test_v5105.Parse]
- [ ] `r5105-03` Position je Seite, Bereich mit `line_range` und Kennung der Diff-Zeile, gelöschte und neue Dateien, Grund bei «allgemein» [auto: test_v5105.Plan]
- [ ] `r5105-04` Abgelehnter Bereich an der ersten Zeile, Ort je Befund gespeichert, Kopieren wieder lesbar, Bearbeiten behält Bereich und Seite [auto: test_v5105.Drafts]
- [ ] `r5105-05` Vorlagen: in der Datei zählen, Bereich, alte Fassung; Oberfläche zeigt Ort und Ergebnis [auto: test_v5105.Texts]

## 2026.51.4

Review-Aufgaben in der Weiche (Wunsch vom 16.12. abends): eigene Schritte und je Schritt, was zu tun ist, Vorprüfung im Ablauf, Review ohne geklontes Repository, Testen von Hand mit einem Klick. `r42-03` geht in `r5104-01` auf, `r36-03` in `r5104-02`.

- [ ] `r5104-01` MR eines Kollegen in der Weiche → oben die Schritte Ansehen → Vorprüfung → Befunde sichten → (Von Hand testen) → Entscheiden → Beim Autor, keine Ticket-Schritte; oben steht je Schritt, was zu tun ist, mit einem Knopf. Einen Agenten auf «Reviewer» ziehen, bei dem das Repository **nicht** geklont ist, «Vorprüfung starten» (ein Satz als Ziel) → der Lauf sagt «über die API», im Auftrag steht «ohne Repository», nach dem Lauf: Befunde mit Datei und Zeile, der Bericht sagt, ob das Ziel erreicht ist; «Stand holen: Repo beim Agenten» erzwingt den Worktree. «Befunde sichten» → als Entwürfe anlegen → der Schritt springt auf «Entscheiden»
- [ ] `r5104-02` Beim selben MR «Ablauf: bei jedem neuen Stand von selbst vorprüfen» an → «Zum Testen vorbereiten» → ein Klick legt das Universum `mr-<nr>` an (nur das Repo des MR geladen) und öffnet IntelliJ; die Schritte des Reviewers zum Testen von Hand abhaken. In GitLab «Änderungen anfordern» → nach dem Abgleich «Beim Autor»; der Autor schiebt nach und fordert das Review neu an → die Aufgabe ist wieder bei dir, der Reviewer prüft den neuen Stand von selbst vor
- [ ] `r5104-03` Diffs, geänderte Dateien, binär, zu gross, umbenannt, gelöscht, nur freigegebene Pfade, kein Pfad hinaus; Auspacken beim Agenten [auto: test_review_weiche.Pack]
- [ ] `r5104-04` Review ohne Repository: automatisch, erzwungen, alter Agent ohne Worktree, Modus api mit Aufräumen, Schritte von Hand des Reviewers [auto: test_review_weiche.Api]
- [ ] `r5104-05` Ablauf bei Reviews: Vorprüfung auf dem aktuellen Stand, neu nach einem Push, wartet beim Autor, hält bei Fehler [auto: test_review_weiche.Flow]
- [ ] `r5104-07` Stand des MR aus dem Abgleich, Reviewer aus der Besetzung [auto: test_review_weiche.InApp]
- [ ] `r5104-06` Schritte und How-to eines Reviews in der Weiche [auto: test_review_weiche.Page]

## 2026.51.3

Ablauf je Aufgabe in der Weiche (Wunsch vom 16.12.: Agenten reichen Ergebnisse weiter). `r5002-04` geht in `r5103-01` auf.

- [ ] `r5103-01` Weiche, Aufgabe mit Kriterien: Planer, Entwickler, Reviewer und Tester besetzen, unter «Ablauf» «Einschalten», Planer starten → nach dem Plan «Plan freigeben» → der Entwickler startet von selbst, sein Auftrag (Log → Gesendeter Prompt) enthält den freigegebenen Plan; danach startet das Review mit Bericht und Commits; mit Befunden gehen sie zurück in die Sitzung des Entwicklers, danach prüft derselbe Reviewer erneut; dann der Test; widerspricht der Tester, geht es zurück, die Zeile unter «Kriterien» ist orange. Die Kette zeigt jeden Lauf mit dem, was er bekommen hat; nach zwei Runden hält der Ablauf mit Grund an, «Weiter» geht weiter. Ein Kriterium selbst mit ✓ abnehmen, eines mit ✗ und einem Satz; Haupt-Entwickler beschäftigt → der Ersatz springt ein. Ausgeschaltet: «Starten» beim Entwickler nimmt den freigegebenen Plan mit, «Befunde an den Entwickler» und «Reviewer prüft erneut» gehen von Hand
- [ ] `r5103-02` Nächster Schritt je Lage: Freigabe, Entwickeln, Review, Test, zurück mit Befunden oder nicht bestätigten Kriterien, erneut prüfen, Halt nach N Runden, Fehler [auto: test_ablauf.Decide]
- [ ] `r5103-03` Weiterreichen genau einmal je Lauf, Runden zählen, Halt mit Grund bis «Weiter», neues Review, wenn die Sitzung des Reviewers weg ist [auto: test_ablauf.Tick]
- [ ] `r5103-04` Freigabe des Plans startet den Entwickler mit Plan, Projekt und Branch aus dem Plan-Lauf, im Audit; Wächter reicht weiter [auto: test_ablauf.InApp]
- [ ] `r5103-05` Kette, «Plan freigeben», Entwickeln nimmt den freigegebenen Plan mit [auto: test_ablauf.Page]

## 2026.51.2

Weiche nach deinem Wunsch vom 16.12.: Details in der Mitte, links höchstens drei Aufgaben, je Agent ein Gesprächsreiter, Agenten sprechen über tinyops miteinander. `r5004-02` geht in `r5102-01` auf, `r40-01` in `r5102-02`.

- [ ] `r5102-01` Weiche mit mehr als drei Aufgaben, einige davon in «Planen» → links stehen genau drei, zuerst die, bei denen du dran bist, Geplantes erst, wenn sonst weniger als drei da sind; der Rest unter «Weitere». «Details» → die Details stehen in der Mitte, die Übersicht der Aufgabe rutscht nach rechts; Klick auf die Übersicht oder Escape → zurück; links eine andere Aufgabe wählen, während die Details offen sind → Details wechseln mit. Eine Aufgabe auf «Fertig» → nur noch unter «Archiv»; im Gespräch steht die neueste Nachricht unten im Blick; Prüfen: Klick auf die Kennung eines Punkts kopiert Kennung, Aufgabe und Erwartung
- [ ] `r5102-02` Aufgabe mit Entwickler (Claude Code oder Codex auf dem Agenten-Rechner) und Reviewer, beide gelaufen → unter «Gespräch» je ein Reiter, im Reiter des Entwicklers nur seine Nachrichten; dort eine Nachfrage senden → gleiche Sitzung, derselbe Ordner und Branch, während des Laufs Zeilen wie «▸ Bash: …». Der Reviewer ruft `tinyops-say entwickler "…"` auf → Reiter «Runde» zeigt die Nachricht mit «an Entwickler zustellen»; Klick → im Reiter des Entwicklers steht sie mit Absender, der Entwickler antwortet darauf. «Letzte Antwort weitergeben an …» und «An alle» in der Runde gehen ebenso
- [ ] `r5102-03` Rollen, Empfänger (jüngster Lauf je Rolle, wer arbeitet, wird übersprungen), Absender im Text, einmal zustellen, an alle [auto: test_weiche_chat.Rules]
- [ ] `r5102-04` `tinyops-say` schreibt, was tinyops einsammelt; beim Start weggeräumt; in der Vorlage beschrieben [auto: test_weiche_chat.Helper]
- [ ] `r5102-05` Nachricht im Gespräch, Zustellen über `/api/agents/relay` mit Audit, Absender beim Empfänger, Einsammeln mit dem Bericht [auto: test_weiche_chat.InApp]
- [ ] `r5102-06` Drei Aufgaben links, ein Reiter je Agent, Details in der Mitte verdrahtet; neue Spalte über Migration 6 [auto: test_weiche_chat.Page]

## 2026.51.1

Refactoring: Prozessauftrag der Review-Umgebung gekapselt, Verhalten unverändert (von Hand weiter mit den Punkten zur Review-Umgebung aus 0.32 und 0.34).

- [ ] `r5101-01` Review-Umgebung starten und stoppen: Zustand, Exit-Code, Timeout, fehlendes sh, Ordner, Umgebung ohne Secrets, Log-Auszug, Audit [auto: test_reviewproc.Worker]
- [ ] `r5101-02` Prozessauftrag ohne App mit Ersatzprozess: Start, Stop, Exit-Code, Timeout, Startfehler [auto: test_reviewproc.Run]

## 2026.50.4

Änderungen je Aufgabe, erster Teil (Kriterien mit ihren Commits, Hinweise, Regel in den Vorlagen); klein: Weiche mit Archiv; Feinschliff aus der Nutzung. `r34-03` geht in `r34-02` auf, `r26-09` in `r32-03`.

- [ ] `r5004-01` Agent entwickeln lassen (Aufgabe mit mindestens zwei Kriterien); im Worktree einen Commit ohne «AK…:» dazu → im Lauf, Reiter «Kriterien»: unter jedem Kriterium die Commits, die es umsetzen, bei einem ohne Commit «kein Commit»; darunter «Commits ohne Kriterium»; im Freigabe-Kasten die Hinweise (Commit ohne Kriterium, Kriterium ohne Commit, Datei ohne Begründung); in der Weiche unter «Kriterien» dieselben Commits je Zeile und die Hinweise. Der Auftrag (Log → Gesendeter Prompt) nennt die Regel «Ein Commit je Kriterium»
- [ ] `r5004-03` Commits je Kriterium: «AK2:», «AK1-3:», «AK1, AK3:», «Refs: KEY AK2», Vorbereitung und Aufräumen; Hinweise nur, wenn es Commits gibt [auto: test_changes.ByCriterion]
- [ ] `r5004-04` Lauf-Ansicht und Prüfliste je Ticket zeigen Commits aller Entwickeln-Läufe je Kriterium [auto: test_changes.InTheApp]
- [ ] `r5004-05` Weiche mit Archiv, Gespräch springt zum Neuesten, Prüfpunkt kopieren verdrahtet [auto: test_weiche.Archive]

## 2026.50.3

Korrektur, Wunsch vom 08.12.: Agenten-Sitzungen vermischen sich nicht mehr.

- [ ] `r5003-01` Weiterführen nur mit der eigenen Kennung des Laufs, sonst neuer Lauf mit Zusammenfassung und Grund; nie «letzte Sitzung»; Goose-Namen eindeutig [auto: test_v40.Conversation]

## 2026.50.2

Dringend, Wunsch vom 08. und 09.12.: Tab «Weiche» (Aufstellung mit Testumgebung zuerst, Rollen mit Ersatz per Ziehen, Token-Stand, Gespräch, Kriterien mit drei Haken, reine Review-Jobs), Universum als Worktree des Aggregators mit Repos nur auf Wunsch und «Bearbeiten», Aufräumen abgeschlossener Tickets. `r4909-01` geht in `r5002-01` auf, `r42-02` in `r5002-04`, `r49-01` und `r49-02` in `r5002-05`.

- [ ] `r5002-01` Tab «Weiche», eine Aufgabe mit Ticket-Key ohne Branch wählen → in der Aufstellung «Branch anlegen» (zwei Repos anhaken: Branch in beiden, dein Checkout steht noch wo vorher, kein Push), dann «Universum anlegen» (Schritt 2 zeigt danach sein Universum), dann einen Agenten aus der Leiste unten auf «Entwickler» ziehen und «Starten» → Auftragsdialog mit Phase Entwickeln; der Token-Stand unten passt zum KI-Kontingent; die Rollen stehen nach dem Neuladen und auf dem Handy noch da
- [ ] `r5002-05` Dein Aggregator (das Universe-Projekt) ist ein Git-Repo: bei einem Ticket «Universum» → im Dialog ist kein Repo geladen, Repos mit passendem Branch sind hervorgehoben; zwei laden (eines «alle mit passendem Branch»), eine Vorlage mit Profil wählen, «Als Vorlage merken», anlegen → IntelliJ öffnet den Worktree des Aggregators mit nur diesen Modulen und Run-Configs, «App starten» läuft auf eigenen Ports; `git status` im Aggregator und im Universum ist sauber. Danach «Bearbeiten», ein drittes Repo dazu, «Universum aktualisieren» → gleicher Ordner, Modul ist da; im Fokus heisst der Knopf jetzt «In IntelliJ öffnen» (Universum). Ein Name, den es schon gibt, ergibt eine Meldung und hinterlässt nichts
- [ ] `r5002-02` Rollen je Aufgabe: höchstens 3 Planer, je 1 Entwickler, Reviewer, Tester, nur bekannte Agenten, leere Besetzung löscht, Eintrag im Verlauf [auto: test_weiche.Crew]
- [ ] `r5002-03` Tab, Ansicht und Skriptteil verdrahtet; die Testumgebung steht nur in der Aufstellung [auto: test_weiche.Page]
- [ ] `r5002-07` Haken je Kriterium von Entwickler und Tester, Widerspruch, Auftrag an den Tester mit den Meldungen, mutigere Vorlagen [auto: test_weiche.ThreeTicks]
- [ ] `r5002-08` Ersatz, Branches, Gespräch und Kriterien verdrahtet [auto: test_weiche.Lane]
- [ ] `r5002-09` Universum als Worktree: Links umgebogen, Status sauber, Bearbeiten im selben Ordner, ganz oder gar nicht, Entfernen mit Schutz, Vorlagen mit «load» [auto: test_universe_wt.Worktree]
- [ ] `r5002-10` Vorwahl im Dialog: ohne Vorlage nichts geladen, Vorschläge, alte Vorlagen behalten ihre Bedeutung [auto: test_universe_wt.DefaultPicks]
- [ ] `r5002-11` Aufräumen abgeschlossener Tickets: nur Abgeschlossenes, nur Sauberes, nur Gewähltes [auto: test_closed.Rules]
- [ ] `r5002-12` Aufräumen über die App, mit Verlauf [auto: test_closed.App]

## 2026.50.1

Refactoring: Zugriffsentscheidungen gebündelt, Verhalten unverändert (von Hand weiter mit den Punkten zu Handy und Zugangsschlüssel aus 0.46 und 2026.49.3).

- [ ] `r5001-01` Zugriff je Herkunft über HTTP: dieser Rechner, gekoppeltes Gerät, Zugangsschlüssel, ohne Anmeldung; Healthcheck, Koppeln, Gerätewiderruf [auto: test_access.WithoutKey]
- [ ] `r5001-02` Mit Zugangsschlüssel: Tausch gegen Cookie, falscher Schlüssel, keine Rechner-Aktionen von aussen [auto: test_access.WithKey]
- [ ] `r5001-03` Entscheidung und Sperrliste einzeln geprüft [auto: test_access.Decide]

## 2026.49.9

Branch aus dem Ticket (`r4909-01` geht in `r5002-01` auf).

- [ ] `r4909-02` Name nach Muster, Ziel-Branch frisch, kein Umschalten, kein Push, Branch auf origin wird übernommen [auto: test_v4909.NewBranch]
- [ ] `r4909-03` Geschützte Namen und fremde Pfade abgelehnt, Routen und Oberfläche verdrahtet [auto: test_v4909.Wiring]

## 2026.49.8

Korrektur: Review-Entwürfe an der Zeile und auf Englisch, weniger Environments-Warnungen. `r4908-01` ist seit 2026.51.5 in `r5105-01`.

- [ ] `r4908-02` Pfade mit Worktree davor, Zeilen ausserhalb der Hunks, abgelehnte Position → an der Zeile bzw. allgemein statt Abbruch [auto: test_v4908.DraftFallback]
- [ ] `r4908-03` Sprache der Entwürfe: Standard Englisch, speichern, Hinweis im Auftrag des Reviewers [auto: test_v4908.Language]
- [ ] `r4908-04` Environments mit 403: eine Warnung je Projekt und Stunde, auch nach Neuladen [auto: test_v4908.EnvNoise]

## 2026.49.7

Dringend: Fragen der Pipeline, Wünsche in die Roadmap (von Hand mit `r4904-01`).

- [ ] `r4907-01` Fragen: Antwort per Klick, Zahl am Reiter sinkt, «aus deinem Wunsch» sichtbar [auto: test_ui.Roadmap]
- [ ] `r4907-02` Antwort und Wünsche mit Kennung im Bericht; Roadmap von GitHub mit Rückfall; neue kleine Stücke oben [auto: test_pipeline.Questions]
- [ ] `r4907-03` Antwort-Route über HTTP, auch von anderen Geräten [auto: test_v46.AccessServer]

## 2026.49.6

Korrektur: Wochenbericht speichern (von Hand weiter mit `r4904-01`).

- [ ] `r4906-01` Neue Routen antworten über HTTP: Wochenbericht speichern (400 statt 404 bei fehlendem Repo), Roadmap, Vorschau, Universen [auto: test_v46.AccessServer]

## 2026.49.5

Korrektur: gleicher Inhalt wie 2026.49.4 (dort von Hand prüfen).

- [ ] `r4905-01` Release-Prüfung findet keine Beispielnamen aus ihren eigenen Tests [auto: test_pipeline.ReleaseTool]

## 2026.49.4

Roadmap zum Sortieren, Wochenbericht ins private Repo, Pipeline. Damit es unter 60 Punkten von Hand bleibt, geht `r46-01` (eigene Namen) in `r48-01` auf.

- [ ] `r4904-01` Privates Repo anlegen (z. B. `AdBuch/tinyops-feedback`), fein eingeschränktes GitHub-Token nur dafür (Contents: Read and write). Prüfen → Wochenbericht: Repo, Token, «jede Woche senden», Speichern; «Vorschau» zeigt Roadmap, Prüfliste, Log-Fehler, Nutzung; «Jetzt senden» → im Repo liegt Branch `bericht/2026-49` mit `bericht.md` und `bericht.json`, ohne Token und ohne Passwörter; ein öffentliches Repo eintragen → abgelehnt. Prüfen → Roadmap: ein Feature nach oben ziehen, eines «später», eine Notiz, einen eigenen Punkt → nach Neuladen alles noch so, «als Nächstes» steht beim obersten offenen; auf dem Handy mit ↑↓ sortieren; Freitag nach 18 Uhr (oder beim nächsten Start) kommt der Bericht von selbst
- [ ] `r4904-03` Roadmap: Datei gültig, Reihenfolge, später, erledigt, Wünsche, Nächstes ohne Blockierte; Woche und Fälligkeit (ISO, verpasster Freitag); Bericht; Push zweimal in derselben Woche ohne --force, Token nie in der Befehlszeile; nur privates Repo; Senden nur am Rechner [auto: test_pipeline.Area]
- [ ] `r4904-04` Release-Prüfung: nächste Version, Changelog, Prüfliste, private Namen [auto: test_pipeline.ReleaseTool]
- [ ] `r4904-05` Oberfläche: sortieren mit ↑ und Ziehen, eigener Punkt, Notiz, Vorschau des Berichts [auto: test_ui.Roadmap]

## 2026.49.3

Korrektur aus dem Audit: AUD-01 (Zugangsschlüssel wie gekoppeltes Gerät) und AUD-02 (keine Zugangsdaten an gestartete Prozesse). Von Hand nichts Neues: das Handy mit Schlüssel prüfst du mit `r46-03`.

- [ ] `r4903-01` Von aussen mit Zugangsschlüssel: Einstellungen, Universen, Worktrees, Update, Koppeln, Vorlagen, Jetzt testen abgewiesen; Lesen geht; am Rechner selbst alles wie bisher [auto: test_v46.AccessServer]
- [ ] `r4903-02` Review-Umgebung und Compose bekommen keine `TINYOPS_…`-Zugangsdaten und keine Variablen, aus denen tinyops ein Secret gelesen hat [auto: test_v46.Pieces]

## 0.49.0

Universen I, «Was sich für dich ändert», Darstellung. Damit es unter 60 Punkten von Hand bleibt: `r32-05` geht in `r32-04` auf, `r32-06` in `r34-04`, `r25-01` in `r25-05`.

- [ ] `r49-03` ◐ oben: Bahnhof, Dunkel, Hell, wie das System → jede Ansicht lesbar (Fokus, Board, Listen, Zeit, Prüfen, Einstellungen, Agentenpanel, Dialoge), nach Neuladen bleibt die Wahl, auf dem Handy eigene Wahl; nach dem nächsten Update zeigt das Banner «Was sich für dich ändert» mit Gründen
- [ ] `r49-04` Universum aus einem Aggregator: POM mit Worktree, `.idea` ohne Persönliches, Run-Configs mit eigenen Ports, Profil `tinyops`, Compose ohne feste Namen, James-Konfiguration, npm-Proxy, nur markierte Ordner löschen [auto: test_v49.Plan]
- [ ] `r49-05` Varianten speichern, höchstens drei Universen, Block-Nummern werden wieder frei, Vorbilder in den Workspaces finden [auto: test_v49.Area]
- [ ] `r49-06` Darstellung wählen und behalten, Schrift ausgeliefert, Universum-Dialog aus «Ausprobieren» mit Branch-Wähler je Repo, «Neues Universum» mit Ticket, Universen in Workspaces [auto: test_ui.ThemeAndUniverse]
- [ ] `r49-07` 0.49.1: Vorwahl nach Muster, Einstellung des Musters, Worktree für lokalen und nur entfernten Branch, Checkout schon auf dem Branch, «als Release», ungültige Branches abgewiesen, Abholen, Compose aus dem Branch, Entfernen räumt nur saubere eigene Worktrees [auto: test_v49.BranchPick]

## 0.48.0

Fokus als Dashboard, Befehlsleiste, Aktualisieren ohne Neuladen (`r48-03` seit 2026.51.6 in `r5106-01`). Damit es unter 60 Punkten von Hand bleibt: `r35-03` (Spielstand abschalten) geht in `r48-01` auf, `r24-08` in `r23-07`, `r20-04` in `r20-01`.

- [ ] `r48-01` Einen Vormittag mit dem neuen Fokus arbeiten: links die Aufgaben, die Mitte zeigt die gewählte mit nächstem Schritt; links eine andere anklicken → sie steht in der Mitte, «Zurück zu …» holt die automatische; ein zweiter Klick öffnet die Details; ein fertiger Review-Lauf zeigt seine Punkte in der Mitte, «Review-Punkte wählen» öffnet den Reiter; rechts «Branch kopieren» und «In IntelliJ öffnen» tun es; unter «Heute» stehen deine Agenten mit Uhrzeit, was läuft, ist geschätzt bis …, was auf dich wartet, ist orange; «Dein Tag» zeigt Fokuszeit und «Agenten warteten auf dich»; Einstellungen → Fokus → Spielstand aus → keine Punkte-Karte, «Dein Tag» bleibt; eine Aufgabe im Detail-Panel umbenennen (Stift, Enter) → überall dein Name, der Titel aus Jira klein daneben, in Jira hat sich nichts geändert (seit 2026.49.4 mit `r46-01`)
- [ ] `r48-02` Ctrl+K (Mac: Cmd+K) in jeder Ansicht → Befehlsleiste; «101» tippen → die Aufgabe, Enter holt sie in die Mitte; «review» → «Review mit Agent» der Aufgabe in der Mitte; «zeit» → Ansicht Zeit; Esc schliesst
- [ ] `r48-04` Timeline: Zeilen je Agent, Schätzung aus den letzten Läufen, zu lang ohne Schätzung, was auf dich wartet, als Nächstes, Wartezeit heute und gestern [auto: test_v48.Timeline]
- [ ] `r48-05` Live: Meldung nur bei echter Änderung, höchstens 8 Verbindungen, `/api/events` meldet eine neue Zuweisung [auto: test_v48.Live]
- [ ] `r48-06` Je Lauf Vorlage, ihre Fassung und der vorgeschlagene Prompt; «=» wenn unverändert; alte oder fremde Vorschläge zählen nicht [auto: test_v48.PromptLog]

## 0.47.0

Agentenpanel neu, Vorlagen, mehr Daten im Nutzungsbericht. Damit es unter 60 Punkten von Hand bleibt: `r39-03` (Seitenpanel) und `r40-02` (Rollen, zurück ans Entwickeln, erneut prüfen) gehen in `r47-01` auf, `r23-09` in `r23-07`.

- [ ] `r47-01` Agenten mit Rollen (`/developer`, `/reviewer`), Lauf öffnen → Seitenpanel rechts, daneben im Fokus weiterklicken geht, × oder Esc schliesst; oben «Jetzt» (Freigabe, Frage oder letzte Log-Zeile), darunter die Reiter; ein fertiger Review mit Befunden öffnet «Review-Punkte» → einen Punkt abhaken, «Angehakte zurück ans Entwickeln» → der Entwickler bessert in seiner Sitzung nur den angehakten nach, der andere steht im Auftrag unter «Nicht in dieser Runde»; danach «Erneut prüfen lassen» → derselbe Reviewer prüft den neuen Stand; im Log sind Befehle und Fehler auf einen Blick zu finden
- [ ] `r47-02` Einstellungen → Agenten → «Vorlagen ansehen und bearbeiten» → Reiter «Entwickeln», einen Satz ergänzen, «Für alle Tickets speichern» → Agent zuweisen: der Auftrag enthält den Satz; `{branch}` löschen → der Dialog nennt den fehlenden Platzhalter; «Auf Standard zurücksetzen» → wieder die mitgelieferte
- [ ] `r47-03` Einen Tag normal arbeiten, dann Prüfen → UI-Nutzung → «Bericht kopieren» → neue Abschnitte «Lange angesehen», «Gescrollt», «Text markiert», «Kopiert», «Agenten-Läufe (aus tinyops)», «Funktionen»; nirgends ein markierter Text oder ein Ticket-Titel
- [ ] `r47-04` Nutzungsdaten: neue Arten gespeichert und ausgewertet, Abschnitte im Bericht, Agenten-Läufe und Funktionen aus tinyops [auto: test_v47.Tracking]
- [ ] `r47-05` Review-Punkte wählen: nur die angehakten im Auftrag, der Rest als «Nicht in dieser Runde», ungültige Auswahl abgewiesen [auto: test_v47.PickFindings]
- [ ] `r47-06` Vorlagen: auflisten, speichern, im Auftrag benutzt, zurücksetzen, fehlende Platzhalter, ungültige Namen, Demo, gekoppelte Geräte [auto: test_v47.Templates]

## 0.46.0

Eigene Namen, Worktrees aufräumen, Zugriff aus dem Netz. Damit es unter 60 Punkten von Hand bleibt: `r35-01` (einzelne Worktrees in Workspaces) geht in `r46-02` auf, `r29-11` in `r29-10`, `r28-09` in `r28-08`.

- [ ] `r46-03` Einstellungen → App und Handy → «Schlüssel erzeugen», «Aus dem Netz erreichbar», Speichern, «Jetzt neu starten» → Handy im selben WLAN: QR-Code scannen → tinyops geht auf; ohne `?token=` aus einem anderen Browser → «Zugriffstoken fehlt»; am Rechner selbst geht es ohne Schlüssel; seit 2026.49.3 auf dem Handy Einstellungen speichern → «geht nur am Rechner selbst», Fokus und Zeit gehen
- [ ] `r46-04` Namen: setzen, leeren, zu lang, im Verlauf, in der Übersicht und in der Oberfläche [auto: test_v46.Names]
- [ ] `r46-05` Worktrees: nur unter .tinyops-wt, sauber und auf einem Branch weg, geändert, losgelöst und laufend bleiben, am Ort neu geprüft, nur Pfade aus dem letzten Einlesen, IntelliJ-Eintrag mit weg [auto: test_v46.Worktrees]
- [ ] `r46-06` Zugriff aus dem Netz: nur mit Schlüssel, dieser Rechner frei, von der Netz-Adresse nur mit Schlüssel, fremder Hostname abgewiesen [auto: test_v46.AccessServer]

## 0.45.0

Refactoring (Einstellungen und Datenbank); 0.45.1: Co-Review deines eigenen MR, von Hand in `r42-03` (seit 2026.51.4 in `r5104-01`). Abgelöst: `r39-01` (Arbeitstag nach dem Umbau 0.39) durch `r45-01`, damit die Liste unter 60 Punkten von Hand bleibt.

- [ ] `r45-01` Update auf 0.45 mit deiner echten Datenbank: Prüfen → Selbsttest zeigt bei «Datenbank» «Schema 1 von 1»; einen Arbeitstag normal arbeiten (Fokus, Detail-Panel, Agent zuweisen, Review, Zeit, Einstellungen speichern) → alles wie mit 0.44, deine Läufe, Ideen und Zeiten sind noch da; Einstellungen → Sonar: bei «Höchstens so viele Prüfungen» steht «1 bis 200, Standard 40.»
- [ ] `r45-02` Datenbank: frisch wie 0.44, Upgrade aus 0.25 ohne Datenverlust, neuere Datei läuft weiter, fehlgeschlagene Migration nimmt alles zurück, paralleler erster Start [auto: test_dbschema.Migrations]
- [ ] `r45-03` Kein Modul legt Tabellen selbst an, Migrationen ohne Lücke [auto: test_dbschema.OnePlace]
- [ ] `r45-04` Zahlenfelder: jedes Feld der Oberfläche steht im Schema, gleiche Grenzen beim Prüfen und Anzeigen, ein Fehlertext [auto: test_v45.Schema]
- [ ] `r45-05` Veraltete Einstellungen fallen beim Laden weg und sind nach dem Speichern aus der config.json; kein Code liest sie mehr [auto: test_v45.Obsolete]
- [ ] `r45-06` `settings.py` unter 700 Zeilen, Verbindungstests in `conntest*.py`, alte Namen erreichbar [auto: test_v45.Split]
- [ ] `r45-07` 0.45.1 Co-Review: eigener MR und Draft erkannt, wer mitgebaut hat zuletzt, Reviewer erfährt es, fremde MRs unverändert, Abschnitt im Detail-Panel deiner Aufgabe [auto: test_v451.CoReview]

## 0.44.0

0.44.1: `r42-03` (seit 2026.51.4 `r5104-01`) prüft jetzt auch einen Agenten, der `tinyops-finding` nicht nutzt, und das Bearbeiten der Befunde.

- [ ] `r44-01` Dein Rechner ohne Grafikkarte: Einstellungen → Sprache → «Eingebaut», Modell «small», «Einrichten» → Bauen und Laden laufen sichtbar durch (oder es sagt, was zum Bauen fehlt); Haken an, Speichern, «Erkennung testen» → grün; dann im Auftrag diktieren → der Text kommt nach wenigen Sekunden, `ps` zeigt `whisper-server` nur auf 127.0.0.1
- [ ] `r44-02` Bauen (Nachbau über cmake), Modell mit Prüfsumme, falsche Prüfsumme verworfen, eigenes Programm ohne Bauen, fehlendes cmake erklärt, Start und Stopp, alter Server nach Neustart beendet [auto: test_v44.Kit]
- [ ] `r44-03` «Eingebaut» ist Standard, Zustand und Modelle, nur am Rechner (nicht vom gekoppelten Gerät) [auto: test_v44.AppLevel]
- [ ] `r44-04` 0.44.1: Befunde ohne `tinyops-finding` aus Bericht oder Antwort lesen (Block, JSON, Tabelle, Aufzählung), Schwere, ungültige Pfade verworfen [auto: test_v441.Parse]
- [ ] `r44-05` 0.44.1: `tinyops-finding` hat Vorrang, alte Läufe beim Ansehen gelesen, deine bearbeitete Liste überlebt «Bericht neu einlesen», zurück zur Liste des Agenten [auto: test_v441.App]

## 0.43.0

Voice Prompting: diktieren und Sprachbefehle an Agenten, erkannt auf deinem Server. Damit die Liste unter 60 Punkten von Hand bleibt, sind `r28-04` bis `r28-06` (Microsoft 365 im Fokus) und `r29-03`, `r29-04`, `r29-07` (BCS) zu je einem Punkt zusammengelegt; du prüfst sie ohnehin zusammen mit den echten Systemen.

- [ ] `r43-01` Einstellungen → Sprache: whisper.cpp (`whisper-server -m models/ggml-small.bin --host 127.0.0.1 --port 8178 -l de`) oder Voxtral Mini über vLLM eintragen, «Erkennung testen» → grün, mit Dauer; danach Einstellungen → «Aufrufe nach aussen» zeigt «Spracherkennung»
- [ ] `r43-02` Agent zuweisen → im Auftrag oben rechts das Mikrofon (oder Alt+M), zwei Sätze sprechen, nochmal klicken → der Text steht an der Cursorstelle, Umlaute und Ticket-Keys stimmen; ebenso in «Nachricht an …», im Review-Ziel und in der Idee (Taste i)
- [ ] `r43-03` Taste v: «DLP-… an <dein Agent> zum Entwickeln» → Vorschlag mit Ticket, Agent und Rolle; einen Cloud-Agenten an einem restricted-Projekt wählen → ausgegraut mit Grund; zurück, «Starten» → der Lauf läuft, im Auftrag steht «Dein gesprochener Auftrag»; dann «Review für MR … mit …» → Review startet
- [ ] `r43-04` Erkennung: whisper.cpp und OpenAI-kompatibel, nur eigenes Netz, nur WAV, Länge begrenzt, Stille ergibt keinen Text [auto: test_v43.Transcribe]
- [ ] `r43-05` Sprachbefehle: Ticket, MR, Agent, Rolle, «nur zuweisen», nicht Erlaubtes mit Grund, Rückfall aufs lokale Modell nur mit bekannten Tickets [auto: test_v43.Commands]
- [ ] `r43-06` Ausführen nur über Zuweisen, Starten, Review-Start; gesprochener Auftrag im Prompt, nicht im Verlauf; Demo startet nichts [auto: test_v43.Run]

## 0.42.0

Seit 0.42 prüft ein Test `b-13`, `b-14` und `b-15` (Schritt ohne Ticket, tiny-Ticket, Teilschritte); dafür ist Platz für die drei Punkte unten.

- [ ] `r42-01` Aufgabe in «Testen» mit MR (oder fertigem Agenten-Lauf): Fokus zeigt sie unter «Wartet auf deinen Test»; Details → «Jetzt testen» → IntelliJ geht auf dem Commit des MR auf, die Review-Umgebung startet (wenn eingetragen); die Prüfliste zeigt die Akzeptanzkriterien und die Testschritte
- [ ] `r42-04` Prüfliste: Quellen, Fehler nur mit Satz, eigene Punkte, Fehler zurück, Abnahme nur ohne Fehler [auto: test_v42.Checklist]
- [ ] `r42-07` Review-Start: Agenten mit Grund, Ticket aus dem MR, Ziel, Kriterien und geschwärzte MR-Beschreibung im Auftrag [auto: test_v42.ReviewStart]
- [ ] `r42-05` Entwürfe: nur erlaubte Pfade, Position im Diff, nur eigene ersetzt, nie abschicken, ohne Token Kopieren, Agent ohne Token [auto: test_v42.Drafts]
- [ ] `r42-06` Einstellungen → «Aufrufe nach aussen»: jeder Aufruf steht in der Liste, keine Verbindung daran vorbei; BCS-Pause wächst bis 10 min [auto: test_v42.ApiCalls]

## 0.41.0

Erledigt ohne eigenen Haken: `r24-10` (tote Klicks nennen den Ort), das zeigen deine Nutzungsberichte seit 0.24.

- [ ] `r41-01` Detail-Panel einer Aufgabe mit MR-Branch und Agent-Branch: am Agent-Branch «Übernehmen in …» → Ziel ist der MR-Branch, Vorschau zeigt die Commits des Agenten; «Rebase» → «… übernommen», dein Arbeitsordner steht noch auf seinem Branch; Push-Befehl kopieren und ausführen → der MR zeigt die Commits
- [ ] `r41-02` Fast-Forward, Merge, Rebase, Cherry-Pick, Konflikt zurück oder zum Lösen im Worktree, ausgecheckter Ziel-Branch, nie push [auto: test_integrate.Run]
- [ ] `r41-03` Dialog: Ziel, Commits, Weg wählen, Ergebnis mit Push-Befehl; Knopf am Agent-Branch [auto: test_ui.BranchInto]

## 0.40.0

Agenten: Weiterführen in derselben Sitzung, Gespräch im Lauf, vier Rollen mit Kreislauf zurück ans Entwickeln; dazu Update aus dem Panel und Dienst unter Linux.
Abgelöst: `r36-01` (Weiterführen) durch `r40-01`, `r28-12` (Ausgabe während des Laufs) geht in `r40-01` auf, `r36-02` (Rollen, Push) in `r40-02`. `r27-12` prüft jetzt ein Test.

- [ ] `r40-03` Einstellungen → Update und Dienst → «Jetzt nachsehen» zeigt das neueste Release; ist eines neuer, steht oben «tinyops … ist da» → «Jetzt aktualisieren» → kurz «startet neu», Seite lädt von selbst, oben rechts die neue Version. Geht erst ab dem Update auf 0.41
- [ ] `r40-04` Ubuntu: «Als Dienst einrichten und neu starten» → tinyops ist nach ein paar Sekunden wieder da, `systemctl --user status tinyops` zeigt «active»; nach Ab- und Anmelden startet es von selbst
- [ ] `r40-05` Weiterführen in derselben Sitzung, zurück ans Entwickeln, erneut prüfen, Git-Benutzer je Agent, neue Sitzung wenn der Ordner fehlt [auto: test_v40.Conversation]
- [ ] `r40-06` Update holen, Selbsttest, zurück bei Fehlern, kein Update auf Branch oder mit geänderten Dateien; Dienst anlegen und entfernen [auto: test_updater.Updates]

## 0.39.0

Oberfläche zerlegt (sichtbar gleich), dazu QR-Code, Agentenfenster als Seitenpanel und Klicks im Detail-Panel. Abgelöst: `r37-01` und `r38-01` (Arbeitstag nach dem Umbau) durch `r39-01`, `r36-05` (Koppeln) durch `r39-02`. Seit 0.45 ist `r39-01` in `r45-01` aufgegangen.

- [ ] `r39-02` Einstellungen → App und Handy: Adresse fürs Handy gespeichert, «Code erzeugen» → QR-Code neben dem Code; mit der Handy-Kamera scannen → Kopplungsseite mit eingesetztem Code, «Koppeln» → Panel auf dem Handy; «Entfernen» → Handy sieht «Noch nicht gekoppelt»
- [ ] `r39-04` Detail-Panel: Klick auf Branch-Code, Repo- oder Branch-Namen kopiert ihn; Klick auf einen Chip mit Erklärung zeigt sie; das Agentenfenster ist ein Seitenpanel [auto: test_ui.SidePanel]
- [ ] `r39-05` Jede Datei der Oberfläche steht in `ui.py`, keine hat 1'200 Zeilen oder mehr; die Seite ist ein Skript wie bisher [auto: test_v39.Parts]
- [ ] `r39-06` QR-Code: Reed-Solomon, Suchmuster und Format nach Norm; ein Decoder liest Adresse und Code zurück [auto: test_v39.Qr]

## 0.38.0

Reines Refactoring. `r21-06` (Windows-Start) ist in `r211-03` aufgegangen.

- [ ] `r38-02` Jeder Bereich ruft nur die Bereiche auf, die er in USES nennt; `server.py` unter 1'500 Zeilen, kein Bereich über 1'000 [auto: test_areas.Areas]
- [ ] `r38-03` Alle Routen antworten wie vor dem Umbau [auto: test_routes.Routes]

## 0.37.0

Reines Refactoring. Von Hand nur ein Rundgang, ob sich wirklich nichts geändert hat.

- [ ] `r37-02` Alle Routen antworten wie vor dem Umbau (Status, Typ, Form) [auto: test_routes.Routes]
- [ ] `r37-03` `server.py` bleibt unter 3'800 Zeilen [auto: test_routes.Sizes]
- [ ] `r37-04` Gepackter Launcher gibt seine Bibliothekspfade nicht an Python und git weiter [auto: test_launcher.Launcher]

## 0.36.0

Abgelöst, weil neuere Punkte dasselbe prüfen: `r20-07` und `r20-08` durch `r32-04` und `r34-02` (IntelliJ), `r24-01` und `r24-02` durch `r34-01` (Helpdesk anheften), `r21-01` durch `r211-03` (Launcher).

- [ ] `r36-04` Helpdesk-Ticket im Fokus oder Panel → «Jira-Ticket daraus anlegen» → Entwurf mit Link und Problem prüfen, anlegen → Ticket in Jira, im Helpdesk-Panel steht der neue Key; das Helpdesk-Ticket ist unverändert
- [ ] `r36-06` Fokus: die oberste Aufgabe zeigt «Worum es geht», «Fertig, wenn» und Teilschritte direkt im Hero [auto: test_ui.Views]
- [ ] `r36-07` Jeder Dialog hat oben rechts ein ×, Klick daneben schliesst ihn (ausser mit Eingetipptem) [auto: test_ui.MrTry]
- [ ] `r36-08` BCS nicht erreichbar → Meldung kommt sofort mit «nächster Versuch in …», statt eine Minute zu warten [auto: test_v36.BcsPause]
- [ ] `r36-09` Handy ohne Kopplung → «Noch nicht gekoppelt»; gekoppelt darf es keine Einstellungen ändern [auto: test_v36.ServerFlow]
- [ ] `r36-10` Eigene App (React-PWA): Kopplung mit Code liefert ein Token, Anfragen mit `Authorization: Bearer` gehen, CORS nur für eingetragene App-Adressen [auto: test_v36.ServerFlow]

## 0.35.0

- [ ] `r35-02` Board: ein tiny-Ticket aus seiner einzigen Kategorie nehmen → Frage «zurück in den Ideenpool?» → ja: es steht bei den Ideen, nein: nichts ändert sich
- [ ] `r35-04` Workspaces → «Fetch» bei einem Repo ohne Zugriff → eine kurze Meldung mit dem nächsten Schritt statt der rohen git-Ausgabe [auto: test_v35.FetchHint]
- [ ] `r35-05` Prüfen → Klick auf den Text eines Punkts → Notizfeld; Klick auf einen Befehl im Text → kopiert [auto: test_ui.QaSession]
- [ ] `r35-06` tinyops neu starten, während das Panel offen ist → oben «Keine Verbindung … Neuer Versuch in …», danach verschwindet der Hinweis von selbst [auto: test_ui.Offline]
- [ ] `r351-01` Config von vor 0.35 (ohne «score») → Fokus zeigt die Spielstand-Karte oben rechts [auto: test_v35.V351]
- [ ] `r351-02` Einstellungen → BCS-Token eintragen, speichern → oben unter «Zugänge» steht BCS grün [auto: test_v35.V351]
- [ ] `r351-03` Einstellungen öffnen → «Zugänge» zugeklappt ganz oben, aufklappen → «Eintragen» springt zum Abschnitt [auto: test_ui.Tokens]

## 0.34.0

- [ ] `r34-01` Helpdesk: ein Ticket aus der Queue oder «Ich beobachte» öffnen → «Als Fokus anheften, Zeit starten» → Hero zeigt das Ticket, «Zeit läuft»; Tab «Zeit» zeigt einen Abschnitt darauf
- [ ] `r34-02` Einstellungen → IntelliJ und Review-Umgebung: Pfad bei einem Projekt leer lassen, das in Workspaces liegt → Platzhalter «aus Workspaces: …»; «In IntelliJ öffnen» an einem MR nimmt diesen Checkout. Bei einem Projekt mit Compose-Datei → «Vorschlag: Docker Compose mit …» → Umsysteme anhaken (z. B. PostgreSQL, ein zweites Repo), speichern. Mit eingetragenem Pfad im Lauf «In IntelliJ öffnen» → IntelliJ öffnet `.tinyops-wt/…-run<nr>`, dein Checkout ist unverändert; bei einem Agenten auf dem SSH-Rechner holt es den Branch von dort (seit 2026.51.11 mit `r32-04` zusammengelegt)
- [ ] `r34-04` MR im Fokus → «Ausprobieren» → Prompt kopieren, git-Befehle kopieren; «Starten» → läuft, «Öffnen» geht auf den Port, `docker ps` zeigt die Umsysteme; «Stoppen» räumt auf; dasselbe im Lauf eines Agenten (Ausprobieren → Review-Umgebung starten)
- [ ] `r34-05` Tab «Zeit» und Einstellungen → Zeiterfassung → nirgends mehr MCP oder Projectron, Buchen nur über BCS [auto: test_ui.Views]

## 0.33.0

- [ ] `r33-01` Prüfen → ein älterer Abschnitt aufklappen → unten «… Punkte prüft ein automatischer Test», die Zahl im Kopf zählt nur die Punkte von Hand [auto: test_ui.QaSession]
- [ ] `r33-02` «Als Nächstes testen» → kein Punkt mit automatischem Test dabei; insgesamt deutlich weniger offen als vorher [auto: test_ui.QaSession]
## 0.32.0

- [ ] `r32-01` Fokus → unter dem Titel Repo und Branch als Piktogramm; derselbe Branch hat in der Liste darunter dasselbe Bild [auto: test_ui.Views]
- [ ] `r32-02` Umsetzen-Lauf fertig → oben «Kurz vorab»: ein Satz, jede Datei mit +/− und Begründung; eine Datei ohne Begründung ist markiert [auto: test_ui.AgentCycle]
- [ ] `r32-03` «Als MR-Beschreibung kopieren» → in einen GitLab-MR einfügen → Vorschau zeigt Abschnitte und Checkliste sauber; «Als Ticket-Kommentar kopieren» → in Jira eingefügt lesbar, tinyops selbst hat nichts ins Ticket geschrieben

## 0.31.0

- [ ] `r31-01` Prüfen → oben «Als Nächstes testen» mit fünf Punkten aus 0.31.0 → einen auf ok setzen → der nächste rückt nach, «in dieser Sitzung 1 erledigt» [auto: test_ui.QaSession]
- [ ] `r31-02` Agent zuweisen → «Phase: Planen» → «Ansehen» zeigt den Prompt mit Überschriften und «Leitplanken»; «Kopieren» legt ihn in die Zwischenablage; «Bearbeiten» zeigt den Text [auto: test_ui.AgentCycle]
- [ ] `r31-03` Plan-Lauf fertig → Plan gerendert, keine Prüfpunkte → «Freigeben» → «Umsetzen vorbereiten …» → im Prompt steht «Freigegebener Plan» mit dem Plan als Zitat [auto: test_ui.AgentCycle]
- [ ] `r31-04` Umsetzen-Lauf fertig → Prüfpunkte (Diff gelesen, Umfang, Tests, je Kriterium, Testschritte des Agenten) → «Freigeben» ist gesperrt, bis alle abgehakt sind [auto: test_ui.AgentCycle]
- [ ] `r31-05` «Zurückgeben» ohne Notiz → Hinweis; mit Notiz → «Nachbessern lassen …» öffnet den Auftrag mit deiner Notiz [auto: test_v31.Cycle]
- [ ] `r31-06` Nach der Freigabe «Review vorbereiten …» mit einem lokalen Agenten → Prompt «Review», Branch des Laufs; danach «Test vorbereiten …» [auto: test_v31.Cycle]
- [ ] `r31-07` Einstellungen → Coding-Agenten → Leitplanken: 3 Dateien, Team-Regel speichern → neuer Prompt zeigt beides; ein Lauf mit mehr Dateien zeigt den Hinweis im Freigabe-Kasten [auto: test_v31.Cycle]

## 0.30.0

- [ ] `r30-01` Ein Bug in Arbeit, dessen Typ nicht unter «Vorgangstypen, die beim Limit zählen» steht → er erscheint im Panel «Tasks in Arbeit» mit «zählt nicht» und auf dem Board [auto: test_v30.App]
- [ ] `r30-02` Bug und Begleitticket, beide in Arbeit und in Jira verknüpft → ein Task: Bug oben, «+ Begleitticket» darunter; das Begleitticket hat keine eigene Karte; MRs beider Tickets stehen beim Task [auto: test_v30.Build]
- [ ] `r30-03` Story mit Unteraufgabe in Arbeit → die Story ist der Task [auto: test_v30.Build]
- [ ] `r30-04` «Gruppieren …» → ein anderes Ticket als Task wählen → nach dem Auffrischen hängt das Ticket dort; «eigener Task» trennt es; «Automatisch» setzt zurück; im Verlauf «Ticket einem Task zugeordnet» [auto: test_v30.App]
- [ ] `r30-05` Einstellungen → Jira → Link-Typen auf euren Begleitticket-Typ setzen → andere Links gruppieren nicht mehr
- [ ] `r30-06` Ein Task aus zwei Tickets zählt einmal zum Limit [auto: test_v30.App]
- [ ] `r30-07` Taste i, Text, Haken «Wunsch an tinyops» → Meldung «Für tinyops notiert»; nicht in der Ideenbox; Prüfen → UI-Nutzung zeigt «Wünsche an tinyops 1», der kopierte Bericht enthält den Text mit Ansicht und «zuvor: …» [auto: test_v30.Usage]
- [ ] `r30-08` Im Ideenfeld «tinyops: …» + Enter → landet ebenfalls als Wunsch im Bericht [auto: test_v30.Usage]
- [ ] `r30-09` Nutzungsbericht nennt die Versionen; «Auffällig» steht mit «nur Sitzungen mit 0.30.0» [auto: test_v30.Usage]
- [ ] `r30-10` Eine Fehlermeldung provozieren (z. B. BCS prüfen ohne Entwürfe) → der Bericht listet sie unter «Fehlermeldungen» ohne Ticket-Keys und Titel [auto: test_v30.Usage]

## 0.29.0

- [ ] `r29-01` Einstellungen → Zeiterfassung → BCS-Middleware: Adresse `http://127.0.0.1:3210` oder, mit Haken «Middleware im eigenen Netz», die Adresse des Windows-Hosts (und Token, falls gesetzt) speichern → in der Zeit-Ansicht erscheint die Karte «BCS» mit Anwesenheit und den Einträgen des Tages
- [ ] `r29-02` Eine Adresse ausserhalb von 127.0.0.1/localhost wird beim Speichern abgelehnt [auto: test_v29.Unit]
- [ ] `r29-04` Mit der echten Middleware einmal ganz: Entwurf bestätigen → «BCS-Aufgabe wählen» (Suche, «oft gebucht», «für alle DLP-… merken») → «In BCS prüfen» zeigt die Buchungen mit «DLP-… …», in BCS ist noch nichts gebucht; eine Warnung der Middleware (unbekannte Aufgabe, Konflikt) steht im Dialog und «In BCS buchen» fehlt dann; ohne Warnung «In BCS buchen» → «In BCS gebucht», in BCS stehen die Einträge genau einmal (seit 0.43 mit `r29-03` und `r29-07`)
- [ ] `r29-06` Entwurf nach dem Prüfen ändern, dann buchen → tinyops verlangt eine neue Prüfung [auto: test_v29.Flow]
- [ ] `r29-08` Middleware im Probelauf: «In BCS buchen» meldet «Probelauf», die Entwürfe bleiben bestätigt [auto: test_v29.Flow]
- [ ] `r29-09` Middleware während «In BCS buchen» stoppen → Entwürfe «unklar», gesperrt; nach dem Neustart «Mit BCS abgleichen» → gebucht oder zurück auf bestätigt, nichts doppelt [auto: test_v29.Flow]
- [ ] `r29-10` «Lernende» aufklappen → Wochen-, Jahressaldo und Ferien übrig wie in BCS; «Texte vorschlagen» mit dem lokalen Modell → Vorschläge je Entwurf, «Vorschlag übernehmen» setzt den Text, sonst bleibt er (seit 0.46 mit `r29-11`)
- [ ] `r29-12` Protokoll: «BCS: Aufgabe zugeordnet», «BCS: Buchungen geprüft», «BCS: Buchungen bestätigt» [auto: test_v29.Flow]

## 0.28.0

- [ ] `r28-01` Einstellungen → Microsoft 365: Tenant und Client-ID speichern, «Anmelden» (oder «Mit Code anmelden») mit 2FA → «Angemeldet als …», im Log «Microsoft 365: angemeldet»
- [ ] `r28-04` Fokus mit echtem Konto: «Heute» zeigt die Termine von heute in der richtigen Uhrzeit, abgesagte fehlen, «Beitreten» kurz vor Beginn; «Wartet auf dich» zeigt eine Mail direkt an dich, die du noch nicht beantwortet hast, nach dem Antworten verschwindet sie; ein ungelesener Teams-Chat steht unter «Teams, ungelesen» und verschwindet nach dem Lesen (seit 0.43 mit `r28-05` und `r28-06`)
- [ ] `r28-07` Vergangener Termin → «als Zeit» → auf ein Ticket übernehmen → steht in der Zeiterfassung; ein zweites Mal wird abgelehnt [auto: test_v28.AppM365]
- [ ] `r28-08` «Fokuszeit im Kalender eintragen dürfen» an, neu anmelden, Sitzung mit Haken starten → Termin «Fokus: …» im Outlook-Kalender; tags darauf ohne neue Anmeldung kommen die Daten weiter; «Abmelden» → «Nicht angemeldet», das gespeicherte Token ist weg (seit 0.46 mit `r28-09`)
- [ ] `r28-11` MR in der Review-Liste freigeben → nach dem nächsten Auffrischen +20 XP, nur einmal [auto: test_v28.ReviewXp]
- [ ] `r28-13` Vibe ohne `--auto-approve` → Warnung im Zuweisen-Dialog [auto: test_v28.Streaming]
- [ ] `r28-14` KI-Kontingent: «Mistral-Abo öffnen» öffnet admin.mistral.ai/subscription [auto: test_v28.Ui]
- [ ] `r28-15` Log: keine wiederholten «GET /logo/… → 404» mehr [auto: test_v28.Ui]

## 0.27.0

- [ ] `r27-01` Agent über SSH zuweisen, Projekt liegt im Arbeitsordner → im Dialog «Repository liegt beim Agenten» mit der Remote-Adresse [auto: test_v27.ServerAccess]
- [ ] `r27-02` Projekt wählen, das beim Agenten fehlt → in der Auswahl «fehlt beim Agenten», Banner «Jetzt klonen», «Zuweisen & starten» ist gesperrt [auto: test_v27.ServerAccess]
- [ ] `r27-03` «Jetzt klonen» über SSH, einmal mit und einmal ohne Zugriff (Schlüssel des Zielrechners fehlt bei GitLab) → mit: «Projekt beim Agenten geklont», der Ordner liegt auf dem Zielrechner, im Log «Klonen gestartet» und «Projekt geklont»; ohne: verständliche Meldung mit dem nächsten Schritt, kein halber Ordner bleibt liegen
- [ ] `r27-05` Goose-Agent mit Modell `qwen…`, Anbieter leer, ohne Cloud-Haken → Lauf startet auf dem Zielrechner mit diesem Modell (im Lauf-Dialog unter «Prompt»/Ausgabe sichtbar)
- [ ] `r27-06` Zweiter Goose-Agent mit einem Cloud-Modell und Cloud-Haken → an einem `restricted`-Projekt gesperrt, an `internal` erlaubt [auto: test_v27.Goose]
- [ ] `r27-07` Goose-Agent ohne Cloud-Haken, Modellname enthält «claude» oder «gpt» → Warnung im Dialog, `restricted` bleibt gesperrt [auto: test_v27.Goose]
- [ ] `r27-08` In einem lokalen Repo ein Passwort committen (nicht pushen) → Workspaces zeigt «1 Geheimnis?» mit Datei und Zeile, ohne den Wert; nach dem Entfernen des Commits ist der Hinweis weg [auto: test_v27.WsSecrets]
- [ ] `r27-10` Ohne Fokus-Sitzung ist oben keine Leiste. Sitzung starten → Leiste mit Uhr; Fokus-Modus schliessen → Leiste bleibt [auto: test_v27.FocusAuto]
- [ ] `r27-11` Zeitbox ablaufen lassen → Leiste zeigt «vorbei», «+15 min» und «Abschliessen»; ohne Klick endet die Sitzung nach zehn Minuten mit einer Meldung, die Zeit auf der Aufgabe läuft weiter [auto: test_v27.FocusAuto]
- [ ] `r27-12` «+15 min» → die Uhr läuft wieder rückwärts [auto: test_v27.FocusAuto]
- [ ] `r27-13` Während einer Sitzung 20 Minuten im Editor arbeiten, Panel im Hintergrund → die Zeit zählt durch, keine Lücke [auto: test_v27.FocusAuto]
- [ ] `r27-14` Einstellungen: Jeder Abschnitt hat «Hilfe: so richtest du das ein»; bei den Agenten steht die SSH-Anleitung [auto: test_ui.Views]

## 0.26.0

- [ ] `r26-01` Jira-Ticket mit Abschnitt «Akzeptanzkriterien»: Agent zuweisen → der Dialog zeigt «Auftrag aus dem Ticket» mit den Kriterien als Haken, der Prompt enthält «AK1: …» [auto: test_v26.ServerBrief]
- [ ] `r26-02` Haken bei einem Kriterium und bei «Beschreibung mitschicken» entfernen → der Prompt baut sich neu auf, ohne diese Teile [auto: test_v26.ServerBrief]
- [ ] `r26-03` Ticket mit einem Passwort oder Token in der Beschreibung → im Prompt steht «entfernt», der Dialog nennt die Zahl der Schwärzungen [auto: test_v26.Criteria]
- [ ] `r26-04` Ticket ohne Akzeptanzkriterien → Hinweis im Dialog, der Prompt sagt dem Agenten, dass er nachfragen soll [auto: test_v26.ServerBrief]
- [ ] `r26-05` Claude Code ohne `--permission-mode` (oder Codex ohne `--full-auto`) → Warnung im Dialog; nach dem Eintragen unter Einstellungen → Agenten ist sie weg [auto: test_v26.ServerActions]
- [ ] `r26-06` Lauf starten und abwarten → auf der Karte «fertig · n/m AK»; im Lauf je Kriterium erfüllt, offen, unklar oder nicht gemeldet, mit Beleg [auto: test_v26.RunResult]
- [ ] `r26-07` Im beendeten Lauf steht «Änderungen» mit Commits und Dateien; sie stimmen mit `git log` auf dem Branch `agent/…` überein [auto: test_v26.RunResult]
- [ ] `r26-08` «Nachbessern …» mit einer Anmerkung → neuer Auftrag mit den offenen Kriterien, Ausgang ist der Branch des ersten Laufs; der neue Lauf sieht dessen Commits [auto: test_v26.ServerActions]
- [ ] `r26-10` Lokale Aufgabe mit zwei offenen Teilschritten → sie stehen als Kriterien im Auftrag [auto: test_v26.ServerBrief]
- [ ] `r26-11` Helpdesk-Ticket und Cloud-Agent → «Beschreibung mitschicken» ist nicht angehakt [auto: test_v26.ServerBrief]

## 0.25.0

- [ ] `r25-02` Tab «Workspaces» → deine Repos erscheinen, auch die in Unterordnern; jedes zeigt GitLab, GitHub, anderer Host oder kein Remote [auto: test_v25.Scan]
- [ ] `r25-03` In einem Repo einen Commit machen, nicht pushen, «Neu einlesen» → «1 Commit nicht gepusht», das Repo steht oben [auto: test_v25.Scan]
- [ ] `r25-04` Eine Datei ändern und einen Stash anlegen → «Dateien offen» und «1 Stash» in der Zeile [auto: test_v25.Scan]
- [ ] `r25-05` Einstellungen → Workspaces: deinen Projektordner eintragen (z. B. `~/work`) → «Durchsucht wird» nennt ihn; Repo aufklappen → Branches mit Upstream, voraus/hinter; «push-Befehl» kopieren und im Terminal ausführen → nach «Neu einlesen» ist das Repo sauber
- [ ] `r25-06` Ein Repo, das nicht in tinyops eingerichtet ist → «nicht in tinyops», Filter «Nicht in tinyops» zeigt es, kein «Agent zuweisen» [auto: test_v25.AppWs]
- [ ] `r25-07` Ein Projektordner ohne Git (z. B. mit `package.json`) → steht unter «Projekte ohne Git» [auto: test_v25.Scan]
- [ ] `r25-08` «Abholen» bei einem Repo → Meldung «abgeholt», dein Arbeitsverzeichnis und deine Branches sind unverändert (`git status`) [auto: test_v25.AppWs]
- [ ] `r25-09` Eingerichtetes Projekt: «Agent zuweisen», Satz eingeben, «Weiter zum Auftrag» → Auftragsdialog mit Prompt; nach dem Start erscheint der Worktree des Agenten im Repo
- [ ] `r25-10` Fokus → Seitenleiste «Nicht gepusht» nennt die Repos; die Zahl am Tab zählt nur Repos über dem Meldealter [auto: test_v25.AppWs]
- [ ] `r25-11` Projekt mit `restricted`: im Agenten-Menü sind Cloud-Agenten ausgegraut [auto: test_agents.Gate]

## 0.24.0

- [ ] `r24-03` Gruppe «Ich beobachte» → deine beobachteten Tickets, geänderte fett; eines anklicken → lesbar im Panel, danach nicht mehr fett [auto: test_v24.AppHd]
- [ ] `r24-04` «Alle gesehen» bei «Ich beobachte» → nichts mehr fett; die Queue bleibt unverändert [auto: test_v24.AppHd]
- [ ] `r24-05` Einstellungen → Helpdesk: Adresse, «basic», Benutzername und Passwort eintragen, Vorschlag unter «Queue» anklicken → Abfrage steht im Feld; «Verbindung testen» zeigt Jira 8.5.1, «Angemeldet als …», die Anzahl deiner Tickets und die Schritte «Queue» und «Ich beobachte» (mit r23-01 zusammengelegt)
- [ ] `r24-06` Fokus-Sitzung starten, «Klein machen» → breite Leiste mit Aufgabe, Restzeit und Fortschritt; sie bleibt in Board, Zeit und Einstellungen sichtbar [auto: test_ui.FocusSession]
- [ ] `r24-07` Klick auf die Leiste → Fokus-Modus öffnet sich wieder [auto: test_ui.FocusSession]
- [ ] `r24-09` Details offen, neben das Panel ins Leere klicken → Panel schliesst sich [auto: test_ui.Detail]

## 0.23.0

- [ ] `r23-02` Speichern → im Fokus erscheint eine Gruppe mit deinen Helpdesk-Tickets; ein Ticket über dem SLA steht oben und zeigt «seit … h» rot [auto: test_v23.AppFocus]
- [ ] `r23-03` Queue-JQL eintragen, speichern → «Queue …» zeigt neue Tickets fett; «Alle gesehen» → nichts mehr fett, nach dem nächsten Abgleich nur wirklich neue [auto: test_v23.AppFocus]
- [ ] `r23-05` Einstellungen → Fokusbereiche: bei Berufsbildung einen Block für jetzt eintragen, speichern → über dem Fokus erscheint das Band «Berufsbildung-Block bis …» [auto: test_v23.Plan]
- [ ] `r23-06` Seitenleiste «Fokuszeit diese Woche» → Berufsbildung mit Ziel, Strich «Soll bis jetzt» und «… h hinter Plan» [auto: test_v23.Plan]
- [ ] `r23-07` Während eines Berufsbildung-Blocks ohne Sitzung zeigt die Leiste «Jetzt wäre: …-Block bis …» → «Block starten» → Tätigkeit «Betreuung Lernende», 25 min → Vollbild mit Uhr, Aufgabe und Tätigkeit; die Tasten j/k/i tun nichts; Tätigkeit wechseln, dann «Klein machen» (oder Esc) → die Uhr läuft in der Kopfzeile weiter, Klick darauf öffnet das Vollbild wieder (seit 0.48 mit `r24-08`)
- [ ] `r23-08` Im Fokus-Modus einen Gedanken eintippen, Enter → «Geparkt in der Ideenbox», das Feld ist leer und behält den Cursor [auto: test_ui.FocusSession]
- [ ] `r23-10` «Erledigt» nach mehr als 20 Minuten → Meldung mit +15 XP; Tab «Zeit» → der Entwurf für Berufsbildung nennt die Tätigkeiten im Text [auto: test_v23.AppFocus]
- [ ] `r23-11` Fokusbereiche: Ziele über 100 % oder einen Block wie «Mo 9-10» speichern → verständliche Fehlermeldung am Feld [auto: test_v23.Config]
- [ ] `r23-12` Log → Verlauf → «Fokus-Sitzung gestartet» und «beendet» mit Bereich, Minuten und Ergebnis [auto: test_v23.AppFocus]

## 0.22.0

- [ ] `r22-01` KI-Kontingent aufklappen und Chips in der Kopfzeile ansehen → jeder Balken hat einen senkrechten Strich (Zeit übrig) und eine Tempo-Zeile, der Tooltip nennt «% der Zeit übrig»
- [ ] `r22-02` Kurz nach einem 5-h-Reset mit wenig Verbrauch → «Vorsprung … verfallen etwa …»; mitten in einer intensiven Sitzung → «Zu schnell … leer in …» [auto: test_v22.Pace]
- [ ] `r22-04` Einige Minuten normal arbeiten, dann Tab «Prüfen» → «UI-Nutzung» zeigt Sitzungen, aktive Minuten und Ereignisse [auto: test_v22.AppUx]
- [ ] `r22-05` «Bericht kopieren» und einfügen → keine Ticket-Titel, kein eingetippter Text, aber Aktionen, Ansichten und Maus-Verteilung [auto: test_v22.Ux]
- [ ] `r22-06` Drei Mal schnell auf etwas nicht Klickbares klicken, Bericht neu kopieren → «tote Klicks» und «Wutklick» erscheinen [auto: test_v22.Ux]
- [ ] `r22-07` Einstellungen → Weiteres → «UI-Nutzung lokal erfassen» aus, speichern → keine neuen Ereignisse mehr; «Daten löschen» leert den Bericht [auto: test_v22.AppUx]

