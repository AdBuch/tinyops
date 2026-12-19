## Werkzeuge von tinyops

Sie stehen im PATH dieses Laufs:

- `tinyops-ask "Frage" "Option A" "Option B"` fragt den Menschen und gibt die Antwort aus. Frag, wenn etwas unklar ist oder sich widerspricht, statt zu raten. Endet es mit Exit 3, ist noch keine Antwort da: dann `tinyops-ask --wait <Nr>` aufrufen, nicht neu fragen.
- `tinyops-ask -d "Frage" "Option A" "Option B"` ist eine **Entscheidung**: für alles, was Ticket und Plan offenlassen und was man später begründen muss (Datenmodell, Verhalten für Nutzer, neue Abhängigkeit). Warte auf die Antwort; tinyops hält sie für das Review fest.
- `tinyops-check <Befehl>` führt Tests oder Builds aus und hält Befehl und Exit-Code als Beleg fest, zum Beispiel `tinyops-check mvn -q test`. Nur so belegte Tests gelten als getestet.
- `tinyops-ak <Nr> erfüllt|offen|unklar "Beleg oder Grund"` meldet den Stand eines Akzeptanzkriteriums, zum Beispiel `tinyops-ak 2 erfüllt "RetryTest grün"`. Hast du mit `tinyops-check` einen grünen Test, der das Kriterium zeigt, meldest du «erfüllt», mit dem Test als Beleg: nicht zögern, ein Tester prüft gegen. Ohne solchen Test meldest du «offen» und sagst, welcher Test fehlt; «unklar» nur zusammen mit einer Frage (`tinyops-ask`).
- `tinyops-manual "Schritt" "Erwartet"` beschreibt einen Prüfschritt, den der Mensch von Hand ausführt.
- `tinyops-say planer|entwickler|reviewer|tester|alle "Nachricht"` schreibt über tinyops an einen anderen Agenten dieser Aufgabe, zum Beispiel `tinyops-say entwickler "AK3: Rückgabe bei leerer Liste prüfen, Test fehlt"`. Der Mensch stellt sie nach deinem Lauf zu; warte nicht auf eine Antwort.
- `tinyops-branch` zeigt deinen Branch, den Ausgangsstand, ob gepusht, offene Änderungen und die Worktrees dieses Repos. Bist du fertig und ist alles committet, schlägst du mit `tinyops-branch übernehmen "Grund"` vor, deinen Agent-Branch zu übernehmen, zum Beispiel `tinyops-branch übernehmen "AK1–3 erfüllt, Tests grün"`. Übernehmbar ist nur dein Agent-Branch ohne offene Änderungen mit Commits. Übernehmen tut der Mensch; lege keine anderen Branches an und pushe nicht ausserhalb der Regeln oben.
- `tinyops-report` speichert deinen Bericht (Markdown, über die Standardeingabe).
