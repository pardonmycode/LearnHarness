# Funktionen

[← Zur Übersicht](README.md)

Was die App für Kinder und der Server für Lehrkräfte kann. Einrichtung und Betrieb stehen in
[Betrieb](BETRIEB.md).

## Die App

### Anmeldung und Profile
- Anmeldung mit **Spitznamen** und Vorkenntnissen, ohne Passwort und ohne echten Namen.
- Mehrere Kinder können einen PC nutzen; jedes Profil hat eigenes Level, Fortschritt und Missionen.
- Mit verbundener Verwaltung werden Profile und Level beim Start abgeglichen (siehe unten).

### Editor für GDScript
- Öffnet nur ein ausdrücklich gewähltes Godot-Projekt und darin nur `*.gd`-Dateien
  (Pfadschutz gegen Dateien außerhalb des Projekts).
- Projektauswahl auch aus Godots eigener Projektliste und „Zuletzt verwendete Projekte“.
- Skriptbaum, der sich automatisch aktualisiert, wenn in Godot Skripte angelegt oder gelöscht
  werden.
- Syntaxhervorhebung für GDScript, Zeilennummern, Suchen/Ersetzen, „Gehe zu Zeile“.
- Atomisches Speichern, Erkennung von Änderungen aus Godot (Konfliktdialog statt Überschreiben),
  optional automatisches Speichern.
- Sicherungen und Wiederherstellung nach einem Absturz; ältere Versionen ansehen.
- „Skript mit Godot prüfen“ (F6) und „Fehler aus dem Godot-Log holen“ → Problembereich mit
  Sprung zur Zeile.

### Lern-Tabs (rechts)

| Tab | Was das Kind dort tut |
|---|---|
| **LearnAgent** | Wünscht sich ein Feature („Meine Figur soll springen“). Der Agent stellt eine Übung (Auswahl oder Lücken) passend zu Level 1–10; erst nach der richtigen Antwort wird kleiner, kommentierter Code in die offene Datei geschrieben. Schwerpunkt wählbar oder automatisch die schwächste Fähigkeit. „Änderungen anzeigen“ zeigt, was geschrieben wurde. |
| **Missionen** | Größere Ziele in Schritten (z. B. „Baue einen Doppelsprung!“, Fortschritt „2 von 4“). Missionen der Lehrkraft stehen unter „Von deiner Lehrkraft“, eigene Wünsche plant die KI. Der letzte Schritt ist immer: in Godot ausprobieren. |
| **Code verstehen** | Code markieren → „Diesen Code erklären“ oder Rechtsklick „Erklär mir das“. Vorgeschlagene Fragen wie „Was macht `velocity.x = speed`?“, kindgerechte Erklärung, danach eine Verständnisfrage. |
| **Tutor** | Chat mit dem Lernbegleiter; antwortet mit Fragen und Hinweisen statt Lösungen, gestaffelte Hinweise zur Aufgabe. |
| **Fortschritt** | Stand je Fähigkeit (Noch nicht begonnen · Mit Hilfe · Fast selbstständig · Sicher), ohne Punktestand. |

### Lehrkraft-Bereich in der App
**Bearbeiten → Lehrkraft-Bereich …** (mit Passwort; bis eine Lehrkraft es über „Passwort
ändern …“ ändert, gilt ein Standardpasswort – bitte vor dem Einsatz mit Kindern ändern). Das
Standardpasswort ist **gewollt**: Die App soll ohne Einrichtung sofort nutzbar sein. Es steht im
öffentlichen Quelltext und kehrt zurück, wenn jemand das gespeicherte Passwort löscht; es schützt
also nur vor neugierigen Kindern. Verbindliche Grenzen setzt der Server:
- Level setzen oder senken, Fortschritt zurücksetzen, Profile löschen (nur ohne zentrale
  Verwaltung – sonst passiert das im Admin).
- **Zentrale Verwaltung …**: Serveradresse, Name des PCs und „Zugang anfragen“ (oder ein
  vorhandener Gerätetoken) sowie optional die Gruppe dieses PCs. Nach dem Speichern, Genehmigen
  oder Trennen verbindet sich die App sofort neu, ohne Neustart.

### Weitere Bedienung
- Einstellungen: Lernserver-Adresse, Schriftgröße, helles/dunkles Design, automatisches Speichern,
  Änderungsansicht nach dem LearnAgent.
- Kurzanleitung (F1), technische Details (Verbindung, Protokollversion, Sitzung).
- Verbindungsstatus mit automatischem Wiederverbinden; ohne Server bleibt der Editor voll
  nutzbar, es geht kein Code verloren.
- Eingebauter **Übungsserver** (`--fake-server`), um alles ohne Server und ohne KI auszuprobieren.

### Tastenkürzel

| Kürzel | Aktion |
|---|---|
| Strg+O | Godot-Projekt öffnen |
| Strg+Umschalt+N | Neues GDScript |
| Strg+S | Speichern |
| Strg+F / Strg+H | Suchen / Suchen und ersetzen |
| Strg+G | Gehe zu Zeile |
| F6 | Skript mit Godot prüfen |
| F1 | Kurzanleitung |

## Für Lehrkräfte (Server)

Alles im Browser unter `http://SERVER:8000/admin/` (Anmeldung als Mitarbeiter). Einrichtung und
Betrieb: [Betrieb](BETRIEB.md).

- **Kinder und Gruppen:** Spitzname, Vorkenntnisse, freigeschaltetes Level (auch senken),
  Gruppe, archivieren/reaktivieren, „Nächstes Level freischalten“, „Fortschritt zurücksetzen“.
- **Gruppenübersicht** `/uebersicht/`: Tabelle Kinder × Fähigkeiten mit Farbe und Text, Level,
  „Zuletzt gesehen“; Filter nach Gruppe; **CSV-Export**.
- **Verlauf pro Kind** `/uebersicht/kind/<id>/`: Entwicklung jeder Fähigkeit mit Datum,
  Level-Verlauf, abgeschlossene Missionen, Zeitraumfilter, **Drucken / als PDF speichern**
  (z. B. fürs Elterngespräch) und **CSV-Export**.
- **Missionen:** anlegen mit Titel, Ziel, 1–8 Schritten (Verstehen, Lernen, Üben, In Godot
  ausprobieren) und je Schritt einem **Hinweis für die KI**, den das Kind nicht sieht; Gruppen
  zuweisen (leer = alle); Anzeige, wie viele Kinder sie geschafft haben.
- **Wartende Geräte:** PCs, die in der App „Zugang anfragen“ geklickt haben, mit einem
  4-stelligen Code. Steht in der App derselbe Code, genügt ein Klick auf **Genehmigen**; die
  App ist dann verbunden. Anfragen verfallen nach 15 Minuten.
- **API-Zugänge:** ein Gerätetoken pro PC (wird nur einmal angezeigt, nur als Hash gespeichert),
  Token erneuern, Zugang sperren.
- **KI-Einstellungen**, **Prompt-Übersicht** und **KI-Protokoll** – siehe nächster Abschnitt.
- **Lernsitzungen:** wer wann mit welchem Projekt gelernt hat, mit Link zu den KI-Anfragen.
- **Datensicherung:** täglicher `pg_dump` mit Aufbewahrungsfrist (Docker-Dienst `backup`).

### Abgleich mit der App
- Beim Start der App (vor der Anmeldung): ausstehende Level-Freischaltungen und erledigte
  Missionen senden, neue lokale Profile hochladen, Profile und Level vom Server übernehmen,
  gelöschte/archivierte Kinder entfernen.
- Ohne Netz lernt das Kind mit dem Stand auf dem PC weiter; Ausstehendes wird später gesendet.

### Übersicht und Verlauf im Detail
- Jede Zelle der Gruppenübersicht zeigt den Stand als Text und Farbe (0 Noch nicht begonnen,
  1 Mit Hilfe, 2 Fast selbstständig, 3 Sicher). `/uebersicht/<gruppen-id>/` zeigt eine Gruppe,
  `/uebersicht/ohne-gruppe/` Kinder ohne Gruppe. Der CSV-Export nutzt Semikolon und UTF-8 und
  öffnet sich direkt in Excel.
- Der Verlauf entsteht automatisch: jede Änderung einer Fähigkeit (vom Lernserver), jede
  Level-Änderung (App oder Admin) und jede abgeschlossene Mission wird mit Zeitpunkt gespeichert.
- Missionen haben eine feste Kennung (z. B. `doppelsprung`). Die App zeigt sie unter „Von deiner
  Lehrkraft“, auch offline aus der letzten Kopie, und meldet abgeschlossene Missionen zurück.
- Archivieren statt Löschen behält den Verlauf; echtes Löschen geht im Admin.

## KI und Harness: keine fertigen Lösungen

Welche KI antwortet, wählt die Lehrkraft im Admin ([KI-Anbieter](BETRIEB.md#ki-anbieter)). Der
Harness in `server/tutor/harness/` sorgt dafür, dass die Kinder keine fertigen Lösungen bekommen:

- **Feste Regeln** im System-Prompt: kurz, kindgerecht, auf Deutsch, Fragen statt Lösungen, keine
  persönlichen Daten. Eigene Anweisungen der Lehrkraft werden angehängt, heben die Regeln nicht auf.
- **Eingaben der Kinder** stehen in `<kind>…</kind>`, Projektcode in `<code>…</code>`; die KI
  behandelt sie als Inhalt, nicht als Anweisung.
- **Code-Filter beim Streamen:** Code mit mehr als N Zeilen am Stück (mit oder ohne Codeblock)
  wird ersetzt, bevor das Kind ihn sieht (Standard 3).
- **Übungen** liefert die KI als JSON mit Aufgabe und Lösung getrennt; das Kind bekommt nur die
  Aufgabe, die Antwort prüft der Server selbst.
- **Code nach richtiger Antwort** bleibt bis dahin auf dem Server, ändert höchstens N Zeilen der
  geöffneten Datei (Standard 12) und nur diese Datei. Bei Verstoß ein zweiter Versuch, sonst kein Code.
- **Kostenbremse:** höchstens N Anfragen pro Kind und Minute (Standard 12).
- Alle Grenzen sind in den KI-Einstellungen einstellbar.

### Überblick über die Prompts
- **`/ki/prompts/`** zeigt für jeden Zweck (Chat, Hinweis, Code verstehen, LearnAgent, Mission,
  Missionsschritt, Code-Prüfung) den vollständigen System-Prompt bei wählbarer Lernstufe und
  Vorkenntnissen, das verlangte JSON-Format und eine Beispielnachricht.
- **KI-Protokoll** (Admin): jede Anfrage mit System-Prompt, Nachrichten, Rohantwort der KI,
  dem, was beim Kind ankam, Eingriffen des Harness, Tokens und Dauer. Filter „Harness hat
  eingegriffen“ zeigt abgefangene Lösungen.

## Datenschutz

- Gespeichert werden nur **Spitznamen**, Vorkenntnisse, Level, Stand je Fähigkeit und Verlauf –
  keine echten Namen. Die Zuordnung Spitzname → Kind kennt nur die Lehrkraft.
- Das KI-Protokoll enthält, was die Kinder schreiben. Es wird nach 30 Tagen gelöscht
  (einstellbar) und lässt sich ganz abschalten; dann werden nur Tokens und Dauer gezählt. Nach
  derselben Frist verschwinden Lernsitzungen ohne Aktivität samt ihren Übungen, Antworten und
  erzeugtem Code sowie die Kurzfassungen der Projektideen.
- Sicherungen enthalten alles weiter, bis sie nach `BACKUP_KEEP_DAYS` gelöscht werden.
- Bei Claude oder ChatGPT gehen Nachrichten und Code-Ausschnitte an den jeweiligen Anbieter; mit
  vLLM bleibt alles im eigenen Netz.
- API-Schlüssel liegen nur in `server/.env`, nie auf den Kinder-PCs.
- „Fortschritt zurücksetzen“ löscht auch den Verlauf. Die App protokolliert keine Code- oder
  Chatinhalte; Logs und Sicherungen liegen im AppData-Ordner des Windows-Benutzers (unter Linux
  in `~/.local/share/LearnHarness/`).

## Windows und Linux

Einmal die Systembibliotheken für Qt installieren (Debian/Ubuntu; auf einem normalen Desktop
sind sie meist schon da, außer `libxcb-cursor0`). Für die fertig gebaute App gilt dasselbe,
nur ohne `python3-venv`:

```bash
sudo apt install python3-venv libegl1 libgl1 libxkbcommon0 libfontconfig1 libglib2.0-0 \
  libdbus-1-3 libgssapi-krb5-2 libxcb-cursor0
```

Ohne `libxcb-cursor0` startet die App auf X11-Desktops (z. B. Linux Mint) nicht und meldet
`Could not load the Qt platform plugin "xcb"`.

Unterschiede zu Windows, die die App selbst berücksichtigt:

| | Windows | Linux |
|---|---|---|
| Godot-Projektliste (`projects.cfg`) | `%APPDATA%\Godot` | `~/.config/godot` (bzw. `$XDG_CONFIG_HOME/godot`) |
| Godot-Log eines Spiels | `%APPDATA%\Godot\app_userdata\<Projekt>\logs` | `~/.local/share/godot/app_userdata/<Projekt>/logs` |
| Godot-Programm für F6 | Einstellungen, sonst `godot` aus dem PATH | Einstellungen, sonst automatisch `godot4`/`godot` aus dem PATH |
| Groß-/Kleinschreibung in Dateinamen | egal (`Player.gd` = `player.gd`) | zählt (`Player.gd` ≠ `player.gd`) |
| Einstellungen der App | Registry (`HKCU\Software\LearnHarness`) | `~/.config/LearnHarness/` |
| Sicherungen, Logs, Wiederherstellung | `%APPDATA%\LearnHarness\LearnHarnessClient` | `~/.local/share/LearnHarness/LearnHarnessClient/` |

Pfade vom Server oder von einem Windows-PC (`scripts\player.gd`) versteht die App auf beiden
Systemen; `..\` gilt auch unter Linux als Versuch, das Projekt zu verlassen.
