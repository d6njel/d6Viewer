# d6Viewer

Ein schneller, dunkler Bildbetrachter im Stil von „Windows Fotos“ für Linux (entwickelt unter Nobara/Fedora mit KDE Plasma und Dolphin).
Bild öffnen, mit den Pfeiltasten blättern, mit der Leertaste wieder schließen.

> **English summary:** d6Viewer is a fast, minimal, dark image viewer for Linux written in Python and PySide6 (Qt 6).
> It browses all images in a folder, supports zoom/pan/rotate, moves images to the trash with `Del`, and can be wired to
> the spacebar in Dolphin as a "quick look" action (experimental, not tested on every setup). The UI is in German.
> Install with `./install.sh` (no sudo, only touches `~/.local`). MIT licensed.

![Hauptansicht](docs/screenshots/hauptansicht.png)

| Gezoomt | Löschen-Rückfrage |
|---|---|
| ![Zoom](docs/screenshots/zoom.png) | ![Rückfrage](docs/screenshots/loeschen-rueckfrage.png) |

*Die Screenshots zeigen selbst erzeugte Beispielbilder.* Ohne geöffnetes Bild zeigt d6Viewer einen Hinweis: [Leerzustand](docs/screenshots/leer.png).

## Features

- Öffnet PNG, JPG, WEBP (auch animiert), BMP, GIF (auch animiert) und – wenn die Qt-Bildformat-Plugins vorhanden sind – TIFF, AVIF, HEIC, JXL.
- Blättert durch alle Bilder im selben Ordner (natürliche Reihenfolge: `bild2` vor `bild10`).
- Drehen, Zoomen (Mausrad an der Mausposition), Verschieben, Vollbild.
- Drehung dauerhaft speichern (JPEG verlustfrei, wenn `jpegtran` installiert ist, sonst mit leichter Neukomprimierung).
- Entf verschiebt das Bild in den Papierkorb, mit Rückfrage und optionalem „Diese Entscheidung merken“.
- Läuft nur einmal: Ein zweiter Start schickt das Bild an das schon offene Fenster.
- Optionale Schnellansicht-Aktion für Dolphin (und experimentell Nautilus).

## Installation

1. Abhängigkeiten installieren (Fedora/Nobara):

   ```
   sudo dnf install python3-pyside6 python3-pillow git
   ```

   Alternative ohne dnf-Pakete: `pip install --user PySide6 Pillow`.

   Optional, für verlustfreies Drehen von JPEGs: `sudo dnf install libjpeg-turbo-utils`.

2. Repository klonen:

   ```
   git clone https://github.com/d6njel/d6Viewer.git ~/d6Viewer
   cd ~/d6Viewer
   ```

3. Installieren:

   ```
   ./install.sh
   ```

Das Skript braucht **kein** sudo und ändert nur Dateien unter `~/.local`. Es fragt vorher, ob d6Viewer Standard-Bildbetrachter werden soll
und ob die Leertaste in Dolphin eingerichtet werden soll. Mehrfaches Ausführen ist unbedenklich. Der geklonte Ordner muss erhalten bleiben,
da die Verknüpfungen darauf zeigen. Fehlt etwas, nennt das Skript den passenden Befehl.

Starten: `viewer ~/Bilder/foto.jpg` (oder `d6viewer …`), auch mit einem Ordner.

## Bedienung und Tastenkürzel

Starten: `viewer ~/Bilder/foto.jpg` (oder `d6viewer …`), auch mit einem Ordner.

| Taste | Aktion |
|---|---|
| Leertaste, Esc | Schließen (Esc beendet zuerst das Vollbild) |
| ← / →, Bild↑ / Bild↓, Maus-Zurück/Vor | Vorheriges / nächstes Bild |
| Pos1 / Ende | Erstes / letztes Bild |
| R | 90° nach rechts drehen |
| Strg+R oder Umschalt+R | 90° nach links drehen |
| Strg+S | Drehung dauerhaft speichern |
| + / = , − | Vergrößern / Verkleinern |
| 0 | An Fenster anpassen |
| 1 | 100 % |
| Entf | Bild in den Papierkorb verschieben (auch Button 🗑 in der Leiste) |
| F11 | Vollbild an/aus |
| Mausrad | Zoom an der Mausposition |
| Ziehen mit der Maus | Bild verschieben |
| Doppelklick | Anpassen / 100 % |

**Drehen:** R dreht zunächst nur die Anzeige. Beim Weiterblättern oder Schließen fragt d6Viewer, ob die Drehung
dauerhaft gespeichert werden soll (mit „Meine Wahl merken“). Strg+S speichert sofort.
Animierte Bilder und sehr große, verkleinert angezeigte Bilder können nur angesehen werden.

**Löschen:** Entf verschiebt das Bild in den Papierkorb (nichts wird endgültig gelöscht; bei einem Link wird nur der Link entfernt).
Beim ersten Mal fragt d6Viewer nach. Mit dem Kästchen „Diese Entscheidung merken“ und „Papierkorb“ fragt er künftig nicht mehr.
Danach erscheint das nächste Bild (beim letzten Bild das vorherige). Eine ungespeicherte Drehung wird dabei verworfen.
Die Rückfrage wieder einschalten: `viewer --reset-trash-confirm`.

## Dolphin: Leertaste einrichten

> **Hinweis:** Die Auslösung per Leertaste ist **experimentell** und nicht auf allen Setups getestet. Dolphin belegt die Leertaste selbst; ob die Aktion sie übernimmt, konnte nicht automatisch geprüft werden. Zuverlässig sind die Alternativen unten.

Dolphin hat keine eingebaute Schnellansicht. d6Viewer bringt deshalb eine Aktion
**„Schnellansicht (d6Viewer)“** im Rechtsklick-Menü mit (nach der Installation vorhanden). Dieser Aktion kann man die Leertaste geben.

### Automatisch

Beim Installieren die Frage „Leertaste in Dolphin einrichten?“ mit `j` beantworten. Oder später (Dolphin vorher schließen):

```
python3 ~/d6Viewer/tools/dolphin_shortcut.py set Space
```

Alternative Tasten: `Shift+Space` (Umschalt+Leertaste). Entfernen: `... dolphin_shortcut.py remove`.

### Von Hand (zuverlässig)

1. Dolphin öffnen.
2. Menü **Einstellungen → Kurzbefehle festlegen…**
3. Oben im Suchfeld „Schnellansicht“ eingeben.
4. Bei „Schnellansicht (d6Viewer)“ auf **Benutzerdefiniert** klicken und die Leertaste drücken.
5. Bei der Warnung „Kürzel schon vergeben“ ggf. bestätigen, dann **OK**.

### Wenn die Leertaste nicht klappt

Dolphin benutzt die Leertaste selbst (Datei markieren, Suche). Ob Dolphin sie für die Aktion freigibt, konnte nicht automatisch geprüft werden. Dann:

1. **Umschalt+Leertaste** als Kürzel verwenden.
2. **Enter** oder **Doppelklick** auf ein Bild (wenn d6Viewer Standardprogramm ist).
3. Rechtsklick → **Schnellansicht (d6Viewer)**.

Ist der Viewer schon offen und du löst die Schnellansicht für dasselbe Bild nochmal aus, schließt er sich. Bei einem anderen Bild zeigt er dieses.

## Nautilus (experimentell, ungetestet)

Ist Nautilus (GNOME-Dateien) installiert, richtet `install.sh` zusätzlich ein:
ein Skript mit Kürzel **F3** und, falls das Paket „sushi“ nicht installiert ist, eine Brücke, die die Leertaste von Nautilus an d6Viewer weiterleitet.
Ist „sushi“ da, bleibt die Leertaste dort belegt (`sudo dnf remove sushi` gibt sie frei).
Das ist **experimentell und ungetestet**, da Nautilus beim Entwickeln nicht verfügbar war.

## Als Standardprogramm festlegen

- Beim Installieren mit `j` bestätigen, **oder**
- Systemeinstellungen → Standard-Anwendungen → Bildbetrachter, **oder**
- Rechtsklick auf ein Bild → Öffnen mit → Andere Anwendung → d6Viewer → „Immer“ ankreuzen.

## Probleme und Lösungen

- **Das Fenster kommt nicht nach vorne (Wayland):** Unter Wayland dürfen schon laufende Fenster nicht immer in den Vordergrund springen. Dann blinkt der Eintrag in der Taskleiste – einfach anklicken. Neu gestartete Fenster bekommen den Fokus normal.
- **Leertaste markiert nur die Datei in Dolphin:** Das Kürzel ist nicht gesetzt oder wurde nicht übernommen. Siehe Abschnitt „Dolphin“ oben (von Hand einrichten oder Umschalt+Leertaste).
- **„Bild kann nicht geöffnet werden“:** Die Datei ist beschädigt oder das Format unbekannt.
- **Drehung speichern ist grau:** Mouseover zeigt den Grund (z. B. schreibgeschützt, animiert).
- **Dateien auf Netzlaufwerken (smb://):** Es wird nur das einzelne Bild angezeigt, Blättern geht nicht.
- **Befehl `viewer` nicht gefunden:** Neues Terminal öffnen oder abmelden und anmelden (`~/.local/bin` muss im Pfad sein).

## Deinstallation

```
cd ~/d6Viewer && ./uninstall.sh
```

Entfernt alle Verknüpfungen und stellt die früheren Standardprogramme wieder her. Der Ordner selbst bleibt erhalten und kann danach gelöscht werden.

## Tests ausführen

```
cd ~/d6Viewer && QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v
```

Weitere Dokumentation zur Architektur: [docs/PLAN.md](docs/PLAN.md).

## Lizenz

[MIT](LICENSE) – Copyright (c) 2026 d6njel
