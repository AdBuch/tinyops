# tinyops: Arbeitspanel

Version: Jahr.Kalenderwoche.Laufnummer, z. B. 2026.49.3 (seit Dezember 2026, Entscheid E18; vorher Semantic Versioning bis 0.49.1). Was sich ändert, steht im [CHANGELOG.md](CHANGELOG.md).

Ein kleines lokales Panel. Nur Python (getestet mit 3.13, sollte ab 3.9 laufen), keine Pflicht-Abhängigkeiten.

**Kann:** deine Branches und MRs mit Pipeline-Status zeigen, sie mit Jira-Tickets verknüpfen, die Stories in Arbeit
gegen ein Limit zählen, die Review-Queue und dir zugeteilte MRs zeigen, offene Branches mit deinen oder Agent-Commits zeigen, eine Ideenbox
führen, Agenten-Ergebnisse und MRs in einer Review-Umgebung starten (Docker Compose, Kubernetes, eigene Befehle) und fertige Prompts füllen.

**Kann bewusst nicht:** approven, mergen, pushen. In Jira schreibt es nur mit ausdrücklichem Opt-in (`jira.allow_create`) und Bestätigung, SonarQube und GitLab liest es nur.

Für die technische Weiterarbeit stehen die [Wartungsroadmap](docs/MAINTENANCE-ROADMAP.md) und der [Codebase-Audit 0.49.0](docs/reviews/codebase-audit-0.49.0.md) bereit.

## 1. Ansehen (ohne GitLab und Jira)

    ./run.sh --demo        # dann http://localhost:8765 öffnen

## 2. Mit deinem GitLab und Jira

**Start:** `./run.sh` und im Browser `http://localhost:8765` öffnen. Ohne `config.json` öffnet sich die Seite
**«Einstellungen»** von selbst. Dort verbindest du GitLab und Jira, und jede Verbindung lässt sich direkt testen:

| Abschnitt | Was du eingibst | Was der Test Schritt für Schritt prüft |
| --- | --- | --- |
| GitLab | Adresse, optional Firmen-CA, Token (Feld unsichtbar) | Adresse gültig → Name auflösbar → Port erreichbar → Zertifikat (Aussteller, Restlaufzeit) → ist es GitLab → Anmeldung → Token-Scopes und Ablaufdatum → Version → jedes gewählte Projekt |
| Projekte | Suche nach Name oder Projekt-ID | Projekt existiert und ist lesbar |
| Meine Commits | Auswahl aus den echten Autoren der letzten Commits («ich», «Agent») | – |
| Jira | Adresse, Anmeldeart (Token oder Benutzer+Passwort), Projekt-Keys, Vorgangstypen, JQL | wie GitLab, dazu: Anmeldung, sichtbare Projekt-Keys, Vorgangstypen, **JQL-Testlauf mit den ersten Treffern** |

Jeder Test zeigt pro Schritt ✓, ! oder ✗ und bei Problemen, **woran es liegt und was du tun kannst**:

| Meldung | Typische Ursache und Hinweis |
| --- | --- |
| Name lässt sich nicht auflösen | Tippfehler oder VPN fehlt |
| Verbindung abgelehnt / Zeitüberschreitung | falscher Port, Firewall |
| Zertifikat nicht vertrauenswürdig | Firmen-CA: PEM-Datei bei «CA-Datei» eintragen (die Prüfung lässt sich absichtlich nicht abschalten) |
| Zertifikat gilt für anderen Namen | Adresse muss dem Namen im Zertifikat entsprechen |
| HTTP 404 auf die API | Kontextpfad fehlt (`https://host/gitlab`, `https://host/jira`) |
| Weiterleitung | Zieladresse wird genannt; oft http→https |
| HTTP 401 | Token ungültig/abgelaufen; bei Jira Hinweis auf Anmeldeart bearer ↔ basic |
| HTTP 403 | fehlender Scope `read_api`, gesperrtes Konto, Firewall |
| Jira verlangt CAPTCHA | einmal im Browser anmelden und das CAPTCHA lösen |
| JQL fehlerhaft / 0 Treffer | Jiras Fehlermeldung plus die Status deiner Instanz zur Hilfe |

Die Tests laufen mit den Werten **in den Feldern**, auch ungespeicherten. «Speichern» schreibt die `config.json` (Rechte 600,
nie mit Secrets) und legt Tokens im Schlüsselbund (sonst in der 600er-Datei) ab; danach gilt alles **sofort ohne Neustart**
und prüft sich nochmal selbst. Gespeicherte Secrets werden nie zurück an den Browser geschickt; das Feld zeigt nur
«gespeichert (← Quelle)». Bei «basic» pausiert tinyops nach einem falschen Passwort 30 Sekunden, damit Jira dein Konto
nicht sperrt.

**Vorerst ausgeblendet** (KI-Konten, Helpdesk) bleibt alles, was nicht GitLab
oder Jira ist. Einschalten: Einstellungen → «Weitere Funktionen». Ausgeschaltete Funktionen sind auch serverseitig gesperrt.

Tokens besorgen und Hintergründe stehen darunter; von Hand geht es auch:
Von Hand:

1. `cp config.example.json config.json` und anpassen (URLs, Projekt-IDs, `jira.project_keys`).
2. Zugangsdaten sicher speichern (Abschnitt 3). **Nie in die config.json schreiben**, das Panel verweigert dann den Start.
3. Starten: `./run.sh`, oder mit Update vorher: `python3 start.py` (siehe 4y)

Tokens besorgen:
- **GitLab:** Profil → Access Tokens, Scope **`read_api`** reicht.
- **Jira 9.4:** Profil → Personal Access Tokens → Token erstellen (Auth `bearer`). Ein Jira-Token hat immer die Rechte
  deines Kontos, man kann es nicht auf «nur lesen» beschränken. Frag, ob ihr ein Lesekonto nehmen könnt.
- Benutzername und Passwort (`"auth": "basic"`, Benutzername in `jira.username`) gehen auch, sind aber schlechter:
  Mehrfach falsche Passwörter können in Jira eine CAPTCHA-Sperre auslösen.

## 2b. Logs

Das Panel schreibt ein Logbuch nach `~/.config/tinyops/logs/tinyops.log` (Rechte 600, 2 MB pro Datei, 5 Dateien
Rotation, ausserhalb des Projektordners). Secrets werden in jeder Zeile geschwärzt, auch in Tracebacks.

| Wie | Was |
| --- | --- |
| `./run.sh` | Stufe `info`: Start, Auffrischen mit Dauer und Zahlen pro Projekt, Jira-Verknüpfung, Jobs, Warnungen, abgelehnte Zugriffe |
| `./run.sh -v` | Stufe `debug`: zusätzlich jeder API-Aufruf mit Dauer und **die Begründung für jede Branch-Entscheidung** («Branch X ausgeblendet: keiner der 3 Commits von dir») sowie die Ausgabe jedes Jobs |
| `python3 server.py --show-log 100` | letzte 100 Zeilen |
| Knopf «Log» im Panel | letzte 400 Zeilen, filterbar nach Stufe |
| `log_level`, `log_dir`, `log_max_mb`, `log_backups` | in der `config.json` |

Jeder Verbindungstest der Einstellungsseite steht mit Ergebnis im Log. Zugriffs-Log: GET-Abfragen im Takt nur bei `debug`,
Aktionen (POST) und alle Fehler (ab HTTP 400) immer. Die Adresse mit `?token=` taucht nie auf, nur der Pfad.

## 2c. Mit Git installieren und aktualisieren

    git clone <adresse-deines-gitlab-repos> tinyops && cd tinyops
    # beim ersten Start im Browser unter «Einstellungen» einrichten
    ./run.sh
    # später: Neues holen, Einstellungen bleiben
    git pull && ./run.sh

`config.json`, `config.json.bak`, `data/` (Ideenbox) und Logs sind in `.gitignore` und werden **nie** eingecheckt oder
überschrieben. Secrets liegen sowieso ausserhalb des Ordners. Neues Repo bei dir anlegen: `git remote add origin <url>`
und `git push -u origin main`.

## 3. Zugangsdaten sicher speichern

Die config.json enthält nur Adressen und Benutzernamen. Secrets (`gitlab_token`, `jira_token`, `jira_password`,
`access_token`) kommen aus dem Secret-Speicher. Quellen in dieser Reihenfolge:

| Quelle | Wann sinnvoll | Einrichten |
| --- | --- | --- |
| Befehl aus der Config | Du hast einen Passwortmanager (`pass`, `secret-tool`, `gpg`, `op`) | `"secrets": {"jira_token": {"cmd": ["pass", "show", "tinyops/jira"]}}` |
| Umgebungsvariable | CI, systemd, kurze Tests | `TINYOPS_JIRA_TOKEN=...` (Name: `TINYOPS_` + Secret-Name in Großbuchstaben) |
| Schlüsselbund des Betriebssystems | Laptop, empfohlen | `pip install keyring`, dann `--set-secret` (nutzt ihn automatisch) |
| Datei `~/.config/tinyops/secrets.json` | Auf der VM ohne Schlüsselbund | `--set-secret` legt sie mit Rechten 600 an |

Befehle:

    python3 server.py --set-secret jira_token       # fragt ohne Echo ab
    pass show tinyops/jira | python3 server.py --set-secret jira_token   # aus einer Pipe
    python3 server.py --list-secrets                # zeigt, WOHER ein Secret kommt, nie den Wert
    python3 server.py --delete-secret jira_token

Was das Panel dafür tut:
- Die Datei liegt außerhalb des Projektordners (kein versehentlicher Git-Commit, kein Zip-Versand) und ist nur für
  deinen Benutzer lesbar. Sind die Rechte offener, **verweigert** das Panel das Lesen.
- Secrets gehen nie an den Browser und werden aus Fehlern, Job-Logs und Serverlog geschwärzt.
- Der Zugriffstoken steht nicht im Cookie (nur ein Hash) und nicht im Log. Die Adresse mit `?token=` wird sofort
  durch eine Weiterleitung ersetzt.
- Weiterleitungen werden nicht befolgt: Dein Token kann so nicht an einen anderen Host geschickt werden.
- Gestartete Jobs (Deploy, Agent) erben keine Secret-Umgebungsvariablen (`TINYOPS_*`, `GITLAB_TOKEN`).
- Läuft GitLab oder Jira über `http://`, gibt es eine Warnung, weil der Token dann unverschlüsselt über das Netz geht.

Ehrlich dazu: **Die Datei ist Klartext.** Rechte 600 schützen vor anderen Benutzern, nicht vor Root und nicht vor
Schadsoftware unter deinem Konto. Schlüsselbund oder Passwortmanager-Befehl sind besser. Getestet habe ich Datei,
Befehl und Umgebungsvariable, den Schlüsselbund nicht (ist hier nicht installiert). Unter Windows lassen sich
Dateirechte nicht prüfen, nimm dort den Schlüsselbund oder einen Befehl.

### Schlüsselbund unter Linux (Schritt für Schritt)

Das Panel nutzt das Python-Paket `keyring`, das über D-Bus mit dem **Secret-Service** deines Desktops spricht
(GNOME Keyring/«Passwörter und Schlüssel», KDE Wallet mit aktivierter Secret-Service-Schnittstelle, KeePassXC).

1. **Paket besorgen** (dasselbe Python, das auch `server.py` startet):
   - Debian/Ubuntu: `sudo apt install python3-keyring` (gilt nur für `/usr/bin/python3`), oder
   - venv: `python3 -m venv .venv && .venv/bin/pip install keyring`. `run.sh` nimmt `.venv` automatisch.
     (Ein venv ist die sauberere Wahl, wenn `pip` sonst `externally-managed-environment` meldet.)
2. **Prüfen:** Unter «Einstellungen → Wo liegt was» steht, ob der Schlüsselbund gefunden wurde, sonst «Datei … (Klartext)».
   Nach dem ersten Speichern zeigt «Gespeichert (← Schlüsselbund)», dass es geklappt hat.
3. **Speichern:** über die Einstellungsseite (oder `python3 server.py --set-secret gitlab_token`). Einträge liegen unter Dienst `tinyops`, Namen wie `gitlab_token`.
   Ansehen und löschen kannst du sie in «Passwörter und Schlüssel» (Seahorse) oder mit `secret-tool search service tinyops`.
4. **Gesperrter Schlüsselbund:** Beim Start entsperrt der Desktop ihn meist automatisch beim Login. Sonst erscheint beim ersten Zugriff ein Dialog.

**Ohne Desktop-Sitzung (SSH, headless VM)** gibt es keinen Secret-Service, `keyring` meldet `fail.Keyring`. Optionen:
- Secrets stattdessen aus einem Passwortmanager holen: `"secrets": {"gitlab_token": {"cmd": ["pass", "show", "tinyops/gitlab"]}}`
  (oder `op read`, `gpg -d`, `secret-tool lookup ...`). Das ist für VMs meist die beste Lösung.
- Oder die 600er-Datei akzeptieren (die Einstellungsseite weist darauf hin).
- Wer unbedingt einen Schlüsselbund auf der VM will: `gnome-keyring` plus `dbus-run-session -- sh -c 'echo -n "$PW" | gnome-keyring-daemon --unlock; ./run.sh'`.
  Das ist fummelig und ich habe es nicht getestet.

Häufige Fehler: `keyring` im System-Python installiert, aber `.venv` aktiv (oder umgekehrt) → `--check` mit demselben Python
starten, das `run.sh` benutzt. Unter `sudo` oder einem anderen Benutzer sieht man den Schlüsselbund des Desktop-Benutzers nicht.

Eigene Firmen-CA: `"ca_bundle": "/pfad/zur/firmen-ca.pem"`. Das Prüfen der Zertifikate lässt sich nicht abschalten.

## 4. Jira: Verknüpfung, Story-Limit, Ticket anlegen

- **Verknüpfung:** Das Panel liest den Ticket-Key aus Branchname und MR-Titel (`feature/DLP-123-retry`).
  Trage `jira.project_keys` ein (zum Beispiel `["DLP"]`). Dann zählen Keys auch kleingeschrieben (`dlp-123`) und
  nur für deine Projekte. Ohne Eintrag zählen nur GROSS geschriebene Keys.
- **Story-Limit:** `jira.story_limit` (Standard 2) gegen die Treffer von `jira.jql_in_progress`. Mit
  `wip_issue_types: ["Story"]` zählen nur Stories (Bugs nicht). Über dem Limit: rotes Banner, rote Kopfzeilen-Pille,
  und «Agent starten» geht nur noch für Tickets, die schon in Arbeit sind (auch serverseitig geprüft).
  **Das Panel kann dich nicht hindern, einen Branch anzulegen.** Eine harte Sperre müsste in Jira sitzen.
- **Ohne Ticket:** MRs und Branches ohne Key bekommen «Ticket anlegen» (öffnet die Jira-Maske, das Panel schreibt
  nicht selbst) und «In Ideenbox parken». Für einen vorausgefüllten Titel setze `create_pid` (Projekt-ID) und
  `create_issuetype` (Vorgangstyp-ID), sonst öffnet sich die leere Maske.
- **Wichtig, ungeprüft gegen dein Jira:** Der Standard `statusCategory = "In Progress"` kann in einer deutschen Instanz
  anders heißen. Teste die JQL im Jira-Suchfeld und passe `jql_in_progress` an, falls nötig.

## 4b. Filter (neu in 1.5)

- **Nur aktive Sprints** (`jira.only_active_sprints`, Standard an): Die JQL für «in Arbeit» wird um `sprint in openSprints()` ergänzt.
  Verknüpfte Tickets, die in keinem aktiven Sprint liegen, bleiben sichtbar, tragen aber den Hinweis «außerhalb Sprint».
  Braucht Jira Software (Sprint-Feld). Der Jira-Test in den Einstellungen warnt, wenn das nicht klappt; dann Option ausschalten.
- **Branches ignorieren** (`branch_filter.ignore_branches`, Standard `["release/*"]`): Muster mit `*`, Groß/Klein zählt.
  Gilt für Branches ohne MR und für deine eigenen MRs. Review-Anfragen und dir zugeteilte MRs bleiben immer sichtbar.
  Im Debug-Log (`-v`) steht, welcher Branch warum ignoriert wurde.
- **Filterleiste** auf der Übersicht: Suche (Taste `/`), Projekt, nur Agent, ohne Ticket, liegt schon lange. Die Auswahl merkt sich der Browser.

## 4c. Layout (neu in 1.6)

- **Großer Bildschirm (z. B. 2560 × 1440):** vier Kacheln nebeneinander (Stories in Arbeit, Braucht dich, Meine MRs, Offene Branches), rechts die Ideenbox. Jede Kachel scrollt für sich.
- **Kachel anklicken:** sie nimmt die halbe Breite ein. Zwei Kacheln gleichzeitig (z. B. Jira-Stories links, Branches rechts); die übrigen schrumpfen zu einer Leiste. Nochmal klicken schließt. Der Browser merkt sich die Wahl.
- **Handy:** eine Spalte und unten ein Menü wie in einer App: Übersicht, Ideen, Einstellungen.
- Die Ideenbox ist jetzt standardmäßig an (`features.ideas`), Testumgebungen bleiben aus.

## 4d. Wo die Config liegt (neu in 1.7)

Config, Ideenbox und Log liegen jetzt **beim Nutzer**, nicht mehr im Projektordner: `~/.config/tinyops/` (`config.json`, `data/`, `logs/`, dazu die Secrets).
Ein neues Auspacken des Bundles, ein frischer Klon oder `git pull` verliert also nichts. Eine alte `config.json` (und `data/tinyops.db`) aus dem
Projektordner wird beim ersten Start automatisch dorthin kopiert; bestehende Dateien werden nie überschrieben. Anderer Ort: `TINYOPS_HOME=/pfad` oder `--config /pfad/config.json`.
Die Ansicht «Kacheln» oder «Liste» (wie in 1.5) schaltest du über den Umschalter neben den Filtern; der Browser merkt sie sich.

## 4e. Jira oder GitLab? Ideen-Drop (neu in 1.8)

- **Farben:** Jira ist violett (Raute), GitLab orange (Punkt). Kachel «Stories in Arbeit» trägt das Jira-Zeichen, die anderen das GitLab-Zeichen.
  In den Zeilen steht «MR !52» oder «Branch» in Orange (GitLab) und das Ticket als «Jira DLP-140 · In Review» in Violett.
- **Ideen-Drop:** Taste `i` oder Knopf «+ Idee» oben öffnet ein kleines Fenster, Enter speichert. Die Ideenbox rechts (am Handy: Tab «Ideen») zeigt alles.

## 4f. Tickets direkt anlegen und KI-Entwurf (neu in 1.9)

**Ticket anlegen, ohne das Panel zu verlassen.** Bei Einträgen ohne Ticket öffnet «Ticket anlegen» einen Dialog: Jira-Projekt, Vorgangstyp, Titel und Beschreibung
sind schon aus Branch, MR-Titel, MR-Beschreibung und Commit-Titeln vorbereitet (Jira-Wiki-Format mit Ausgangslage, Ziel, Akzeptanzkriterien).
- **Schreibzugriff ist standardmäßig aus.** Einschalten: Einstellungen → Jira → «Tickets aus dem Panel anlegen» (`jira.allow_create`). Danach legt das Panel
  ein Ticket nur an, wenn du «In Jira anlegen» drückst und die Rückfrage bestätigst. Das Konto braucht die Jira-Berechtigung «Vorgänge erstellen».
  Es ist der einzige schreibende Aufruf; er steht im Log als «SCHREIBEN POST /issue». Approve, Merge und Push bleiben ausgeschlossen.
- Ist es aus, bleibt der Dialog nützlich: «Text kopieren» oder «In Jira öffnen».
- Erlaubt sind nur die Projekt-Keys aus den Einstellungen und Vorgangstypen, die das Jira-Projekt wirklich hat.

**KI-Entwurf mit lokalem Modell** (Einstellungen → KI-Entwurf). Zwei Dialekte: **Ollama** (`ollama serve`, Adresse `http://127.0.0.1:11434`) und **OpenAI-kompatibel**
(llama.cpp `llama-server`, LM Studio, vLLM; Adresse z. B. `http://127.0.0.1:8080`). Der Verbindungstest prüft Adresse, Server, Modell und einen Testentwurf.
- **DLP:** Es werden nur Adressen im eigenen Netz angenommen (localhost, private Adressen, Namen im Büro-Netz). Eine externe Adresse braucht ein ausdrückliches Häkchen.
  Gesendet werden Titel, Branch, MR-Beschreibung und Commit-Titel, nie Diffs oder Code. Antwortet das Modell nicht brauchbar, bleibt die Vorlage.
- **Langsame oder grosse Modelle:** Die Antwort wird gestreamt; der Timeout (Standard 120 s, einstellbar) gilt nur für Pausen ohne Lebenszeichen, nicht für die ganze Antwort.
  Das erste Zeichen kommt bei grossen Modellen erst nach dem Laden. Der Testentwurf ist auf 400 Token begrenzt und zeigt die Dauer.
- **Log:** Jede Anfrage, Dauer, «erstes Zeichen nach …», Fehler und alle Testschritte stehen im Log (Knopf «Log» oben, Logger `tinyops.llm`). Mit `-v` zusätzlich Prompt und Antwort.
- **Weitere APIs:** In `llm.py` eine Klasse mit `models()` und `chat()` schreiben und mit `register()` eintragen; sie erscheint dann in der Auswahl.
  Ein optionaler Zugangsschlüssel liegt wie alle Secrets im Schlüsselbund (`llm_key`).

## 4g. Verknüpfen per Drag and drop und Pools (neu in 2.0; Pools heissen ab 2.5 «Kategorien» und leben im Board, siehe 4k)

- **Ticket und Branch passen nicht zusammen** (zum Beispiel Sammel-Tickets für Bugs): Ziehe die Zeile eines Branches oder MRs auf eine Story in der Kachel
  «Stories in Arbeit». Oder drücke bei der Zeile «Zuordnen» bzw. «Ticket ändern» und gib einen Key ein; das geht auch am Handy.
  Die Zuordnung überstimmt die Erkennung aus dem Branch-Namen, ist mit «manuell» gekennzeichnet und lässt sich mit dem × wieder lösen; dann gilt wieder der Name.
- **Pools** sind benannte Arbeitsbereiche ausserhalb von Sprint und Story-Limit, zum Beispiel «Agenten-VM» oder ein Produkt. Du legst sie in der Kachel «Pools» an
  und ziehst Zeilen (Branch/MR), Stories oder Ticket-Chips hinein. Ein Ticket, das nicht in den Listen steht, fügst du über den Key hinzu (Jira liefert Titel und Status).
- **Nur lokal:** Alles liegt in `~/.config/tinyops/data/tinyops.db`. In Jira und GitLab wird nichts geändert.

## 4h. Sync-Status und Teilergebnisse (neu in 2.2)

Das Panel wartet nicht mehr, bis alles geladen ist. Der Server synchronisiert im Hintergrund, die Seite fragt alle 0,9 s nach, solange das läuft.

* Eine Leiste über den Kacheln zeigt, was gerade abgeglichen wird: GitLab-Anmeldung, jedes Projekt, Review-Queue, zugeteilte MRs, Jira-Stories und das Verknüpfen. Pro Schritt siehst du Ergebnis und Dauer. Danach bleibt eine einzeilige Zusammenfassung («Synchronisiert um 17:06:21 in 6 s»), die sich aufklappen lässt.
* Schon geladene Projekte erscheinen sofort. Leere Kacheln zeigen «lädt …», bis der Abruf durch ist. Jira-Stories kommen früh (parallel zu GitLab), ihre Zuordnung zu Branches folgt am Ende.
* Beim Auffrischen bleiben die alten Daten stehen, bis die neuen komplett sind. «Neu laden» startet den Abgleich und blockiert nicht.
* GitLab-Projekte werden mit bis zu 3 Anfragen parallel geladen (nur lesend). Ein Fehler in einem Projekt stoppt die anderen nicht.
* Für Skripte: `POST /api/refresh` startet den Abgleich, `GET /api/overview` liefert sofort und enthält `sync` und `loading`.
* Zum Ansehen mit künstlicher Verzögerung: `TINYOPS_DEMO_DELAY=1.2 ./run.sh --demo`.

## 4i. KI-Konten: Rest im Zeitfenster (neu in 2.3, ab 2.4 standardmässig aus)

Einschalten unter Einstellungen → Weitere Funktionen → «KI-Konten» (`features.ai` in der config.json). Ausgeschaltet bleibt die Kachel weg und `/api/ai/*` antwortet mit 404; gespeicherte Konten bleiben erhalten.

Kachel «KI-Konten». Claude.ai, ChatGPT und Mistral Vibe (Abos) bieten **keine offizielle Abfrage** für das Restlimit. Das Panel liest deshalb nichts von dort (und braucht dafür keine Zugangsdaten), sondern rechnet mit dem, was du einträgst:

* Pro Konto: Name, Art, Fenster in Stunden (Standard 5; für ein Wochenlimit 168 als zweites Konto), Budget (Standard 100 %) und Einheit.
* **Stand setzen:** «Verbraucht» und «Reset in» (Minuten) so eintragen, wie es die Anzeige des Anbieters zeigt. Danach läuft das Fenster im Panel weiter: Restwert, Balken (grün, gelb unter 20 %, rot bei leer) und Zeit bis zum Reset. Ist das Fenster abgelaufen, steht das Konto auf «Fenster frei» (0 verbraucht). Mit −10 / +10 passt du schnell an.
* **Lokales Modell:** Art «Lokal» zählt die Anfragen des Panels (KI-Entwurf) automatisch, ohne Limit.
* Gespeichert wird nur lokal in `tinyops.db`, nichts geht an einen Anbieter. API: `POST /api/ai/save|set|delete`, `ai` im `/api/overview`.
* Grenze: Der Stand ist nur so aktuell wie dein letzter Eintrag. Verbrauch ausserhalb des Panels (Web, Handy) siehst du erst, wenn du ihn nachträgst.

## 4j. Board: Workflow und eine Karte pro Aufgabe (neu in 2.4)

Zweite Seite «Board» mit den Spalten **Ideenpool → Geplant → Umsetzung → Review → Test → Getestet → Fertig**.

* **Eine Karte pro Aufgabe.** Alles mit demselben Ticket-Key wird zu einer Karte zusammengeführt. Ein Ticket kann beliebig viele MRs und Branches haben, sie erscheinen als Chips auf der Karte. MRs und Branches ohne Ticket (nur deine) haben eine eigene Karte «ohne Ticket» und lassen sich ausblenden.
* **Quellen:** Jira-Tickets in Arbeit, Pool-Tickets, Tickets, die du aufs Board holst (Jira-Key ins Feld oben eintragen), **lokale Aufgaben** (Text eintragen, sie heissen `LOC-1`, `LOC-2` …) und offene Ideen aus der Ideenbox (Spalte Ideenpool, Knopf «Planen» macht daraus eine Aufgabe in Geplant).
* **Verschieben:** Karte in eine andere Spalte ziehen oder ◀ ▶ benutzen. Die Stufe gilt nur im Panel, in Jira wird nichts geändert. Ohne eigene Stufe gilt: in Jira in Arbeit → Umsetzung, mit offenem MR (kein Draft) → Review, sonst Geplant. ✕ löscht lokale Aufgaben oder setzt die eigene Stufe zurück.
* **Verbinden:** einen MR-/Branch-Chip auf eine andere Karte ziehen, dann gehört er zu deren Ticket (wie das Verknüpfen aus 4g, auch mit `LOC-…`-Aufgaben).
* **Jira-Panel:** Umsetzung, Review und Test zählen als «in Arbeit». Solche Aufgaben erscheinen zusätzlich zu den Jira-Stories im Panel «Stories in Arbeit», zählen für das Limit und tragen dort ihre Stufe. Jira-Stories in Arbeit bleiben immer sichtbar, auch wenn du sie im Board woandershin schiebst (sonst würde das Limit etwas verstecken).
* «Fertig» zeigt die 12 neuesten Karten. API: `POST /api/board/stage|add|remove|plan_idea`, `board` im `/api/overview`.

## 4k. Kategorien statt Pools-Kachel, Ideen mit Kategorie (neu in 2.5)

* Die Kachel «Pools» ist weg. Pools sind jetzt **Kategorien im Board**: Projekte oder Aufgabengruppen ohne Jira (z. B. «Agenten-VM», «Produkt X»). Die Leiste über den Spalten filtert nach Kategorie («Alle» zeigt alles), legt neue an, benennt um und löscht (Aufgaben, Tickets und Branches bleiben bestehen). Bestehende Pools und ihre Zuordnungen bleiben erhalten.
* Karte auf eine Kategorie ziehen ordnet sie zu (Jira-Tickets, lokale Aufgaben, Branches). Eine Karte kann in mehreren Kategorien stehen; das × am Kategorie-Chip nimmt sie wieder heraus.
* **Regel:** Ideen und lokale Aufgaben ohne Kategorie bleiben im Ideenpool. Ab «Geplant» (und beim Übernehmen einer Idee mit «Planen») braucht eine Aufgabe ohne Jira eine Kategorie. Jira-Tickets brauchen keine. Die letzte Kategorie einer geplanten Aufgabe lässt sich nicht entfernen, solange sie nicht zurück im Ideenpool ist.
* Ideen ohne Kategorie sieht man nur unter «Alle», nicht innerhalb einer Kategorie.
* API: `POST /api/board/assign|unassign` (`key` oder `ref`, `pool_id`), `add` und `plan_idea` nehmen `pool_id`.
* Layout: höchstens 4 Kacheln nebeneinander; in schmalen Kacheln rutschen die Knöpfe unter den Titel, statt ihn zu überdecken.

## 4l. SonarQube: Quality Gate je MR und Branch (neu in 0.7.0)

Aus per Voreinstellung. Einschalten unter Einstellungen → Sonar (Adresse, Token) und je GitLab-Projekt den **Sonar-Projektschlüssel** eintragen.
Der Token kommt wie alle Secrets in den Schlüsselbund oder in `TINYOPS_SONAR_TOKEN`, nie in die `config.json`.

* tinyops fragt ausschliesslich per GET `api/qualitygates/project_status` (MR: `pullRequest=<iid>`, Branch: `branch=<name>`).
  Der Chip zeigt «Gate grün», «Gate rot» (mit den verletzten Bedingungen im Tooltip und Link zu Sonar), «Warnung» oder «keine Analyse».
* Ein rotes Gate setzt den MR unter «Braucht dich». Im Board und in den Stories erscheint ein Punkt am MR-Chip.
* Je Abgleich höchstens `sonar.max_items` Abfragen (Standard 40), Ergebnisse `sonar.cache_seconds` (Standard 300) im Speicher.
  Ein falscher Token bricht die Sonar-Abfragen mit einer klaren Meldung ab, ein einzelner Fehler nur diesen Eintrag.
* **Edition:** Gates je Merge Request liefert SonarQube erst ab Developer Edition. In der Community Edition steht für MRs «keine Analyse».
* Der Test in den Einstellungen und `--preflight` prüfen Erreichbarkeit, Token und, ob die eingetragenen Schlüssel existieren.

## 4m. KI-Kontingent: Claude und Codex (neu in 0.8.0)

Aus per Voreinstellung. Einstellungen → KI-Kontingent: «Claude lesen» und/oder «Codex lesen» ankreuzen, speichern, «Jetzt abfragen».

* Claude: `GET https://api.anthropic.com/api/oauth/usage`, Token aus `~/.claude/.credentials.json`. Codex: `GET https://chatgpt.com/backend-api/wham/usage`,
  Token aus `~/.codex/auth.json` (ChatGPT-Anmeldung, ein reiner API-Schlüssel reicht nicht). Pfade lassen sich ändern.
* **Inoffiziell:** Beide Schnittstellen sind nicht dokumentiert und können sich ohne Ankündigung ändern oder gesperrt werden. Dann steht in der Kachel «nicht abrufbar» mit Grund.
* Das Token wird nur gelesen (nie erneuert, kopiert oder geloggt) und nur an den genannten Host geschickt. Ist es abgelaufen: einmal `claude` bzw. `codex` im Terminal starten.
* Im Container müssen die Dateien eingehängt sein (z. B. als Secret-Volume, schreibgeschützt). Das Manifest tut das bewusst nicht von selbst.
* Mistral Vibe bietet keine Abfrage; dafür bleiben die von Hand gepflegten KI-Konten (Einstellungen → Weiteres).

## 4n. Sonar-Links und Findings-Report (neu in 0.9.0)

* Hinter jedem MR und Branch mit Sonar-Analyse (Zeilen, Board, Stories): **Sonar** (Dashboard), **Findings** (offene Findings in Sonar, nur bei Gate grün/Warnung/rot) und **Report kopieren**.
* **Report kopieren** liest auf Knopfdruck per GET Quality Gate, offene Findings (`api/issues/search`) und Security Hotspots (`api/hotspots/search`)
  und legt Markdown in die Zwischenablage: nicht erfüllte Bedingungen, Zähler nach Schwere und Art, Findings je Datei mit Zeile, Regel und Meldung.
  Höchstens `sonar.report_max` Findings (Standard 200, nach Schwere sortiert), der Rest steht in Sonar.
* **DLP:** Der Report enthält Dateipfade, Zeilennummern, Regelnamen und Sonar-Meldungen (die manchmal Bezeichner aus dem Code nennen), aber keinen Quelltext.
  Er geht nirgends hin, ausser in deine Zwischenablage. Was du damit machst (z. B. in einen Cloud-Chat einfügen), entscheidest du; bei Kundenprojekten vorher lesen.
* Hotspots brauchen die Berechtigung «Administer Security Hotspots» bzw. «Browse»; sonst steht im Report «Nicht lesbar».

> Ab 0.10.0 steht der Stand der Abos als eingeklappte Box «KI-Kontingent» unter der Ideenbox (Klick öffnet, ein Reload schliesst sie wieder).
> «MR erstellen» an Branches ohne MR öffnet in GitLab das Formular für einen neuen Merge Request. Abgleich höchstens alle `cache_seconds` (Standard 300).

> Ab 0.11.0: **Trend** der Findings neben dem Gate (Sonar-Verlauf, sonst lokal beobachtet), Auswertung nach Auswirkung (SonarQube 2026.1), Schritt «Pull-Request-Analyse» im Verbindungstest.

## 4o. Mistral im KI-Kontingent per Lesezeichen (neu in 0.9.0)

Mistral hat keine Schnittstelle fürs Restkontingent, die Budgets stehen nur auf `admin.mistral.ai/subscription` und nur mit der Browser-Sitzung. Die bekommt tinyops nicht zu sehen.

1. Einstellungen → KI-Kontingent → «Mistral anzeigen» ankreuzen und speichern.
2. Den Link «tinyops: Mistral lesen» in die Lesezeichenleiste ziehen.
3. Eingeloggt auf `admin.mistral.ai` das Lesezeichen anklicken. Es holt dort die Seite selbst, liest `vibe_budget` und `api_budget` (Prozent, Budget, Währung, Reset)
   und öffnet tinyops in einem neuen Tab nur mit diesen Zahlen (`#mistral=...`). tinyops prüft sie, speichert sie in `usage_push.json` im Datenordner (nur Zahlen) und zeigt sie in der Kachel.

`usage_percentage` ist ein Prozentwert (0,159 bei 30 $ = 0,05 $ verbraucht). Nach 36 Stunden zeigt die Kachel «veraltet»; nach dem Monatswechsel «abgelaufener Monat».
Voraussetzung: tinyops muss in diesem Browser unter der gewohnten Adresse erreichbar (und angemeldet) sein. Ändert Mistral die Seite, meldet das Lesezeichen «Keine Budgetdaten gefunden».

## 4p. Coding-Agenten an Tickets (neu in 0.12.0)

Agenten sind CLI-Programme (Claude Code, Codex, Mistral Vibe oder dein eigener Befehl), die auf diesem Rechner oder per SSH auf einem anderen laufen. Du weist sie auf der Karte einem Ticket zu; der Status steht danach direkt auf der Karte.

1. Einstellungen → **Coding-Agenten** → «Verbindung hinzufügen» (Name, Rechner, Benutzer, Port, optional Schlüsseldatei). Auf dem Zielhost müssen `tmux` und der Agent installiert und angemeldet sein, und der SSH-Schlüssel muss ohne Passwortabfrage funktionieren (ssh-agent). Der Host-Schlüssel muss bekannt sein: einmal im Terminal `ssh <rechner>` ausführen.
2. «Agent hinzufügen»: Name, Art, Verbindung (oder lokal), **Arbeitsordner** (auf dem Zielhost absolut, z. B. `/home/me/work`), optional zusätzliche Argumente (`--model opus`). «Testen» zeigt, woran es hängt.
3. Unter GitLab → Projekte: optional **Agent-Ordner** (Standard: Projektname; das Repository muss unter dem Arbeitsordner liegen) und **Cloud-Agent erlaubt**.
4. Auf der Karte «Agent zuweisen …», Prompt prüfen, «Zuweisen & starten». Der Chip zeigt den Stand; ein Klick öffnet das Log, «Stoppen» beendet die Sitzung.

Stände: *zugewiesen* (noch nicht gestartet), *läuft*, *fertig* (Exit 0), *fehlgeschlagen* (Exit ≠ 0 oder Start gescheitert), *abgebrochen* (von dir), *verloren* (Sitzung ohne Exit-Datei weg, z. B. Neustart des Zielhosts). Ist der Zielhost kurz nicht erreichbar, bleibt der Lauf auf *läuft* mit Hinweis «Status unbekannt».

**DLP:** Claude, Codex und Vibe senden Prompt und Code an den Anbieter. Sie starten deshalb nur, wenn beim Projekt «Cloud-Agent erlaubt» angekreuzt ist (Standard: aus). Ein eigener Befehl mit lokalem Modell: in der `config.json` beim Agenten `"cloud": false` und `"command": "mein-agent {prompt_file}"` setzen. Den Befehl kann die Oberfläche nicht ändern.
Der Prompt enthält nur Key, Titel, Projekt, Branch und Link plus die Regeln aus `prompts/agent-task.md` (kein Merge, kein Push auf geschützte Branches, kein Force-Push). **Das ist eine Bitte an den Agenten, keine technische Sperre:** Was der Agent mit seinen eigenen Zugangsdaten auf dem Zielhost darf, bestimmen dort die Rechte. Gib ihm dort nur, was er braucht (zum Beispiel keinen Token mit Merge-Recht auf geschützte Branches).

## 4q. Fokus: ein Ablauf, ein nächster Schritt (neu in 0.13.0)

Die Startansicht beantwortet eine Frage: **Was mache ich jetzt?** Jedes Vorhaben (Jira-Ticket, eigene Aufgabe, Branch oder MR, auch ohne Ticket) liegt auf derselben Strecke:

| Station | erkannt an | nächster Schritt (Beispiele) |
|---|---|---|
| Planen | Ticket ohne Branch, nicht in Arbeit | Loslegen (Branch-Befehl kopieren) |
| Branch | in Arbeit, aber kein Branch mit dem Key | Branch anlegen |
| Code | Branch ohne MR | MR erstellen, oder der nächste Teilschritt |
| MR | Draft-MR | Draft fertigstellen |
| Prüfen | MR offen | Pipeline reparieren, Sonar-Findings beheben, Konflikt lösen, Kommentare klären; warten auf CI oder Review |
| Testen | Pipeline grün, Gate ok, nichts offen | Manuell testen → «Getestet» |
| Mergen | von dir als getestet markiert | MR öffnen und mergen |
| Fertig | von dir abgeschlossen, oder MR weg nach «Prüfen» → «Abschliessen» | – |

Übersteuern: im Detail-Panel auf eine Station klicken oder die Karte im Board verschieben; «Automatisch» nimmt das zurück. Blocker und Warten bleiben trotzdem sichtbar.
Branch und MR sind Tatsachen aus GitLab und lassen sich nicht von Hand setzen. tinyops merged nie selbst und ändert in Jira nichts.

Der Spielstand zählt nur echten Fortschritt (eine noch nie erreichte Station, ein abgehakter Teilschritt, ein fertiger Agentenlauf). Das Tagesziel stellst du in der `config.json` ein: `"flow": {"daily_goal": 3}`.

## 4r. GitHub, Review-Pflicht und Ticketpflicht (neu in 0.14.0)

**GitHub verbinden:** Auf GitHub unter Settings → Developer settings → Fine-grained tokens einen Token anlegen. Repository access: die gewünschten Repos,
Permissions nur **Read-only**: Metadata, Contents, Pull requests, Commit statuses, Checks. In tinyops unter Einstellungen → GitHub Token eintragen, «Verbindung testen»,
Repos suchen und hinzufügen, «GitHub einschalten», speichern. GitHub Enterprise: API-Adresse `https://host/api/v3`. Umgebungsvariable: `TINYOPS_GITHUB_TOKEN`.
Ein Abgleich braucht je eigenem PR etwa fünf Anfragen (PR, Checks, Status, Reviews, Reaktionen) und je Branch eine; das Limit liegt bei 5000 pro Stunde.

**Review vor dem Merge:** ohne Reviewer → «Reviewer zuweisen»; mit Reviewer, ohne Approve oder 👍 → «Review abwarten»; erst danach Testen und Mergen.
Verlangen die Approval-Regeln in GitLab noch Freigaben, zählt ein Daumen nicht.

**Ticketpflicht:** Jeder Branch und MR braucht ein Jira- oder tiny-Ticket. Ohne Ticket ist der Schritt «Ticket zuordnen»; ein Klick legt ein tiny-Ticket an
(Kategorie = Projekt). Wer das Ticket schon im Branchnamen hat (`feature/DLP-123-…` oder `feature/LOC-4-…`), merkt davon nichts.

**Schritt erledigt** (✓): schliesst die aktuelle Station ab, wenn tinyops sie nicht selbst erkennen kann (zum Beispiel nach dem manuellen Test).

## 4s. Abnahme am Commit, Zeitlimit, angehefteter Fokus (neu in 0.15.0)

- **Abnahme:** «Getestet» gilt für genau den Commit, auf dem du getestet hast. Ein neuer Commit im MR macht sie ungültig, das Vorhaben steht wieder auf «Erneut testen».
  Notiz und Umgebung trägst du im Detail-Panel ein; sie stehen neben der Abnahme.
- **Unbekannt:** Was tinyops nicht lesen kann (Freigaben, ein ausgefallenes Projekt), zeigt es als unbekannt oder veraltet, nie als in Ordnung.
- **Zeitlimit:** Jeder Agent hat ein Zeitlimit (Standard 60 min). Danach wird der Lauf beendet und steht auf «abgelaufen».
- **Fokus anheften:** Im Panel «Als Fokus anheften». Der Fokus bleibt, bis du ihn löst; Blocker anderswo siehst du als Hinweis.

## 4t. Datenklassen, Worktree und Export (neu in 0.16.0)

| Datenklasse | Lokale Agenten (Goose/opencode mit Ollama, eigener Befehl ohne Cloud) | Cloud-Agenten (Claude, Codex, Vibe) |
|---|---|---|
| restricted (Standard) | ja, im eigenen Worktree | **nein** (Zuweisen gesperrt) |
| internal ohne Cloud-Pfade | ja, Worktree | ja, Worktree mit dem ganzen Repo |
| internal mit Cloud-Pfaden | ja, Worktree | ja, aber nur im **Export** dieser Pfade; Ergebnis per «Übernehmen» |
| public | ja | ja, Worktree |

**Worktree:** `<Arbeitsordner>/.tinyops-wt/<Nr>`, Branch `agent/<key>-<nr>`. Das Repository muss unter dem Arbeitsordner geklont sein. Aufräumen mit «Entfernen».
**Export:** Ein Ordner mit nur den freigegebenen Dateien und eigenem Git. «Übernehmen» legt einen Commit auf `agent/<key>-<nr>` im echten Repo an, wenn nur Dateien in den Pfaden geändert wurden.
Pushen und MR erstellen bleiben bei dir. Ob ein Pfad in die Cloud darf, entscheidet dein DLP- oder Sicherheitsverantwortlicher; tinyops setzt nur durch, was eingetragen ist.
**Eigener Agent-Benutzer (empfohlen für restricted):** auf dem Zielhost einen Benutzer ohne sudo und ohne Docker-Gruppe anlegen, die Repos dort klonen, in GitLab nur Developer-Rechte und Protected Branches. Der Agenten-Test zeigt Warnungen, wenn das nicht so ist.

## 4u. Verlauf, Doppelt-Schutz und Aufbewahrung (neu in 0.17.0)

**Verlauf:** Was du in tinyops entscheidest, steht im Verlauf: Tickets anlegen, Stationen, «Schritt erledigt», Abnahmen mit Commit, Agenten, Einstellungen und Deploys. Pro Vorhaben siehst du ihn im Detail-Panel, alles zusammen unter **Log → Verlauf**.
- Die Einträge sind nur anhängend und per SHA-256 verkettet. «Kette prüfen» oder `python3 server.py --verify-audit` meldet, wenn ein Eintrag nachträglich geändert oder gelöscht wurde.
- Prompts stehen nur als Hash drin (`sha256:…`), Secrets nie.
- Wer den Verlauf als Beleg braucht, legt den Export (`--export-audit verlauf.json` oder der Knopf) regelmässig dort ab, wo tinyops nicht hinschreibt.

**Doppelt-Schutz:** Legst du in Jira dasselbe Ticket (Titel, Projekt) innerhalb von 10 Minuten nochmals an, fragt tinyops nach und verlinkt das vorhandene.

**Aufbewahrung:** `agent_log_days` (Standard 30) löscht alte Logs, Prompts und Patches der Agentenläufe auf allen Rechnern. `0` heisst «nie löschen».

## 4v. Rückfragen, Bericht und offene Review-Punkte (neu in 0.18.0)

**Rückfragen:** Im Lauf eines Agenten stehen `tinyops-ask`, `tinyops-check`, `tinyops-ak` und `tinyops-report` im PATH. Fragt der Agent, steht «Agent fragt» unter «Du bist dran». Du antwortest im Lauf-Dialog, und der Agent arbeitet weiter.

**Bildschirme (seit 2026.51.8):** tinyops ist für Full HD, 2300×1440 und 4K optimiert, dazu das Handy. Breite Bildschirme nutzen die Breite; in der Weiche steht ab 2000 Pixeln das Gespräch rechts neben der Aufgabe. Bei 4K mit 100 % (z. B. 43 Zoll, wie vier Full-HD-Bildschirme) nutzen die Ansichten die volle Breite; die Weiche legt ihre Abschnitte in zwei Spalten (seit 2026.51.10).

**Branch-Karte und Aufräumen (seit 2026.51.7):** In der Weiche zeigt «Branches» je Aufgabe und Repo den Feature-Branch, den MR, die Agent-Branches und jeden Worktree mit Ort, gegen git geprüft (Warnungen: falscher Branch, Ordner fehlt, Commit auf keinem Branch, nicht gepusht, geändert liegen gelassen, unberührt). Steht eine Aufgabe auf «Fertig», räumt tinyops ihre sauberen Worktrees hier und auf den Agenten-Rechnern einmal von selbst auf (E27); geänderte bleiben, Branches und Universen bleiben.

**Review in der Weiche (seit 2026.51.4):** Ein fremder MR hat eigene Schritte: Ansehen, Vorprüfung, Befunde sichten, von Hand testen, entscheiden, beim Autor. Oben steht jeweils, was jetzt zu tun ist. Liegt das Repository nicht beim Agenten, prüft er über die GitLab-API: tinyops holt die Diffs und die geänderten Dateien im Stand des MR (`GET …/merge_requests/:iid/diffs`, `…/repository/files/:path/raw`). «Zum Testen vorbereiten» legt mit einem Klick das Universum aus dem MR an und öffnet IntelliJ.

**Vier Ansichten je Aufgabe (seit 2026.53.9):** Eine eigene Aufgabe zeigt in der Weiche Planen → Entwickeln ⇄ Review → Testen → Kollegen. Die Leiste sagt je Ansicht, wer dran ist und wie es steht; offen ist beim Wählen die aktuelle. In jeder Ansicht stehen die Branches mit ihren Worktrees; im Review neben den Befunden der Agenten auch die Sonar-Findings. Die Kollegen kommen nach deinem eigenen Test, mit Freigaben und Kommentaren am MR. Was Agenten schreiben, auch untereinander, erscheint als Markdown. HTML und Bilder darin zeigt tinyops nicht an.

**Ablauf je Aufgabe (seit 2026.51.3):** In der Weiche unter «Ablauf» einschalten. tinyops reicht dann fertige Läufe an die nächste besetzte Rolle weiter. Ein freigegebener Plan geht ans Entwickeln, der Bericht ans Review, Befunde zurück in die Sitzung des Entwicklers (danach prüft derselbe Reviewer erneut), und das Ergebnis geht an den Test. Halt ist bei der Plan-Freigabe, bei Rückfragen, Fehlern und der Abnahme und nach höchstens N Runden zurück (Standard 2). Der Wächter prüft alle 30 Sekunden.

**Agenten untereinander (seit 2026.51.2, Gespräche seit 2026.53.11):** Ein Agent schreibt mit `tinyops-say` an eine andere Rolle derselben Aufgabe: `--frage` (kommt ohne Antwort nicht weiter), `--einwand` (hält etwas für falsch) oder ohne Angabe als Hinweis. Geantwortet wird auf die Nummer der Nachricht (`--antwort 12.0`, `--einig 12.0`). Mit eingeschaltetem Ablauf stellt tinyops selbst zu, bevor die nächste Rolle startet: gebündelt, nur an freie Agenten mit Kontingent, höchstens sechs Nachrichten je Runde. Sonst stellst du in der Weiche im Reiter «Runde» zu. Was sich nach vier Beiträgen nicht klärt oder ohne Antwort bleibt, steht bei «Du bist dran»; dein Entscheid geht an den Absender. Wer später startet, bekommt offene Nachrichten und Geklärtes mit. Was dabei nicht läuft, steht gezählt und ohne Ticket-Angaben im Nutzungsbericht unter «Was nicht lief, wie es sollte».

**Commits je Kriterium (seit 2026.50.4):** Agenten beginnen jede Commit-Nachricht mit dem Kriterium (`AK2: …`, `AK1-3: …`, `Refs: DLP-124 AK2`), sonst mit `Vorbereitung:` oder `Aufräumen:`. Im Lauf (Reiter «Kriterien») und in der Weiche steht dann unter jedem Kriterium, welche Commits es umsetzen; der Freigabe-Kasten nennt Commits ohne Kriterium, Kriterien ohne Commit und Dateien ohne Begründung.

    tinyops-ask "Retry exponentiell oder fix?" "exponentiell" "fix"   # wartet, Antwort auf stdout; Exit 3 = weiter warten mit --wait 1
    tinyops-check mvn -q test                                        # Beleg: Befehl + Exit-Code
    tinyops-report < bericht.md                                      # Bericht für das Panel

Für eigene Befehle (LangGraph usw.) gilt dieselbe Konvention: `$TINYOPS_RUN_DIR/$TINYOPS_RUN_ID.question.json` schreiben, auf `….answer.<id>` warten.

**Offene Review-Punkte:** «Offene Punkte» bei einem MR/PR zeigt die offenen Threads mit Datei, Zeile und Commit. Auswählen, dann:
- **Als Prompt kopieren**, etwa für einen Chat oder ein IDE-Werkzeug
- **JSON** mit allen Zielangaben
- **Agent beauftragen**, der die Punkte im Worktree des MR-Branches bearbeitet

Bei restricted-Projekten erinnert der Dialog daran, dass Kommentare Code oder Kundendaten enthalten können.

## 4w. Fokus-Zeit, Zeitentwürfe, Prüfen (neu in 0.19.0)

**Fokus-Zeit:** Solange ein Vorhaben als Fokus angeheftet ist, läuft die Zeit (Pause im Fokus-Kopf). Das Panel meldet sich jede Minute, solange du es benutzt. Nach 15 Minuten ohne Aktivität endet der Abschnitt beim letzten Lebenszeichen; die Pause erscheint als **Lücke** und zählt nur, wenn du sie annimmst. Agentenlaufzeit zählt nie.

**Zeitentwürfe (Tab «Zeit»):** je Tag und Ticket, auf 15 Minuten gerundet, mit Text und Belegen (Stationen, Teilschritte, Abnahmen). Bearbeiten, zusammenlegen, verwerfen, von Hand ergänzen. Gebucht wird erst nach **Bestätigen**.

**Buchen:** nur über BCS (Einstellungen → Zeiterfassung → BCS-Middleware): bestätigen, dann «In BCS prüfen» und «In BCS buchen». Der frühere Export an einen Projectron-MCP ist seit 0.34 entfernt (Entscheid E1).

**Prüfen (Tab «Prüfen»):** Oben «Als Nächstes testen» mit fünf Punkten. Punkte mit `[auto: …]` prüft ein automatischer Test bei jedem Release (darunter `tests/test_ui.py` im echten Browser), sie zählen nicht als offen. Prüfliste aus `QA-CHECKLIST.md` zum Abhaken (ok, Fehler mit Notiz, übersprungen), «Ergebnis kopieren», Fehler als Aufgabe ins Board. **Selbsttest** (Knopf oder `python3 server.py --selftest`): Vorlagen, Hilfsskripte, Datenbank, Kette des Verlaufs und ein Durchlauf der Kernfunktionen mit Demo-Daten in einem leeren Ordner.

## 4x. Ideen bewerten, Ticket aus Idee, IntelliJ auf dem MR, Review-App (neu in 0.20.0)

**Ideen bewerten:** Eine Idee im Board oder unter Listen → «Mit dem lokalen Modell bewerten» (nur Modelle im eigenen Netz) oder «Selbst bewerten». Das Ergebnis wird an der Idee gespeichert und bleibt ein Vorschlag:
- Empfehlung (jetzt / später / verwerfen), Kategorie, Nutzen 1–3, Aufwand S/M/L mit Begründung
- Dubletten laut Modell
- «Ähnlich»: findet tinyops selbst, ohne Modell, über gemeinsame Wörter mit anderen Ideen und laufenden Vorhaben

**Ticket aus Idee:** «Ticket daraus» öffnet den Ticket-Dialog mit Story, Akzeptanzkriterien, Risiken, Tests, Abhängigkeiten und offenen Fragen (Vorlage oder lokales Modell).
- **In Jira anlegen** (nur mit `allow_create`, Rückfrage, Doppelt-Schutz, Verlauf) oder **Als tiny-Ticket** in einer Kategorie.
- Die Akzeptanzkriterien werden auf Wunsch Teilschritte. Die Idee gilt danach als erledigt und kennt ihr Ticket.

**IntelliJ auf dem MR-Commit:** Einstellungen → IntelliJ: Pfad zum lokalen Checkout je Projekt und der Befehl (Standard `idea {path}`). Beim Testen öffnet «In IntelliJ öffnen»:
- Fehlt der Commit, holt tinyops ihn mit `git fetch origin refs/merge-requests/<iid>/head` (GitHub `refs/pull/<n>/head`), nur lesend.
- Dann `git worktree add --detach ../.tinyops-wt/<repo>-mr<iid>-<sha8> <sha>` und der IDE-Befehl. Dein Checkout bleibt unberührt.
- «Getestet» bindet die Abnahme an den Commit im Worktree, nicht an einen inzwischen neueren Push.
- Beim «Fertig» räumt tinyops saubere Worktrees weg. Geänderte bleiben, × am Chip fragt nach.

**Review-App:** Hat ein Projekt GitLab-Environments, zeigt das Panel den Link der Review-App, wenn deren Name auf den Branch-Slug endet (`review/$CI_COMMIT_REF_SLUG`) oder die letzte Bereitstellung den Branch hat. Ein GET je Projekt und Minute, nur lesend; tinyops deployt dafür nichts. Lehnt GitLab die Abfrage ab (z. B. Environments im Projekt aus), fragt tinyops dieses Projekt eine Stunde nicht mehr und meldet das einmal im Log.

## 5q. Roadmap, Wochenbericht, Pipeline (neu in 2026.49.4)

**Prüfen → Roadmap:** Feature und Refactoring in deiner Reihenfolge (ziehen oder ↑↓), «später», Notizen, eigene Punkte. Die Pipeline baut sonntags das oberste offene Feature, dienstags das oberste Refactoring.

**Prüfen → Wochenbericht:** Repo (privat), Token (nur für dieses Repo, Contents: Read and write), Tag und Stunde. tinyops legt den Bericht einmal je Woche auf `bericht/<jahr>-<kw>`. Ablauf der Pipeline: `docs/PIPELINE.md`.

**Fragen der Pipeline (seit 2026.49.7):** Braucht ein Stück eine Entscheidung von dir, steht oben in Prüfen → Roadmap eine Frage, meist mit Antworten zum Anklicken; im Fokus erscheint eine Karte, am Reiter «Prüfen» die Zahl offener Fragen. Deine Antwort geht mit dem nächsten Wochenbericht mit; antworten geht auch vom Handy. tinyops liest dafür `docs/roadmap.json` von GitHub (öffentlich, nur lesen, höchstens alle 6 Stunden, «neu holen» sofort), damit neue Punkte und Fragen ohne Update erscheinen. Deine Wünsche gehen mit Kennung in den Bericht; die Pipeline baut jeden in die Roadmap ein (Hinweis «aus deinem Wunsch»).

**Release-Prüfung:** `python3 tools/release.py check` (mit `--full` alle Tests), `python3 tools/release.py next` für die nächste Versionsnummer.

## 5p. Universen, «Was sich für dich ändert», Darstellung (neu in 0.49.0)

**Universum:** «Universum» neben «In IntelliJ öffnen» legt für einen MR oder Agent-Lauf einen eigenen Ordner `.tinyops-wt/u-<name>` neben deinen Repos an: Aggregator-POM mit dem Ticket-Repo als Worktree, `.idea` ohne Persönliches, nur die Run-Configs der Variante mit eigenen Ports und Profil `tinyops`, `compose.yaml` mit den gewählten Umsystemen und `universe.env`. In IntelliJ startet «tinyops · Universum starten» alles; «Umsysteme hoch» läuft vor jeder Anwendung. Deine Checkouts bleiben, wie sie sind.

**Seit 0.49.1:** «Universum» gibt es bei jeder Aufgabe mit Ticket (Werkzeuge rechts, Detail-Panel oben, Ctrl+K) und in Workspaces als «Neues Universum». Im Dialog wählst du je Repo des Aggregators die Quelle: dein Checkout, einen Branch, MR oder Lauf, oder als Release. Branches wie `*{key}*` (Einstellung unter Varianten) sind vorgewählt.

**Nachziehen (seit 2026.51.11):** Kommt ein Repo aus einem Lauf, zieht das Universum nach jedem fertigen Entwickeln-Lauf derselben Aufgabe in diesem Repo nach: tinyops holt den neuen Stand in denselben Worktree (`checkout --detach`, kein Branch verschoben, nichts gepusht). Ein Worktree mit geänderten Dateien bleibt, wie er ist; der Grund steht an der Karte des Universums.

**Varianten (seit 0.49.1 Vorlagen):** Workspaces → Universen → Varianten. Je Variante ein Aggregator (Ordner mit `pom.xml`, der die Repos über `../` einbindet, und Run-Configs), die Run-Configs, zusätzliche Spring-Profile (z. B. `h2` oder dein persönliches Profil für Oracle oder MSSQL), Compose-Dienste (z. B. postgres, redis, activemq) und Repos, die als Release aus Maven kommen.

**Ports:** Universum 1 nimmt 21000 bis 21039, Universum 2 21040 bis 21079 und so weiter. Welcher Port wofür, steht in `universe.env` und in Workspaces.

**Was sich für dich ändert:** Nach einem Update zeigt das Banner oben nur die geänderten Abläufe der neuen Versionen, mit Grund.

**Darstellung:** ◐ oben rechts: wie das System, Hell, Dunkel, Bahnhof. Je Gerät gespeichert.

## 5o. Fokus als Dashboard, Befehlsleiste, Live (neu in 0.48.0)

**Drei Spalten:** Links die Aufgaben, gestapelt, zuerst was auf dich wartet. Ein Klick holt eine Aufgabe in die Mitte, ein zweiter öffnet die Details; j und k wählen. In der Mitte die offene Aktion der Aufgabe: nächster Schritt mit Knöpfen, ein wartender Lauf mit seinen Review-Punkten und Kriterien, darunter «Worum es geht» und Teilschritte. Rechts die Werkzeuge der Aufgabe und dein Tag.

**Timeline «Heute»:** eine Zeile je Agent und eine für dich. Gestreift läuft, gestrichelt ist geschätzt (Median der letzten Läufe desselben Agenten in derselben Phase), orange wartet auf dich, rot wurde nicht fertig. Klick auf einen Block öffnet den Lauf. «Als Nächstes» sagt, was jetzt bei dir liegt und wann welcher Agent fertig sein dürfte.

**Dein Tag:** Tagesziel, Serie, Woche, Fokuszeit heute und wie lange fertige Agenten heute auf dich warteten (Median, mit gestern). Weniger Warten heisst: die Agenten arbeiten, statt auf dich zu warten.

**Befehlsleiste:** <kbd>Ctrl</kbd>+<kbd>K</kbd> (Mac <kbd>Cmd</kbd>+<kbd>K</kbd>) in jeder Ansicht. Aufgaben, Läufe, Ansichten und Aktionen der Aufgabe in der Mitte; tippen, Pfeile, Enter.

**Live:** Die Seite hält `/api/events` offen und holt den Stand, sobald sich ein Lauf ändert. Nur «etwas ist neu», keine Inhalte; dieselben Zugangsregeln wie jede Abfrage.

## 5n. Agentenpanel mit Reitern, Vorlagen, Review-Punkte wählen (neu in 0.47.0)

**Agentenpanel:** Oben steht, was jetzt dran ist: die Frage des Agenten, die Freigabe mit ihren Schritten oder bei einem laufenden Agenten die letzte Zeile aus dem Log. Darunter fünf Reiter: **Gespräch** (Auftrag, deine Nachrichten, Antworten, Weiterführen), **Kriterien** (je AK Stand, Belege, Prüfpunkte von Hand), **Review-Punkte** (Befunde mit Datei und Zeile), **Änderungen** («Kurz vorab», Commits, Dateien) und **Log**. Offen ist, was gerade zählt: bei einer Frage das Gespräch, bei einem Review mit Befunden die Review-Punkte, sonst die Kriterien. Schickst du etwas ab, bleibt das Gespräch offen.

**Log lesbar:** Werkzeugaufrufe (▸), Befehle (`$`), Fehler und Meldungen des Agenten (●) als eigene Zeilen; lange Ausgaben sind zugeklappt, das Suchfeld filtert.

**Review-Punkte wählen:** Im Reiter «Review-Punkte» hakst du an, was der Entwickler in dieser Runde umsetzt. «Angehakte zurück ans Entwickeln» schickt genau diese; die anderen stehen im Auftrag unter «Nicht in dieser Runde», damit er dort nichts ändert.

**Vorlagen der Agenten:** Einstellungen → Agenten → «Vorlagen ansehen und bearbeiten», oder im Auftragsdialog «Vorlage bearbeiten». Je Phase (Planen, Entwickeln, Review, Test, Review eines MR) der Text, aus dem tinyops den Auftrag baut. Deine Fassung liegt im Datenordner unter `prompts/` und gilt für alle Tickets; «Auf Standard zurücksetzen» nimmt wieder die mitgelieferte. Fehlt ein Platzhalter wie `{branch}`, sagt der Dialog es.

**Rückmeldung auf jeden Klick:** Ein Knopf, der etwas an tinyops schickt, zeigt sofort einen Kreisel und nimmt bis zur Antwort keinen zweiten Klick an.

**Nutzungsbericht mit mehr Daten:** Lange angesehen und nicht geklickt, Scrollen (wie oft, wie tief), markierter Text (nur wo, nie der Text), Kopieren, das Detail-Panel wie ein Dialog, Zeit bis zur ersten Aktion je Dialog. Dazu aus tinyops selbst: Agenten-Läufe je Phase (Dauer, Fehlschläge, wie lange ein fertiger Lauf auf dich wartete) und welche Funktionen du laut Verlauf benutzt hast.

**Reviews (seit 2026.53.1):** Der Reiter «Reviews» zeigt nur Arbeit von anderen: am Reiter und gross oben, wie viele Reviews offen sind, darunter die Liste, das älteste zuerst. MRs, bei denen der Autor dran ist (Entwurf, von dir kommentiert, freigegeben oder zurückgeschickt), stehen eingeklappt darunter und zählen nicht. Ein «?» an der Zahl heisst: GitLab oder GitHub ist gerade nicht vollständig gelesen.

«Diff ansehen» zeigt die Änderungen ohne Klon, mit Befunden der Vorprüfung und offenen Kommentaren an der Zeile. Oben steht die Einstufung; jeden Befund bewertest du mit «Nützlich» oder «Daneben». Die Review-Art (Senior, Junior, Apprentice) wählst du einmal je Autor; danach richtet sich, wie der Reviewer schreibt. Die Dateien sind nach Art geordnet, und «Tests in Worten» sagt je Testfall, was er absichert. Zum praktischen Testen stehen IntelliJ, Universum und Review-App daneben; dafür braucht es das Repository auf dem Rechner.

**Womit der Agent prüft (seit 2026.53.2):** «Nur die Änderungen» holt Diff und geänderte Dateien über die GitLab-API und gibt nur sie dem Agenten. Er kennt den Rest des Codes nicht, und es braucht keinen Klon. «Ganzes Repository» arbeitet in einem eigenen Worktree und kann bauen und testen. tinyops merkt sich deine Wahl. «Nur die Änderungen» geht auch, wenn das Projekt in tinyops nicht eingerichtet ist (seit 2026.53.4): mit lokalen Agenten direkt, mit Cloud-Agenten erst nach deinem Haken für dieses eine Review.

**Mehrere Reviewer (seit 2026.53.5):** Bis zu drei Agenten prüfen denselben Commit. Bei einer **Review-Aufgabe** (Arbeit von anderen) siehst du ihre Befunde zusammen und legst sie mit einem Klick als Entwürfe in GitLab an. Bei einer **eigenen Aufgabe** wartet der Ablauf auf alle, gibt die Befunde gemeinsam an den Entwickler zurück und lässt danach wieder alle prüfen. In der Weiche wählst du beim Reviewer «Alle prüfen» oder «Einer prüft, die anderen sind Ersatz».

**Bauplan für Maven-Projekte (seit 2026.53.8):** Unter «Testen» den Analyse-Prompt kopieren, einem Agenten bei deinen Repos geben und seine Antwort einfügen. Danach baut ein Klick (oder der Agent mit `tinyops-env test start [k8s|compose]`) mit Maven, erstellt die Images `<Ticket>-SNAPSHOT` und startet sie: über Harbor im Kubernetes-Namespace oder ohne Pushen mit Docker Compose. Prompt und erwartetes Ergebnis: `prompts/build-analysis.md`.

**Testen auf dem Agenten-Rechner (seit 2026.53.8):** Unter Einstellungen → Coding-Agenten trägst du je Verbindung Kubernetes-Kontext und Namespace ein und unter «Testen» je Projekt die Befehle (Helm, Compose oder eigene). Der Agent startet damit seinen Stand selbst (`tinyops-env test start`), und du siehst, startest und stoppst denselben Stand in der Weiche, im Lauf und im Review. Der Zugang zum Cluster bleibt auf dem Agenten-Rechner; tinyops legt keine Namespaces an. Mit einem Image-Namen baut der Agenten-Rechner das Image aus dem Stand des Laufs, pusht es mit eigenem Tag `ti-…` in eure Registry und startet es; dort einmal `docker login` ausführen.

**Wer darf was:** Der Entwickler schreibt auf seinem Branch `agent/…` in seinem Worktree. Planer, Reviewer und der Koordinator lesen, jeder in einem eigenen Ordner; was dort entsteht, geht nicht weiter. Der Koordinator (seit 2026.53.12) richtet eine Aufgabe ein (Branch-Karte, Universum anlegen und starten) und ändert keinen Code; mit Ablauf startet danach Planen oder Entwickeln von selbst, mit seinem Bericht im Auftrag. Weitergegeben wird nur, was committet ist, und der Nächste startet auf genau diesem Branch und Commit oder gar nicht. Auf deinen Feature-Branch kommt etwas nur durch dich. «Wer arbeitet wo» in der Weiche zeigt das je Agent.

**Handy (seit 2026.53.2):** Von aussen und auf einem schmalen Bildschirm startet tinyops mit «Für dich»: Fragen der Agenten zum Beantworten, offene Reviews, deine nächsten Schritte und was gerade läuft. Reviews und Diff sind dieselben wie am Rechner. Einstellungen gehen weiter nur am Rechner.

**Das Handy kommt nicht durch?** Einstellungen → App und Handy zeigt je Adresse, ob tinyops dort lauscht, und ob seit dem Start schon eine Anfrage von aussen ankam. Lauscht es, und es kommt nichts an, blockiert meist die Firewall: `sudo ufw allow in on wg0 to any port 8765 proto tcp`. Nach dem Ändern der Adresse einmal neu starten.

## 5m. Eigene Namen, Worktrees aufräumen, Zugriff aus dem Netz (neu in 0.46.0)

**Eigene Namen:** Im Detail-Panel gibst du einer Aufgabe mit dem Stift neben dem Titel einen kurzen Namen, z. B. «Export Umlaute». Er steht dann im Fokus, im Hero, im Board und im Agenten-Dialog; der Titel aus Jira, GitLab oder dem Helpdesk klein daneben. Der Name gilt nur in tinyops; Jira und GitLab bleiben unverändert, und der Auftrag an einen Agenten nimmt weiter den Titel aus dem Ticket.

**Worktrees aufräumen:** Workspaces → «Worktrees aufräumen» zeigt alles, was tinyops unter `.tinyops-wt` angelegt hat (Agenten-Läufe, IntelliJ, «Jetzt testen», «Übernehmen»), auf diesem Rechner und auf jedem Agenten-Rechner über SSH, mit Lauf, Ticket und Alter. «Angehakte entfernen» nimmt nur saubere, deren Commit auf einem Branch liegt; geprüft wird beim Entfernen noch einmal am Ort. Branches bleiben. Geänderte und laufende bleiben stehen, mit Grund. Bleibt beim Entfernen eines Laufs sein Worktree liegen, sagt tinyops das jetzt (bisher still).

**Zugriff aus dem Netz:** Einstellungen → App und Handy → «Zugriff aus dem Netz». «Schlüssel erzeugen» zeigt den Zugangsschlüssel mit Link und QR-Code fürs Handy; «Aus dem Netz erreichbar» lässt tinyops auf allen Adressen dieses Rechners lauschen (statt nur 127.0.0.1), nur mit gespeichertem Schlüssel. Gilt nach dem Neustart («Jetzt neu starten»). Von aussen braucht jede Anfrage den Schlüssel (einmal per Link, danach ein Cookie) oder ein gekoppeltes Gerät; dieser Rechner selbst braucht keinen. Die Adresse, über die das Handy kommt, ist von selbst erlaubt; für einen Rechnernamen gibt es «Weitere Namen».

**Nur im VPN (seit 2026.53.1):** Unter «Nur auf diesen Adressen» trägst du die VPN-Adresse dieses Rechners ein (WireGuard: `ip -4 addr show wg0`). tinyops lauscht dann auf 127.0.0.1 und nur dort, nicht im WLAN oder LAN. Ist das VPN beim Start noch nicht verbunden, startet tinyops trotzdem und versucht die Adresse alle 15 Sekunden wieder. In der `config.json` oder als `TINYOPS_BIND` stehen mehrere Adressen mit Komma, z. B. `"bind": "127.0.0.1, 10.0.0.5"`.

## 5l. Einstellungen und Datenbank aufgeräumt (neu in 0.45.0)

Für dich ändert sich fast nichts. Neu sichtbar: Zahlenfelder in den Einstellungen nennen ihren erlaubten Bereich und den Standard, und der Browser lässt nur diesen Bereich zu. Ein falscher Wert ergibt überall denselben Hinweis («Ganze Zahl von 1 bis 200.»), direkt am Feld.

Unter der Haube: Die Datenbank `tinyops.db` hat jetzt eine Schema-Version (`pragma user_version`, im Selbsttest als «Schema 1 von 1»). Alle Tabellen stehen in `dbschema.py`; beim ersten Start bringt tinyops die Datei einmal auf den neuesten Stand, auch eine aus 0.25. Einstellungen, die es nicht mehr gibt (z. B. `kube_context` aus der alten Testumgebung), ignoriert tinyops beim Laden; beim nächsten Speichern verschwinden sie aus der `config.json`.

## 5k. Eingebautes Whisper (neu in 0.44.0)

Einstellungen → Sprache → **«Eingebaut»** → «Einrichten»: tinyops holt whisper.cpp (v1.9.5), baut es mit cmake für deinen Prozessor und lädt das Modell («small» 181 MB, «base» 57 MB, «turbo» 547 MB) mit Prüfsumme. Der Server startet beim ersten Diktieren, nur auf 127.0.0.1, und hört nach 20 Minuten ohne Nutzung auf. Zum Bauen braucht der Rechner git, cmake und einen C++-Compiler (Ubuntu: `sudo apt install build-essential cmake git`). Alles liegt in `<Datenordner>/whisper/`.

## 5j. Voice Prompting (neu in 0.43.0)

Einstellungen → **Sprache**: einen Server zur Spracherkennung in deinem Netz eintragen, zum Beispiel `whisper-server -m models/ggml-small.bin --host 127.0.0.1 --port 8178 -l de` (whisper.cpp) oder Voxtral Mini über vLLM (`vllm serve mistralai/Voxtral-Mini-3B-2507 --tokenizer_mode mistral --config_format mistral --load_format mistral`, OpenAI-kompatibel). Nur Adressen im eigenen Netz; die Aufnahme wird nicht gespeichert.

**Diktieren:** Mikrofon oben rechts in den Prompt-Feldern oder <kbd>Alt</kbd>+<kbd>M</kbd>. **Sprachbefehl:** Taste <kbd>v</kbd>, zum Beispiel «DLP-123 an Qwen zum Entwickeln» oder «Review für MR 47 mit Claude». tinyops zeigt den Vorschlag und führt erst auf «Starten» aus.

## 5i. Testen von Hand, Review in GitLab, Aufrufe nach aussen (neu in 0.42.0)

**Testen:** Ab der Station «Prüfen» steht im Detail-Panel «Testen von Hand» mit einer Prüfliste: die Akzeptanzkriterien (ohne Agent aus dem Jira-Ticket), die Testschritte von Entwickler und Test-Agent und eigene Punkte. «Jetzt testen» legt einen Worktree auf genau dem Commit des MR (oder dem Branch des Agenten) an, öffnet IntelliJ und startet die Review-Umgebung, wenn eine eingetragen ist. Je Punkt ✓ oder ✗ mit einem Satz. «↺ Fehler zurück an …» schickt die ✗ in die Sitzung des Entwicklers; «Alles ok: Getestet» nimmt am Commit ab. Im Fokus stehen solche Aufgaben unter «Wartet auf deinen Test».

**Review in GitLab:** «▶ Review mit Agent» an einem MR eines Kollegen öffnet einen kurzen Start: Agent wählen, Ticket (aus dem MR erkannt, änderbar) und ein Satz zum Ziel. Der Reviewer-Agent (eigener Worktree) prüft den Commit des MR gegen dieses Ziel und die Akzeptanzkriterien des Tickets. Er hält Befunde mit Datei und Zeile fest (`tinyops-finding`). Mit dem **Token für Review-Entwürfe** (Einstellungen → GitLab, Scope `api`) legt «als Entwürfe in GitLab» daraus deine Entwürfe am MR an; abschicken machst du in GitLab. tinyops benutzt dieses Token nur für die Pfade in `gitlab_review.ALLOWED` (Entwürfe lesen, anlegen, eigene löschen), schickt nie ab und ersetzt nur Entwürfe, die es selbst angelegt hat. Agenten sehen kein Token. Ohne Token: «Kopieren». Die Entwürfe sitzen an der Zeile, auch an unveränderten Zeilen einer geänderten Datei; allgemein wird ein Entwurf nur, wenn die Datei nicht im Diff ist, die Zeile fehlt oder GitLab die Position ablehnt (die Meldung nennt den Grund). Seit 2026.51.5 kann ein Befund einen Bereich nennen (`42-48`, in GitLab ein Entwurf über mehrere Zeilen) oder eine Zeile, die der MR entfernt (`alt:17`, links im Diff). Nach dem Anlegen steht bei jedem Befund, wo er gelandet ist, und bei «allgemein» der Grund. Die **Sprache der Entwürfe** stellst du unter Einstellungen → GitLab ein (Standard Englisch); der Reviewer schreibt seine Befunde dann in dieser Sprache.

Seit 0.45.1 auch für **deine eigenen MRs**, auch als Draft (**Co-Review**): im Detail-Panel deiner Aufgabe unter «Co-Review mit Agent», oder «Co-Review» oben im Fokus. Hat die Aufgabe mehrere MRs, wählst du einen. Ein Agent, der am MR mitgebaut hat (Läufe am Ticket oder auf dem Branch), steht zuletzt in der Auswahl und ist mit «hat mitgebaut» markiert; vorgewählt ist ein anderer. Der Reviewer erfährt, dass es dein eigener MR ist und ob er noch Draft ist, und soll genauso streng prüfen wie bei einem Kollegen. Die Entwürfe in GitLab siehst nur du; «Kopieren» gibt dir die Befunde für den Entwickler-Agenten.

Seit 0.44.1: Ruft ein Agent `tinyops-finding` nicht auf, liest tinyops die Befunde aus seinem Bericht oder seiner letzten Antwort (Block ```` ```findings ```` mit `pfad:zeile | schwere | text`, JSON, Tabelle oder Aufzählung mit `pfad:zeile`) und sagt das dazu. «Bearbeiten» ändert Ort (Zeile, «bis», neu/alt), Schwere und Text, löscht oder ergänzt Befunde, bevor sie Entwürfe werden.

**Aufrufe nach aussen:** Einstellungen → «Aufrufe nach aussen» listet jeden Aufruf je Dienst mit Methode, Pfad, Zweck, Zeitpunkt, Zugang und Zähler seit dem Start. Die Liste steht in `apicalls.py`; ein Test lässt ein Release scheitern, wenn ein Aufruf daran vorbeigeht.

## 5h1. Branch aus dem Ticket (neu in 2026.49.9)

Bei jeder Aufgabe mit Ticket-Key steht **«Branch anlegen»**: im Detail-Panel oben neben «Universum» und in der Mitte unter den Werkzeugen. Der Dialog schlägt den Namen nach Muster vor (Standard `feature/{key}`, einstellbar unter Workspaces → Universen → Varianten; `{key_lower}` für klein) und listet die Repos, die in Frage kommen: das Repo des MR der Aufgabe (vorgewählt), die Module deines Aggregators und die Checkouts deiner Projekte. Je Repo wählst du den Ziel-Branch (vorgewählt, worauf `origin/HEAD` zeigt, sonst develop, main oder master). Welche Repos du je Jira-Projekt anhakst, merkt sich der Browser.

«Anlegen» holt den Ziel-Branch (`git fetch origin <ziel>`, abschaltbar) und legt den Branch lokal davon an, ohne deinen Checkout umzuschalten. Gibt es ihn schon auf origin, wird er lokal übernommen und verfolgt origin; gibt es ihn lokal, bleibt er, wie er ist. Namen wie main, master, develop, `release/*` und `hotfix/*` legt tinyops nicht an. **Gepusht wird nicht:** der Push-Befehl steht danach zum Kopieren da. Nur am Rechner, nicht von gekoppelten Geräten.

## 5h. Agent-Branch übernehmen (neu in 0.41.0)

Im Detail-Panel steht am Branch eines Agenten «Übernehmen in …». Ziel ist der Feature-Branch des Tickets (der Branch des MR). Die Vorschau zeigt die Commits, den Umfang und ob Konflikte zu erwarten sind. Dann einen Weg wählen:
- **Fast-Forward**, wenn der Feature-Branch nichts Eigenes hat,
- **Rebase**: die Commits des Agenten obendrauf, gerade Geschichte,
- **Merge** mit Merge-Commit,
- **Cherry-Pick** der angehakten Commits.

tinyops holt vorher beide Branches, arbeitet in einem eigenen Worktree neben deinem Checkout und lässt den Feature-Branch nur vorrücken. Ist er bei dir ausgecheckt (und sauber), wird er dort nachgezogen. Bei Konflikten wird alles zurückgenommen, oder der Worktree öffnet sich in IntelliJ; nach dem Lösen «Abschliessen». Pushen machst du: Der Befehl steht im Ergebnis.

## 5g. Gespräch mit dem Agenten, Kreislauf, Update und Dienst (neu in 0.40.0)

**Gleiche Sitzung.** Unten im Lauf steht «Nachricht an …». Claude Code, Codex, Mistral Vibe, Goose und opencode setzen dabei ihre Sitzung fort: gleicher Ordner, gleicher Branch, der Agent weiss, was er vorher getan hat. So fragst du nach («Warum so?») oder sagst, wie es weitergeht, ohne etwas zu kopieren. Das «Gespräch» im Lauf zeigt deine Nachrichten und die Antworten des Agenten, Runde für Runde. Neue Sitzung (mit Zusammenfassung wie bis 0.39) gibt es nur, wenn es nicht anders geht: anderer Agent, eigener Befehl, Ordner weg; der Grund steht neben dem Eingabefeld.
- Claude Code bekommt beim Start `--session-id`, weiter geht es mit `--resume`. Codex nennt seine Sitzung im Log, weiter mit `codex exec resume`. Vibe mit `--resume`, Goose mit `--name … --resume` (Name mit Zufallsteil). Seit 2026.50.3 nie mehr «letzte Sitzung» (`--continue`, `resume --last`): Nennt ein Agent seine Kennung nicht, oder kann er nur so fortsetzen (opencode), startet ein neuer Lauf mit Zusammenfassung, damit sich keine fremden Gespräche vermischen.
- Gegen die echten Programme geprüft ist das noch nicht, nur gegen Nachbauten (Prüfpunkt `r40-01`).

**Vier Rollen und der Kreislauf.** Oben im Lauf stehen Planen, Entwickeln, Review und Test, je mit Agent und Stand. Aus Review oder Test schickt «↺ Zurück ans Entwickeln» den Befund (und deine Notiz) in die Sitzung des Entwicklers, mit einem Klick. Danach «Erneut prüfen lassen»: derselbe Reviewer prüft in seiner Sitzung den neuen Stand. «Umsetzen» heisst jetzt «Entwickeln», wie die Rolle.

**Git-Benutzer je Agent.** Einstellungen → Agenten: Git-Name und Git-E-Mail. Die Commits des Agenten tragen sie, egal welches Konto auf dem Agenten-Rechner läuft.

**Update aus dem Panel.** tinyops sieht alle 6 Stunden nach, ob es ein neueres Release gibt (`git ls-remote`, ändert nichts). Oben steht dann «tinyops … ist da» mit «Was ist neu?» und «Jetzt aktualisieren». Das läuft wie beim Start über `start.py` (holen, Selbsttest, bei Fehlern zurück), danach startet tinyops neu und die Seite lädt von selbst. Einstellungen → Update und Dienst zeigt den Stand und «Jetzt nachsehen».

**Als Dienst (Linux).** Einstellungen → Update und Dienst → «Als Dienst einrichten und neu starten», oder im Terminal `python3 server.py --install-service`. Das legt einen Benutzer-Dienst an (`~/.config/systemd/user/tinyops.service`, kein sudo). tinyops startet dann bei der Anmeldung und nach einem Absturz von selbst. Log: `journalctl --user -u tinyops -f`. Ohne Anmeldung (z. B. nach einem Neustart) erst nach einmal `loginctl enable-linger $USER`. Entfernen: `--remove-service` oder der Knopf.

## 5f. Weiterführen, Rollen, App aufs Handy (neu in 0.36.0)

**Lauf weiterführen.** Unten im Lauf steht «Weiterführen»: Du schreibst, wie es weitergehen soll, und derselbe Agent arbeitet auf dem Branch des Laufs weiter. Offene Kriterien und fehlgeschlagene Belege gehen von selbst mit.

**Entscheidungen.** Ein Agent fragt mit `tinyops-ask -d "Frage" "Option A" "Option B"` und wartet auf dich. Was er im Bericht unter `## Offene Entscheidungen` auflistet, erscheint im Lauf mit Antwortfeldern. Deine Antworten stehen später im Review und in der MR-Beschreibung.

**Agenten** (Einstellungen → Agenten):
- *Rollen:* `coordinate=/coordinator, plan=/planner, develop=/developer, review=/reviewer, test=/tester`. Der Befehl steht am Anfang des Prompts, passend für eigene Slash-Befehle auf dem Agenten-Rechner. Ohne Rollen ist der Agent für alle Phasen da.
- *Kontingent:* welches Abo der Agent verbraucht. Die Auswahl beim Zuweisen zeigt den freien Anteil.
- *pusht seinen Branch:* Der Agent pusht am Ende nur seinen Lauf-Branch. tinyops selbst pusht nie.
- In der Seitenleiste lassen sich Agenten auf eine Aufgabe ziehen.

**Helpdesk → Jira.** Bei einem Helpdesk-Ticket «Jira-Ticket daraus anlegen». Du prüfst den Entwurf (Link, Problem, Kriterien) und bestätigst. Das Helpdesk-Ticket bleibt unverändert.

**App und Handy** (Einstellungen → App und Handy):
1. «Als App installieren» legt tinyops als eigenes Fenster an.
2. Fürs Handy den Rechner erreichbar machen, ohne tinyops ins Netz zu stellen, z. B. mit `tailscale serve --bg 8765`. tinyops bleibt auf 127.0.0.1.
3. Die Adresse (z. B. `https://mein-rechner.tailnet.ts.net`) eintragen und speichern; tinyops lässt diesen Namen dann zu.
4. «Code erzeugen». Mit der Handy-Kamera den QR-Code daneben scannen: Die Kopplungsseite öffnet sich mit eingesetztem Code. Ohne Kamera: auf dem Handy `<Adresse>/pair` öffnen und den Code eintippen (gilt 5 Minuten, einmal).

**Eigene App** (React-PWA aus dem eigenen Repo, Entscheide E9–E11): Ihre Adresse unter «Adressen der eigenen App» eintragen. Sie koppelt sich mit demselben Code über `POST /api/pair/claim` mit `{"code": "…", "name": "…", "mode": "token"}`, bekommt `token` zurück und schickt es danach als `Authorization: Bearer <token>` (dazu `X-Requested-With: tinyops`). CORS gilt nur für die eingetragenen Adressen.

Von aussen sieht tinyops nur gekoppelte Geräte. Ein gekoppeltes Gerät ändert keine Einstellungen und koppelt keine weiteren; unter «App und Handy» entfernst du es jederzeit. Gespeichert wird nur ein Hash seines Tokens. Auf dem Handy wird nur die leere Seite für den Start zwischengespeichert, nie Daten.

## 5e. Weniger Begriffe, Worktrees, Verbindung (neu in 0.35.0)

**Zwei Begriffe statt fünf** (Entscheid E4):
- **Fokus** ist das, woran du gerade bist, mit Sitzung. Die Leiste unter der Kopfzeile und das Vollbild gehören zur Sitzung.
- **Bereiche** verteilen deine Woche (Einstellungen → Fokus). Klick auf einen Bereich in der Seitenleiste startet eine Sitzung dafür.

**Spielstand** (Entscheid E3): Punkte und Serie stehen nur noch auf einer Karte im Fokus, ohne Level-Balken. Ein- und abschalten unter Einstellungen → Fokus → «Spielstand im Fokus zeigen». Dann gibt es auch keine XP-Meldungen.

**Worktrees in Workspaces.** Agenten und tinyops legen Worktrees an. Workspaces zählt sie oben, die Zahl filtert auf Repos mit Worktrees. Ein Worktree lässt sich entfernen, wenn er sauber ist und sein Commit noch auf einem Branch oder Remote liegt. Sonst fehlt der Knopf, damit keine Arbeit verloren geht.

**Kleinigkeiten aus dem Nutzungsbericht:**
- Ist tinyops kurz weg (Neustart, Update, Rechner schlief), steht oben ein Hinweis, und das Panel verbindet sich selbst wieder.
- Prüfen: Klick auf den Text eines Punkts öffnet eine Notiz, Klick auf einen Befehl kopiert ihn.
- Ein fehlgeschlagenes «Fetch» sagt kurz, was zu tun ist (Schlüssel, Netz, Rechte).
- Nimmst du ein tiny-Ticket aus seiner letzten Kategorie, fragt tinyops, ob es zurück in den Ideenpool soll.

## 5d. Einfach reviewen und ausprobieren (neu in 0.32.0)

**Kurz vorab.** Jeder fertige Lauf beginnt mit einer kurzen Übersicht: was jetzt anders ist, jede Datei mit Umfang und Begründung, wo du anfangen sollst, Kriterien und Belege. Begründungen stehen im Bericht, nicht als Kommentar im Code. Fehlt eine, steht dort «Keine Begründung». Kommen fünf oder mehr neue Kommentarzeilen dazu, erscheint ein Hinweis.

**Für andere.** «Als MR-Beschreibung kopieren» gibt eine fertige Beschreibung für GitLab: worum es geht, was und warum, wie testen. Pushen und MR erstellen machst du.

**Ausprobieren.**
- «In IntelliJ öffnen» holt den Branch des Agenten in einen eigenen Worktree neben deinem Checkout (`../.tinyops-wt/<repo>-run<nr>`). Dafür braucht es unter Einstellungen → IntelliJ und Review-Umgebung den Pfad zu deinem Checkout.
- «Befehle kopieren» gibt dir die git-Befehle zum Selbermachen.
- **Review-Umgebung:** Je Projekt Start- und Stopp-Befehl eintragen. Vorlagen gibt es für Docker Compose und Kubernetes. Platzhalter `{name}` (review-ticket-lauf), `{port}` (20000 + Lauf), `{path}`, `{branch}`, `{sha}`, `{ticket}`. Die Befehle laufen nur auf deinen Klick, auf diesem Rechner, im Worktree des Laufs.

**Piktogramme.** Repo und Branch haben je ein eigenes Bild, aus dem Namen errechnet. Die Form der Commits im Branch-Bild zeigt die Art: Kreis für feature, Raute für fix, Quadrat für agent.

## 5c. Agenten-Zyklus, Leitplanken, Testsitzung (neu in 0.31.0)

**Zyklus.** Ein Ticket durchläuft mit Agenten vier Phasen, jede mit deiner Freigabe:

1. **Planen.** Im Agenten-Panel (seit 0.39 rechts neben der Liste) «Phase: Planen» wählen. Der Agent ändert nichts und liefert einen Plan. Du liest ihn und gibst frei oder gibst zurück.
2. **Entwickeln** (bis 0.39 «Umsetzen»). Nach der Freigabe «Entwickeln vorbereiten …». Der Plan steht im Auftrag. Kleine Aufgaben kannst du ohne Plan direkt umsetzen lassen.
3. **Review.** Ein zweiter Agent, gern ein lokales Modell, liest das Ergebnis und meldet je Kriterium sein Urteil.
4. **Test.** Tests laufen lassen und ergänzen, Schritte für deinen Test von Hand beschreiben (`tinyops-manual`).

Im Lauf hakst du die **Prüfpunkte** ab. Erst dann geht «Freigeben». «Zurück ans Entwickeln» mit einem Satz geht seit 0.40 direkt in die Sitzung des Entwicklers.

**Leitplanken** (Einstellungen → Coding-Agenten): höchstens Dateien und Zeilen je Lauf, dazu eine Team-Regel. Sie stehen in jedem Prompt. Geht ein Ergebnis darüber, zeigt der Lauf einen Hinweis.

**Prompt ansehen.** «Ansehen» zeigt den Prompt gerendert, «Bearbeiten» als Text, «Kopieren» legt ihn in die Zwischenablage. So lässt er sich auch von Hand in ein anderes Werkzeug geben.

**Testsitzung.** Prüfen → «Als Nächstes testen» zeigt fünf Punkte, das aktuelle Release zuerst. Ältere Releases ruhen, bis du sie holst.

## 5b. Tasks statt einzelner Tickets, Wünsche an tinyops (neu in 0.30.0)

**Tasks.** Jira-Tickets in Arbeit, die zusammengehören, erscheinen als ein Task. Bug mit Begleitticket: der Bug ist der Task. Story mit Unteraufgaben: die Story. Erkannt wird über Issue-Links (Einstellungen → Jira → «Link-Typen, die Tickets zu einem Task gruppieren», leer = alle) und Eltern-Tickets; «Gruppieren …» am Task setzt es von Hand. Bugs bleiben immer sichtbar; ob sie zum Limit zählen, bestimmen die «Vorgangstypen, die beim Limit zählen».

**Wunsch an tinyops.** Taste i, Text schreiben, Haken «Wunsch an tinyops» (oder im Ideenfeld mit `tinyops:` beginnen). Der Wunsch steht wörtlich im Nutzungsbericht unter Prüfen → UI-Nutzung, mit Ansicht, Version und den Klicks davor. Bericht kopieren und mir geben.

## 5a. BCS buchen über die Middleware (neu in 0.29.0)

Einstellungen → Zeiterfassung → BCS-Middleware: «In BCS buchen» einschalten, Adresse (Standard `http://127.0.0.1:3210`) und, falls die Middleware ein `BCS_API_TOKEN` verlangt, dieses als Token eintragen.

```json
"time": {"enabled": true, "bcs": {"enabled": true, "url": "http://127.0.0.1:3210", "apprentices": true}}
```

**Middleware auf einem anderen Rechner** (0.35.1), z. B. tinyops in WSL oder einer VM und die Middleware auf dem Windows-Host. Am einfachsten bleibt es bei `127.0.0.1`:
- WSL: `networkingMode=mirrored` unter `[wsl2]` in `%UserProfile%\.wslconfig`, danach `wsl --shutdown`.
- Sonst ein SSH-Tunnel: `ssh -N -L 3210:127.0.0.1:3210 du@windows-host`.
- Direkt geht es mit dem Haken «Middleware im eigenen Netz» (`"allow_lan": true`), nur für private Adressen. Die Middleware muss dann Anfragen aus dem Netz annehmen, sonst antwortet sie mit 403.

In der Zeit-Ansicht: Entwürfe bestätigen → je Entwurf «BCS-Aufgabe wählen» (einmal je Projekt reicht) → «In BCS prüfen» → «In BCS buchen». Nur was die Middleware als `committed` meldet, gilt als gebucht. Bricht die Verbindung ab, sind die Entwürfe «unklar», bis du «Mit BCS abgleichen» wählst; tinyops wiederholt nie von selbst.

«Texte vorschlagen» lässt das eingestellte Sprachmodell kurze Buchungstexte formulieren; du übernimmst sie einzeln.

## 4z. Microsoft 365, Review-XP, Agenten mitlesen (neu in 0.28.0)

**Microsoft 365.** Einmalig braucht es eine App-Registrierung in Entra ID (macht meist die IT):

1. Neue Registrierung, nur Konten dieses Verzeichnisses.
2. Plattform «Mobile- und Desktopanwendungen», Umleitungs-URI `http://localhost`.
3. «Öffentliche Clientflows zulassen» auf Ja (für die Anmeldung mit Code). Kein Client-Secret.
4. Delegierte Graph-Rechte: `User.Read`, `Mail.Read`, `Calendars.Read` (oder `Calendars.ReadWrite` zum Eintragen der Fokuszeit), `Chat.Read`, `offline_access`.

```json
"m365": {"enabled": true, "tenant": "<Verzeichnis-ID>", "client_id": "<Anwendungs-ID>", "mail": true, "calendar": true, "teams": true, "calendar_write": false}
```

Dann Einstellungen → Microsoft 365 → «Anmelden». Im Fokus erscheinen «Heute» (Termine) und «Wartet auf dich» (Mail, Teams). Vergangene Termine übernimmst du mit «als Zeit» in die Zeiterfassung. Mit `calendar_write` kannst du beim Start einer Fokus-Sitzung einen Termin «Fokus: …» eintragen lassen.

**Review-XP.** Eine Freigabe von dir auf einem MR in deiner Review-Liste gibt einmal 20 XP.

**Agenten mitlesen.** Claude Code und Mistral Vibe laufen mit Streaming-Ausgabe; der Lauf-Dialog zeigt Schritt für Schritt, was sie tun. Vibe braucht `--auto-approve` in den zusätzlichen Argumenten, sonst lehnt es Werkzeugaufrufe ab.

## 4y. Projekte beim Agenten, Goose mit eigenem Modell, Geheimnis-Scan, Hilfe (neu in 0.27.0)

**Projekte beim Agenten.** Ein Projekt liegt unter `<Arbeitsordner des Agenten>/<Projektname>` (oder dem «Agenten-Ordner» des Projekts). Der Zuweisen-Dialog zeigt, ob es da ist. Fehlt es, klont «Jetzt klonen» es dort, mit den Git-Zugangsdaten des Zielrechners:

    ssh -T git@gitlab.firma.ch        # auf dem Zielrechner: klappt das, klappt auch der Klon über SSH

tinyops gibt kein Token weiter, überschreibt nichts und schreibt Start und Ergebnis ins Protokoll.

**Goose und mehrere Modelle über einen Proxy.** Je Modell ein Agent:

```json
{"id": "qwen", "name": "Qwen lokal", "kind": "goose", "connection": "dev-vm", "workspace_root": "/home/benutzer/work",
 "model": "qwen-lokal", "provider": "", "cloud": false, "clone_via": "ssh"}
```

- `provider` leer: Goose nimmt seine eigene Konfiguration (`goose configure`), tinyops setzt nur `GOOSE_MODEL`. Mit Wert (z. B. `ollama`, `openai`, `litellm`) setzt tinyops auch `GOOSE_PROVIDER`.
- `cloud: false` nur für Modelle, die im eigenen Netz rechnen. Nur diese Agenten dürfen an `restricted`-Projekte. Über einen gemeinsamen Proxy sieht tinyops den Unterschied nicht: Du sagst es je Agent.

**Geheimnis-Scan.** Workspaces prüft ungepushte Commits und offene Änderungen, der Lauf-Dialog das Ergebnis eines Agenten. Testdaten nimmst du mit dem Kommentar `tinyops:allow-secret` in derselben Zeile aus.

**Vorprüfen lassen.** Im beendeten Lauf einen zweiten Agenten wählen: Er liest das Ergebnis, ändert nichts und meldet je Akzeptanzkriterium sein eigenes Urteil.

**Fokus.** Die Leiste oben gibt es nur während einer Fokus-Sitzung. Die Sitzung endet von selbst zehn Minuten nach der Zeitbox, wenn du nicht «+15 min» wählst.

**Hilfe.** Jeder Abschnitt der Einstellungen hat eine aufklappbare Anleitung, bei den Agenten auch SSH Schritt für Schritt.

## 4x. Agenten: Auftrag aus dem Ticket, Ergebnis je Kriterium (neu in 0.26.0)

Beim Zuweisen eines Agenten baut tinyops den Auftrag aus dem Ticket: Beschreibung, nummerierte Akzeptanzkriterien (AK1, AK2 …) und auf Wunsch die letzten Kommentare.

- Kriterien erkennt tinyops unter der Überschrift «Akzeptanzkriterien», «Abnahmekriterien», «Acceptance Criteria» oder «Definition of Done». Bei lokalen Aufgaben sind es die offenen Teilschritte.
- Im Dialog entscheidest du per Haken, was mitgeht. Geheimnisse im Tickettext werden geschwärzt; Helpdesk-Text geht an Cloud-Agenten erst nach deinem Haken.
- Der Agent meldet jedes Kriterium zurück:

      tinyops-ak 1 erfüllt "RetryTest grün"
      tinyops-ak 2 offen "Limit fehlt noch"
      tinyops-ak 3 unklar "Backoff fix oder exponentiell?"

- Im Lauf siehst du Stand und Beleg je Kriterium, die Commits und Dateien des Laufs, Belege und Bericht.
- «Nachbessern …» startet einen neuen Lauf mit den offenen Punkten auf dem Branch des ersten. «Als Ticket-Kommentar kopieren» legt das Ergebnis in die Zwischenablage.

Damit Cloud-CLIs im Lauf Dateien ändern dürfen, brauchen sie ein zusätzliches Argument unter Einstellungen → Agenten: Claude Code `--permission-mode acceptEdits`, Codex `--full-auto`. tinyops weist im Dialog darauf hin, wenn es fehlt.

## 4w. Workspaces: lokale Repos und ungepushte Arbeit (neu in 0.25.0)

Der Tab «Workspaces» zeigt je lokalem Repo, was nur auf deinem Rechner liegt: Commits ohne Remote, Branches ohne Upstream, offene Dateien, Stashes und die Worktrees der Agenten.

```json
"workspaces": {"enabled": true, "roots": ["~/work"], "depth": 3, "stale_days": 2, "scan_minutes": 5}
```

- `roots` sind Ordner, deren Unterordner Projekte sind (`~/work/dlp-core`, `~/work/kunden/sync-tool`). Die Arbeitsordner lokaler Agenten und die Ordner über `repo_path` kommen von selbst dazu.
- Gefunden werden auch Repos, die tinyops nicht kennt (GitLab, GitHub, andere Hosts, ohne Remote), und Projektordner ohne Git.
- «Agent zuweisen» in der Repo-Zeile legt eine lokale Aufgabe an und öffnet den Auftragsdialog. Das geht nur für eingerichtete Projekte.
- tinyops liest nur. «Abholen» ist ein `git fetch --prune`; gepusht wird nie, den Befehl kopierst du.

## 4ü. Helpdesk lesen, Beobachten und Fokus-Leiste (neu in 0.24.0)

- **Ticket im Panel:** «Ticket ansehen» zeigt Beschreibung und die letzten Kommentare in tinyops. Geschrieben wird weiterhin nur im Helpdesk.
- **Ich beobachte:** Tickets, bei denen du Watcher bist. Fett heisst: geändert seit deinem letzten Blick.

  ```json
  "helpdesk": {"watch_jql": "watcher = currentUser() AND (assignee is EMPTY OR assignee != currentUser()) AND resolution = Unresolved ORDER BY updated DESC"}
  ```
- **Leiste unter der Kopfzeile** (bis 0.34 «Fokus-Leiste»): Der Balken zeigt in jeder Ansicht die laufende Sitzung, die laufende Zeit oder den Block, der jetzt dran wäre.

## 4ö. Helpdesk, Fokusbereiche und Fokus-Modus (neu in 0.23.0)

**Helpdesk-Jira** (Einstellungen → Helpdesk) bindet eine zweite Jira-Instanz nur lesend ein.
- Dir zugewiesene Tickets stehen im Fokus, nach Priorität und SLA sortiert.
- Eine Queue-JQL meldet neue Tickets, bis du «Alle gesehen» drückst.
- Angeheftet läuft die Zeit auf das Helpdesk-Ticket.
- Für Jira 8.5: Anmeldeart «basic» mit Benutzername und Passwort (Secret `helpdesk_password`). Ab Jira 8.14 geht auch ein Token (`helpdesk_token`).

```json
"helpdesk": {"enabled": true, "name": "Servicedesk", "url": "https://helpdesk.firma.example", "auth": "basic", "username": "abucher",
             "assigned_jql": "assignee = currentUser() AND resolution = Unresolved ORDER BY priority DESC, updated ASC",
             "queue_jql": "project = SD AND assignee is EMPTY AND resolution = Unresolved ORDER BY created DESC", "sla_hours": 24, "area": "hd"}
```

**Fokusbereiche** (Einstellungen → Fokus) verteilen deine Woche. Standard ist Berufsbildung mit 30 %.
- Die Seitenleiste zeigt je Bereich Ist, Ziel und «Soll bis jetzt», dazu den Rückstand in Stunden.
- Feste Blöcke (`Di 13:30-17:00, Do 08:00-10:00`) erscheinen zur Blockzeit als Band über dem Fokus.
- Zeit ohne Vorhaben (z. B. «Betreuung Lernende») bucht auf das Buchungsziel des Bereichs, sonst auf seinen Namen.

**Fokus-Sitzung:** Aufgabe oder Bereich wählen, Tätigkeit, 25/50/90 Minuten. «Vollbild» (bis 0.34 «Fokus-Modus») blendet alles andere aus.
- Was dir dazwischen einfällt, parkst du mit einem Satz in der Ideenbox.
- «Klein machen» lässt die Sitzung als Uhr in der Kopfzeile weiterlaufen.
- Braucht die Zeiterfassung (Einstellungen → Zeit).

**Releases:** Nach `git push origin main` setzt GitHub Actions den Tag aus `VERSION` selbst und baut das Release (Workflow «Auto-Tag»).

## 4ä. KI-Tempo und UI-Nutzung (neu in 0.22.0)

**Zeitmarke im KI-Kontingent:** Der Strich im Balken zeigt, wie viel Zeit im Fenster noch übrig ist, die Füllung, wie viel Kontingent frei ist. Füllung rechts vom Strich heisst Vorsprung (der Rest verfällt beim Reset, also ruhig mehr nutzen), links davon heisst zu schnell. 20 % nach 15 Minuten ist etwas anderes als 20 % in der letzten halben Stunde; die Tempo-Zeile darunter rechnet das aus.

**UI-Nutzung:** tinyops erfasst lokal, wie du die Oberfläche benutzt, und wertet es unter **Prüfen → UI-Nutzung** aus: Ansichten, Aktionen mit Zögern, tote Klicks, Wutklicks, Tasten, Dialoge ohne Aktion und eine Maus-Verteilung.
- Nie erfasst werden Feldinhalte und Titel.
- «Bericht kopieren» ergibt Markdown für die nächste UI-Runde.
- Ausschalten: Einstellungen → Weiteres.

## 4z. Launcher zum Herunterladen (neu in 0.21.1)

Unter **Releases** auf https://github.com/AdBuch/tinyops liegt für jedes System ein Launcher:
- `tinyops-launcher-windows-x64.exe`
- `tinyops-launcher-macos-arm64`
- `tinyops-launcher-linux-x64`
- `tinyops-launcher.pyz`: läuft überall mit `python3 tinyops-launcher.pyz`

Herunterladen und starten (macOS/Linux vorher `chmod +x`). Bricht der Start mit einem Fehler zu `ssl` oder `OPENSSL` ab (Launcher vor 0.37.1), startest du direkt mit `python3 ~/.local/share/tinyops/app/start.py` oder nimmst `tinyops-launcher.pyz`. Beim ersten Mal lädt er tinyops in einen eigenen Ordner, danach hält `start.py` es aktuell. Der Browser geht auf, sobald tinyops läuft. Voraussetzung: git und Python 3.10+.

    tinyops-launcher                 # laden bzw. aktualisieren, starten, Browser
    tinyops-launcher --demo          # mit Demo-Daten
    tinyops-launcher --where         # Ordner, Repo, Version
    tinyops-launcher --dir ~/tools/tinyops --repo https://github.com/AdBuch/tinyops.git

## 4y. Starter mit Update (neu in 0.21.0)

`python3 start.py` (Windows: `start.cmd`) holt vor dem Start die neueste Version aus dem Repo, prüft sie und startet tinyops. Woher er holt, bestimmt die Git-Remote `origin` (GitHub oder euer GitLab); eine andere Remote setzt du mit `git config tinyops.remote <name>`.

    python3 start.py              # neuestes Release holen, Selbsttest, starten
    python3 start.py --demo       # Optionen für server.py einfach anhängen
    python3 start.py --check      # nur nachsehen, ob es etwas Neues gibt
    python3 start.py --no-update  # ohne Netz starten

- **Releases:** Der Starter wechselt auf das neueste Tag `vX.Y.Z` (detached).
- **Selbsttest:** Danach läuft `server.py --selftest`. Schlägt er fehl, geht es zurück auf die alte Version, und der Grund steht in der Konsole und im Panel.
- **Was neu ist:** Die Konsole zeigt die CHANGELOG-Abschnitte. Das Panel zeigt einmal «Aktualisiert auf …» mit der Zahl der neuen Prüfpunkte und «Jetzt prüfen».
- **Gefahrlos:** Bei geänderten Dateien im Checkout, auf einem Branch oder ohne Netz startet tinyops unverändert, mit Hinweis. Einstellungen, Zugangsdaten und Datenbank liegen ausserhalb des Repos und bleiben, wie sie sind.
- `--channel main` folgt dem Branch `main` (nur vorspulen). `--verify` übernimmt nur signierte Tags.

**Einmalig umstellen** (bisher aus einem Bundle geklont):

    git remote set-url origin <URL des Repos>     # z. B. git@github.com:AdBuch/tinyops.git oder eure GitLab-URL
    git fetch --tags && git checkout --detach v0.21.0
    python3 start.py

## 12. Kubernetes und IntelliJ (neu in 2.6)

Ausführliche Testliste: `MANUAL-TESTS.md`.

**In IntelliJ starten:** Der Ordner `.run/` bringt fertige Run-Konfigurationen mit (Python-Plugin und Interpreter nötig):
*tinyops - Demo*, *Echt (dev-Config)*, *Preflight*, *Tests*. Config, Datenbank und Logs liegen dabei in `.dev/` im Projekt
(`TINYOPS_HOME`), getrennt von deiner echten Config.

**Preflight:** `python3 server.py --preflight` prüft Config, beschreibbare Ordner, Secrets, GitLab, Jira, Sprachmodell und macht einen
echten Probe-Durchlauf (nur lesend). Exit-Code 1 bei Problemen, jeder Fehler mit Hinweis. Im Cluster: `python deploy/k8s.py preflight`.

**Nach Kubernetes:** Einmal `deploy/deploy.example.json` → `deploy/deploy.local.json` (Registry, Namespace, Kontext) und
`deploy/k8s/config.seed.json` anpassen. Dann:

    python deploy/k8s.py secret      # GitLab-/Jira-Token verdeckt abfragen, Zugriffstoken erzeugen
    python deploy/k8s.py release     # Tests, Image bauen (docker oder podman), pushen, ausrollen
    python deploy/k8s.py forward --open

Weitere Befehle: `logs`, `status`, `token`, `preflight`, `deploy`, `build`, `push`, `reseed --yes` (Config auf die Vorlage zurück),
`undeploy` (Daten bleiben), `purge --yes` (alles weg). `--dry-run` zeigt nur die Befehle.

Aufbau: ein Pod, ein Volume `/data` (Config, SQLite, Logs), Secret für die Zugangsdaten (als Umgebungsvariablen
`TINYOPS_ACCESS_TOKEN`, `TINYOPS_GITLAB_TOKEN`, `TINYOPS_JIRA_TOKEN`, `TINYOPS_LLM_KEY`), nur ein ClusterIP-Service ohne Ingress. Der Pod läuft
unprivilegiert (uid 10001, Root-Dateisystem schreibgeschützt, keine Capabilities). `/healthz` ist für die Probes ohne Token
erreichbar und verrät nur die Version. `TINYOPS_BIND`, `TINYOPS_PORT`, `TINYOPS_ALLOWED_HOSTS` überschreiben die Werte der config.json.
Ohne Zugriffstoken startet das Panel bei `bind 0.0.0.0` nicht.

Grenzen: Ein Pod, keine Hochverfügbarkeit (SQLite auf einem Volume). Optional liegen `networkpolicy.optional.yaml` (Egress nur zu GitLab,
Jira, Modell) und `ingress.optional.yaml` bei; beide sind nicht aktiv und müssen vorher angepasst werden. Das Secret liegt im Cluster
im etcd, schützt es dort wie jedes andere. Docker-Image, Manifeste und die IntelliJ-Konfigurationen sind nicht gegen einen echten
Cluster oder eine echte IDE getestet; getestet ist die Befehlsfolge mit Ersatzprogrammen, der Preflight und `/healthz`.

## 5. Offene Branches von dir und deinem Agenten (`branch_filter`)

Neben den MRs zeigt das Panel Branches ohne MR, die mindestens einen Commit von dir oder deinem Agenten tragen.
Pro Branch werden alle Commits verglichen, die er dem Default-Branch voraus hat (nicht nur der letzte). Geschützte,
gemergte und Default-Branches fehlen. Konfigurierbar in `branch_filter`:

| Schlüssel | Bedeutung |
| --- | --- |
| `emails`, `names` | Deine Identitäten (zusätzlich zu `my_emails` und deinem GitLab-Konto). Ohne Beachtung der Groß-/Kleinschreibung |
| `agent_emails`, `agent_names` | Läuft dein Agent unter eigenem Konto, trage es hier ein. Solche Branches zählen immer und tragen das Badge «Agent» |
| `agent_message_patterns` | Textstellen in der Commit-Nachricht (Standard `Co-Authored-By: Claude`, `Claude-Session`). Sie **beschriften** nur: Ein Branch mit solchem Text, aber ohne Commit von dir oder dem Agenten-Konto, taucht nicht auf (sonst erschienen fremde Branches) |
| `max_branches`, `max_age_days` | Höchstens so viele Branches pro Projekt (neueste zuerst, Standard 40) und nicht älter als 90 Tage (0 = kein Limit) |

Kosten: ein API-Aufruf pro Branch, pro Commit-Stand nur einmal (Zwischenspeicher im Speicher). Der erste Start mit
vielen Branches ist langsamer. Schlägt ein Vergleich fehl, zählt ersatzweise nur der letzte Commit.
Branches, die ein Agent unter **deinem** Git-Namen committet, erkennst du nur am Muster in der Nachricht. Prüfe in einem
echten Agent-Commit, was dort steht, und passe `agent_message_patterns` an.

## 6. Mir zugeteilte MRs und Helpdesk

- **Mir zugeteilt:** MRs mit dir als Assignee, die nicht von dir sind und nicht in «Wartet auf mich» stehen.
- **Helpdesk (standardmäßig aus):** Erscheint nur, wenn `jira.helpdesk.jql` gesetzt ist, und nur für dieselbe Jira-Instanz. Eine Zahl in der Kopfzeile aus `jira.helpdesk.jql`: offene Anfragen, älteste in Stunden, wie viele
  älter als `sla_hours` sind. Das ist das Alter, **kein echter SLA** aus Jira Service Management. Kein Popup, keine
  Liste, die Zahl wird höchstens alle `cache_minutes` (30) aktualisiert. Ein Klick öffnet die Liste in Jira.
  Läuft euer Helpdesk nicht in Jira, bleibt das Feld leer.

## 7. Zugriff

| Wo es läuft | Wie du draufkommst |
| --- | --- |
| Auf deinem Laptop (empfohlen) | `http://localhost:8765` |
| Auf der Office-VM | Vom Laptop: `ssh -L 8765:localhost:8765 user@vm`, dann `http://localhost:8765`. Nichts im Netz offen |
| Im Büronetz direkt | `bind` auf die VM-IP, `allowed_hosts` auf den Hostnamen, `--set-secret access_token`. Ohne Token startet das Panel nicht. Einmal `http://vm:8765/?token=...` öffnen |

## 8. Review-Umgebung pro MR oder Agenten-Lauf

Seit 0.34 ersetzt die Review-Umgebung die frühere Testumgebung per Helm (Entscheid E2). Einrichten unter Einstellungen → IntelliJ und Review-Umgebung, je Projekt:

- **Docker Compose:** tinyops schlägt die Compose-Datei aus deinem Checkout vor. Ohne Compose-Datei, aber mit Dockerfile baut es die Anwendung selbst.
  - **Umsysteme** (PostgreSQL, MariaDB, Redis, ActiveMQ Artemis, RabbitMQ, Mailpit) und andere Repos aus Workspaces mit Dockerfile wählst du per Haken. Daraus schreibt tinyops eine Compose-Datei in seinen Datenordner, nie ins Repo, und gibt sie mit `-f` dazu.
- **Kubernetes** oder **eigene Befehle:** mit Platzhaltern `{name}`, `{port}`, `{path}`, `{branch}`, `{sha}`, `{ticket}`, `{compose_files}`.

Am MR («Ausprobieren …» im Fokus-Detail und in den Listen) und im Agenten-Lauf: starten, stoppen, öffnen, oder alles als Befehle kopieren. tinyops führt nur aus, was in den Einstellungen steht, und nur auf deinen Klick, auf diesem Rechner.

## 9. Prompts, Agenten, Ideenbox

Am MR gibt es unter «Ausprobieren …» drei Prompts zum Kopieren: Review-Brief, Smoke-Test und Repro-Test. Platzhalter: `{project} {branch} {mr_iid} {mr_url} {title} {sha8} {ticket} {review_name} {review_url}`.
Den gefüllten Text gibst du in Claude Code, Mistral Vibe, Goose oder ein Chatfenster. Für DLP-Projekte ist das der richtige Weg: Du entscheidest pro Aufruf, wer den Text sieht. Agenten startest du über die Agenten-Läufe (Abschnitt Agenten).

Die Ideenbox fasst höchstens 25 Ideen, unbehandelte verfallen nach 30 Tagen. Sie startet nie etwas.

## 10. Dateien

    server.py            Ort der Config, Kern von App (Clients, Speicher, Audit), Start
    config.py            Standardwerte, Config laden, Umgebungsvariablen
    area_sync.py         Bereich Übersicht und Sync (GitLab, Jira, GitHub, Sonar, Helpdesk)
    area_tickets.py      Bereich Tickets, Board und Ideen
    area_agents.py       Bereich Agenten-Anbindung, Review-Punkte, Prompts
    area_time.py         Bereich Zeit und BCS
    area_focus.py        Bereich Fokus (Schritte, Sitzung, Arbeitsfläche)
    area_qa.py           Bereich Prüfen und Nutzungsbericht
    timeline.py          Timeline «Heute» fürs Dashboard: Läufe, deine Zeit, Schätzung, als Nächstes (0.48)
    events.py            Live-Aktualisierung: Meldungen an /api/events (0.48)
    prompt_log.py        je Lauf Vorlage, Fassung und vorgeschlagener Prompt (0.48)
    pipeline.py          Roadmap mit deiner Reihenfolge, Wochenbericht, Hochladen ins private Repo (2026.49.4)
    area_pipeline.py     Bereich Roadmap und Wochenbericht (2026.49.4)
    tools/release.py     Release-Prüfung und nächste Versionsnummer (2026.49.4)
    universe.py          Universen: Aggregator lesen, Ports vergeben, POM, .idea, Run-Configs, Compose umschreiben (0.49)
    area_universe.py     Bereich Universen: Varianten, anlegen, Umsysteme hoch und runter, entfernen (0.49), nachziehen (2026.51.11)
    unifollow.py         Regeln: welches Universum nach einem Entwickeln-Lauf nachzieht (2026.51.11)
    ux.py                Nutzung der Oberfläche: Ereignisse, Auswertung, Bericht mit Agenten-Läufen und Funktionen (0.47)
    area_workspaces.py   Bereich Workspaces, mit «Worktrees aufräumen» (0.46)
    wtclean.py           Worktrees von tinyops finden und sicher entfernen, lokal und über SSH (Skripte und Regeln)
    area_m365.py         Bereich Microsoft 365
    area_ide.py          Bereich IntelliJ und Review-Umgebung
    area_test.py         Bereich Testen von Hand: Prüfliste je Ticket, Jetzt testen, Fehler zurück, Abnahme
    area_review.py       Bereich Review mit Agent: Review starten, Befunde, Entwürfe in GitLab
    area_newbranch.py    Bereich Branch aus dem Ticket: Name nach Muster, Repos, lokal anlegen, nie pushen
    gitlab_review.py     Review-Entwürfe in GitLab: feste Liste erlaubter Pfade, Diff-Positionen, nie abschicken
    review_findings.py   Review-Befunde aus dem Bericht eines Agenten lesen (ohne tinyops-finding) und bearbeitete Listen prüfen
    voicekit.py          eingebautes Whisper: whisper.cpp bauen, Modell mit Prüfsumme laden, Server starten und beenden
    voice.py             Spracherkennung über einen lokalen Server (whisper.cpp, OpenAI-kompatibel), Einstellungen und Test
    area_voice.py        Bereich Sprache: diktieren, Sprachbefehle verstehen und nach Bestätigung ausführen
    apicalls.py          jeder Aufruf nach aussen: Liste mit Zweck und Zugang, Zähler für die Einstellungen
    routes.py            HTTP: Zugang (Host, Token, Geräte), Routentabelle, Antworten
    common.py            gemeinsame Bausteine: Fehlerarten, Zeit, Jira-Keys, Secrets auflösen
    httpclient.py        HTTP-Client für GitLab, Jira und Co. (ohne Weiterleitungen)
    gitlab_client.py     GitLab lesen: MRs, Branches, Pipelines, Freigaben
    jira_client.py       Jira lesen, Tickets nur mit Freigabe anlegen
    ideas.py             Ideen (SQLite in data/) und ähnliche finden
    dbschema.py          Datenbank: alle Tabellen an einer Stelle, nummerierte Migrationen, Version in user_version
    demo.py              Demo-Daten für --demo und die Tests
    settings.py          Einstellungsseite: anzeigen, prüfen, speichern
    settings_schema.py   Zahlenfelder der Einstellungen: Grenzen, Standard, Hilfe (auch für die Oberfläche)
    conntest.py          Verbindungstests: GitLab, GitHub, Sonar, lokales Modell, Sprache, Agenten
    conntest_jira.py     Verbindungstests: Jira und Helpdesk
    listen.py            Auf welchen Adressen tinyops lauscht (dieser Rechner, VPN), auch wenn das VPN erst später kommt
    mrdiff.py            Diff eines MR oder PR zum Ansehen, ohne geklontes Repository
    reviewteam.py        Mehrere Reviewer am selben Stand: Runde, gleiche Stellen, gemeinsamer Auftrag zurück
    buildplan.py         Bauplan: Maven, Docker, Harbor und Kubernetes oder Compose; prüft die Antwort des Analyse-Agenten
    testspot.py          Testen auf dem Agenten-Rechner: Kubernetes je Rechner, Befehle je Projekt, Skript je Lauf
    handover.py          Übergabe zwischen Agenten: Rechte, Arbeitsbaum, verlangter Stand
    outside.py           Review eines Projekts, das nicht eingerichtet ist (restricted, Haken je Review)
    mrgroup.py           Dateien eines MR nach Art, Testfälle in Worten
    review_level.py      Review-Art nach dem Autor, Einstufung und Bewertung der Vorprüfung
    net.py               Netzwerk: TLS, Fehlerarten, keine Weiterleitungen
    tlog.py              Logging (Rotation, Schwärzung)
    secretstore.py       Secret-Speicher
    audit.py             Verlauf: nur anhängend, Hash-Kette, Prüfen und Export
    review.py            Offene Review-Punkte: lesen, Prompt und JSON
    timesheet.py         Fokus-Zeit, Lücken, Zeitentwürfe (gebucht wird in BCS)
    devices.py           App (PWA) und Handy-Kopplung: Codes, Geräte, wer von aussen darf
    qa.py                Prüfliste und Selbsttest
    QA-CHECKLIST.md      Prüfliste zum Abhaken, je Release ergänzt; [auto: …] prüft ein Test
    docs/DECISIONS.md    getroffene und offene Entscheide
    start.py, start.cmd  Starter: neueste Version holen, prüfen, starten
    launcher/            Launcher zum Herunterladen (Skript, Zipapp, PyInstaller über .github/workflows)
    agents.py            Coding-Agenten: Läufe an Tickets (Zuweisen, Start, Stand, Bericht, Freigabe)
    agent_rules.py       Agenten-Regeln: Konfiguration prüfen, Rollen, Datenklassen, Phasen, Leitplanken
    agent_cmd.py         Aufruf der Agenten-Programme: Argumente, Sitzung fortsetzen, Git-Benutzer, lesbare Ausgabe
    agent_scripts.py     Shell-Skripte eines Laufs: Hilfsbefehle, Worktree/Export, tmux, Bericht
    agent_ssh.py         Verbindung zu den Agenten-Rechnern (SSH) und Prüfen für die Einstellungen
    agent_talk.py        Gespräch: Weiterführen in derselben Sitzung, Kette der Läufe
    integrate.py         Branch übernehmen: Fast-Forward, Rebase, Merge, Cherry-Pick im eigenen Worktree, nie push
    updater.py           Update aus dem Panel (neue Version, Neustart) und Dienst unter Linux (systemd --user)
    flow.py              Ablauf, nächster Schritt, Spielstand
    aiquota.py           Rest-Kontingent der KI-Abos (früher usage.py)
    reviewenv.py         Review-Umgebung: Befehle, Umsysteme, Compose-Datei
    helpdesk.py          Helpdesk-Jira, nur lesend
    ui.py                setzt die Oberfläche zusammen: index.html + app.css + static/js in fester Reihenfolge, ohne Build
    qr.py                QR-Code als SVG für die Handy-Kopplung, ohne Fremdbibliothek
    static/index.html    Oberfläche: nur HTML, mit Platzhaltern für CSS und Skript
    static/app.css       alle Stile (seit 0.49 dazu static/css/*.css, in ui.CSS_PARTS)
    static/fonts/        Zuricc für die Darstellung «Bahnhof» (aus Inter Tight, SIL Open Font License, OFL.txt)
    static/js/*.js       Skript je Ansicht (lists, board, agents, runpanel, time, qa, settings, focus, dashboard, cmdbar, live, detail, session, workspaces …), Bausteine in core.js
    prompts/*.md         Prompt-Vorlagen; deine Fassung liegt im Datenordner unter prompts/ (0.47)
    tests/               Unit-Tests und Fake-GitLab/Jira: python3 -m unittest discover -s tests -v

## 11. Ehrliche Grenzen

- Getestet: über 140 Tests (darunter die Verbindungstests gegen Fake-GitLab/Jira inkl. TLS, Weiterleitung, 401/403/404/503, CAPTCHA, und der ganze Weg über den Server), Demo-Modus, GitLab und Jira gegen Fake-Server (Bearer, Basic, falscher Token),
  Zugriffsschutz, Secret-Rechte, Schwärzung, Oberfläche im Headless-Browser.
  **Nicht getestet:** dein echtes Jira 9.4 und GitLab 19.2, `helm`/`kubectl` gegen dein Cluster, der Schlüsselbund,
  Windows, Python unter 3.13.
- Jira-Details, die in deiner Instanz abweichen können: JQL für «In Arbeit», Ticket-Erstellen-URL, Suchlimit
  (100 Treffer, bei Überschreitung zeigt die Helpdesk-Pille ein «+»).
- Pipeline-Status gibt es nicht für Branches ohne MR. Mehr als 100 Branches pro Projekt werden nicht gelesen. Der Branch-Filter ist gegen den Fake-GitLab getestet, nicht gegen dein 19.2.
- Stop-Regel für dich: Wenn du das Panel nach vier Wochen nicht täglich öffnest, lösche es.

### Logos
Aus Markenrechtsgründen liegen keine Logos im Projekt. Eigene Dateien (offizielle Logos aus eurem Brand-Bereich) legst du hin als
`~/.config/tinyops/logos/jira.svg` und `gitlab.svg` (oder `.png`, höchstens 256 KB); sie erscheinen dann in den Kachelköpfen. Fehlt eine Datei, bleibt es beim Text.
