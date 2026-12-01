#!/usr/bin/env bash
# d6Viewer - Installation (alles unter ~/.local, kein sudo nötig, mehrfach ausführbar)
set -euo pipefail

ROOT="$(dirname "$(readlink -f "$0")")"
BIN_DIR="$HOME/.local/bin"
BIN="$BIN_DIR/d6viewer"
APPS="$HOME/.local/share/applications"
ICONS="$HOME/.local/share/icons/hicolor/scalable/apps"
KIO="$HOME/.local/share/kio/servicemenus"
STATE="$HOME/.local/share/d6viewer"
MIMES="image/png image/jpeg image/webp image/bmp image/gif image/tiff image/avif image/heif image/jxl image/x-tga image/vnd.microsoft.icon"

ja() {   # Ja/Nein-Frage, Standard Nein; ohne Terminal automatisch Nein
    local antwort=""
    read -r -p "$1 [j/N] " antwort || true
    [[ "$antwort" =~ ^[jJyY] ]]
}

echo "=== d6Viewer wird installiert ==="

# 1. Voraussetzungen prüfen (nichts wird automatisch mit sudo installiert)
if ! command -v python3 >/dev/null 2>&1 || ! python3 -c "import PySide6, PIL" 2>/dev/null; then
    echo "FEHLER: Es fehlen Programme (Python mit PySide6 und Pillow)."
    echo "Bitte in einem Terminal ausführen und danach dieses Skript noch einmal starten:"
    echo "    sudo dnf install python3-pyside6 python3-pillow"
    echo "(Alternative ohne sudo: pip install --user PySide6 Pillow)"
    exit 1
fi

# 2. Optionaler Hinweis
if ! command -v jpegtran >/dev/null 2>&1; then
    echo "Hinweis: Für verlustfreies Drehen von JPEG-Fotos empfohlen:"
    echo "    sudo dnf install libjpeg-turbo-utils"
    echo "(Ohne das Paket funktioniert alles, JPEGs werden beim Speichern nur leicht neu komprimiert.)"
fi

# 3. Startbefehl
chmod +x "$ROOT/bin/d6viewer"
mkdir -p "$BIN_DIR"
ln -sf "$ROOT/bin/d6viewer" "$BIN"
if ! command -v viewer >/dev/null 2>&1 || [ "$(readlink -f "$(command -v viewer)")" = "$(readlink -f "$ROOT/bin/d6viewer")" ]; then
    ln -sf "$ROOT/bin/d6viewer" "$BIN_DIR/viewer"
    echo "Befehl 'viewer' eingerichtet."
else
    echo "Hinweis: Der Befehl 'viewer' ist schon belegt, er wird nicht überschrieben (nutze 'd6viewer')."
fi

# 4. Icon
mkdir -p "$ICONS"
cp "$ROOT/data/d6viewer.svg" "$ICONS/d6viewer.svg"
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t "$HOME/.local/share/icons/hicolor" 2>/dev/null || true

# 5. Anwendungseintrag
mkdir -p "$APPS"
sed "s|@BIN@|$BIN|g" "$ROOT/data/d6viewer.desktop" > "$APPS/d6viewer.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" 2>/dev/null || true

# 6. Dolphin-Service-Menü (muss ausführbar sein)
mkdir -p "$KIO"
sed "s|@BIN@|$BIN|g" "$ROOT/data/d6viewer-quickview.desktop" > "$KIO/d6viewer-quickview.desktop"
chmod +x "$KIO/d6viewer-quickview.desktop"
command -v kbuildsycoca6 >/dev/null 2>&1 && kbuildsycoca6 --noincremental >/dev/null 2>&1 || true

# 7. Standard-Bildbetrachter
if ja "d6Viewer als Standard-Bildbetrachter festlegen?"; then
    mkdir -p "$STATE"
    touch "$STATE/previous-defaults.txt"
    for m in $MIMES; do
        old="$(xdg-mime query default "$m" 2>/dev/null || true)"
        # nur beim ersten Mal sichern (damit ein zweiter Lauf nichts überschreibt)
        if ! grep -q "^$m=" "$STATE/previous-defaults.txt"; then
            [ "$old" = "d6viewer.desktop" ] && old=""
            echo "$m=$old" >> "$STATE/previous-defaults.txt"
        fi
        xdg-mime default d6viewer.desktop "$m"
    done
    echo "d6Viewer ist jetzt Standard für Bilder."
fi

# 8. Leertaste in Dolphin
if ja "Leertaste in Dolphin einrichten? (Dolphin wird dafür geschlossen)"; then
    go=1
    if pgrep -x dolphin >/dev/null 2>&1; then
        if ja "Dolphin läuft. Jetzt beenden (offene Dolphin-Fenster werden geschlossen)?"; then
            pkill -x dolphin || true
            sleep 1
        else
            go=0
            echo "Übersprungen. Später nachholen (Dolphin vorher schließen):"
            echo "    python3 $ROOT/tools/dolphin_shortcut.py set Space"
        fi
    fi
    if [ "$go" = 1 ]; then
        python3 "$ROOT/tools/dolphin_shortcut.py" set Space \
            || echo "Hinweis: Automatisch ging es nicht. Anleitung zum manuellen Einrichten: README.md"
    fi
fi

# 9. Nautilus (nur wenn vorhanden, experimentell)
if command -v nautilus >/dev/null 2>&1; then
    echo "Nautilus gefunden - richte (experimentelle) Unterstützung ein."
    if rpm -q sushi >/dev/null 2>&1; then
        echo "Hinweis: Die Leertaste in Nautilus ist mit 'Sushi' belegt. Damit sie d6Viewer öffnet:"
        echo "    sudo dnf remove sushi"
    else
        mkdir -p "$HOME/.local/share/dbus-1/services"
        sed "s|@BRIDGE@|$ROOT/d6viewer/nautilus_bridge.py|g" "$ROOT/data/org.gnome.NautilusPreviewer.service" \
            > "$HOME/.local/share/dbus-1/services/org.gnome.NautilusPreviewer.service"
    fi
    mkdir -p "$HOME/.local/share/nautilus/scripts" "$HOME/.config/nautilus"
    sed "s|@BIN@|$BIN|g" "$ROOT/data/nautilus-script.sh" > "$HOME/.local/share/nautilus/scripts/d6Viewer"
    chmod +x "$HOME/.local/share/nautilus/scripts/d6Viewer"
    touch "$HOME/.config/nautilus/scripts-accels"
    grep -q " d6Viewer$" "$HOME/.config/nautilus/scripts-accels" || echo "F3 d6Viewer" >> "$HOME/.config/nautilus/scripts-accels"
fi

# 10. Fertig
cat <<TXT

=== Fertig! ===
Bild öffnen:     viewer ~/Bilder/foto.jpg   (oder Doppelklick, wenn Standardprogramm)
Blättern:        Pfeiltasten links/rechts
Schließen:       Leertaste oder Esc
Drehen:          R (rechts), Strg+R (links), Speichern mit Strg+S
Zoom:            Mausrad, + / -, 0 = anpassen, 1 = 100 %
Dolphin:         Rechtsklick auf ein Bild -> "Schnellansicht (d6Viewer)"
Mehr Hilfe:      $ROOT/README.md
TXT
