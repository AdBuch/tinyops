# Auftrag: Bauplan für tinyops ermitteln

Du bist in einem Ordner, in dem mehrere Git-Repos nebeneinander liegen (oder in einem davon; die anderen liegen unter `../`). Finde heraus, wie jedes Projekt mit Maven gebaut wird, welche Docker-Images daraus entstehen, wie sie in Kubernetes oder mit Docker Compose starten und welche Repos voneinander abhängen. Das Ergebnis ist **ein JSON**, das tinyops einliest. tinyops baut damit später den Stand eines Tickets, versieht die Images mit dem Tag `<Ticket>-SNAPSHOT` und startet sie.

## Regeln

- **Nur lesen.** Keine Datei ändern, nichts bauen, nichts pushen, nichts im Cluster ausführen. Erlaubt sind Lesen, Suchen und Befehle wie `git log`, `git remote -v`, `mvn help:evaluate -o`, `docker compose config --services` und `helm template` ohne Zugriff auf den Cluster.
- **Nichts erfinden.** Jeder Wert steht in einer Datei. Was du nicht findest oder was mehrdeutig ist, gehört als Satz mit Fundort in `open`, nicht als Vermutung in ein Feld.
- **Keine Zugangsdaten**, auch nicht, wenn sie im Klartext im Repo stehen. Braucht etwas ein Passwort, nenn in `open` den Namen des Secrets oder der Variable.
- **Keine Befehle** im JSON, nur die Felder unten. Unbekannte Platzhalter und Pfade mit `..` mitten drin lehnt tinyops ab.

## Projekte

{projects}

Bearbeite alle, die ein Dockerfile haben oder von denen ein solches abhängt. Bibliotheken ohne Image bekommen keinen eigenen Eintrag, sie stehen nur unter `depends_on`.

## Vorgehen je Projekt

1. **Maven:** Verzeichnis des Root-POM, Wrapper (`mvnw`), Ziele und Argumente so, wie die CI baut (`.gitlab-ci.yml` und eingebundene Vorlagen), aber ohne Tests (`-DskipTests`) und ohne `deploy`. `modules` nur, wenn für die Images nicht alles gebaut werden muss. Welches JDK das POM verlangt: weicht es vom Standard ab, in `open` nennen.
2. **Was das Dockerfile erwartet:** Verfolge jedes `COPY` und `ARG` bis zu der Datei, die Maven erzeugt. Kopiert, benennt um oder entpackt die CI oder ein Buildskript etwas, bevor `docker build` läuft? Dann gehört jeder dieser Schritte unter `files`; tinyops führt das Buildskript nicht aus. Eine Datei, die nur als Abhängigkeit im POM steht, holst du mit dem zusätzlichen Ziel `dependency:copy-dependencies` und den Argumenten `-DincludeArtifactIds=…` und `-DincludeTypes=…`; sie liegt danach unter `<Modul>/target/dependency/`. Daraus folgen `context`, `args` und das nötige Maven-Ziel (manche Artefakte, z. B. ein Distributions-ZIP oder ein Frontend, entstehen erst mit `package` in einem bestimmten Modul oder mit einem Profil).
3. **Images:** eines je Dockerfile, das für den Betrieb gebraucht wird. Name und Registry aus der CI. Den Tag weglassen.
4. **Abhängigkeiten zwischen Repos:** Welche SNAPSHOT- oder Parent-Versionen in den POMs stammen aus einem Repo daneben? In **Baureihenfolge** auflisten (zuerst, was die anderen brauchen), auch indirekte. tinyops baut ein solches Repo nur dann selbst, wenn es dort einen Branch mit der Ticketnummer gibt; sonst nimmt Maven das veröffentlichte Artefakt.
   Prüfe, ob die Version im Verbraucher zur Version auf dem Standard-Branch des anderen Repos passt. Passt sie nicht, würde der Ticket-Branch gar nicht verwendet: in `open` nennen.
5. **Kubernetes:** Charts, auch aus einem anderen Repo (`../<Repo>/…`), mit den Werte-Dateien für eine Testumgebung. Such in den Templates, welche Werte Image und Tag setzen, und trag sie unter `set` ein. Nimm `{pin:<name>}` für den Tag (das ist `<Tag>@sha256:…`, damit sicher das neue Image läuft). Teilen sich mehrere Images einen Tag, oder verwendet das Chart den Tag auch als Label, nimm `{build}`: ein eigener Tag je Bau (`<Ticket>-SNAPSHOT-<Zeit>`), gleich für alle Images des Projekts. Ein Release, das ein Image setzt, aber keinen Tag, lehnt tinyops ab. Dasselbe Chart für mehrere Images desselben Projekts ist **ein** Release, nicht mehrere. `modules` setzt `-pl` und `-am` von selbst. Maven-Platzhalter in `Chart.yaml` und `values.yaml` füllt tinyops aus dem Root-POM des Chart-Repos, lokale Chart-Abhängigkeiten legt es dazu. Steht im Template ein fester `namespace:`, der nicht der Test-Namespace ist, bricht tinyops ab: jede Stelle in `open`. Zeigen die Werte auf eine **gemeinsame Datenbank** oder einen gemeinsamen Broker, schreib das als ersten Satz in `open`: Migrationen aus einem Ticket liefen sonst dort. Prüfe, ob zwei Releases im selben Namespace nebeneinander gehen: fester `namespace:`, feste Ressourcennamen, feste NodePorts oder Ingress-Hosts gehören in `open`, oder in `set`, wenn das Chart einen Wert dafür hat (z. B. Host mit `{name}`).
6. **Compose:** Dateien, die die Anwendung mit Umsystemen starten. `services` ordnet einem Dienst eines deiner Images zu. `ports` nennt nur die Dienste, die von aussen erreichbar sein sollen, mit dem Port **im Container**. `wait: false`, wenn ein Dienst nach getaner Arbeit endet (z. B. Flyway). Gibt es nur Umsysteme und keine Anwendung in Compose, lass `compose` weg und schreib es in `open`.
7. **Startreihenfolge:** `releases` in der Reihenfolge, in der sie starten müssen.

## Felder

| Feld | Bedeutung |
|---|---|
| `defaults.registry` | Registry mit Projekt; gilt für jedes `image` ohne `/` |
| `defaults.tag` | immer `{ticket}-SNAPSHOT` |
| `project` | Ordnername des Repos |
| `maven` | `dir`, `goals`, `args`, `modules` (leer = alles), `java_home` (leer lassen); ohne Maven weglassen |
| `depends_on` | `../<Repo>` in Baureihenfolge |
| `images[]` | `name` (kurz, klein), `image` (ohne Tag), `dockerfile` und `context` (Pfad ab Repo), `args`, `platform` (nur wenn nötig), `files` |
| `images[].files[]` | `from`: Pfad im Projekt, `*` erlaubt, muss auf genau eine Datei passen; `not`: Namen, die nicht gemeint sind (`*-sources.jar`); `to`: Name im Kontext. Zum Auspacken `extract` mit Mustern und `to` als Ordner (`.`); `replace` mit `in`, `find`, `with` ersetzt festen Text |
| `k8s.releases[]` | `name` (höchstens 20 Zeichen), `chart` (Pfad oder `oci://…`), `version` (nur bei `oci://`), `values`, `set` |
| `compose` | `files`, `services`, `ports`, `start` (leer = alle), `profiles`, `wait`, `url` |
| `default` | `k8s` oder `compose`: was ohne weitere Angabe startet |
| `open` | offene Punkte als Sätze mit Fundort |

Platzhalter in `set`: `{pin:<name>}`, `{repo:<name>}`, `{tag}`, `{build}`, `{name}` (Name des Releases), `{namespace}`, `{ticket}`. In `url`: `{name}`, `{namespace}`, `{ticket}`, bei Compose `{port:<Dienst>}`.

## Erwartetes Ergebnis

Antworte zuerst mit höchstens zehn Sätzen: was klar ist und was offen bleibt. Danach genau **ein** JSON-Block in dieser Form (das Beispiel ist erfunden):

```json
{
  "schema": "tinyops-build/1",
  "defaults": { "registry": "harbor.example.ch/shop-test", "tag": "{ticket}-SNAPSHOT" },
  "projects": [
    {
      "project": "shop-app",
      "maven": { "dir": ".", "goals": ["package"], "args": ["-DskipTests"], "modules": [] },
      "depends_on": ["../shop-parent", "../shop-framework"],
      "images": [
        { "name": "backend", "image": "shop-backend", "dockerfile": "docker/backend/Dockerfile", "context": "docker/backend", "args": { "JAR_FILE": "backend.jar" },
          "files": [
            { "from": "backend/target/shop-backend-*.jar", "not": ["*-sources.jar", "*-tests.jar"], "to": "backend.jar" },
            { "from": "backend/target/shop-backend-*-tests.jar", "to": "testdata", "extract": ["testdata/*"] }
          ] },
        { "name": "import", "image": "shop-import", "dockerfile": "docker/import/Dockerfile", "context": "." }
      ],
      "k8s": {
        "releases": [
          {
            "name": "backend",
            "chart": "../shop-environment/helm-charts/backend",
            "values": ["../shop-environment/helm-charts/backend/.values/values-dev.yaml"],
            "set": { "image.repository": "{repo:backend}", "image.tag": "{pin:backend}", "ingress.host": "{name}.dev.example.ch" }
          },
          {
            "name": "import",
            "chart": "../shop-environment/helm-charts/import",
            "values": [],
            "set": { "image.repository": "{repo:import}", "image.tag": "{tag}", "image.pullPolicy": "Always" }
          }
        ],
        "url": "https://{name}.dev.example.ch"
      },
      "compose": {
        "files": ["docker/docker-compose.yml"],
        "services": { "backend": "backend", "import": "import" },
        "ports": { "backend": 8080 },
        "start": [],
        "profiles": [],
        "wait": true,
        "url": "http://localhost:{port:backend}"
      },
      "default": "k8s",
      "open": [
        "Das Chart backend erwartet ein Secret «shop-db» im Namespace (helm-charts/backend/templates/deployment.yaml:41)."
      ]
    }
  ],
  "open": ["shop-legacy hat ein Dockerfile, aber keinen CI-Job, der es baut (shop-legacy/docker/Dockerfile)."]
}
```

Prüf am Ende selbst: Gibt es jeden genannten Pfad? Kommt jedes Image unter `set` oder `services` vor? Steht nirgends ein Passwort? Ist es gültiges JSON ohne Kommentare?
