"""Dateien eines MR nach Art ordnen und Tests in Worten beschreiben (2026.53.1).

Fachbereich Review, Regeln ohne App. Die Art kommt aus dem Pfad. Testfälle kommen aus den Zeilen des Diffs (JUnit, Jest/Jasmine/Playwright,
pytest/unittest, Go): Name in Worten, neu, geändert oder entfernt, und was erwartet wird. Es ist gelesen, nicht ausgeführt."""
import re

GROUPS = (("code", "Fachlogik"), ("ui", "Oberfläche"), ("db", "Datenbank"), ("test", "Tests"), ("config", "Konfiguration und Deployment"),
          ("docs", "Dokumentation"), ("deps", "Abhängigkeiten und Generiertes"), ("asset", "Bilder und Dateien"))
_RULES = (
    ("deps", r"(^|/)(package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|go\.sum|cargo\.lock|composer\.lock|gradle\.lockfile)$|(^|/)(node_modules|dist|generated|__generated__|vendor)/|\.min\.(js|css)$"),
    ("test", r"(^|/)(tests?|__tests__|e2e|testdata|cypress)/|(^|/)src/(test|it|integrationtest)/|\.(spec|test|cy)\.[jt]sx?$|_test\.(go|py)$|(^|/)(test_[^/]*|conftest)\.py$|(?-i:Tests?|IT|TestCase)\.(java|kt|groovy|cs)$"),
    ("db", r"\.sql$|(^|/)(migrations?|flyway|liquibase|changelogs?)/"),
    ("docs", r"\.(md|adoc|rst)$|(^|/)docs?/|(^|/)(license|changelog)(\.[^/]*)?$"),
    ("deps", r"(^|/)(package\.json|pom\.xml|requirements[^/]*\.txt|pyproject\.toml|go\.mod|cargo\.toml|build\.gradle(\.kts)?)$"),
    ("config", r"(^|/)(dockerfile[^/]*|jenkinsfile|makefile|\.gitlab-ci\.yml|\.env[^/]*|\.editorconfig|\.gitignore)$|(^|/)(\.github|helm|charts?|k8s|deploy|terraform)/|\.(ya?ml|properties|toml|ini|conf|tf|tpl)$|(^|/)[^/]*config[^/]*\.(json|js|ts)$"),
    ("ui", r"\.(html|css|scss|sass|less|vue|svelte|jsx|tsx)$|\.(component|directive|pipe)\.ts$"),
    ("asset", r"\.(png|jpe?g|gif|svg|ico|webp|pdf|woff2?|ttf|zip|jar)$"),
)
_RULES = tuple((k, re.compile(rx, re.I)) for k, rx in _RULES)

_JS = re.compile(r"""^\s*(?:test\.)?(?P<kind>describe|context|it|test)(?:\.\w+)*\s*\(\s*(?P<q>['"`])(?P<name>.+?)(?P=q)""")
_PY = re.compile(r"^\s*(?:async\s+)?def (?P<name>test_?\w*)\s*\(")
_GO = re.compile(r"^func (?P<name>Test\w+)\s*\(")
_DISPLAY = re.compile(r'@DisplayName\(\s*"(?P<name>.+?)"\s*\)')
_ANNOT = re.compile(r"^\s*@(?:Test|ParameterizedTest|RepeatedTest)\b")
_METHOD = re.compile(r"^\s*(?:(?:public|protected|private|final|static|fun|void|suspend)\s+)*(?:void\s+|fun\s+)?(?P<name>`[^`]+`|\w+)\s*\([^;]*\{?\s*$")
_EXPECT = re.compile(r"^\s*(?:await\s+)?(?:self\.)?(?:Assertions?\.|Assert\.)?(?:assert\w*|expect|verify|require)\b.*[(\s].+", re.I)
_REPORT = re.compile(r"^#{1,4}\s*(?:Tests in Worten|Tests in words)\s*:?\s*$(?P<body>.*?)(?=^#{1,4}\s|\Z)", re.I | re.M | re.S)
MAX_CASES, MAX_EXPECT = 60, 4


def group(path):
    for key, rx in _RULES:
        if rx.search(path or ""):
            return key
    return "code"


def words(name):
    """Aus einem Testnamen einen lesbaren Satz: `test_leere_liste` → «leere liste», `returnsEmptyList` → «returns empty list»."""
    s = str(name or "").strip().strip("`")
    if " " in s:
        return s
    s = re.sub(r"^(?:test_?|Test_?)(?=.)", "", s)
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s))
    parts = [p if len(p) > 1 and p.isupper() else p.lower() for p in re.split(r"[_\s]+", s) if p]
    return " ".join(parts) or str(name)


def _case(line, java, armed):
    """(Art, Name) für eine Zeile, die einen Testfall oder eine Gruppe beginnt, sonst None."""
    m = _JS.match(line)
    if m:
        return ("suite" if m.group("kind") in ("describe", "context") else "case"), m.group("name")
    m = _PY.match(line) or _GO.match(line)
    if m:
        return "case", m.group("name")
    if java and armed:
        m = _METHOD.match(line)
        if m:
            return "case", m.group("name")
    return None


def tests(f):
    """Testfälle einer Datei (`f` aus mrdiff.parse), in der Reihenfolge im Diff: name, suite, state (neu, geändert, entfernt), expect."""
    java = f["path"].lower().endswith((".java", ".kt", ".groovy", ".cs"))
    out, suite = [], ""
    for h in f["hunks"]:
        cur, armed, title = None, False, ""
        got = _case(h.get("head") or "", java, True)
        if got and got[0] == "case":                       # Der Abschnitt beginnt mitten in diesem Test
            cur = {"name": words(got[1]), "suite": suite, "state": "", "expect": []}
            out.append(cur)
        for kind, _, _, text in h["lines"]:
            if kind == "\\":
                continue
            m = java and _DISPLAY.search(text)
            if m or (java and _ANNOT.match(text)):
                title, armed = (m.group("name") if m else title), True
                cur = None
                continue
            got = _case(text, java, armed)
            if got:
                if got[0] == "suite":
                    suite, cur = got[1], None
                    continue
                cur = {"name": title or words(got[1]), "suite": suite, "state": {"+": "neu", "-": "entfernt"}.get(kind, ""), "expect": []}
                armed, title = False, ""
                out.append(cur)
                continue
            if cur is None or kind == " " or not text.strip():
                continue
            if not cur["state"]:
                cur["state"] = "geändert"
            if kind == "+" and cur["state"] != "entfernt" and _EXPECT.match(text) and len(cur["expect"]) < MAX_EXPECT:
                cur["expect"].append(text.strip()[:160])
    return _merge([c for c in out if c["state"]])


def _merge(cases):
    """Gleicher Test entfernt und neu (Zeile geändert) ist ein geänderter; derselbe Test in zwei Abschnitten steht einmal da."""
    seen, out = {}, []
    for c in cases:
        k = (c["suite"], c["name"])
        if k not in seen:
            seen[k] = c
            out.append(c)
            continue
        o = seen[k]
        if o["state"] != c["state"]:
            o["state"] = "geändert"
        o["expect"] = (o["expect"] + [x for x in c["expect"] if x not in o["expect"]])[:MAX_EXPECT]
    return out


def arrange(files):
    """Jede Datei bekommt `group` (und Tests `tests`); zurück kommt die Übersicht der vorhandenen Arten in fester Reihenfolge."""
    left = MAX_CASES * 5
    for f in files:
        f["group"] = group(f["path"])
        if f["group"] == "test":
            found = tests(f)
            keep = min(MAX_CASES, left)
            f["tests"], f["tests_more"] = found[:keep], max(0, len(found) - keep)
            left -= len(f["tests"])
    return [{"id": k, "label": label, "files": n} for k, label in GROUPS if (n := sum(1 for f in files if f["group"] == k))]


def from_report(summary):
    """Abschnitt «Tests in Worten» aus dem Bericht des Reviewers."""
    m = _REPORT.search(summary or "")
    return m.group("body").strip()[:3000] if m else ""
