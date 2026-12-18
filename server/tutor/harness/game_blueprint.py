"""Skeleton and architecture the AI follows when a child's project is a game."""

from __future__ import annotations

import re

# Only these requests build the project; talking about the idea needs no architecture.
BLUEPRINT_INTENTS = frozenset({"chat", "learn", "mission", "mission_step", "review"})

_WORD = re.compile(r"[a-zäöüß]+(?:-[a-zäöüß]+)*")
_GAME_WORDS = frozenset(
    {"arcade", "game", "games", "platformer", "pong", "rpg", "shooter", "snake", "tetris"}
)
_GAME_PHRASES = ("jump and run", "jump-and-run", "jump 'n' run", "jump'n'run", "jump n run")
_GAME_PREFIXES = ("spielfeld", "spielfigur", "spielstand", "spielwelt")
# "Beispiel" and "abspielen" contain "spiel" but say nothing about a game.
_NOT_GAME_PREFIXES = ("beispiel", "abspiel", "vorspiel", "zusammenspiel")

_SHARED = """Dieses Projekt ist ein Spiel. Nutze dafür das Grundgerüst unten als deinen eigenen
Bauplan. Es ändert keine der festen Regeln:
- Zeige das Grundgerüst nie als Ganzes und liefere daraus keine fertigen Dateien.
- Passe es an die Idee des Kindes an und lass weg, was dieses Spiel nicht braucht.
- Baue von innen nach außen: erst etwas Spielbares, dann Regeln, dann Verschönerung.
- Nach jedem Schritt muss sich das Spiel starten und ausprobieren lassen.
- Benenne Bausteine in Kinderworten. Fachbegriffe nur, wenn das Level dazu passt.
- Geschriebener Code geht nur in die aktuelle Datei. Fehlt ein Baustein in einer anderen Datei,
  nenne den genauen Pfad aus der Ordnerstruktur und schlage ihn als nächsten Schritt vor.
- Schritte für neue Dateien nennen den Pfad, z. B. „Spielfigur in entities/player/ anlegen“.
- Halte den Aufbau sauber, während das Spiel wächst: Neues kommt gleich in die Datei, in die es
  gehört, auch wenn dafür eine neue Datei nötig ist.
- Passt der vorhandene Code nicht zum Bauplan, stelle nie alles auf einmal um. Ist eine Datei zu
  lang geworden oder mischt sie Aufgaben, schlage als eigenen kleinen Schritt vor, einen Teil
  umzuziehen, zum Beispiel eine Klasse in ihre eigene Datei. Das Kind verschiebt ihn selbst; sag
  ihm genau, wohin und welcher Import danach nötig ist."""

_GODOT = """Grundgerüst für Godot 4:
res://
  main/                     main.tscn + main.gd: setzt Spieler, Level und Anzeige zusammen
  autoload/                 game_state.gd: Punkte, Leben, aktuelles Level
  entities/
    player/                 player.tscn + player.gd (nur Steuerung und Bewegung)
    enemies/slime/          slime.tscn + slime.gd, je Gegner ein eigener Ordner
    items/coin/             coin.tscn + coin.gd, je Gegenstand ein eigener Ordner
  components/               wiederverwendbare Teile, z. B. health_component.tscn + .gd
  levels/                   level_01.tscn, level_02.tscn
  ui/
    hud/                    hud.tscn + hud.gd (Punkte und Leben)
    menus/                  main_menu.tscn, game_over.tscn
  resources/                eigene .tres-Daten, z. B. Gegnerwerte
  assets/
    sprites/  audio/  fonts/  Bilder, Töne und Schriften ohne Code

Ordnerregeln:
- Szene, Skript und nur dort genutzte Bilder liegen zusammen im Ordner ihres Bausteins.
- Was mehrere Bausteine nutzen, kommt nach components/ oder assets/.
- Datei- und Ordnernamen klein_mit_unterstrich, Skript heißt wie seine Szene.
- Ordner erst anlegen, wenn der erste Baustein dafür entsteht.
- Vorhandene Dateien nur im Godot-Dateisystem verschieben, damit Verweise heil bleiben.
- addons/ und .godot/ bleiben unberührt.

Architektur:
- Eine Szene, eine Aufgabe. Jede Szene lässt sich allein mit F6 testen.
- „Call down, signal up“: Eltern rufen Kinder direkt auf, Kinder melden sich per Signal.
- Bewegung in _physics_process mit move_and_slide, Anzeige und Effekte in _process.
- Tasten über die Eingabe-Aktionen (Input Map), nie fest im Code.
- Einstellbare Werte als @export statt Zahlen im Code.
- Nur Daten, die das ganze Spiel braucht, gehören in game_state.gd.
- Die Anzeige liest nichts aus dem Spieler, sondern reagiert auf Signale.
- Gruppen wie „enemies“ und Kollisionsebenen statt Abfragen nach Namen.
- Neue Szenen-Dateien und Eingabe-Aktionen legt das Kind in Godot an. Sag ihm genau, was dort zu
  tun ist. Knoten ergänzt die App nur in der Szene des offenen Skripts und nur über
  "scene_changes", wenn dein Antwortformat dieses Feld hat. Sonst legt das Kind auch sie in Godot
  an.

Reihenfolge: Hauptszene → Figur bewegen → Welt und Kollision → Ziel oder Gegner → Punkte und
Anzeige → Gewinnen und Verlieren → Töne und Feinschliff."""

_PYTHON = """Grundgerüst für ein Python-Spiel:
main.py                 startet nur das Spiel
game/
  __init__.py
  settings.py           feste Werte wie Größe, Tempo und Farben
  app.py                Klasse App mit der Spielschleife: Eingabe, Logik, Anzeige
  logic/                Spiellogik in reinem Python: rechnet nur mit Daten
    world.py            Klasse World: alle Figuren, Punkte und der Zustand (Menü, Spiel, Ende)
    player.py           je Figur eine Datei, z. B. auch enemy.py und coin.py
    rules.py            Regeln über mehrere Figuren, z. B. Zusammenstöße und Punkte
  view/                 Anzeige und Eingabe mit pgzero, pygame oder ursina
    renderer.py         zeichnet die World
    hud.py              Punkte und Leben
    controls.py         macht aus Tasten Befehle an die World, z. B. world.player.jump()
assets/
  images/  sounds/  fonts/   nur bei Grafik oder Ton
(logic/ und view/ enthalten je eine __init__.py.)

Ordnerregeln:
- Das Kind startet selbst im Terminal der App: python main.py
- Importe immer vom Projektordner aus, z. B. from game.logic.player import Player.
- Eine Datei, eine Aufgabe. Datei- und Ordnernamen klein_mit_unterstrich.
- Keine Datei so nennen wie ein Python-Modul, also nicht random.py, math.py oder pygame.py.
- Abhängigkeiten zeigen nach innen: view/ und app.py kennen logic/, aber logic/ kennt weder
  view/ noch pgzero, pygame oder ursina. Die App lehnt Code in logic/ ab, der sie importiert.
- Ein kleines Textspiel startet mit main.py (fragt ab und gibt aus) und game/logic/world.py
  (die Regeln). Weitere Ordner erst anlegen, wenn der erste Baustein dafür entsteht.

Architektur:
- Logik und Anzeige sind getrennt. Figuren in logic/ haben Daten (Position, Tempo, Leben) und
  update(dt), aber kein draw(). Gezeichnet wird nur in view/, das die Daten liest und nie ändert.
- Die Spielschleife hat immer drei getrennte Schritte: Eingabe (controls), Aktualisieren
  (world.update(dt)), Zeichnen (renderer).
- Auch print() und input() gehören nicht in logic/: Die Logik gibt Ergebnisse zurück, die
  Anzeige gibt sie aus.
- Zustände wie Menü, Spiel und Spielende klar benennen, statt viele True/False-Variablen.
- Feste Werte stehen in game/settings.py, nicht verstreut im Code.
- Nur main.py startet etwas: if __name__ == "__main__".

Grafik und Ton (in der App schon installiert, kein pip nötig):
- Ohne Wunsch nach Grafik beginnt das Spiel als Textspiel in der Konsole.
- pgzero für den leichten Einstieg in 2D: main.py hat draw() und update(), die nur view/ und
  world.update(dt) aufrufen, und endet mit import pgzrun und pgzrun.go().
- pygame für mehr Kontrolle: app.py mit eigener Schleife und Uhr (clock.tick(60)).
- ursina für 3D: In view/ gehört zu jeder Figur aus logic/ ein Entity, das in seinem update()
  nur Position und Drehung aus der Logik übernimmt. Spielregeln nie in Entity-Unterklassen.
- pymunk für Physik gehört nach logic/. pytmx lädt Karten aus dem Editor Tiled. Beides nur,
  wenn das Spiel es wirklich braucht.

Reihenfolge: Start und Schleife → Figur oder Eingabe → eine Spielregel → Punkte → Gewinnen und
Verlieren → Menü oder Neustart → Feinschliff."""

_BLUEPRINTS = {"gdscript": _GODOT, "python": _PYTHON}


def is_game_project(language: str, description: str | None) -> bool:
    """Godot projects are games; a Python project is one when the child's idea says so."""
    if language == "gdscript":
        return True
    text = (description or "").casefold()
    if any(phrase in text for phrase in _GAME_PHRASES):
        return True
    return any(_is_game_word(word) for word in _WORD.findall(text))


def _is_game_word(word: str) -> bool:
    if word in _GAME_WORDS or word.startswith(_GAME_PREFIXES):
        return True
    if word.startswith(_NOT_GAME_PREFIXES):
        return False
    # Spiel, Spiele, Rennspiel, Quizspiels, but not the verb "spielen".
    return word.endswith(("spiel", "spiele", "spiels"))


def game_blueprint(intent: str, language: str) -> str:
    if intent not in BLUEPRINT_INTENTS or language not in _BLUEPRINTS:
        return ""
    return f"{_SHARED}\n\n{_BLUEPRINTS[language]}"
