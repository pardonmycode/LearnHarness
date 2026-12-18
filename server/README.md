# LearnHarness-Verwaltung und Lernserver

Django-Projekt mit zwei Apps: `children/` verwaltet Kinder, Gruppen, Fortschritt, Missionen und
Geräte; `tutor/` ist der Lernserver mit KI-Harness. Die Lern-App spricht mit demselben Server.

| Thema | Dokument |
|---|---|
| Einrichten und betreiben (SQLite, Docker, ohne Docker, Tokens, Sicherung) | [docs/BETRIEB.md](../docs/BETRIEB.md) |
| Was der Server für Lehrkräfte kann, Harness, Datenschutz | [docs/FUNKTIONEN.md](../docs/FUNKTIONEN.md) |
| Aufbau des Codes | [docs/SERVER.md](../docs/SERVER.md) |
| API unter `/api/v1/` | [docs/PROTOKOLL.md](../docs/PROTOKOLL.md#schnittstelle-apiv1) |
| Prüfen und testen | [docs/ENTWICKLUNG.md](../docs/ENTWICKLUNG.md#prüfen) |

Vorlagen für den Betrieb ohne Docker liegen in [`deploy/`](deploy/).
