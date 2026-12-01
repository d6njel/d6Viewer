#!/usr/bin/env bash
# Nautilus-Skript: Schnellansicht mit d6Viewer (Tastenkürzel F3 über scripts-accels)
# Nautilus übergibt die ausgewählten Dateien als Argumente.
[ -n "$1" ] && exec "@BIN@" --toggle "$1"
