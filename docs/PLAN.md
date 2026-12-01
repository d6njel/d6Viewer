# d6Viewer – Architektur & Umsetzungsplan

Stand: 2026-12-01 · Erstellt vom Advisor (Opus) · Umsetzung durch Worker (Sonnet) **strikt nach diesem Plan**.

Minimalistischer, dunkler Bildbetrachter im Stil von "Windows Fotos" für Nobara Linux (Fedora 44, KDE Plasma 6 / Dolphin, optional GNOME / Nautilus, Wayland + X11). Zielgruppe sind Einsteiger → alle Texte in der App, im Installer und in der Anleitung auf **Deutsch**, einfach formuliert.

---

## 0. Ist-Zustand des Systems (geprüft per Bash)

| Komponente | Status |
|---|---|
| Python | 3.14.10 |
| PySide6 (python3-pyside6, dnf) | 6.11.2 installiert, Import ~0,06 s |
| PyQt6 | fehlt (nicht nötig) |
| GTK4 + python3-gobject | installiert (nur für optionale Nautilus-Brücke via Gio) |
| dbus-python | installiert (wird **nicht** benutzt) |
| Pillow (python3-pillow) | 12.3.0 installiert |
| qt6-qtimageformats, kf6-kimageformats | installiert → Qt liest PNG, JPEG, WEBP (inkl. animiert), BMP, GIF, AVIF, HEIC, JXL, TIFF … |
| Dolphin | 26.08.3, enthält `ServiceMenuShortcutManager` → **Service-Menü-Aktionen können eigene Tastenkürzel bekommen** |
| qdbus / qdbus-qt6 / gdbus / kwriteconfig6 | vorhanden |
| Nautilus, nautilus-python | **nicht installiert** (in Repo verfügbar) |
| jpegtran (libjpeg-turbo-utils) | **nicht installiert**, in Repo verfügbar → für verlustfreies JPEG-Drehen empfohlen |
| exiftool, piexif | fehlen (werden nicht gebraucht, eigener EXIF-Patcher) |
| pytest | fehlt → Tests mit `unittest` |
| Befehl `viewer` | existiert noch nicht → darf als Alias angelegt werden |
| Session | Wayland, KDE |
| ~/.local/share/kxmlgui5/dolphin/dolphinui.rc | existiert, enthält aktuell **keine** Space-Belegung |

### Technologie-Entscheidung
- **Python 3 + PySide6 (Qt 6)** – bereits installiert, schneller Start, native Wayland/X11-Unterstützung, Bilddekodierung inkl. EXIF-Autorotation (`QImageReader.setAutoTransform(True)`), Animationen via `QMovie`, alle Formate via Qt-Plugins.
- **Pillow** nur für: EXIF-Orientierung lesen beim Speichern, Speichern gedrehter PNG/WEBP/BMP und als JPEG-Fallback.
- **jpegtran** (optional, empfohlen) für verlustfreies JPEG-Drehen.
- **Single-Instance über `QLocalServer`/`QLocalSocket`** (Unix-Socket in `$XDG_RUNTIME_DIR`), kein dbus-python (vermeidet Konflikt GLib-Loop vs. Qt-Loop).
- Keine pip-Pakete nötig. Keine Root-Installation – alles unter `~/.local`.

---

## 1. Ehrliche Bewertung: Leertaste im Dateimanager

### Dolphin (Hauptziel)
- Dolphin hat **keinen** eingebauten "Quick Look". Dolphins Auswahl ist **nicht** per D-Bus abfragbar (die D-Bus-Schnittstelle kennt nur Fenster/URLs, nicht die Auswahl). Eine globale KDE-Tastenkombination auf "Leertaste" wäre fatal (Leertaste würde systemweit beim Tippen fehlen) → **ausgeschlossen**.
- **Beste realistische Lösung:** ein **KIO-Service-Menü** (`~/.local/share/kio/servicemenus/d6viewer-quickview.desktop`, `MimeType=image/*`, `Exec=… --toggle %f`). Dolphin (ab 23.x, hier 26.08 bestätigt durch `ServiceMenuShortcutManager`) listet Service-Menü-Aktionen unter *Einstellungen → Kurzbefehle festlegen…* und erlaubt, ihnen ein Tastenkürzel zu geben. Dolphin übergibt die aktuelle Auswahl automatisch als `%f` → kein Abfragen der Auswahl nötig, Wayland-unabhängig.
- **Risiko Leertaste:** Dolphin nutzt Leertaste intern (Element an-/abwählen im Tastatur-Fokus, langes Drücken = Auswahlmodus, Leerzeichen in Typeahead-Suche). Ein QAction-Shortcut hat normalerweise Vorrang vor `keyPressEvent`, aber KDE meldet evtl. "Kürzel ist bereits vergeben" bzw. die Item-View konsumiert die Taste per ShortcutOverride. **Muss in Schritt 8 praktisch getestet werden.**
- **Fallback-Reihenfolge**, falls Leertaste nicht zuverlässig funktioniert:
  1. `Umschalt+Leertaste` als Kürzel der Service-Aktion.
  2. **Enter / Doppelklick** – funktioniert immer, sobald d6Viewer Standard-Bildbetrachter ist.
  3. Rechtsklick → "Schnellansicht (d6Viewer)".
- Schließen erfolgt **im Viewer** (Leertaste oder Esc, Viewer hat dann den Fokus). Drückt man in Dolphin erneut die Taste, während der Viewer offen ist, schickt der zweite Aufruf `--toggle` an die laufende Instanz (gleiches Bild → schließen, anderes Bild → dieses anzeigen).

### Nautilus (optional, aktuell nicht installiert)
- Nautilus belegt Leertaste fest mit "Vorschau" und ruft dafür per D-Bus den Dienst `org.gnome.NautilusPreviewer` (normalerweise *Sushi*) auf. Nautilus-Python-Erweiterungen können **keine** Tastenkürzel registrieren.
- **Beste Lösung:** d6Viewer stellt eine kleine **Previewer-Brücke** bereit (`nautilus_bridge.py`, Gio/GDBus, D-Bus-Aktivierung über `~/.local/share/dbus-1/services/org.gnome.NautilusPreviewer.service`), die `ShowFile(uri, window_handle, close_if_shown)` / `Close()` an d6Viewer weiterleitet. Dann ist die native Nautilus-Leertaste = d6Viewer. **Voraussetzung:** Paket `sushi` nicht installiert (Namenskonflikt) – Installer prüft und erklärt das.
- Fallback: Nautilus-Skript `~/.local/share/nautilus/scripts/d6Viewer` + Kürzel in `~/.config/nautilus/scripts-accels` (z. B. `F3`), sowie Enter/Doppelklick als Standardprogramm.
- Status: **ungetestet** (Nautilus nicht installiert) → in README als "experimentell" kennzeichnen.

---

## 2. Dateistruktur

```
~/d6Viewer/
├── docs/PLAN.md                    (dieses Dokument)
├── README.md                    Deutsche Anleitung für Laien (Installation, Bedienung, Dolphin/Nautilus, Probleme)
├── install.sh                   Installiert alles nach ~/.local (idempotent, fragt bei Standardprogramm nach)
├── uninstall.sh                 Entfernt alles wieder, stellt Backups her
├── bin/
│   └── d6viewer                 Startskript (bash): exec python3 -m d6viewer "$@" mit PYTHONPATH auf Projektordner
├── d6viewer/
│   ├── __init__.py              VERSION = "1.0.0", APP_ID = "d6viewer"
│   ├── __main__.py              ruft app.main()
│   ├── app.py                   Argumente, Single-Instance, QApplication, Dark-Theme, Startlogik
│   ├── ipc.py                   QLocalServer/QLocalSocket, JSON-Protokoll
│   ├── theme.py                 Dunkle Palette + kompaktes Stylesheet
│   ├── window.py                ViewerWindow: Topbar, Shortcuts, Navigation, Rotationsfluss, Meldungen
│   ├── canvas.py                ImageCanvas (QGraphicsView): Zoom, Pan, Fit, Rotation, Animation
│   ├── loader.py                Hintergrund-Dekodierung (QThreadPool) + LRU-Cache
│   ├── folder.py                Ordnerliste, Filter, natürliche Sortierung, Überwachung
│   ├── formats.py               Endungen/MIME-Typen, Prüf-Helfer
│   ├── orientation.py           D4-Mathematik: EXIF-Orientierung ∘ Benutzerdrehung → Operation
│   ├── exif_patch.py            Orientation-Tag in JPEG-Bytes in-place auf 1 setzen
│   ├── rotate_save.py           Dauerhaftes Speichern der Drehung (jpegtran / Pillow), atomar
│   ├── settings.py              QSettings-Wrapper (Fenstergröße, Dreh-Speichermodus)
│   └── nautilus_bridge.py       Optionale Nautilus-Previewer-Brücke (Gio, eigener Prozess)
├── data/
│   ├── d6viewer.desktop                 Anwendungseintrag (MimeType, %f)
│   ├── d6viewer-quickview.desktop       KIO-Service-Menü für Dolphin
│   ├── org.gnome.NautilusPreviewer.service   D-Bus-Aktivierung (Vorlage, Pfad wird ersetzt)
│   ├── nautilus-script.sh               Fallback-Skript für Nautilus
│   └── d6viewer.svg                     Icon (einfach, dunkel, selbst gezeichnet)
├── tools/
│   └── dolphin_shortcut.py      Setzt/entfernt Kürzel für die Service-Aktion in dolphinui.rc (mit Backup)
└── tests/
    ├── make_samples.py          Erzeugt Testbilder in tests/samples/ (per Pillow)
    ├── test_folder.py
    ├── test_orientation.py
    ├── test_exif_patch.py
    ├── test_rotate_save.py
    ├── test_ipc.py
    └── test_loader.py
```

Die App läuft direkt aus `~/d6Viewer` (wie die anderen d6-Projekte). `install.sh` verlinkt nur.

---

## 3. Module & Schnittstellen

### 3.1 `app.py`
```
def main(argv: list[str] | None = None) -> int
```
- Argumente (argparse, deutsche Hilfe):
  - `pfad` (optional, mehrere erlaubt → nur erster zählt; Ordner erlaubt → erstes Bild im Ordner)
  - `--toggle` (Aufruf aus Dateimanager-Kürzel)
  - `--new-window` (Single-Instance umgehen, für Tests)
  - `--version`
- Pfad-Normalisierung `normalize_arg(s) -> str`: `file://`-URLs per `QUrl(s).toLocalFile()` dekodieren (Prozentkodierung, Umlaute), sonst `os.path.abspath(os.path.expanduser(s))`. **Kein** `realpath` (Symlink-Name soll angezeigt werden).
- Ablauf:
  1. `QApplication` erst **nach** dem IPC-Versuch erzeugen? → Nein: `QLocalSocket` braucht nur `QCoreApplication`. Ablauf: `QApplication(sys.argv)` erzeugen (Import schnell genug), `setDesktopFileName("d6viewer")` (wichtig für Wayland-Icon/Taskleiste), `setApplicationName("d6Viewer")`, `setOrganizationName("d6")`.
  2. `ipc.try_send(cmd, path, token)` → bei Erfolg `return 0`.
  3. Sonst `ipc.Server` starten, Fenster erzeugen, Bild öffnen, `show()`.
  4. `app.setQuitOnLastWindowClosed(True)` – **Fenster schließen = Prozess endet** (so funktioniert Wayland-Aktivierung bei jedem neuen Start sauber, kein Hintergrundprozess).
- `QImageReader.setAllocationLimit(1024)` (MB) global setzen.

### 3.2 `ipc.py`
- Socket-Pfad: `os.path.join(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir(), f"d6viewer-{os.getuid()}.sock")`.
- Protokoll: eine JSON-Zeile UTF-8, `{"cmd": "open"|"toggle", "path": str|null, "token": str|null}\n`, Antwort `{"ok": true}\n`.
```
def try_send(cmd: str, path: str | None, token: str | None, timeout_ms: int = 300) -> bool
class Server(QObject):
    message = Signal(str, object, object)   # cmd, path, token
    def __init__(self, parent=None)
    def start(self) -> bool                 # removeServer() bei veraltetem Socket, dann listen()
    def close(self)
```
- Race (zwei schnelle Starts): Schlägt `listen()` fehl → einmal 100 ms warten und `try_send` wiederholen; schlägt das auch fehl → ohne Server weiterlaufen.
- Token = `os.environ.get("XDG_ACTIVATION_TOKEN")` des Client-Prozesses (KIO/Dolphin setzt ihn).

### 3.3 `window.py` – `ViewerWindow(QMainWindow)`
```
def open_path(self, path: str) -> None
def handle_ipc(self, cmd: str, path: str | None, token: str | None) -> None
def current_path(self) -> str | None
```
- `handle_ipc`: `toggle` + gleicher Pfad (Vergleich per `os.path.realpath`) → `close()`; sonst `open_path(path)` und `activate(token)`.
- `activate(token)`: falls Token: `os.environ["XDG_ACTIVATION_TOKEN"] = token`; dann `showNormal()/raise_()/activateWindow()` bzw. `windowHandle().requestActivate()`. (Qt 6 Wayland nutzt das Env-Token beim requestActivate – im Test prüfen; wenn KWin es trotzdem nicht nach vorne holt, blinkt der Taskleisten-Eintrag – akzeptabel, im README erwähnen.)
- **Layout** (Windows-Fotos-Stil, dunkel):
  - Obere Leiste, ~36 px, Hintergrund `#202020`: links Dateiname (elidiert, Tooltip = voller Pfad), daneben grau `3 / 24`; rechts Zoomanzeige `100 %` (klickbar → Menü 25/50/100/200 %/Anpassen) und kompakte `QToolButton`s: ⟲ Links drehen, ⟳ Rechts drehen, − Verkleinern, + Vergrößern, ⤢ Anpassen, 💾 "Drehung speichern" (nur sichtbar wenn Drehung ausstehend), ✕ Schließen. Icons aus Theme (`object-rotate-left`, `object-rotate-right`, `zoom-out`, `zoom-in`, `zoom-fit-best`, `document-save`, `window-close`) mit Unicode-Text-Fallback. Tooltips Deutsch inkl. Tastenkürzel.
  - Darunter Canvas, Hintergrund `#1a1a1a`.
  - Halbtransparente Pfeil-Buttons links/rechts am Bildrand, nur bei Mausbewegung sichtbar (Timer 1,5 s), nur wenn >1 Bild.
  - Keine Menüleiste, keine Statusleiste. Kurzlebige Hinweise (Toast, 2,5 s) unten mittig im Canvas: z. B. "Drehung gespeichert", "Verkleinert angezeigt (Bild ist sehr groß)".
- **Fenster**: normale Fensterdekoration; Startgröße aus Settings, sonst 80 % des Bildschirms; Geometrie beim Schließen speichern. F11 / Doppelklick nicht (Doppelklick = Anpassen) → F11 = Vollbild.
- **Tastenkürzel** (alle als `QShortcut` mit `Qt.WindowShortcut`):

| Taste | Aktion |
|---|---|
| Leertaste, Esc | Schließen (Esc verlässt zuerst Vollbild, falls aktiv) |
| ← / → , Bild↑ / Bild↓, Maus-Zurück/Vor | Vorheriges / nächstes Bild (am Ende **nicht** umlaufen, kurzer Hinweis "Letztes Bild") |
| Pos1 / Ende | Erstes / letztes Bild |
| R | 90° im Uhrzeigersinn |
| Strg+R, Umschalt+R | 90° gegen den Uhrzeigersinn |
| Strg+S | Drehung dauerhaft speichern |
| + / = / Strg++ , − / Strg+− | Zoom rein / raus |
| 0 / Strg+0 | An Fenster anpassen |
| 1 / Strg+1 | 100 % |
| F11 | Vollbild an/aus |

- **Navigation**: `folder.FolderModel` liefert Liste; Index des aktuellen Pfads. Vor Wechsel: Rotationsfluss (3.8). Nach Wechsel: `loader.request(path)` für aktuelles Bild, danach `loader.prefetch([prev, next])`.
- **Fehleranzeige** im Canvas (zentrierter grauer Text + Dateiname): "Bild kann nicht geöffnet werden (beschädigt oder unbekanntes Format)", "Datei wurde gelöscht oder verschoben", "Keine Bilder in diesem Ordner", "Datei nicht gefunden: …". Navigation bleibt nutzbar.

### 3.4 `canvas.py` – `ImageCanvas(QGraphicsView)`
```
def set_image(self, image: QImage, scaled_down: bool = False) -> None
def set_movie(self, movie: QMovie) -> None
def show_message(self, text: str) -> None
def rotate_by(self, quarter_turns: int) -> None   # ±1, akkumuliert 0..3
def rotation(self) -> int                          # 0..3 (Viertel im Uhrzeigersinn)
def reset_rotation(self) -> None
def zoom_in(self) / zoom_out(self) / zoom_to(self, factor: float) / fit(self)
zoomChanged = Signal(float)                        # Faktor relativ zu Originalpixeln
```
- `QGraphicsScene` mit einem `QGraphicsPixmapItem` (TransformationMode Smooth). Drehung über `item.setRotation(90*k)` mit Ursprung Bildmitte; Fit nutzt `item.sceneBoundingRect()` → korrekt auch gedreht.
- **Fit-Modus** ist Standard: Bilder größer als Fenster werden verkleinert, kleinere **nicht** über 100 % vergrößert. Fit-Modus bleibt bei Fenstergrößenänderung aktiv (`resizeEvent`), bis Nutzer manuell zoomt.
- Mausrad = Zoom (Faktor 1,2 pro Raste, `AnchorUnderMouse`), Grenzen 2 %–3200 %. Touchpad-`pixelDelta` proportional behandeln.
- Ziehen = Pan (`ScrollHandDrag`), Scrollbars aus (`ScrollBarAlwaysOff`).
- Doppelklick (links) = An Fenster anpassen; ist bereits Fit → 100 % an Mausposition (wie Windows Fotos).
- Bei Zoom > 300 % `Qt.FastTransformation` (Pixel sichtbar), sonst Smooth.
- Animation: `QMovie` (GIF, animierte WEBP) → `frameChanged` aktualisiert die Pixmap; `movie.setCacheMode(CacheAll)` nur wenn Frames × Größe < 200 MB; Movie stoppen/löschen beim Bildwechsel.
- Hintergrund für transparente Bilder: dunkles Schachbrett (dezent) hinter dem Item.

### 3.5 `loader.py`
```
class ImageLoader(QObject):
    loaded = Signal(str, object)        # path, LoadResult
    def request(self, path: str) -> None          # Priorität hoch; Cache-Treffer → sofort emit (QTimer.singleShot 0)
    def prefetch(self, paths: list[str]) -> None  # Priorität niedrig
    def invalidate(self, path: str | None = None) -> None
@dataclass
class LoadResult:
    image: QImage | None
    animated: bool
    scaled_down: bool
    error: str | None
    original_size: QSize | None
```
- Worker = `QRunnable` in eigenem `QThreadPool` (maxThreadCount 2). Im Thread nur `QImage` (thread-sicher), **nie** `QPixmap`. Ergebnis per Signal (queued) in den GUI-Thread.
- Dekodierung: `QImageReader(path)`, `setAutoTransform(True)`, `setDecideFormatFromContent(True)`. Animiert, wenn `reader.supportsAnimation() and reader.imageCount() != 1` → `animated=True`, kein Volldekodieren im Thread (GUI erstellt `QMovie`), aber erstes Frame als Vorschau liefern.
- **Riesige Bilder**: `reader.size()` vorab lesen; wenn Pixel > 120 MP oder eine Kante > 20000 px → `reader.setScaledSize()` so, dass die längste Kante 8192 px beträgt (Seitenverhältnis halten) → `scaled_down=True` (Toast). Allokationslimit fängt den Rest ab (→ Fehlertext).
- Cache: LRU (OrderedDict) nach Schlüssel `(path, mtime_ns, size)`; max 5 Einträge **und** max ~600 MB (`image.sizeInBytes()`). Veraltete Generation: jede Anfrage hat eine laufende Nummer; Ergebnisse alter `request`-Aufrufe werden nur gecacht, nicht angezeigt.
- Fehler: `reader.errorString()` → deutscher Standardtext, Originaltext nur in stderr-Log.

### 3.6 `folder.py`
```
def natural_key(name: str) -> tuple
def list_images(directory: str, include_hidden: bool = False) -> list[str]
class FolderModel(QObject):
    changed = Signal()
    def __init__(self, start_path: str)
    def paths(self) -> list[str]
    def index_of(self, path: str) -> int
    def refresh(self) -> None
```
- `natural_key`: `re.split(r"(\d+)", name.casefold())` → Ziffernblöcke als `int`, Rest als `str` (Tupel aus `(0,int)` / `(1,str)` um Typvergleich zu vermeiden). Ergebnis: `bild2.png` < `bild10.png`, Groß-/Kleinschreibung egal.
- `list_images`: `os.scandir`, nur reguläre Dateien bzw. Symlinks (auch kaputte Symlinks aufnehmen → zeigen dann Fehler), Endungsfilter aus `formats.py`, versteckte Dateien nur, wenn das Startbild selbst versteckt ist. `PermissionError` → leere Liste + Hinweis.
- Startpfad ist Datei, aber Endung unbekannt → trotzdem in die Liste aufnehmen (Qt erkennt Inhalt).
- Überwachung: `QFileSystemWatcher` auf Ordner, Änderungen mit 300 ms-Debounce → `refresh()`; Fenster hält aktuellen Pfad und sucht neuen Index; ist aktueller Pfad weg → Meldung "Datei wurde gelöscht", Position zeigt z. B. "– / 23", ←/→ springt zum Nachbarn an der alten Position.

### 3.7 `formats.py`
- Pflicht: `.png .jpg .jpeg .jpe .jfif .webp .bmp .gif`; Zusatz (weil Qt-Plugins vorhanden): `.tif .tiff .avif .heic .heif .jxl .ico .tga .qoi`. Nur Zusatz-Endungen aufnehmen, die in `QImageReader.supportedImageFormats()` stehen (zur Laufzeit prüfen).
- MIME-Liste für `.desktop`: `image/png;image/jpeg;image/webp;image/bmp;image/gif;image/tiff;image/avif;image/heif;image/jxl;image/x-tga;image/vnd.microsoft.icon;`
- `is_jpeg(path)` per Magic Bytes `FF D8 FF`.

### 3.8 Rotationsfluss (in `window.py`) + `settings.py`
- R / Strg+R drehen **sofort** nur die Anzeige (`canvas.rotate_by`). Ausstehende Drehung ⇒ Speichern-Button erscheint, Dateiname bekommt "•".
- Setting `rotation/save_mode`: `"ask"` (Standard) | `"always"` | `"never"`.
- Beim Verlassen des Bildes (Navigation, Schließen via Esc/Leertaste/✕/IPC-Toggle) mit ausstehender Drehung:
  - `always` → speichern, `never` → verwerfen,
  - `ask` → `QMessageBox` (Deutsch): "Die Drehung von „name.jpg“ dauerhaft speichern?" Buttons **Speichern** / **Nicht speichern** / **Abbrechen**, Checkbox "Meine Wahl merken" (setzt Modus). Abbrechen bricht Navigation/Schließen ab.
- Strg+S speichert sofort, ohne Rückfrage.
- Nicht speicherbar (animiertes GIF/WEBP, verkleinert geladenes Riesenbild ohne jpegtran-Weg, schreibgeschützt, Zusatzformate außer TIFF) → Speichern-Button deaktiviert mit Tooltip-Grund, beim Verlassen keine Rückfrage.

### 3.9 `orientation.py`
- EXIF-Orientierung 1–8 als 2×2-Matrizen der Korrektur-Transformation; Benutzerdrehung k×90° cw als Matrix; Gesamt = R_user · O_exif → Rückabbildung auf genau eine von 8 Operationen:

| Wert | Operation (jpegtran) | PIL `Image.Transpose` |
|---|---|---|
| 1 | – | – |
| 2 | `-flip horizontal` | FLIP_LEFT_RIGHT |
| 3 | `-rotate 180` | ROTATE_180 |
| 4 | `-flip vertical` | FLIP_TOP_BOTTOM |
| 5 | `-transpose` | TRANSPOSE |
| 6 | `-rotate 90` | ROTATE_270 (PIL dreht ccw!) |
| 7 | `-transverse` | TRANSVERSE |
| 8 | `-rotate 270` | ROTATE_90 |

```
def combined_op(exif_orientation: int, quarter_turns_cw: int) -> int   # Ergebnis 1..8 im obigen Schema
def jpegtran_args(op: int) -> list[str]
def pil_transpose(op: int) -> Image.Transpose | None
```
- Unbekannte/ungültige EXIF-Werte → wie 1 behandeln.

### 3.10 `exif_patch.py`
```
def set_jpeg_orientation(path: str, value: int = 1) -> bool
```
- JPEG-Marker bis APP1 `Exif\0\0` durchlaufen, TIFF-Header (II/MM) lesen, IFD0 nach Tag `0x0112` (Typ SHORT) durchsuchen, 2 Bytes in-place überschreiben (`r+b`). Kein Tag → `True` (nichts zu tun). Fehlerhafte Struktur → `False`, Datei unverändert. Keine Abhängigkeiten.

### 3.11 `rotate_save.py`
```
class SaveError(Exception)
@dataclass
class SaveResult: lossless: bool; method: str   # "jpegtran", "pillow-reencode", "pillow-lossless"
def can_save(path: str, animated: bool) -> tuple[bool, str]   # (ok, deutscher Grund)
def save_rotation(path: str, quarter_turns_cw: int) -> SaveResult
```
- Ziel: `target = os.path.realpath(path)` (Symlink → echtes Ziel überschreiben, Link bleibt). Schreibrecht für Datei **und** Ordner prüfen.
- Temporärdatei im **selben Ordner** (`tempfile.mkstemp(prefix=".d6viewer-", dir=…)`), danach Rechte (`os.stat().st_mode`) übernehmen, `os.replace(tmp, target)`. Bei jedem Fehler Temp löschen, Original unangetastet.
- EXIF-Orientierung lesen: `Image.open(target).getexif().get(0x0112, 1)` (nur Header).
- **JPEG**:
  1. `jpegtran` vorhanden (`shutil.which`) → `jpegtran -copy all -perfect <op-Args> -outfile tmp target`; danach `exif_patch.set_jpeg_orientation(tmp, 1)` → `lossless=True`.
  2. `-perfect` scheitert (Bildmaße kein Vielfaches der MCU) oder kein jpegtran → Pillow: `ImageOps`-freie manuelle `transpose(op)`, Speichern mit `quality=95`, `subsampling` wie Original (`JpegImagePlugin.get_sampling`), `icc_profile` übernehmen, `exif` übernehmen mit Orientation=1 → `lossless=False`, Toast "Gespeichert (leicht neu komprimiert)". README empfiehlt `sudo dnf install libjpeg-turbo-utils`.
- **PNG / BMP / TIFF**: Pillow transpose + Speichern im gleichen Format (verlustfrei); PNG: `pnginfo` (Textchunks), `icc_profile`, `exif` (Orientation=1) übernehmen.
- **WEBP (statisch)**: Pillow; wenn Original verlustfrei (`im.info.get("lossless")` bzw. VP8L-Chunk prüfen) → `lossless=True`, sonst `quality=95` + Hinweis.
- **GIF (nicht animiert)**: Pillow, Palette bleibt erhalten. Animiert → `can_save=False`.
- Nach Erfolg: `loader.invalidate(path)`, neu laden, Rotation zurücksetzen.

### 3.12 `theme.py`
- `app.setStyle("Fusion")` + dunkle `QPalette` (Window `#202020`, Base `#1a1a1a`, Text `#e6e6e6`, Highlight `#3a7bd5`) + kleines Stylesheet für flache ToolButtons (Hover `#333`, 28×28, Radius 4). Gilt auch für die Rückfrage-Dialoge.

### 3.13 `nautilus_bridge.py` (optional)
- Eigener Prozess mit `Gio.bus_own_name("org.gnome.NautilusPreviewer")`, exportiert Objekt `/org/gnome/NautilusPreviewer` mit Interface **`org.gnome.NautilusPreviewer2`**. Worker muss die exakte Introspection-XML aus dem Nautilus-Quelltext (Datei `src/nautilus-previewer.c` bzw. `data/dbus-interfaces/org.gnome.NautilusPreviewer2.xml`, Version passend zu Fedora 44) übernehmen; erwartet mindestens `ShowFile(s uri, s window_handle, b close_if_shown)`, `Close()`, Signal `SelectionEvent(u direction)` und Property `Visible`.
- `ShowFile` → `bin/d6viewer --toggle <uri>` starten (subprocess, nicht warten) bzw. bei `close_if_shown` toggeln; `Close` → IPC-Kommando `close` (Protokoll um `"close"` erweitern). Beendet sich nach 60 s ohne Aufruf.

---

## 4. Lieferdateien (Inhalt)

### 4.1 `bin/d6viewer`
```bash
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "$0")")/.."
export PYTHONPATH="$HERE${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m d6viewer "$@"
```

### 4.2 `data/d6viewer.desktop` → `~/.local/share/applications/d6viewer.desktop`
- `Name=d6Viewer`, `GenericName=Bildbetrachter`, `Comment=Bilder schnell ansehen`, `Exec=@BIN@ %f` (Installer ersetzt `@BIN@` durch `~/.local/bin/d6viewer`), `Icon=d6viewer`, `Terminal=false`, `Type=Application`, `Categories=Graphics;Viewer;`, `MimeType=` (Liste aus 3.7), `StartupWMClass=d6viewer`, `SingleMainWindow=true`.

### 4.3 `data/d6viewer-quickview.desktop` → `~/.local/share/kio/servicemenus/` (**muss ausführbar sein**, `chmod +x`, KF6-Pflicht)
```ini
[Desktop Entry]
Type=Service
MimeType=image/png;image/jpeg;image/webp;image/bmp;image/gif;image/tiff;image/avif;image/heif;image/jxl;
Actions=d6viewerQuickview
X-KDE-Priority=TopLevel

[Desktop Action d6viewerQuickview]
Name=Schnellansicht (d6Viewer)
Icon=d6viewer
Exec=@BIN@ --toggle %f
```

### 4.4 `tools/dolphin_shortcut.py`
```
python3 tools/dolphin_shortcut.py set "Space"     # oder "Shift+Space"
python3 tools/dolphin_shortcut.py remove
python3 tools/dolphin_shortcut.py show
```
- **Erst ermitteln (Worker, Schritt 8):** Service-Menü installieren, Dolphin → *Einstellungen → Kurzbefehle festlegen…* → nach "Schnellansicht" suchen, Kürzel setzen, OK, Dolphin schließen, dann `diff` von `~/.local/share/kxmlgui5/dolphin/dolphinui.rc` gegen Backup ansehen → exakter Aktionsname (erwartet `servicemenu_d6viewerQuickview` o. ä. in `<ActionProperties scheme="Default"><Action name="…" shortcut="Space"/>`) und Format übernehmen.
- Skript: prüft, ob Dolphin läuft (`pgrep -x dolphin`) → dann abbrechen mit Hinweis "Bitte Dolphin schließen"; legt Backup `dolphinui.rc.d6viewer-backup` an; ändert per **Textbearbeitung mit `xml.dom.minidom`** (DOCTYPE erhalten!), nicht ElementTree; prüft, ob das Kürzel schon an andere Aktion vergeben ist (dann Warnung + Abbruch). Falls `dolphinui.rc` nicht existiert → Hinweis auf manuelle Einrichtung.
- Fallback immer: manuelle Anleitung im README mit Klickpfad.

### 4.5 `install.sh` (bash, `set -euo pipefail`, deutsche Ausgaben, idempotent)
1. Prüfen: `python3`, `python3 -c "import PySide6, PIL"`; fehlt etwas → Befehl ausgeben `sudo dnf install python3-pyside6 python3-pillow` (Fallback: `pip install --user PySide6 Pillow`) und abbrechen. **Kein** automatisches sudo.
2. Optional-Hinweis, falls `jpegtran` fehlt: `sudo dnf install libjpeg-turbo-utils` (für verlustfreies JPEG-Drehen).
3. `chmod +x bin/d6viewer`; Symlink `~/.local/bin/d6viewer` → `bin/d6viewer`; Symlink `~/.local/bin/viewer` nur, wenn `command -v viewer` leer **oder** bereits auf uns zeigt.
4. Icon → `~/.local/share/icons/hicolor/scalable/apps/d6viewer.svg`.
5. `.desktop` mit ersetztem `@BIN@` schreiben; `update-desktop-database ~/.local/share/applications` (falls vorhanden).
6. Service-Menü schreiben + `chmod +x`; `kbuildsycoca6 --noincremental` (falls vorhanden, Ausgabe unterdrücken).
7. Frage (j/N): "d6Viewer als Standard-Bildbetrachter festlegen?" → `xdg-mime default d6viewer.desktop <jede MIME>`; vorherige Werte (`xdg-mime query default …`) in `~/.local/share/d6viewer/previous-defaults.txt` sichern.
8. Frage (j/N): "Leertaste in Dolphin einrichten? (Dolphin wird dafür geschlossen)" → bei ja: Dolphin per `qdbus`/`pkill -x dolphin` **nur nach Rückfrage** beenden, `tools/dolphin_shortcut.py set Space`.
9. Nautilus: wenn `command -v nautilus` → wenn `rpm -q sushi` installiert: Hinweis "Leertaste ist mit Sushi belegt; für d6Viewer `sudo dnf remove sushi`"; sonst D-Bus-Service-Datei nach `~/.local/share/dbus-1/services/` schreiben. Immer Nautilus-Skript + `scripts-accels`-Eintrag `F3 d6Viewer` (nur ergänzen, nicht überschreiben).
10. Abschlussmeldung mit Kurzbedienung.

### 4.6 `uninstall.sh`
Entfernt alle Dateien/Symlinks aus 4.5, stellt Standardprogramme aus `previous-defaults.txt` wieder her, `dolphin_shortcut.py remove`, `kbuildsycoca6`, `update-desktop-database`. Projektordner bleibt.

### 4.7 `README.md` (Deutsch, für Laien)
Abschnitte: Was ist das · Installation (1 Befehl: `bash ~/d6Viewer/install.sh`) · Optional verlustfreies JPEG-Drehen · Bedienung (Tabelle der Tasten) · Dolphin-Leertaste einrichten (automatisch + manueller Klickpfad + Fallback Umschalt+Leertaste/Enter) · Nautilus (experimentell) · Als Standardprogramm festlegen (Systemeinstellungen → Standard-Anwendungen / Rechtsklick → Öffnen mit → Immer) · Probleme & Lösungen (Fenster kommt nicht nach vorne unter Wayland, Leertaste wählt nur Datei aus, etc.) · Deinstallation.

---

## 5. Umsetzungsreihenfolge (Worker)

1. **Grundgerüst**: Ordnerstruktur, `__init__`, `__main__`, `bin/d6viewer`, `theme.py`, `settings.py`, `formats.py`.
2. **folder.py + orientation.py + exif_patch.py** inkl. Unit-Tests (reine Logik, keine GUI) → `python3 -m unittest discover -s tests` grün.
3. **loader.py** (+ `tests/make_samples.py`, `test_loader.py` mit `QT_QPA_PLATFORM=offscreen`).
4. **canvas.py**: Anzeige, Fit, Zoom, Pan, Doppelklick, Rotation (nur Anzeige), Animation, Meldungstexte.
5. **window.py**: Topbar, Shortcuts, Navigation, Prefetch, Ordnerüberwachung, Fehlerzustände, Toasts, Vollbild.
6. **rotate_save.py** + Rotationsfluss/Rückfrage + `test_rotate_save.py`.
7. **ipc.py + app.py**: Single-Instance, `--toggle`, Token-Weitergabe, `test_ipc.py`.
8. **Dolphin-Integration**: Service-Menü, Aktionsnamen empirisch ermitteln (siehe 4.4), `tools/dolphin_shortcut.py`, **praktischer Leertasten-Test**; Ergebnis (funktioniert / Fallback nötig) in README und am Ende dieses PLAN.md unter "Ergebnisse" festhalten.
9. **install.sh / uninstall.sh / .desktop / Icon / README**.
10. **Nautilus-Brücke** (optional, zuletzt; ungetestet markieren, wenn Nautilus fehlt).
11. Manuelle Testliste (Abschnitt 6) durchgehen, Ergebnisse notieren.

Regeln für den Worker: keine zusätzlichen Abhängigkeiten; keine `sudo`-Befehle selbst ausführen (nur ausgeben); keine Änderungen an Systemdateien außerhalb `~/.local`, `~/.config/nautilus`, `~/.local/share/kxmlgui5/dolphin/dolphinui.rc` (mit Backup); alle Nutzertexte Deutsch.

---

## 6. Testliste

### Automatisch (`cd ~/d6Viewer && QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests -v`)
- `natural_key`: `["b10.png","B2.png","b1.png","a.png"]` → `a, b1, B2, b10`; Umlaute/Emoji-Namen sortierbar ohne Exception.
- `list_images`: filtert Nicht-Bilder, Großbuchstaben-Endungen (`.JPG`), Symlink + kaputter Symlink enthalten, versteckte Dateien nur auf Wunsch, Ordner ohne Bilder → `[]`, Ordner ohne Leserecht → `[]`.
- `combined_op`: alle 8×4 Kombinationen gegen Referenz (Pixeltest: 2×3-Testbild mit Pillow, EXIF-Korrektur + Drehung vs. einzelne Operation identisch).
- `set_jpeg_orientation`: Little- und Big-Endian-EXIF, ohne EXIF, kaputtes APP1 → Datei unverändert.
- `save_rotation`: JPEG mit Orientation 6 + R → Ergebnis-Pixel korrekt, Orientation=1; Pfad ohne jpegtran (monkeypatch `shutil.which`) → Pillow-Fallback; PNG verlustfrei pixelgleich; Symlink → Ziel geändert, Link bleibt Link; schreibgeschützte Datei → `SaveError`, Original unverändert, keine `.d6viewer-*`-Reste.
- `loader`: gültiges Bild, beschädigte Datei (abgeschnittenes JPEG, Zufallsbytes mit `.png`) → `error`, 0-Byte-Datei, animiertes GIF → `animated=True`, Bild 30000×30000 (PNG, einfarbig, klein komprimiert) → `scaled_down=True`, Cache-Treffer, Invalidierung nach mtime-Änderung.
- `ipc`: Server starten, `try_send("toggle", p, None)` → Signal empfangen; veralteter Socket-Datei wird ersetzt; ohne Server → `False` innerhalb Timeout.

### Manuell (Wayland **und** einmal X11-Session)
1. `viewer ~/Bilder/x.jpg` öffnet; `d6viewer` mit Ordner öffnet erstes Bild; nicht existierender Pfad → Meldung, kein Absturz.
2. Doppelklick in Dolphin (nach Standardprogramm-Festlegung) öffnet d6Viewer.
3. Dolphin: Bild markieren + Leertaste → Viewer öffnet (Zeit < 0,5 s gefühlt); Leertaste/Esc im Viewer schließt; Fokus kehrt zu Dolphin zurück; erneut Leertaste → öffnet wieder.
4. Dolphin: Viewer offen, Dolphin anklicken, anderes Bild + Leertaste → Viewer zeigt das neue Bild (kommt nach vorne oder Taskleiste blinkt); gleiches Bild + Leertaste → schließt.
5. Dolphin: Leertaste auf Ordner/Textdatei → nichts passiert, Dolphin-Verhalten unverändert; Typeahead-Suche mit Leerzeichen prüfen.
6. ←/→ in Ordner mit 24 Bildern: Anzeige "3 / 24", natürliche Reihenfolge wie Dolphin, Wechsel ohne spürbare Verzögerung (Prefetch).
7. EXIF-gedrehte Handyfotos stehen richtig.
8. Formate: PNG (transparent), JPG, JPEG, WEBP, animiertes WEBP, BMP, GIF animiert (läuft flüssig), GIF statisch.
9. Zoom: Mausrad an Cursorposition, Ziehen, Doppelklick = Anpassen/100 %, Anzeige der Zoomstufe stimmt, Fenstergröße ändern im Fit-Modus.
10. Drehen R / Strg+R / Buttons; Weiterblättern → Rückfrage; "Meine Wahl merken"; Strg+S; JPEG danach in Dolphin-Vorschau und Gwenview/Browser korrekt gedreht; mit und ohne jpegtran.
11. Edge Cases: Bild im Viewer anzeigen und in Dolphin löschen → Meldung, Weiterblättern geht; neues Bild in Ordner kopieren → Zähler aktualisiert; beschädigte Datei; 0-Byte-Datei; riesiges Bild (z. B. 20000×20000) → Toast "verkleinert", kein Einfrieren; Ordner mit nur einem Bild (keine Pfeile); Symlink auf Bild in anderem Ordner (Navigation im Ordner des Links); Dateinamen mit Leerzeichen, Umlauten, `#`, `%20`, `'`, Emoji, führendem `-`.
12. Netzwerkpfad in Dolphin (smb://) → `%f` liefert lokale Kopie; Anzeige funktioniert (Navigation dann nur Einzelbild – akzeptiert).
13. `install.sh` zweimal ausführen (idempotent), `uninstall.sh` stellt Standardprogramme wieder her.

---

## 7. Bekannte Grenzen (ehrlich, auch ins README)
- Leertaste in Dolphin ist nur über die Service-Menü-Kurzbefehlfunktion möglich; ob Dolphin die Leertaste dafür freigibt, wird in Schritt 8 geprüft. Fallback: Umschalt+Leertaste oder Enter.
- Unter Wayland darf ein bereits laufendes Fenster nicht immer "nach vorne springen" (Fokus-Diebstahlschutz von KWin). Neu gestartete Fenster (Normalfall) bekommen den Fokus zuverlässig.
- Navigation bei Remote-Dateien (smb/sftp über KIO) nicht möglich.
- Animierte Bilder und stark verkleinert geladene Riesenbilder können nur angesehen, nicht gedreht gespeichert werden.
- Nautilus-Integration ungetestet, solange Nautilus nicht installiert ist.

---

## 8. Ergebnisse (vom Worker nach Umsetzung ausfüllen)
- **Dolphin-Aktionsname in dolphinui.rc:** NICHT empirisch ermittelt (Dolphin-GUI lässt sich hier nicht automatisch bedienen). In der Dolphin-Binary steht das Präfix `servicemenu_`; `tools/dolphin_shortcut.py` verwendet daher `servicemenu_d6viewerQuickview` als Annahme (`--name` überschreibt, `show` listet vorhandene `servicemenu_*`-Einträge). Format: `<Action name="…" shortcut="Space"/>` in `<ActionProperties scheme="Default">`. Das Skript bearbeitet den Text (DOCTYPE/Formatierung bleiben byte-genau erhalten, Rundlauf set+remove getestet auch an einer Kopie der echten Datei).
- **Leertaste in Dolphin funktioniert:** UNGETESTET (kein interaktiver Dolphin-Test möglich). Fallbacks stehen im README: manuell über Einstellungen → Kurzbefehle festlegen…, Umschalt+Leertaste, Enter/Doppelklick, Rechtsklick → Schnellansicht.
- **Wayland-Aktivierung bestehender Instanz:** UNGETESTET (Token wird per IPC weitergereicht und als `XDG_ACTIVATION_TOKEN` + `requestActivate()` genutzt). Single-Instance, `--toggle` (anderes Bild bleibt offen, gleiches Bild schließt) automatisch im Offscreen-Test geprüft.
- **Nautilus-Brücke:** geschrieben, aber UNGETESTET (Nautilus nicht installiert). D-Bus-Interface-XML aus dem Gedächtnis nachgebaut (Quelltext nicht verfügbar), wird unter `…NautilusPreviewer` und `…NautilusPreviewer2` angeboten.
- **install.sh / uninstall.sh:** nur Syntaxprüfung (`bash -n`), NICHT ausgeführt (laut Auftrag).
- **Testergebnisse:** `QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests` → 35 Tests, OK (1 übersprungen: jpegtran-Zweig, `jpegtran` nicht installiert; Pillow-Fallback getestet). Abgedeckt: natürliche Sortierung, list_images (Symlink/kaputter Symlink/versteckt/ohne Leserecht), alle 8×4 Orientierungs-Kombinationen pixelgenau, EXIF-Patch (LE/BE/ohne/kaputt), save_rotation (JPEG-Fallback, PNG, BMP/GIF/TIFF/WEBP, Symlink, schreibgeschützt, keine Temp-Reste), Loader (gültig, EXIF-Autorotation, defekt, 0 Byte, animiert, 30000×30000 verkleinert, Cache/Invalidierung), IPC (Roundtrip, veralteter Socket, kein Server), Ende-zu-Ende-Prozesstest, dolphin_shortcut.
- **Nicht getestet (manuelle Liste Abschnitt 6):** alles mit echter Wayland-/X11-Oberfläche, Dolphin-Interaktion, Mausrad/Doppelklick/Drag per Hand, Vollbild, optische Prüfung. Ein Fenster-Smoketest (offscreen) für Öffnen, Blättern, Drehen+Speichern, Toggle, fehlende Datei, Ordner ohne Pfad lief ohne Fehler.
- **Abweichungen vom Plan:** (1) Loader gibt Ergebnisse über eine `queue` + 8-ms-Timer an den GUI-Thread (statt Signal aus dem Pool-Thread), robuster mit PySide. (2) Qt kann 30000×30000-PNG selbst nicht lesen → Pillow-Notlösung (nur bei < 1,5 GB geschätztem Speicher), sonst Fehlertext. (3) `ImageCanvas.set_image` hat zusätzlich `original_size`. (4) `can_save` hat zusätzlich `scaled_down`.

---

## 9. Nachtrag: Entf = Papierkorb (2026-12-01)
- Neu: `d6viewer/trash.py` (`move_to_trash`: `QFile.moveToTrash`, Fallback `gio trash`; Symlink = nur Link). Fenster nutzt `self._trash_func` (in Tests ersetzbar).
- `ViewerWindow.delete_current()` (Taste Entf, Button 🗑): Rückfrage mit Kästchen „Diese Entscheidung merken“; nur bei „Papierkorb“ + Kästchen wird `trash/confirm=false` in QSettings gespeichert (gleicher Ort wie `rotation/save_mode`). Abbrechen merkt nie etwas.
- Danach: Drehung verwerfen (ohne Rückfrage), Cache invalidieren, Ordnerliste sofort aktualisieren (`_showing_image=False`, damit der Watcher nicht „Datei wurde gelöscht“ meldet), nächstes Bild, sonst vorheriges, sonst Meldung „Keine Bilder mehr“. Fehler -> Toast, Zustand bleibt.
- Zurücksetzen: `d6viewer --reset-trash-confirm` (`Settings.reset_trash_confirm`).
- Tests: `tests/test_trash.py` (nur Temp-Dateien, Papierkorb gemockt). Läuft in der Gesamtsuite per Subprozess, weil andere Tests eine QCoreApplication anlegen. Ergebnis: 45 Tests OK (10 übersprungen, davon 9 nur wegen der Subprozess-Aufteilung, 1 jpegtran).
- Nicht getestet: echter Papierkorb auf dem Desktop (nur gemockt).
