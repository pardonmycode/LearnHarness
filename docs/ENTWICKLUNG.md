# Entwicklung

[← Zur Übersicht](README.md) · [Alle Testdateien](DATEIEN_TESTS.md)

Die Befehle gelten im Repository-Stamm. Unter Windows `.\.venv\Scripts\python.exe` statt
`.venv/bin/python` schreiben (und `\` statt `/` in Pfaden); unter Linux immer `/`, sonst
verschluckt die Shell den Backslash.

## Einrichten

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ./protocol -e "./client[dev]" -e "./server[dev]"
```

Wer nur die App braucht, lässt `-e "./server[dev]"` weg. Systempakete für Linux:
[Windows und Linux](FUNKTIONEN.md#windows-und-linux).

## App starten

```bash
# Mit eingebautem Übungsserver und Beispielprojekt (ohne Server, ohne KI)
.venv/bin/python -m learnharness_client --fake-server --project ./client/tests/fixtures/sample_godot_project
# Mit einem Lernserver
.venv/bin/python -m learnharness_client --server http://SERVER:8000
# Ohne Optionen: Adresse und Projekt aus den Einstellungen (der Erststart-Dialog fragt danach)
.venv/bin/python -m learnharness_client
```

| Option | Bedeutung |
|---|---|
| `--project PFAD` | Projekt direkt öffnen |
| `--server URL` | Lernserver-Adresse für diesen Start; steht auch unter „Zentrale Verwaltung“ schon im Adressfeld (dauerhaft erst nach dem Speichern oder der Genehmigung). Ohne `http://`/`https://` gilt `http://` |
| `--fake-server` | Eingebauten Übungsserver verwenden |

Nach `pip install` gibt es dafür auch den Befehl `learnharness`. Den Server lokal starten:
[Betrieb](BETRIEB.md#lokal-ausprobieren-sqlite).

## Prüfen

```bash
.venv/bin/ruff check client protocol server tools
.venv/bin/ruff format --check client protocol server tools
.venv/bin/python -m pytest                              # Client und Protokoll
(cd client && ../.venv/bin/mypy)                        # strenge Typprüfung der App
(cd server && ../.venv/bin/mypy)                        # Harness und KI-Anbieter
(cd server && ../.venv/bin/python -m pytest)            # Server
(cd server && DJANGO_SETTINGS_MODULE=learnharness_server.test_settings ../.venv/bin/python manage.py makemigrations --check --dry-run)
.venv/bin/python tools/file_lists.py --check            # Dateilisten aktuell?
```

Tests laufen ohne Fenster (`QT_QPA_PLATFORM=offscreen`); der Server testet ohne `POSTGRES_DB` mit
SQLite. GitHub Actions (`.github/workflows/ci.yml`) führt bei jedem Push alles aus, die App unter
Windows, den Server unter Linux mit PostgreSQL 17.

## Regeln für den Code

- Eine Python-Datei hat höchstens **250 Zeilen**, besser unter 200.
- Wird eine Datei zu groß, entsteht ein Paket. Das `__init__.py` behält die öffentlichen Namen,
  damit bestehende Importe weiter funktionieren.
- Jede Datei beginnt mit einem Kommentar in einem Satz. Daraus erzeugt
  `python tools/file_lists.py` die `DATEIEN_*.md`; nach dem Anlegen oder Verschieben von Dateien
  einmal ausführen.
- Namen mit `_` am Anfang bleiben in ihrem Modul; was andere Module brauchen, ist öffentlich.
- `tutor/harness/` kennt weder Django noch die Datenbank (geprüft in
  `server/tests/test_architecture.py`).
- Was Client und Server gleich wissen müssen (Fähigkeiten, Level, Aufgaben), steht in
  `protocol/src/learnharness_protocol/vocabulary.py`.
- Sichtbare Texte stehen nur in `client/src/learnharness_client/texts/`.
- Dateizugriffe auf Projekte laufen immer über den `PathGuard`.

## Protokoll-Schemas neu erzeugen

Nach Änderungen in `protocol/`:
`(cd protocol && ../.venv/bin/python -m learnharness_protocol.export_schema)`.
Mehr dazu in [Protokoll](PROTOKOLL.md#protokoll-ändern).

## App bauen und veröffentlichen

Ergebnis ist der Ordner `client/dist/LearnHarness` mit `LearnHarness.exe` (Windows) bzw.
`LearnHarness` (Linux). Gebaut wird für das System, auf dem der Befehl läuft:
`(cd client && ../.venv/bin/pyinstaller learnharness.spec)`.

Am einfachsten baut GitHub beide Versionen (`LearnHarness-windows-x64.zip` und
`LearnHarness-linux-x64.tar.gz`; Linux ab Ubuntu 22.04, Linux Mint 21 und Debian 12). Beide
bringen in `runtime/` ein eigenes Python mit `pygame`, `ursina`, `pgzero`, `pymunk` und `pytmx`
mit (python-build-standalone, Pakete aus `client/runtime-requirements.txt`). Das Terminal der App
startet Python-Programme damit; die Schulrechner brauchen weder Python noch `pip` noch
Admin-Rechte. Fehlt `runtime/`, nimmt die App das Python des Systems.

- **Release:** Version in `client/pyproject.toml` erhöhen (z. B. `0.3.0`) und auf `main`
  pushen. Sobald die CI grün ist, baut der Workflow *Build app* beide Versionen und erstellt das
  GitHub-Release `v0.3.0` mit Tag. Pushes ohne neue Version bauen nichts.
- **Testbuild ohne Release:** **Actions → Build app → Run workflow**; die Dateien liegen unten
  auf der Seite des Laufs.

## Abhängigkeiten festschreiben

Die `pyproject.toml`-Dateien nennen Bereiche (`django>=5.2,<6`). Docker-Image und Release-Build
installieren aber genau die Versionen mit Prüfsummen aus den Lock-Dateien
`server/requirements.lock`, `client/requirements-build.lock` und
`client/runtime-requirements.lock`. Nach einer geänderten Abhängigkeit oder für Updates neu
erzeugen (braucht `uv`) und mit committen:

```bash
.venv/bin/python tools/lock_dependencies.py
```

Die CI prüft die Lock-Dateien mit `pip-audit` auf bekannte Sicherheitslücken. GitHub Actions
sind per Commit-SHA festgelegt; beim Aktualisieren den Kommentar mit der Version mitziehen.

## Tests finden

| Bereich | Ordner |
|---|---|
| Projekte, Pfade, Speichern | [`client/tests/domain/`](../client/tests/domain/) |
| Netzwerk und Übungsserver | [`client/tests/net/`](../client/tests/net/) |
| Fenster, Tabs, Editor, Übungen | [`client/tests/ui/`](../client/tests/ui/) |
| Protokoll | [`protocol/tests/`](../protocol/tests/) |
| Server | [`server/tests/`](../server/tests/) |

Gemeinsame Test-Hilfen stehen in `conftest.py` und den `*_helpers.py`-Dateien.

## Bekannter Testfehler

`test_known_projects_are_parsed_filtered_and_deduplicated` schlägt unter macOS fehl. Der Test
erwartet, dass Pfade mit anderer Groß- und Kleinschreibung als gleich erkannt werden, und das
trifft in dieser Form nur unter Windows zu.
