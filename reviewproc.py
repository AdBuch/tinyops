"""Prozessauftrag der Review-Umgebung (Slot 2, 2026.51.1).

Ein Befehl für «Starten» oder «Stoppen» wird als `Job` beschrieben: Befehl, Arbeitsordner, zusätzliche Umgebung und Timeout.
`run()` führt ihn mit `sh -c` aus und liefert `(rc, ausgabe)`. Was daraus wird (Zustand, Log-Auszug, Audit), entscheidet weiter
der Aufrufer (`IdeArea._env_worker`).

Vertrag (aus 2026.49.3 und davor, gesichert in tests/test_reviewproc.py):
- Der Prozess erbt keine Zugangsdaten von tinyops (`secretstore.child_env`, AUD-02), stdin ist leer.
- stdout und stderr werden gesammelt und in dieser Reihenfolge zusammengefügt.
- Feste Ersatzcodes: 127 ohne `sh`, 124 nach Ablauf des Timeouts, 126 wenn der Start scheitert.

Prozessstart und Suche nach `sh` sind ersetzbar (`runner`, `which`), damit Tests ohne echten Prozess auskommen.
"""

import shutil
import subprocess
from dataclasses import dataclass, field

from secretstore import child_env

TIMEOUT = 1800                     # 30 Minuten
NO_SH = "Für die Review-Umgebung braucht tinyops «sh» (Windows: Git\\bin von Git for Windows im PATH)."
TIMED_OUT = "Nach 30 Minuten abgebrochen."


@dataclass(frozen=True)
class Job:
    """Ein Befehl der Review-Umgebung. `env` enthält nur die Variablen, die zur Umgebung von tinyops dazukommen."""
    cmd: str
    cwd: str
    env: dict = field(default_factory=dict)
    timeout: int = TIMEOUT


def job_for(cmd, path, vals):
    """Auftrag aus dem ausgefüllten Befehl und den Werten der Umgebung (Name, Port)."""
    return Job(cmd=cmd, cwd=path, env={"REVIEW_NAME": vals["name"], "REVIEW_PORT": vals["port"], "COMPOSE_PROJECT_NAME": vals["name"]})


def run(job, runner=None, which=None):
    """Führt den Auftrag aus. Gibt (rc, ausgabe) zurück; wirft nicht bei Prozessfehlern."""
    shx = (which or shutil.which)("sh")
    if not shx:
        return 127, NO_SH
    try:
        p = (runner or subprocess.run)([shx, "-c", job.cmd], cwd=job.cwd, capture_output=True, text=True, timeout=job.timeout,
                                       stdin=subprocess.DEVNULL, env=child_env(**job.env))
    except subprocess.TimeoutExpired:
        return 124, TIMED_OUT
    except OSError as e:
        return 126, str(e)
    return p.returncode, (p.stdout or "") + (p.stderr or "")
