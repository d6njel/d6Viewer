"""Dunkles Erscheinungsbild (Fusion-Stil + Palette + kleines Stylesheet)."""
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    p = QPalette()
    p.setColor(QPalette.Window, QColor("#202020"))
    p.setColor(QPalette.WindowText, QColor("#e6e6e6"))
    p.setColor(QPalette.Base, QColor("#1a1a1a"))
    p.setColor(QPalette.AlternateBase, QColor("#262626"))
    p.setColor(QPalette.Text, QColor("#e6e6e6"))
    p.setColor(QPalette.Button, QColor("#2b2b2b"))
    p.setColor(QPalette.ButtonText, QColor("#e6e6e6"))
    p.setColor(QPalette.ToolTipBase, QColor("#2b2b2b"))
    p.setColor(QPalette.ToolTipText, QColor("#e6e6e6"))
    p.setColor(QPalette.Highlight, QColor("#3a7bd5"))
    p.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    p.setColor(QPalette.PlaceholderText, QColor("#888888"))
    p.setColor(QPalette.Disabled, QPalette.Text, QColor("#666666"))
    p.setColor(QPalette.Disabled, QPalette.ButtonText, QColor("#666666"))
    p.setColor(QPalette.Disabled, QPalette.WindowText, QColor("#666666"))
    app.setPalette(p)
    app.setStyleSheet("""
        QToolButton { background: transparent; border: none; border-radius: 4px;
                      min-width: 28px; max-width: 28px; min-height: 28px; max-height: 28px;
                      color: #e6e6e6; font-size: 15px; }
        QToolButton:hover { background: #333333; }
        QToolButton:pressed { background: #404040; }
        QToolButton:disabled { color: #666666; }
        QToolButton#zoomLabel { max-width: 70px; min-width: 56px; font-size: 12px; }
        QToolButton::menu-indicator { image: none; }
        QToolTip { color: #e6e6e6; background: #2b2b2b; border: 1px solid #444; }
    """)
