#!/usr/bin/env python3
"""Setzt/entfernt ein Tastenkürzel für die Dolphin-Aktion „Schnellansicht (d6Viewer)“.

Aufruf:
    python3 tools/dolphin_shortcut.py set "Space"     # oder "Shift+Space"
    python3 tools/dolphin_shortcut.py remove
    python3 tools/dolphin_shortcut.py show

Das Kürzel steht in ~/.local/share/kxmlgui5/dolphin/dolphinui.rc. Dolphin muss dabei
geschlossen sein (sonst überschreibt es die Datei beim Beenden wieder).
Vor der ersten Änderung wird eine Sicherung „dolphinui.rc.d6viewer-backup“ angelegt.

HINWEIS: Der Aktionsname („servicemenu_d6viewerQuickview“) folgt dem Muster, das Dolphin
für Service-Menü-Aktionen verwendet. Er ist NICHT mit einer laufenden Dolphin-Oberfläche
verifiziert. Falls das Kürzel nicht wirkt: Kürzel einmal von Hand in Dolphin setzen
(Einstellungen -> Kurzbefehle festlegen), Dolphin schließen und mit `show` den echten
Namen ansehen; dann mit --name verwenden.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from xml.dom import minidom

DEFAULT_RC = os.path.expanduser("~/.local/share/kxmlgui5/dolphin/dolphinui.rc")
DEFAULT_NAME = "servicemenu_d6viewerQuickview"
BACKUP_SUFFIX = ".d6viewer-backup"


def dolphin_running() -> bool:
    try:
        return subprocess.run(["pgrep", "-x", "dolphin"], capture_output=True).returncode == 0
    except OSError:
        return False


def _props(doc, create: bool):
    """<ActionProperties scheme="Default"> finden (ggf. anlegen)."""
    for el in doc.getElementsByTagName("ActionProperties"):
        if el.getAttribute("scheme") in ("Default", ""):
            return el
    if not create:
        return None
    el = doc.createElement("ActionProperties")
    el.setAttribute("scheme", "Default")
    doc.documentElement.appendChild(el)
    return el


def _norm(key: str) -> str:
    return key.replace(" ", "").lower()


def read(rc: str) -> str:
    with open(rc, "r", encoding="utf-8") as f:
        return f.read()


def load(rc: str):
    """XML nur zum Lesen/Prüfen (minidom verändert die Formatierung, darum wird
    zum Schreiben reiner Text bearbeitet)."""
    return minidom.parseString(read(rc).encode("utf-8"))


def save_text(text: str, rc: str) -> None:
    minidom.parseString(text.encode("utf-8"))      # Ergebnis muss gültiges XML sein
    tmp = rc + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, rc)


def _action_re(name: str):
    return re.compile(r'[ \t]*<Action\s+[^>]*?name="' + re.escape(name) + r'"[^>]*?/>[ \t]*\n?')


def cmd_show(rc: str, name: str) -> int:
    doc = load(rc)
    props = _props(doc, False)
    found = False
    if props is not None:
        for a in props.getElementsByTagName("Action"):
            if a.hasAttribute("shortcut") or a.getAttribute("name").startswith("servicemenu_"):
                print(f'{a.getAttribute("name")}: {a.getAttribute("shortcut") or "(kein Kürzel)"}')
                found = True
    if not found:
        print("Keine Kürzel in dolphinui.rc gefunden.")
    return 0


def cmd_set(rc: str, name: str, key: str) -> int:
    doc = load(rc)
    props = _props(doc, True)
    for a in props.getElementsByTagName("Action"):
        if a.getAttribute("name") != name and a.hasAttribute("shortcut"):
            existing = [_norm(k) for k in a.getAttribute("shortcut").split(";")]
            if _norm(key) in existing:
                print(f'Abbruch: Das Kürzel „{key}“ ist schon der Aktion „{a.getAttribute("name")}“ '
                      "zugewiesen.", file=sys.stderr)
                return 4
    text = read(rc)
    m = _action_re(name).search(text)
    if m:
        tag = m.group(0)
        if 'shortcut="' in tag:
            new = re.sub(r'shortcut="[^"]*"', f'shortcut="{key}"', tag)
        else:
            new = re.sub(r'\s*/>', f' shortcut="{key}"/>', tag, count=1)
        text = text[:m.start()] + new + text[m.end():]
    else:
        line = f'  <Action name="{name}" shortcut="{key}"/>\n'
        block = re.search(r'<ActionProperties\s+scheme="Default"\s*>', text)
        if block:
            end = text.index("</ActionProperties>", block.end())
            text = text[:end].rstrip(" \t") + line + " " + text[end:]
        else:
            end = text.rindex("</gui>")
            text = (text[:end] + ' <ActionProperties scheme="Default">\n' + line +
                    ' </ActionProperties>\n' + text[end:])
    save_text(text, rc)
    print(f"Kürzel „{key}“ für die Schnellansicht gesetzt.")
    return 0


def cmd_remove(rc: str, name: str) -> int:
    text = read(rc)
    m = _action_re(name).search(text)
    if not m:
        print("Kein Kürzel von d6Viewer gefunden.")
        return 0
    tag = m.group(0)
    attrs = re.findall(r'(\w+)="', tag)
    if set(attrs) <= {"name", "shortcut"}:
        text = text[:m.start()] + text[m.end():]
    else:
        new = re.sub(r'\s+shortcut="[^"]*"', "", tag)
        text = text[:m.start()] + new + text[m.end():]
    save_text(text, rc)
    print("Kürzel entfernt.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("aktion", choices=["set", "remove", "show"])
    ap.add_argument("taste", nargs="?", help='z. B. "Space" oder "Shift+Space" (nur für set)')
    ap.add_argument("--rc", default=os.environ.get("D6VIEWER_DOLPHIN_RC", DEFAULT_RC),
                    help="Pfad zu dolphinui.rc (Standard: Benutzerordner)")
    ap.add_argument("--name", default=DEFAULT_NAME, help="Aktionsname in dolphinui.rc")
    ap.add_argument("--ignore-running", action="store_true", help="Laufenden Dolphin ignorieren (Tests)")
    args = ap.parse_args(argv)

    if args.aktion == "set" and not args.taste:
        ap.error("Für „set“ muss eine Taste angegeben werden.")
    if not os.path.exists(args.rc):
        print("dolphinui.rc existiert noch nicht (Dolphin wurde noch nie mit Einstellungen beendet).\n"
              "Bitte das Kürzel einmal von Hand setzen: Dolphin -> Einstellungen -> "
              "Kurzbefehle festlegen... -> „Schnellansicht“ suchen.", file=sys.stderr)
        return 3
    if args.aktion != "show":
        if dolphin_running() and not args.ignore_running:
            print("Bitte Dolphin schließen und den Befehl danach noch einmal ausführen.", file=sys.stderr)
            return 2
        backup = args.rc + BACKUP_SUFFIX
        if not os.path.exists(backup):
            shutil.copy2(args.rc, backup)
    try:
        if args.aktion == "show":
            return cmd_show(args.rc, args.name)
        if args.aktion == "set":
            return cmd_set(args.rc, args.name, args.taste)
        return cmd_remove(args.rc, args.name)
    except Exception as exc:     # z. B. kaputte XML-Datei; Original bleibt unverändert
        print(f"Fehler: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
