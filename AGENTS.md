# TinyOps · Anweisungen für Coding-Agenten

## Geltungsbereich

Diese Regeln gelten für das ganze Repository. Verwende sie für geplante Wochen-Features, Refactorings, direkt beauftragte Extras und Bugfixes. Die [Produktroadmap](docs/ROADMAP.md) beschreibt Features. Die [Wartungsroadmap](docs/MAINTENANCE-ROADMAP.md) beschreibt die technischen Schritte und ihre Abnahme. Geplante Läufe folgen [docs/PIPELINE.md](docs/PIPELINE.md) und wählen ihre Arbeit aus [docs/roadmap.json](docs/roadmap.json).

## Zielarchitektur

TinyOps bleibt ein modularer Python-Monolith mit SQLite. Die Fachbereiche entwickeln sich schrittweise nach **Ports & Adapters (hexagonale Architektur)**.

- **Nach Fachbereich organisieren.** Ordne eine neue Funktion möglichst einem bestehenden Fachbereich zu, etwa Review, Agentenläufe, Universen, Zeitbuchung oder Übersicht. Der HTTP-Handler übersetzt Anfrage und Antwort. Der Fachbereich entscheidet, was passiert.
- **Seiteneffekte an den Rand legen.** SQLite, externe APIs, Dateien, Git, SSH und Prozesse sind Adapter. Übergib benötigte Abhängigkeiten explizit. Fachregeln und Ablaufentscheidungen sollen mit Ersatzadaptern testbar sein. Eine Funktion oder ein kleiner Aufrufvertrag reicht, wo er die Grenze klar macht.
- **Bestehende Bausteine wiederverwenden.** Alte `App`-Einstiege dürfen an den Fachbereich delegieren. Für neue Fachlogik keine neuen App-Mixins oder Querzugriffe auf mutable App-Attribute einführen. Würde die passende Grenze einen grösseren Umbau brauchen, halte die Überleitung klein und dokumentiere den Folgeschritt.
- **Datenverantwortung festlegen.** TinyOps speichert seine lokalen Entscheidungen und Workflow-Zustände. Angebundene Systeme bleiben führend für ihre eigenen Daten. Bei einem externen Schreibvorgang den Fall eines Fehlers oder unklaren Ergebnisses mitdenken. Vorhandene SQLite-Daten und die Kompatibilität bestehender Schnittstellen bei Änderungen absichern.

## Umfang und Abnahme

- Kläre vor der Umsetzung kurz den Fachbereich, die betroffenen Grenzen und wie das Verhalten geprüft wird. Das gilt auch bei spontanen Features. Halte diese drei Punkte bei relevanten Architekturänderungen im PR oder in der Übergabe fest.
- Beschränke die Änderung auf den beauftragten Umfang. Grössere notwendige Strukturarbeit erhält einen eigenen Wartungsslot. Pro Woche höchstens ein Refactoring. Gezielte Verhaltenskorrekturen werden als eigene Fixes nachvollziehbar.
- Verwende vorhandene Tests für HTTP- und Persistenzverträge. Prüfe neue fachliche Regeln möglichst isoliert. Details zur Testfolge und Release-Prüfung stehen in [docs/PIPELINE.md](docs/PIPELINE.md).

## Code Review Rules

- Prüfe bei neuen Use Cases, ob Fachlogik in HTTP, Prozess- oder API-Adaptern gelandet ist oder sich auf neue gemeinsame `App`-Attribute stützt. Ein alter Einstieg darf für Kompatibilität an einen Dienst delegieren.
- Prüfe bei zusätzlichen externen Schreibzugriffen, ob der Ablauf ein unklar bestätigtes Ergebnis von einem sicheren Fehlschlag unterscheiden kann. Achte bei SQLite-Änderungen auf bestehende Daten und die zugehörigen Migrationstests.
