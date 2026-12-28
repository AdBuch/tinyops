"""Auf welchen Adressen tinyops lauscht (2026.53.1).

`bind` in der config.json (oder TINYOPS_BIND) ist eine Adresse oder mehrere, durch Komma getrennt: «127.0.0.1, 10.0.0.5» heisst
dieser Rechner und zusätzlich nur diese Adresse, z. B. die des VPN. «0.0.0.0» heisst alle. Regeln ohne App; Sockets, Uhr und
Threads kommen als Adapter (`make`, `sleep`, `spawn`)."""
import errno
import ipaddress
import re
import threading
import time

from common import LOOPBACK

ALL = "0.0.0.0"
HOME = "127.0.0.1"
RETRY = 15                    # Sekunden, bis eine fehlende Adresse (VPN noch nicht verbunden) wieder versucht wird

STATUS = {}                   # Adresse → {"state": on|wait|error, "why"}: was dieser Prozess gerade tut (die Einstellungen zeigen es)
SEEN = {}                     # Adresse, über die zuletzt jemand von aussen kam → {"ts", "ok"}; ohne Absender

_VPN = re.compile(r"^(wg|tun|tap|utun|ppp|tailscale|zt|nordlynx|ipsec)", re.I)
_VIRTUAL = re.compile(r"^(docker|br-|veth|virbr|cni|flannel|cali|kube|podman|lxcbr|lxdbr|vmnet|vboxnet|nerdctl)", re.I)


def kind(name, info=""):
    """vpn, lan oder virtual (Docker und Ähnliches: von anderen Geräten nie erreichbar)."""
    if info in ("wireguard", "tun") or _VPN.match(name or ""):
        return "vpn"
    return "virtual" if _VIRTUAL.match(name or "") or info in ("veth",) else "lan"


def interfaces(rows):
    """Adressen ordnen: VPN zuerst, dann das eigene Netz, Docker und Ähnliches zuletzt. `rows`: (Adresse, Schnittstelle, Art laut System).
    Nichts wird weggelassen: bei vielen Docker-Netzen fiel sonst die VPN-Adresse aus der Liste."""
    out, seen = [], set()
    for a, name, info in rows:
        try:
            ip = ipaddress.ip_address(a)
        except ValueError:
            continue
        if ip.version != 4 or ip.is_loopback or ip.is_link_local or a in seen:
            continue
        seen.add(a)
        k = kind(name, info)
        if not name and re.match(r"172\.(1[7-9]|2\d|3[01])\.\d+\.1$", a):       # Schnittstelle unbekannt: Standardnetze von Docker
            k = "virtual"
        out.append({"ip": a, "name": name, "kind": k})
    order = {"vpn": 0, "lan": 1, "virtual": 2}
    return sorted(out, key=lambda x: (order[x["kind"]], not ipaddress.ip_address(x["ip"]).is_private, tuple(int(n) for n in x["ip"].split("."))))


def reachable(ifaces):
    """Adressen für Link und QR-Code: ohne Docker-Netze, ausser es gibt nur solche."""
    return [x["ip"] for x in ifaces if x["kind"] != "virtual"] or [x["ip"] for x in ifaces]


def seen(address, ok, now=None):
    """Eine Anfrage von aussen kam an (auch eine abgelehnte): die Strecke bis tinyops steht."""
    SEEN[address] = {"ts": now or time.time(), "ok": bool(ok)}


def addresses(bind):
    """Die Adressen aus `bind`, jede einmal. «0.0.0.0» schliesst alle anderen ein."""
    out = []
    for a in str(bind or "").split(","):
        a = a.strip()
        if a and a not in out:
            out.append(a)
    return [ALL] if ALL in out else out or [HOME]


def network(bind):
    """Ist tinyops damit von anderen Geräten erreichbar? Dann braucht es den Zugangsschlüssel."""
    return any(a not in LOOPBACK for a in addresses(bind))


def only(bind):
    """Die Netz-Adressen ohne diesen Rechner; leer, wenn tinyops auf allen oder nur lokal lauscht."""
    return [a for a in addresses(bind) if a not in LOOPBACK and a != ALL]


def with_home(values):
    """(bind, Fehler) aus den eingetippten Netz-Adressen: dieser Rechner bleibt immer dabei. Ohne Angabe gelten alle Adressen."""
    good, bad = [], []
    for v in values:
        try:
            ip = ipaddress.ip_address(v)
        except ValueError:
            bad.append(v)
            continue
        if ip.version != 4 or ip.is_loopback or ip.is_unspecified or ip.is_multicast:
            bad.append(v)
        elif str(ip) not in good:
            good.append(str(ip))
    if bad:
        return "", "Nur IPv4-Adressen dieses Rechners, ohne Port, z. B. die des VPN: %s" % ", ".join(bad[:3])
    return ", ".join([HOME] + good) if good else ALL, ""


def _spawn(fn):
    threading.Thread(target=fn, daemon=True, name="lauschen").start()


def serve(bind, make, log, sleep=time.sleep, spawn=_spawn, status=STATUS):
    """Öffnet jede Adresse. `make(adresse)` gibt einen Server mit `serve_forever` zurück. Der erste läuft im Aufrufer weiter, die anderen
    nebenher. Fehlt eine zusätzliche Adresse gerade (VPN aus), startet tinyops trotzdem und versucht sie weiter; jeder andere Fehler bricht den Start ab."""
    first, *more = sorted(addresses(bind), key=lambda a: a not in LOOPBACK)      # dieser Rechner zuerst: er hängt nie am VPN
    status.clear()
    srv = make(first)
    status[first] = {"state": "on", "why": ""}

    def later(a):
        while True:
            sleep(RETRY)
            try:
                s = make(a)
            except OSError as e:
                if e.errno != errno.EADDRNOTAVAIL:
                    log.error("Lauscht nicht auf %s: %s", a, e)
                    status[a] = {"state": "error", "why": e.strerror or str(e)}
                    return
                continue
            log.info("Lauscht jetzt auch auf %s", a)
            status[a] = {"state": "on", "why": ""}
            s.serve_forever()
            return

    ready, wait = [], []
    try:
        for a in more:
            try:
                ready.append(make(a))
                status[a] = {"state": "on", "why": ""}
            except OSError as e:
                if e.errno != errno.EADDRNOTAVAIL:
                    raise
                log.warning("Die Adresse %s gibt es gerade nicht (VPN aus?). tinyops versucht es alle %d s wieder.", a, RETRY)
                wait.append(a)
                status[a] = {"state": "wait", "why": "Diese Adresse gibt es auf diesem Rechner gerade nicht."}
    except OSError:
        for s in [srv] + ready:
            s.server_close()
        raise
    for s in ready:
        spawn(s.serve_forever)
    for a in wait:
        spawn(lambda a=a: later(a))
    return srv
