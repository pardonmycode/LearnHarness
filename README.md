# LearnHarness

LearnHarness ist eine Programmierwerkstatt für Kinder, die Spiele mit **Godot 4** oder
**Python** (pygame, ursina) bauen. Die App ist ein sicherer Editor mit KI-Lernbegleiter. Die KI
gibt **keine fertigen Lösungen**: Code wird erst nach einer richtig gelösten Übung geschrieben,
klein und mit erklärenden Kommentaren.

| Ordner | Inhalt |
|---|---|
| `client/` | Die App für die Kinder-PCs (PyQt6) |
| `server/` | Zentrale Verwaltung für Lehrkräfte **und** Lernserver mit KI-Harness (Django, PostgreSQL, Channels) |
| `protocol/` | Gemeinsame Nachrichtenmodelle (Pydantic) und JSON-Schemas von App und Server |

```
Kinder-PC (App) ──HTTP/WebSocket + Gerätetoken──► Server (Django)
                                                   ├─ Verwaltung: Kinder, Gruppen, Missionen, Verlauf
                                                   ├─ Lernserver: Harness, Übungen, Prompt-Protokoll
                                                   └─► KI: Claude · ChatGPT · lokales Modell (vLLM)
```

## Schnellstart

**Fertige App:** Unter [Releases](https://github.com/pardonmycode/LearnHarness/releases) liegen
`LearnHarness-windows-x64.zip` und `LearnHarness-linux-x64.tar.gz` mit eigenem Python; entpacken
und `LearnHarness` starten.

**Aus dem Quellcode** (Windows: `.\.venv\Scripts\python.exe` statt `.venv/bin/python`):

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ./protocol -e "./client[dev]" -e "./server[dev]"
# App mit eingebautem Übungsserver und Beispielprojekt, ohne Server und ohne KI
.venv/bin/python -m learnharness_client --fake-server --project ./client/tests/fixtures/sample_godot_project
```

Unter Linux braucht Qt einige Systempakete, siehe
[Windows und Linux](docs/FUNKTIONEN.md#windows-und-linux).

## Dokumentation

| Dokument | Inhalt |
|---|---|
| [Funktionen](docs/FUNKTIONEN.md) | Was App und Verwaltung können, Harness, Datenschutz |
| [Betrieb](docs/BETRIEB.md) | Server einrichten, KI-Anbieter, Gerätetokens, Sicherung |
| [Entwicklung](docs/ENTWICKLUNG.md) | Einrichten, prüfen, bauen, veröffentlichen |
| [Wegweiser](docs/README.md) | Aufbau des Codes: Was liegt wo? |
| [Protokoll](docs/PROTOKOLL.md) | Nachrichten und API zwischen App und Server |
