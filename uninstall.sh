#!/usr/bin/env bash
# d6Viewer - Deinstallation (der Projektordner bleibt erhalten)
set -uo pipefail

ROOT="$(dirname "$(readlink -f "$0")")"
BIN_DIR="$HOME/.local/bin"
STATE="$HOME/.local/share/d6viewer"

echo "=== d6Viewer wird entfernt ==="

# Standardprogramme wiederherstellen
if [ -f "$STATE/previous-defaults.txt" ]; then
    while IFS='=' read -r mime old; do
        [ -z "$mime" ] && continue
        cur="$(xdg-mime query default "$mime" 2>/dev/null || true)"
        if [ "$cur" = "d6viewer.desktop" ]; then
            if [ -n "$old" ]; then
                xdg-mime default "$old" "$mime"
            else
                # früher war nichts festgelegt: Eintrag aus mimeapps.list löschen
                for f in "$HOME/.config/mimeapps.list" "$HOME/.local/share/applications/mimeapps.list"; do
                    [ -f "$f" ] && sed -i "\|^$mime=d6viewer.desktop\$|d" "$f"
                done
            fi
        fi
    done < "$STATE/previous-defaults.txt"
    echo "Standardprogramme wiederhergestellt."
fi

# Dolphin-Kürzel entfernen
if pgrep -x dolphin >/dev/null 2>&1; then
    echo "Dolphin läuft - Kürzel nicht entfernt. Später (Dolphin geschlossen):"
    echo "    python3 $ROOT/tools/dolphin_shortcut.py remove"
else
    python3 "$ROOT/tools/dolphin_shortcut.py" remove 2>/dev/null || true
fi

# Befehle nur entfernen, wenn sie auf uns zeigen
for l in "$BIN_DIR/d6viewer" "$BIN_DIR/viewer"; do
    if [ -L "$l" ] && [ "$(readlink -f "$l")" = "$(readlink -f "$ROOT/bin/d6viewer")" ]; then
        rm -f "$l"
    fi
done

rm -f "$HOME/.local/share/applications/d6viewer.desktop"
rm -f "$HOME/.local/share/icons/hicolor/scalable/apps/d6viewer.svg"
rm -f "$HOME/.local/share/kio/servicemenus/d6viewer-quickview.desktop"
rm -f "$HOME/.local/share/dbus-1/services/org.gnome.NautilusPreviewer.service"
rm -f "$HOME/.local/share/nautilus/scripts/d6Viewer"
[ -f "$HOME/.config/nautilus/scripts-accels" ] && sed -i '/ d6Viewer$/d' "$HOME/.config/nautilus/scripts-accels"
rm -rf "$STATE"

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$HOME/.local/share/applications" 2>/dev/null
command -v kbuildsycoca6 >/dev/null 2>&1 && kbuildsycoca6 --noincremental >/dev/null 2>&1

echo "Fertig. Der Ordner $ROOT bleibt erhalten; zum vollständigen Löschen einfach den Ordner entfernen."
exit 0
