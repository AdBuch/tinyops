"""Live-Aktualisierung (0.48): der Server sagt der Seite, wenn sich etwas geändert hat, statt dass sie alle 5 s alles neu holt.

- `Hub.publish(topic)` zählt eine Version hoch und weckt alle Wartenden. Aufgerufen wird es von links.Store, wenn sich Läufe ändern.
- `Hub.wait(seen, timeout)` wartet, bis es eine neuere Version gibt (oder die Zeit um ist), und gibt (Version, Themen seither) zurück.
- `/api/events` (routes.py) hält dafür eine Verbindung offen (Server-Sent Events). Solange jemand zuhört und ein Agent läuft,
  fragt der Server selbst alle paar Sekunden dessen Stand ab; die Seite holt sich nur dann den neuen Stand, wenn es einen gibt.
Nur Bescheid «etwas ist neu», nie Inhalte: die Seite holt sie wie bisher über /api/overview mit denselben Rechten.
"""
import threading
import time

MAX_LISTENERS = 8


class Hub:
    def __init__(self):
        self._cv = threading.Condition()
        self.version = 0
        self._log = []           # (Version, Thema), die letzten 50
        self.listeners = 0

    def publish(self, topic):
        with self._cv:
            self.version += 1
            self._log = (self._log + [(self.version, str(topic))])[-50:]
            self._cv.notify_all()

    def wait(self, seen, timeout):
        end = time.time() + timeout
        with self._cv:
            while self.version == seen:
                left = end - time.time()
                if left <= 0:
                    break
                self._cv.wait(left)
            topics = sorted({t for v, t in self._log if v > seen})
            return self.version, topics

    def join(self):
        with self._cv:
            if self.listeners >= MAX_LISTENERS:
                return False
            self.listeners += 1
            return True

    def leave(self):
        with self._cv:
            self.listeners = max(0, self.listeners - 1)
