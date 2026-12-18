# Protokoll

[← Zur Übersicht](README.md) · [Alle Protokoll-Dateien](DATEIEN_PROTOKOLL.md)

Das Paket `learnharness_protocol` definiert alle Nachrichten mit Pydantic. Client und Server
nutzen dieselben Modelle. Die aktuelle Version ist **1.15**
([`base.py`](../protocol/src/learnharness_protocol/base.py)). Unbekannte Felder werden abgelehnt,
deshalb sollten Client und Server immer zusammen aktualisiert werden.

## Dateien

| Datei | Inhalt |
|---|---|
| [`messages.py`](../protocol/src/learnharness_protocol/messages.py) | `StudentMessage`, `LearningResponse`, Sitzung, Aufgaben |
| [`exercises.py`](../protocol/src/learnharness_protocol/exercises.py) | Übungen, Abgaben, `ReviewResult` |
| [`missions.py`](../protocol/src/learnharness_protocol/missions.py) | Missionen und Schritte |
| [`devices.py`](../protocol/src/learnharness_protocol/devices.py) | Zugang anfragen: `DeviceRequestCreate`, `DeviceRequestStatus` |
| [`scenes.py`](../protocol/src/learnharness_protocol/scenes.py) | Godot-Szenen: Kontext, erlaubte Änderungen, Werteprüfung |
| [`progress.py`](../protocol/src/learnharness_protocol/progress.py) | Fähigkeiten und Fortschritt |
| [`profiles.py`](../protocol/src/learnharness_protocol/profiles.py) | Kinderprofile der Verwaltung |
| [`health.py`](../protocol/src/learnharness_protocol/health.py) | Serverstatus |
| [`export_schema.py`](../protocol/src/learnharness_protocol/export_schema.py) | Schreibt die JSON-Schemas |

Die erzeugten Schemas liegen in [`protocol/schemas/`](../protocol/schemas/).

## Absichten einer `StudentMessage`

| `intent` | Bedeutung | Server-Methode |
|---|---|---|
| `chat` | Frage an den Tutor | `_chat` |
| `learn` | LearnAgent-Runde | `_learn` |
| `explain` | Code erklären | `_explain` |
| `mission` | Mission aus einem Wunsch planen | `_plan_mission` |
| `mission_step` | Einen Missionsschritt bearbeiten | `_mission_step` |
| `project_plan` | Fragen zum Projekt stellen, Beschreibung vorschlagen | `_plan_project` |
| `review` | Rückmeldung zum geöffneten Skript, ohne Fortschritt; Antwort mit `marked_lines` | `_review_project` |

`language` ist `gdscript` oder `python`.

Die Felder `project_description` und `project_done_missions` geben jeder Anfrage das Projekt mit.
`project_turns`, `project_question` und `project_skipped_questions` tragen das Fragegespräch. Die Antwort kann
`description_suggestion` und `project_ready` enthalten. Die Beschreibung ändert sich erst, wenn das
Kind den Vorschlag übernimmt.

`mission_from_project` markiert eine Mission, die das Kind ohne eigenen Wunsch über den
Projekt-Knopf startet. Dann gilt die Lernreihenfolge der Themen verbindlich.

`project_hint_level` (1 bis 4) markiert den Hinweis-Knopf in einem Projekt.

## Godot-Szenen

Bei Godot-Projekten schickt der Client mit jeder Anfrage `scene` und `input_actions` mit.
`scene` ist die Szene (`.tscn`, nur Godot 4), an der das offene Skript hängt: Knoten mit Pfad,
Typ, Instanz, Skript und ein paar einfachen Werten, dazu die Signalverbindungen und der Name der
Wurzel (`root_name`). Knoten innerhalb einer Instanz sind unbekannt und bleiben unberührt.
`input_actions` sind die Aktionen aus dem Abschnitt `[input]` von `project.godot`.
`project_files` listet die Szenen und Skripte des Projekts (höchstens 200, Szenen zuerst).
Neuer Code darf mit `preload()`/`load()` nur `.tscn`- und `.gd`-Dateien daraus laden.

Eine LearnAgent-Runde oder ein Missionsschritt kann die Szene ändern. Die Änderungen sind einzelne,
geprüfte Schritte (`SceneChange`), nie eine ganze Datei:

| `op` | Felder |
|---|---|
| `add_node` | `parent`, `name`, `type` (nur Typen aus `NODE_TYPES`) |
| `set_property` | `node`, `property`, `value` (nur einfache Werte, siehe `value_problem`) |
| `remove_node` | `node` (nicht die Wurzel, nicht der Knoten mit dem Skript) |
| `connect` / `disconnect` | `signal`, `from_node`, `to_node`, `method` |

`LearningResponse.scene_preview` zeigt vor der Antwort, was dazukommt. `ReviewResult.scene_edits`
liefert die Änderungen erst nach einer richtigen Antwort. Der Client schreibt die Szene nur, wenn
sie seit der Anfrage gleich geblieben ist und der Code geschrieben wurde, und legt vorher eine
Sicherung unter „Ältere Versionen“ an.

## Schnittstelle (`/api/v1/`)

Jede Anfrage trägt den Gerätetoken im Header `Authorization: Bearer <token>`.

Die Inhalte sind die Pydantic-Modelle aus `protocol/` (`ChildProfile`, `ChildProfileList`,
`ChildProfileUpdate`, `LevelUnlock`, `ProgressUpdate`, `MissionList`, `Mission`, Fehler als
`ErrorMessage`).

| Methode | Pfad | Wer | Zweck |
|---|---|---|---|
| GET | `children/?group=…` | App, Lernserver | aktive Kinder, optional nach Gruppe |
| POST | `children/` | App, Lernserver | Profil anlegen (mehrfach senden ist harmlos) |
| GET, PATCH | `children/<id>/` | App, Lernserver | Profil lesen, Spitzname/Vorkenntnisse ändern |
| POST | `children/<id>/unlock/` | App, Lernserver | Level erhöhen (nie senken) |
| GET | `children/<id>/progress/` | App, Lernserver | Stand pro Fähigkeit |
| PUT | `children/<id>/progress/` | nur Lernserver | Stand pro Fähigkeit eintragen (Änderungen landen im Verlauf) |
| GET | `children/<id>/missions/` | App, Lernserver | Missionen für die Gruppe des Kindes + erledigte IDs (ohne Hinweise) |
| POST | `children/<id>/missions/<mission-id>/done/` | App, Lernserver | Mission als abgeschlossen melden (mehrfach harmlos) |
| GET | `missions/`, `missions/<mission-id>/` | nur Lernserver | aktive Missionen mit Lehrkraft-Hinweisen je Schritt |

Level senken, Fortschritt zurücksetzen und archivieren geht nur im Admin durch die Lehrkraft.

Lernserver-Protokoll für die App (gleicher Token): `GET health`, `POST sessions`,
`WS sessions/<id>/stream`, `POST sessions/<id>/hints`, `GET tasks/<id>`,
`POST tasks/<id>/submissions`, `POST exercises/<id>/submissions`, `GET progress?session_id=…`.

## Protokoll ändern

1. Modell in `protocol/src/learnharness_protocol/` anpassen.
2. `PROTOCOL_VERSION` erhöhen. Eine neue Hauptversion macht alte Clients inkompatibel.
3. Schemas neu erzeugen:

   ```bash
   cd protocol
   python -m learnharness_protocol.export_schema
   ```

4. Server, echten Client und Übungsserver anpassen.
