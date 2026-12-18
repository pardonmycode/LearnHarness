# Betrieb des Servers

[← Zur Übersicht](README.md)

Alles, was man braucht, um Verwaltung und Lernserver zu betreiben: Start, Zugänge, KI-Anbieter,
Sicherung. Was der Server kann, steht in [Funktionen](FUNKTIONEN.md), wie er gebaut ist in
[Server](SERVER.md).

Die Befehle gelten im Repository-Stamm. Unter Windows `.\.venv\Scripts\python.exe` statt
`.venv/bin/python` schreiben; unter Linux braucht `docker` meist `sudo` davor, außer der Benutzer
ist in der Gruppe `docker`.

## Einrichtung im Klassenraum

1. **Server starten** (Docker, siehe unten) und in `server/.env` die nötigen KI-Schlüssel eintragen.
2. Im Admin **KI-Einstellungen** öffnen: Anbieter und Modell wählen, speichern, „Verbindung testen“.
3. **Gruppen** und optional **Missionen** anlegen.
4. Jeden Kinder-PC verbinden: in der App **Lehrkraft-Bereich → Zentrale Verwaltung** Adresse und
   Namen eintragen, **Zugang anfragen** klicken und den PC im Admin unter **Wartende Geräte**
   genehmigen (gleicher Code auf beiden Seiten). Lernserver-Adresse in den Einstellungen und
   Adresse der Verwaltung müssen gleich sein, sonst schickt die App ihren Token nicht mit.
5. Kinder melden sich mit ihrem Spitznamen an und öffnen ihr Projekt.

Für HTTPS einen Proxy (z. B. Caddy) vor den Server setzen und `DJANGO_SECURE=1` sowie
`DJANGO_CSRF_TRUSTED_ORIGINS=https://…` setzen. Ohne HTTPS geht der Gerätetoken im Klartext
durchs Schulnetz; Caddy mit eigener Zertifizierungsstelle (`tls internal`) reicht dafür.

## Absichern, wenn der Server aus dem Internet erreichbar ist

- **Nur über den Proxy oder Tunnel erreichbar machen:** `daphne -b 127.0.0.1` (so steht es in
  der Vorlage [`learnharness-server.service`](../server/deploy/learnharness-server.service)).
  Mit `DJANGO_SECURE=1` vertraut der Server dem Kopf `X-Forwarded-Proto`; den darf dann
  niemand anderes als der Proxy setzen können.
- **Admin-Anmeldung:** nach 5 falschen Passwörtern ist ein Benutzername 15 Minuten gesperrt.
  Trotzdem lange Passwörter verwenden. `/admin/`, `/uebersicht/` und `/ki/` am besten nur im
  Schulnetz oder hinter einer zusätzlichen Anmeldung des Proxys anbieten.
- **HTTPS erzwingen:** `DJANGO_SSL_REDIRECT=1`, HSTS-Dauer über `DJANGO_HSTS_SECONDS`
  (Standard ein Tag). `/api/v1/health` bleibt ohne Umleitung.
- **Prüfen:** `python manage.py check --deploy` meldet fehlende Einstellungen; die CI führt es mit
  Produktionswerten aus.
- **Gerätetoken:** Jeder genehmigte PC darf alle Kinder sehen, umbenennen und ihr Level
  heben, denn Kinder wechseln die Plätze. Jede solche Änderung steht mit dem Namen des PCs im
  Verlauf des Kindes. Bei Missbrauch den PC im Admin unter **API-Clients** deaktivieren.
- **Geräte genehmigen:** Der vierstellige Code im Admin **muss** zu dem am PC passen. Eine
  Anfrage namens „PC 3“ kann jeder stellen, der den Server erreicht.

## Lokal ausprobieren (SQLite)

```bash
cd server
export DJANGO_DEBUG=1            # PowerShell: $env:DJANGO_DEBUG = "1"
../.venv/bin/python manage.py migrate
../.venv/bin/python manage.py createsuperuser
../.venv/bin/python manage.py runserver 0.0.0.0:8000
```

Danach: Admin `http://localhost:8000/admin/`, Übersicht `/uebersicht/`, Prompts `/ki/prompts/`.
Nur zum Ausprobieren von Prompts gibt es den [Teststand](TESTSTAND.md).

## Mit Docker (PostgreSQL)

```bash
cp server/.env.example server/.env          # Werte eintragen: Secret Key, Passwort, KI-Schlüssel
docker compose -f server/docker-compose.yml up -d --build
docker compose -f server/docker-compose.yml exec web python manage.py createsuperuser
docker compose -f server/docker-compose.yml logs -f web                 # Protokoll ansehen
git pull && docker compose -f server/docker-compose.yml up -d --build   # Update, Migrationen laufen beim Start
```

Gestartet wird mit `daphne` (HTTP und WebSocket), im Docker-Image automatisch.

## Ohne Docker (Linux, z. B. für die Claude-CLI)

Der Anbieter **Claude (Claude-CLI)** braucht das Programm `claude` und dessen Anmeldung; beides
gibt es im Container nicht. Dann bleiben nur Datenbank und Sicherung in Docker, und der Webserver
läuft als normaler Benutzer. Die Vorlagen liegen in [`server/deploy/`](../server/deploy/):

1. [`docker-compose.local.yml`](../server/deploy/docker-compose.local.yml) und
   [`server-local.env.example`](../server/deploy/server-local.env.example) nach
   `~/.config/learnharness/` kopieren (die zweite als `server-local.env`). Die erste gibt die
   Datenbank nur für den Rechner frei, die zweite ersetzt `POSTGRES_HOST=db` aus `server/.env`.
2. Nur Datenbank und Sicherung starten; ein laufender `web`-Container wird entfernt:

   ```bash
   docker compose -f server/docker-compose.yml rm -sf web
   docker compose -f server/docker-compose.yml -f ~/.config/learnharness/docker-compose.local.yml up -d db backup
   ```

   Später immer `db backup` dazuschreiben, sonst startet der `web`-Container wieder und belegt
   Port 8000.
3. [`learnharness-server.service`](../server/deploy/learnharness-server.service) nach
   `~/.config/systemd/user/` kopieren, `REPO` und `VENV` ersetzen, dann:

   ```bash
   systemctl --user daemon-reload
   systemctl --user enable --now learnharness-server
   sudo loginctl enable-linger "$USER"   # optional: läuft ab dem Hochfahren, ohne Anmeldung
   ```

4. Die Claude-CLI für denselben Benutzer anmelden (`claude auth login`) und im Admin den Anbieter
   **Claude (Claude-CLI, ohne API-Schlüssel)** wählen.

Im Alltag:

```bash
systemctl --user status learnharness-server                # läuft er?
journalctl --user -u learnharness-server -f                # Protokoll
git pull && systemctl --user restart learnharness-server   # Update, Migrationen beim Start
```

`manage.py` braucht dann dieselben Umgebungsvariablen wie der Dienst:
`set -a; . server/.env; . ~/.config/learnharness/server-local.env; set +a` vorher ausführen.

## KI-Anbieter

Im Admin unter **Lernserver (KI) › KI-Einstellungen**. Umschalten wirkt sofort, ohne Neustart
und ohne Änderung an den Kinder-PCs.

| Anbieter | Einstellung im Admin | Schlüssel in `server/.env` |
|---|---|---|
| Lokales Modell (vLLM) | Adresse, z. B. `http://ki-pc:8001/v1`, und Modellname wie beim vLLM-Start | `VLLM_API_KEY` nur bei `--api-key` |
| Claude (Anthropic) | Modell (Standard `claude-opus-5-5`), Denkaufwand (Standard niedrig) | `ANTHROPIC_API_KEY` |
| Claude (Claude-CLI, ohne API-Schlüssel) | dieselben Felder wie Claude | keiner: `claude auth login` für den Benutzer des Servers |
| ChatGPT (OpenAI) | Modellname | `OPENAI_API_KEY` |

„Verbindung testen“ prüft die **gespeicherten** Einstellungen. Bei Claude-Modellen, die es
unterstützen, leitet der Server abgelehnte Anfragen automatisch an ein Ersatzmodell weiter.

**Claude-CLI:** Der Server ruft für jede Anfrage `claude -p` auf (ohne Werkzeuge, Einstellungen,
MCP-Server und gespeicherte Sitzung) und nutzt das angemeldete Claude-Konto, z. B. ein Pro- oder
Max-Abo; es gelten dessen Nutzungslimits. Liegt `claude` nicht im `PATH`, gehört der Pfad als
`CLAUDE_CLI_PATH` in `server/.env`. Ein gesetzter `ANTHROPIC_API_KEY` wird an die CLI nicht
weitergegeben, damit sie wirklich über das Konto läuft.

## Gerätetokens

Am einfachsten verbindet sich ein PC selbst über **Zugang anfragen** (siehe oben); der Token wird
dabei nie angezeigt. Von Hand im Admin unter „API-Zugänge“ oder im Ordner `server`:

```bash
../.venv/bin/python manage.py create_api_token "PC Raum 12"                      # Kinder-PC
../.venv/bin/python manage.py create_api_token "Lernserver" --kind learnserver   # externer Lernserver
```

Im Docker-Betrieb: `docker compose -f server/docker-compose.yml exec web python manage.py
create_api_token "PC Raum 12"`. Der Token wird nur einmal angezeigt und nur als Hash gespeichert;
ein verlorener Token wird im Admin mit „Neuen Token erzeugen“ ersetzt. Ohne gültigen Token
antwortet der Lernserver nicht (`TUTOR_REQUIRE_TOKEN=0` schaltet das ab).

## Datensicherung

Der Dienst `backup` sichert die Datenbank täglich um `BACKUP_TIME` (Standard 02:30, Zeitzone
`TZ`) mit `pg_dump -Fc` nach `server/backups/` und löscht Sicherungen, die älter als
`BACKUP_KEEP_DAYS` Tage sind (Standard 14). Das Skript ist `server/scripts/backup.sh`. Den Ordner
`server/backups/` zusätzlich auf ein anderes Gerät kopieren, sonst hilft die Sicherung nicht,
wenn die Festplatte ausfällt.

```bash
# Sofort sichern (z. B. vor einem Update)
docker compose -f server/docker-compose.yml exec backup sh /usr/local/bin/backup.sh once
# Inhalt einer Sicherung prüfen
docker compose -f server/docker-compose.yml exec backup pg_restore --list /backups/<datei>.dump
# Wiederherstellen (überschreibt die Datenbank): Webdienst anhalten, einspielen, starten
docker compose -f server/docker-compose.yml stop web
docker compose -f server/docker-compose.yml exec backup sh -c \
  'PGPASSWORD="$POSTGRES_PASSWORD" pg_restore -h db -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner /backups/<datei>.dump'
docker compose -f server/docker-compose.yml start web
```

Ohne Docker-Webdienst statt `stop web`/`start web` den systemd-Dienst anhalten und starten.

## Einstellungen in `server/.env`

Vorlage: [`server/.env.example`](../server/.env.example).

| Variable | Bedeutung |
|---|---|
| `DJANGO_SECRET_KEY` | Langer Zufallswert (Pflicht) |
| `DJANGO_ALLOWED_HOSTS` | Hostnamen des Servers, z. B. `learnserver,localhost` |
| `DJANGO_SECURE`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Hinter einem HTTPS-Proxy |
| `DJANGO_SSL_REDIRECT`, `DJANGO_HSTS_SECONDS` | HTTPS erzwingen (nur mit `DJANGO_SECURE=1`) |
| `POSTGRES_*` | Datenbank |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `VLLM_API_KEY` | KI-Schlüssel (nur die benötigten) |
| `CLAUDE_CLI_PATH` | Pfad zum Programm `claude`, nur falls es nicht im `PATH` liegt |
| `TUTOR_REQUIRE_TOKEN` | `1` = Lernserver nur mit Gerätetoken (empfohlen) |
| `TUTOR_AI_CALLS_PER_DEVICE`, `TUTOR_AI_CALLS_TOTAL` | KI-Aufrufe pro Minute je PC (60) und für den ganzen Server (300); je Kind im Admin |
| `BACKUP_TIME`, `BACKUP_KEEP_DAYS`, `TZ` | Datensicherung |
