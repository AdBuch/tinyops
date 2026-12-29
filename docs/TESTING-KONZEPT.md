# Testkonzept: Universen

**Stand:** 2026-12-02. Eingeordnet als 0.49 (lokal, Compose, IntelliJ) und 0.50 (Kubernetes, `tinyops-env`, Entscheid E17). Dein Wunsch vom 02.12.: «k8s-Namespace habe ich jetzt für den Agenten und mich zum Testen, zudem docker-compose und lokal, sowie worktree-basierte IntelliJ-Universen mit guter Run-Config».
Geklärt am 02.12.: Image aus der Pipeline; Run-Configs zuerst für Maven/Spring Boot und npm. Noch offen sind die Fragen 2 und 4, gebraucht erst für 0.50.

## Worum es geht

Heute gibt es die Teile einzeln: «Jetzt testen» legt einen Worktree an und öffnet IntelliJ (ohne Run-Configs), die Review-Umgebung führt je Projekt eingetragene Befehle aus (Compose, Kubernetes, eigene), «Worktrees aufräumen» räumt am Ende weg. Was fehlt, ist das Ganze:

- Du siehst nicht auf einen Blick, **was gerade wo läuft**, auf welchem Stand, unter welcher Adresse.
- Ein neues IntelliJ-Fenster ist **leer**: keine Run-Config, keine Ports, keine Verbindung zu Datenbank und Umsystemen.
- Die Kubernetes-Vorlage legt **je Lauf einen Namespace an**. Du hast aber zwei feste: einen für dich, einen für den Agenten.
- Der **Agent kann nichts starten**, um seine Arbeit selbst gegen ein laufendes System zu testen.

## Begriff: Universum

Ein Universum ist ein Stand zum Testen, mit allem, was dazugehört, unter **einem Namen**:

| Teil | Was | Beispiel für `dlp-120-r41` (Ticket DLP-120, Lauf 41) |
|---|---|---|
| Worktree | eigener Ordner auf dem Stand (Branch des Agenten, Commit des MR) | `…/.tinyops-wt/dlp-core-dlp-120-r41` |
| IntelliJ-Fenster | eigenes Projekt mit Namen und Run-Configs | Fenstertitel «DLP-120 · Lauf 41 (Codex, Review)» |
| Ort | wo die Anwendung läuft: lokal, Compose, dein Namespace, Agent-Namespace | Compose-Projekt `dlp-120-r41` |
| Ports | ein Block von 10 Ports je Universum | App 21410, Debug 21411, PostgreSQL 21412, Redis 21413 … |
| Umgebungsdatei | Ports, Adressen, Zugänge der Umsysteme | `.tinyops/universe.env` im Worktree |

Angelegt, gestartet, angezeigt und weggeräumt wird ein Universum **als Ganzes**. Wegräumen heisst: Anwendung stoppen (Compose `down -v` oder in Kubernetes alles mit seinem Label löschen), dann den Worktree entfernen, wenn er sauber ist (Regeln von 0.46). Branches bleiben.

## Vier Orte

| Ort | Für wen | Wofür | Wie |
|---|---|---|---|
| **Lokal** | du | Debuggen, schnell ändern und neu starten | Anwendung aus der Run-Config in IntelliJ, die Umsysteme (Datenbank, Redis, MQ) als Compose daneben |
| **Docker Compose** | du, oder der Agent auf seinem Rechner | Die ganze Anwendung mit Umsystemen, ohne Cluster | Compose-Projekt mit dem Namen des Universums, Ports aus seinem Block |
| **Kubernetes, dein Namespace** | du | Nah an Produktion: Ingress, Konfiguration, Ressourcen; zum Zeigen (auch Lernenden) | Neben anderen Universen im selben Namespace, getrennt über Namen und Label |
| **Kubernetes, Agent-Namespace** | der Agent | Integrations- und End-to-End-Tests, bevor du es ansiehst | Der Agent startet sein Universum selbst über `tinyops-env`; Ergebnisse als Belege |

Je Projekt stellst du ein, wo **du** standardmässig testest (z. B. lokal) und wo **der Agent** testet (z. B. Agent-Namespace oder Compose auf seinem Rechner). «Jetzt testen» bekommt eine Auswahl daneben.

## Bausteine je Dienst: gebaut, released oder aus dev (02.12.)

Ein Universum besteht meist aus mehreren Diensten. Nur den, an dem du gerade arbeitest, baut man aus dem Worktree. Die anderen kommen fertig:

| Quelle | Wann | Wie |
|---|---|---|
| **Aus dem Worktree gebaut** | der Dienst, um den es im Ticket geht | lokal `docker build`. Das Jar kommt aus Maven mit lokalem Cache, oder aus einem Multi-Stage-Build mit Cache für `~/.m2`. Image-Tag `tinyops/<repo>:<universum>`, wird beim Wegräumen gelöscht |
| **Released** | Dienste, die du nicht änderst | Image mit Versions-Tag aus der Registry oder Jar aus dem Maven-Repo, Version aus pom, BOM oder Compose |
| **Aus dev** | was lokal zu schwer ist | z. B. ein Test-User oder -Schema auf der dev-Datenbank |

**Für Docker Compose ist lokal bauen richtig** (deine Frage vom 02.12.): Der Stand im Worktree läuft ohne Registry und ohne Pipeline, schnell neu gebaut, nur bei dir. Einschränkung: Es ist nicht dasselbe Artefakt, das die Pipeline baut. Wer genau das prüfen will, was ausgeliefert wird, nimmt in Compose das Pipeline-Image; in Kubernetes ist es immer das Pipeline-Image (E17).

**Datenbanken:**
- **Lokal in Compose:** PostgreSQL, Oracle Free (`gvenzl/oracle-free`) und MSSQL (Developer Edition) je Universum, mit Migrationen (Liquibase oder Flyway) beim Start. Getrennt und wegwerfbar.
- **Test-User oder -Schema in dev:** Oracle, MSSQL oder PostgreSQL mit echten Daten, aber geteilt. Ein Schema hat höchstens ein Universum zur gleichen Zeit; tinyops zeigt, welches es gerade benutzt, und warnt beim zweiten. Zugangsdaten nur über den Schlüsselbund wie alle Secrets.

**Bestehende Universen:** `dlp-universe` und `dlp-mailhandler-universe` gibt es schon. tinyops soll sie übernehmen und nicht nachbauen. Wie, entscheidet die Bestandsaufnahme (Prompt vom 02.12.).

## Was die Bestandsaufnahme zeigt (02.12.)

Die Erhebung selbst liegt nur im Projekt, nicht im Repo, weil sie interne Namen enthält. Was daraus fürs Konzept folgt:

- **Die bestehenden Universen sind IntelliJ-Aggregatoren.** Ein Maven-Aggregator bindet die Geschwister-Repos über `../`-Module ein, dazu kommen rund 30 eingecheckte Run-Configs. Ein tinyops-Universum ist deshalb **kein einzelner Worktree, sondern ein erzeugter Aggregator**:
  - Das Repo, um das es im Ticket geht, kommt als Worktree hinein.
  - Weitere Repos kommen nur, wenn du sie im Quelltext brauchst, aus dem Haupt-Checkout.
  - Alles andere bleibt draussen; Maven nimmt es als Artefakt aus dem Repository. So kommen die released Artefakte ins Spiel, und IntelliJ indexiert weniger.
- **Die Run-Configs sind der Katalog der Varianten** (z. B. «Backend H2», «Backend Oracle», «Mailhandler»). tinyops erfindet keine Profil-Kombinationen. Es kopiert die gewählten Run-Configs ins Universum und ändert dabei nur:
  - Alle Spring-Configs laden schon `file:$MODULE_DIR$/profiles/`. Dazu kommt ein zweiter Ort im Universum mit einem Profil `tinyops`, das zuletzt aktiv wird und Port, Datenbank- und Broker-Adresse überschreibt.
  - Im Repo ändert sich dadurch nichts.
- **Ports kollidieren heute schon ohne Universen:** 8088 sechsmal, 8082 viermal, 9876, 4200 und 5432 je zweimal. Das Mailhandler-Compose setzt dazu feste `container_name`. tinyops vergibt je Dienst einen Port aus dem Block des Universums.
  - Für Compose wird die gerenderte Konfiguration (`docker compose config`) ohne `container_name` und mit neuen Host-Ports als eigene Datei im Universum geschrieben. Die Compose-Datei im Repo bleibt unberührt.
- **James:**
  - Die Konfiguration (`conf/`) kommt je Universum als Kopie mit angepassten Ports (SMTP, WebAdmin) und angepasster Datenbank-Adresse. `working.directory` zeigt dorthin.
  - Der dokumentierte Weg «Release-Distribution entpacken und mit Remote Debug starten» ist genau die Quelle **released**: tinyops lädt die Version aus dem Maven-Repository, entpackt sie ins Universum, startet sie mit JDWP auf dem Debug-Port des Universums und legt die Run-Config «Remote JVM Debug» dazu.
- **Startreihenfolge** ist heute Handarbeit. Im Universum gibt es eine Compound-Run-Config «Universum starten»:
  1. Umsysteme mit `docker compose up --wait` (die Healthchecks gibt es),
  2. dann Backend,
  3. dann Dataimport,
  4. dann der Rest.
- **Datenbanken:** H2 ist die schnellste Variante und Standard. Oracle und MSSQL laufen als vorbereitete Images aus der Registry im vorhandenen Compose, PostgreSQL für den Mailhandler. Die Profile «…-minikube» zeigen heute auf eine Minikube-Infrastruktur; das Profil `tinyops` biegt sie auf die Dienste des Universums um.
- **Umgebung und Zugänge:** `APPLICATION_DIR`, `TENANT_ID` und die Keystore-Profile bleiben, wie du sie hast. Das Universum verweist auf deinen Keystore-Ordner und kopiert ihn nicht. Klartext-Passwörter, die in einigen Dateien stehen, kommen nicht in Logs, Berichte oder den Verlauf. Die gerenderte `compose.yaml` eines Universums enthält sie (Compose braucht die Werte); sie bleibt in dessen Ordner.
- **JDK:** Die Aggregatoren setzen JDK 21 (einer 23) und unterschiedliche Sprachlevel. Das Universum übernimmt die Einstellung seines Vorbilds.
- **Image-Tags der Pipeline:** gebaut wird mit `CURRENT_VERSION` und `latest`, im Release mit Versionsnummer, **nicht je Commit**. Für einen Feature-Branch gibt es also kein eigenes Image. Für Kubernetes (0.50) heisst das:
  - Entweder die Pipeline setzt zusätzlich den Commit als Tag; das ist eine Zeile im gemeinsamen Template, empfohlen.
  - Oder es geht nur mit released Ständen und `main`.
- **Helm:** Die Charts nehmen `image.tag` mit Rückfall auf die App-Version, einzelne Templates setzen «dev» fest. Für ein Universum im eigenen Namespace braucht es eigene Werte (Release-Name, Tag, Host-Namen). Die festen Stellen müssen eventuell im Chart geändert werden; das ist eine Änderung in eurem Repo, nicht in tinyops.

## Kubernetes in festen Namespaces

- tinyops legt **keine Namespaces** an. In einem Namespace stehen mehrere Universen nebeneinander:
  - jede Ressource mit dem Namen des Universums als Zusatz (`app-dlp-120-r41`)
  - und dem Label `tinyops.dev/universe=dlp-120-r41`.
- **Wie deployt wird**, kommt aus dem Repo, tinyops ergänzt nur:
  - Kustomize: tinyops schreibt ein Overlay in seinen Datenordner (nie ins Repo) mit `namespace`, `nameSuffix`, `labels` und dem Image-Tag.
  - Helm: Release-Name gleich Universum, Werte aus derselben Quelle.
  - Eigene Befehle bleiben möglich, mit den Platzhaltern wie heute.
- **Wegräumen** löscht nur, was das Label des Universums trägt. Was tinyops nicht angelegt hat, fasst es nicht an.
- **Image:** Am liebsten das, das die Pipeline für genau diesen Commit gebaut hat (Tag = Commit). Sonst lokal bauen und in die Registry schieben. Das wäre ein neuer schreibender Weg nach aussen und bräuchte einen Entscheid (siehe Fragen).
- **Adresse:** Port-Forward geht immer (tinyops startet ihn und zeigt `http://localhost:<port>`). Ein Ingress je Universum geht nur, wenn es einen Wildcard-Namen gibt.
- **Debuggen:** Port-Forward auf den Debug-Port des Pods, dazu eine Run-Config «Remote JVM Debug» im IntelliJ des Universums.
- **Zugang:**
  - Deiner: dein Kubeconfig-Kontext für deinen Namespace, nur bei dir.
  - Der Agent: ein eigenes Kubeconfig auf dem Agenten-Rechner, mit einem ServiceAccount, der nur im Agent-Namespace etwas darf.
  - tinyops gibt deinen Zugang nie an einen Agenten weiter (wie bei allen Tokens). Beim Einrichten zeigt tinyops mit `kubectl auth can-i`, was der Agent darf, und warnt, wenn er mehr darf als seinen Namespace.
  - Die Grenze setzt der Cluster (RBAC), nicht tinyops.

## Der Agent testet selbst: `tinyops-env`

Neben `tinyops-check`, `tinyops-ask` und `tinyops-report` bekommt jeder Lauf ein viertes Hilfsskript:

```
tinyops-env test start   # seit 2026.53.6, dazu status, logs, stop. Ursprünglicher Plan:
tinyops-env up        # sein Universum starten (Compose auf seinem Rechner oder im Agent-Namespace)
tinyops-env url       # Adresse und Ports
tinyops-env logs      # Logs der Anwendung
tinyops-env down      # stoppen und wegräumen
```

- Es führt nur die Befehle aus den Projekteinstellungen aus, mit dem Universum seines Laufs. Ein anderes Universum kann er damit nicht anfassen.
- Was er danach gegen die laufende Anwendung prüft, läuft über `tinyops-check` und wird zum Beleg.
- Am Ende des Laufs räumt tinyops das Universum des Agenten weg, ausser du sagst «stehen lassen», um es dir anzusehen.

## IntelliJ-Universen mit guter Run-Config

- **Eigenes Fenster je Universum**, mit Namen: tinyops schreibt `.idea/.name` («DLP-120 · Lauf 41 (Codex, Review)»). So erkennst du die Fenster in der Taskleiste und im Fenster-Menü.
- **Run-Configs als Dateien** unter `.run/` im Worktree, alle mit «tinyops ·» am Anfang. Damit `git status` sauber bleibt (und «Aufräumen» funktioniert), trägt tinyops `.run/tinyops*`, `.idea/.name` und `.tinyops/` in `.git/info/exclude` ein. Das gilt nur lokal und für alle Worktrees des Repos. Run-Configs, die das Repo selbst mitbringt, bleiben unverändert.
- **Welche Configs**, erkannt am Repo:
  - «App starten»: Spring Boot (Maven `spring-boot:run` oder Gradle `bootRun`), sonst Application mit Hauptklasse, oder `npm run dev` fürs Frontend. Mit Port, Profil und den Adressen der Umsysteme aus der Umgebungsdatei.
  - «Umsysteme hoch» und «Umsysteme runter»: Docker Compose nur mit Datenbank, Redis, MQ, Mail-Falle.
  - «Tests»: Maven/Gradle/npm, wie das Repo es macht.
  - «Ganze App in Compose».
  - Für Kubernetes: «In meinen Namespace», «Port-Forward», «Logs», «Debug (Remote JVM)».
  - «Universum wegräumen».
- **Umgebungsdatei** `.tinyops/universe.env`: alle Ports und Adressen. IntelliJ liest sie in den Run-Configs; im Terminal reicht `source .tinyops/universe.env`.
- **Grenzen:**
  - Jedes Fenster indexiert seinen Worktree neu; das kostet Zeit und Platz. Darum höchstens drei offene Universen gleichzeitig, das vierte fragt.
  - Shared Indexes für JDK und Maven-Abhängigkeiten machen es schneller, sind aber Sache von IntelliJ.
  - Fenster schliessen kann tinyops nicht.

## Übersicht «Universen»

- **Im Dashboard rechts** eine Karte, dazu eine Liste in Workspaces, je Universum:
  - Ticket mit deinem Namen
  - Quelle (Lauf, MR, Branch)
  - Ort, Stand (läuft, gestoppt, Fehler), Adresse und Ports, Alter
- **Aktionen:** IntelliJ öffnen, Starten und Stoppen, Logs, Port-Forward, Wegräumen.
- **In der Timeline** erscheint ein laufendes Universum als Zeile, damit du siehst, was seit wann läuft.
- **Erinnerung:** Nach dem Merge oder bei «Fertig» schlägt tinyops vor, die Universen der Aufgabe wegzuräumen. Ab drei Tagen ohne Nutzung gibt es einen Hinweis.

## Was gleich bleibt

- Befehle nur aus den Einstellungen und nur auf deinen Klick. Ausnahme: `tinyops-env` des Agenten, das nur die Befehle seines Projekts in seinem Namespace oder auf seinem Rechner ausführt.
- tinyops pusht nie Code.
- Geänderte Worktrees bleiben beim Wegräumen stehen, mit Grund.
- Restricted-Projekte: Was der Agent startet, läuft nur dort, wo er selbst laufen darf (lokale Agenten).

## Umgesetzt in 0.49

- `universe.py` liest einen Aggregator (pom.xml mit `../`-Modulen und Run-Configs in `.idea/runConfigurations` oder `.run`), vergibt Ports aus dem Block `21000 + 40 × Nummer` und schreibt `.tinyops-wt/u-<name>`: POM mit Worktree, `.idea` ohne Persönliches, Run-Configs der Variante, `spring/application-tinyops.properties`, `compose.yaml`, `wd/<config>/conf` (z. B. James), `fe/<config>/proxy.conf.json`, `universe.env`, Markierung `.tinyops-universe.json`.
- Spring: Profile der Variante plus `tinyops` zuletzt, `additional-location` ergänzt um `optional:file:$PROJECT_DIR$/spring/`, `SERVER_PORT` (und `MANAGEMENT_SERVER_PORT`), «Umsysteme hoch» vor dem Start. Adressen `localhost:<alt>` aus den Profilen zeigen im Profil `tinyops` auf die Ports des Universums.
- Compose: je Datei `docker compose config --format json` im Ordner der Datei, dann nur die gewählten Dienste und ihre Abhängigkeiten, ohne `container_name`, Ports aus dem Block auf 127.0.0.1, Projekt `tinyops-<name>`.
- Noch nicht: Dev-Schema statt Container-DB, Debug-Varianten mit released Artefakten als eigene Config, Kubernetes (0.50).

## Vorschlag für die Umsetzung

1. **Universen lokal und mit Compose:** Name und Port-Block, Umgebungsdatei, IntelliJ-Fenster mit Run-Configs, Übersicht, Wegräumen als Ganzes. «Jetzt testen» mit Auswahl des Orts.
2. **Kubernetes in festen Namespaces:** dein Namespace und der des Agenten, Overlay mit Label, Image aus der Pipeline, Port-Forward, Remote Debug, `tinyops-env` für Agenten, Prüfung der Rechte des Agenten.

## Offene Fragen

1. ~~Image für Kubernetes~~ **Geklärt 02.12.:** aus der Pipeline. Noch zu sehen: welchen Tag eure Pipeline setzt (Commit-SHA, kurz oder lang).
2. **Deploy im Repo:** Kustomize, Helm oder eigene Manifeste? Darf in deinem Namespace mehr als ein Universum gleichzeitig stehen (Ressourcen, Quota)?
3. ~~Stack~~ **Geklärt 02.12.:** Java mit Maven und Spring Boot, Frontend mit npm. Hilfreich wäre ein Beispiel: wie startet ihr lokal (Profil, `application-local.yml`, Umgebungsvariablen für DB und Redis)?
5. **Commit-Tag in der Pipeline:** Lässt sich im gemeinsamen CI-Template zusätzlich der Commit als Image-Tag setzen? Ohne das gibt es Branch-Stände in Kubernetes nur über lokal bauen und pushen.
6. ~~Welche Varianten zuerst?~~ **Geklärt 02.12.:** «Backend und Frontend mit H2, Oracle oder MSSQL (dein persönliches Profil)», «Mailhandler mit PostgreSQL, Redis und ActiveMQ, Synctool-Mock als Scanner», «Synctools mit ActiveMQ». In 0.49 als Varianten (Workspaces → Universen → Varianten).
4. **Agent-Zugang zum Cluster:** Gibt es den ServiceAccount für den Agent-Namespace schon, oder soll tinyops dir die Anleitung (Role, RoleBinding, Kubeconfig) für die IT erzeugen?
