"""Hauptfenster: Topbar, Tastenkürzel, Navigation, Rotationsfluss, Meldungen."""
import os

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QIcon, QKeySequence, QMovie, QPainter, QShortcut
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QMainWindow, QMenu,
                               QMessageBox, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from . import rotate_save, trash
from .canvas import ImageCanvas
from .folder import FolderModel, list_images
from .loader import ImageLoader, LoadResult
from .settings import Settings

TOPBAR_HEIGHT = 36


class ElidedLabel(QLabel):
    """Label, das zu langen Text mit „…“ kürzt und den vollen Text als Tooltip zeigt."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(40)

    def set_full_text(self, text: str, tooltip: str = "") -> None:
        self._full = text
        self.setToolTip(tooltip or text)
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setPen(self.palette().windowText().color())
        p.drawText(self.rect(), Qt.AlignVCenter | Qt.AlignLeft,
                   self.fontMetrics().elidedText(self._full, Qt.ElideMiddle, self.width()))


def _tool_button(text: str, theme_icon: str, tooltip: str, slot) -> QToolButton:
    """Kompakter Button; Theme-Icon, sonst Unicode-Zeichen als Ersatz."""
    b = QToolButton()
    icon = QIcon.fromTheme(theme_icon)
    if icon.isNull():
        b.setText(text)
    else:
        b.setIcon(icon)
    b.setToolTip(tooltip)
    b.setAutoRaise(True)
    b.setFocusPolicy(Qt.NoFocus)
    b.clicked.connect(slot)
    return b


class ViewerWindow(QMainWindow):
    def __init__(self, settings: Settings | None = None):
        super().__init__()
        self.settings = settings or Settings()
        self.loader = ImageLoader(self)
        self.loader.loaded.connect(self._on_loaded)
        self._trash_func = trash.move_to_trash   # in Tests austauschbar
        self.model: FolderModel | None = None

        self._path: str | None = None
        self._last_index = -1          # Position, falls die Datei verschwindet
        self._animated = False
        self._scaled_down = False
        self._showing_image = False
        self._closing_confirmed = False

        self.setWindowTitle("d6Viewer")
        self.setWindowIcon(QIcon.fromTheme("d6viewer"))
        self._build_ui()
        self._build_shortcuts()

        geo = self.settings.geometry()
        if geo is not None:
            self.restoreGeometry(geo)
        else:
            screen = self.screen().availableGeometry()
            self.resize(int(screen.width() * 0.8), int(screen.height() * 0.8))

    # ------------------------------------------------------------ Aufbau
    def _build_ui(self) -> None:
        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        bar = QWidget()
        bar.setFixedHeight(TOPBAR_HEIGHT)
        bar.setStyleSheet("background: #202020;")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 0, 6, 0)
        bl.setSpacing(2)
        self.name_label = ElidedLabel()
        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #8a8a8a; padding-left: 8px;")
        bl.addWidget(self.name_label, 1)
        bl.addWidget(self.count_label)
        bl.addSpacing(12)

        self.zoom_btn = QToolButton()
        self.zoom_btn.setObjectName("zoomLabel")
        self.zoom_btn.setText("100 %")
        self.zoom_btn.setToolTip("Zoomstufe wählen")
        self.zoom_btn.setPopupMode(QToolButton.InstantPopup)
        self.zoom_btn.setFocusPolicy(Qt.NoFocus)
        menu = QMenu(self.zoom_btn)
        for pct in (25, 50, 100, 200):
            a = menu.addAction(f"{pct} %")
            a.triggered.connect(lambda _c=False, f=pct / 100: self.canvas.zoom_to(f))
        menu.addSeparator()
        menu.addAction("An Fenster anpassen").triggered.connect(lambda: self.canvas.fit())
        self.zoom_btn.setMenu(menu)
        bl.addWidget(self.zoom_btn)

        bl.addWidget(_tool_button("⟲", "object-rotate-left",
                                  "Nach links drehen (Strg+R)", lambda: self.rotate(-1)))
        bl.addWidget(_tool_button("⟳", "object-rotate-right",
                                  "Nach rechts drehen (R)", lambda: self.rotate(1)))
        bl.addWidget(_tool_button("−", "zoom-out", "Verkleinern (−)", lambda: self.canvas.zoom_out()))
        bl.addWidget(_tool_button("+", "zoom-in", "Vergrößern (+)", lambda: self.canvas.zoom_in()))
        bl.addWidget(_tool_button("⤢", "zoom-fit-best", "An Fenster anpassen (0)",
                                  lambda: self.canvas.fit()))
        self.save_btn = _tool_button("💾", "document-save", "Drehung speichern (Strg+S)",
                                     self.save_rotation_now)
        self.save_btn.hide()
        bl.addWidget(self.save_btn)
        bl.addWidget(_tool_button("🗑", "user-trash", "In den Papierkorb verschieben (Entf)",
                                  self.delete_current))
        bl.addWidget(_tool_button("✕", "window-close", "Schließen (Leertaste oder Esc)",
                                  self.close))
        lay.addWidget(bar)

        self.canvas = ImageCanvas()
        self.canvas.zoomChanged.connect(self._on_zoom)
        self.canvas.navigateRequested.connect(self.navigate)
        self.canvas.mouseActivity.connect(self._show_arrows)
        self.canvas.installEventFilter(self)
        lay.addWidget(self.canvas, 1)
        self.setCentralWidget(central)

        # Pfeile am Bildrand (nur bei Mausbewegung sichtbar)
        self.prev_btn = self._make_arrow("‹", "Vorheriges Bild (←)", -1)
        self.next_btn = self._make_arrow("›", "Nächstes Bild (→)", 1)
        self._arrow_timer = QTimer(self)
        self._arrow_timer.setSingleShot(True)
        self._arrow_timer.setInterval(1500)
        self._arrow_timer.timeout.connect(self._hide_arrows)

    def _make_arrow(self, text: str, tip: str, delta: int) -> QToolButton:
        b = QToolButton(self.canvas)
        b.setText(text)
        b.setToolTip(tip)
        b.setFocusPolicy(Qt.NoFocus)
        b.setStyleSheet("QToolButton { background: rgba(30,30,30,170); color: #e6e6e6;"
                        " border-radius: 6px; font-size: 26px; min-width: 40px; max-width: 40px;"
                        " min-height: 64px; max-height: 64px; }"
                        "QToolButton:hover { background: rgba(60,60,60,220); }")
        b.clicked.connect(lambda: self.navigate(delta))
        b.hide()
        return b

    def _build_shortcuts(self) -> None:
        def sc(keys, slot):
            for k in ([keys] if isinstance(keys, str) else keys):
                s = QShortcut(QKeySequence(k), self)
                s.setContext(Qt.WindowShortcut)
                s.activated.connect(slot)

        sc("Space", self.close)
        sc("Esc", self._escape)
        sc(["Left"], lambda: self.navigate(-1))
        sc(["Right"], lambda: self.navigate(1))
        sc("PgUp", lambda: self.navigate(-1))
        sc("PgDown", lambda: self.navigate(1))
        sc("Home", lambda: self.navigate_to(0))
        sc("End", lambda: self.navigate_to(-1))
        sc("R", lambda: self.rotate(1))
        sc(["Ctrl+R", "Shift+R"], lambda: self.rotate(-1))
        sc("Ctrl+S", self.save_rotation_now)
        sc(["+", "=", "Ctrl++"], lambda: self.canvas.zoom_in())
        sc(["-", "Ctrl+-"], lambda: self.canvas.zoom_out())
        sc(["0", "Ctrl+0"], lambda: self.canvas.fit())
        sc(["1", "Ctrl+1"], lambda: self.canvas.zoom_to(1.0))
        sc("Delete", self.delete_current)
        sc("F11", self.toggle_fullscreen)

    # ------------------------------------------------------------ Hilfen
    def current_path(self) -> str | None:
        return self._path

    def _escape(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.close()

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def eventFilter(self, obj, ev):
        if obj is self.canvas and ev.type() == QEvent.Resize:
            self._place_arrows()
        return super().eventFilter(obj, ev)

    def _place_arrows(self) -> None:
        h = self.canvas.height()
        self.prev_btn.move(10, (h - self.prev_btn.height()) // 2)
        self.next_btn.move(self.canvas.width() - self.next_btn.width() - 10,
                           (h - self.next_btn.height()) // 2)

    def _show_arrows(self) -> None:
        if self.model is None or len(self.model.paths()) <= 1:
            return
        self._place_arrows()
        self.prev_btn.show()
        self.next_btn.show()
        self._arrow_timer.start()

    def _hide_arrows(self) -> None:
        self.prev_btn.hide()
        self.next_btn.hide()

    def _on_zoom(self, z: float) -> None:
        self.zoom_btn.setText(f"{round(z * 100)} %")

    # ------------------------------------------------------------ Öffnen
    def open_path(self, path: str) -> None:
        """Öffnet eine Datei (oder das erste Bild eines Ordners)."""
        if not self._confirm_leave():
            return
        path = os.path.abspath(path)
        if os.path.isdir(path):
            imgs = list_images(path)
            if not imgs:
                self._path = None
                self._set_info("", "Keine Bilder in diesem Ordner")
                self.canvas.show_message("Keine Bilder in diesem Ordner")
                return
            path = imgs[0]
        self._path = path
        self._attach_model(path)
        if not os.path.lexists(path):
            self._showing_image = False
            self._animated = self._scaled_down = False
            self._update_name()
            self._update_save_state()
            self.canvas.show_message(f"Datei nicht gefunden:\n{path}")
            return
        self._show_current()

    def _attach_model(self, path: str) -> None:
        d = os.path.dirname(path)
        if self.model is None:
            self.model = FolderModel(path, self)
            self.model.changed.connect(self._on_folder_changed)
        elif self.model.directory() != d:
            self.model.set_start(path)
        else:
            self.model.refresh()
        idx = self.model.index_of(path)
        self._last_index = idx if idx >= 0 else self._last_index

    def _set_info(self, name: str, tooltip: str = "") -> None:
        self.name_label.set_full_text(name, tooltip)
        self.setWindowTitle(f"{name} – d6Viewer" if name else "d6Viewer")
        self._update_counter()

    def _update_counter(self) -> None:
        paths = self.model.paths() if self.model else []
        if not paths:
            self.count_label.setText("")
            return
        idx = self.model.index_of(self._path) if self._path else -1
        self.count_label.setText(f"{idx + 1 if idx >= 0 else '–'} / {len(paths)}")

    def _show_current(self) -> None:
        path = self._path
        if path is None:
            return
        self._showing_image = False
        self._animated = self._scaled_down = False
        self._update_name()
        self.loader.request(path)
        self._update_save_state()

    def _update_name(self) -> None:
        name = os.path.basename(self._path or "")
        pending = self._pending()
        self._set_info(("• " if pending else "") + name, self._path or "")

    def _on_loaded(self, path: str, res: LoadResult) -> None:
        if path != self._path:
            return
        if res.error:
            self.canvas.show_message(f"{res.error}\n\n{os.path.basename(path)}")
            self._showing_image = False
        elif res.animated:
            movie = QMovie(path)
            if movie.isValid():
                self.canvas.set_movie(movie)
                self._showing_image = True
                self._animated = True
            else:
                self.canvas.set_image(res.image)
                self._showing_image = True
        else:
            self.canvas.set_image(res.image, res.scaled_down, res.original_size)
            self._showing_image = True
            self._scaled_down = res.scaled_down
            if res.scaled_down:
                self.canvas.toast("Verkleinert angezeigt (Bild ist sehr groß)")
        self._update_name()
        self._update_save_state()
        # Nachbarn vorladen
        if self.model:
            idx = self.model.index_of(path)
            paths = self.model.paths()
            near = [paths[i] for i in (idx - 1, idx + 1) if 0 <= idx and 0 <= i < len(paths)]
            self.loader.prefetch(near)

    # ------------------------------------------------------------ Navigation
    def navigate(self, delta: int) -> None:
        if self.model is None:
            return
        paths = self.model.paths()
        if not paths:
            return
        idx = self.model.index_of(self._path) if self._path else -1
        if idx < 0:      # Datei verschwunden: Nachbar an alter Position
            idx = min(self._last_index, len(paths))
            new = idx if delta > 0 else idx - 1
        else:
            new = idx + delta
        if new < 0:
            self.canvas.toast("Erstes Bild")
            return
        if new >= len(paths):
            self.canvas.toast("Letztes Bild")
            return
        self.open_path(paths[new])

    def navigate_to(self, index: int) -> None:
        if self.model is None or not self.model.paths():
            return
        paths = self.model.paths()
        self.open_path(paths[index if index >= 0 else len(paths) - 1])

    def _on_folder_changed(self) -> None:
        if self.model is None or self._path is None:
            return
        idx = self.model.index_of(self._path)
        if idx >= 0:
            self._last_index = idx
        elif not os.path.exists(self._path) and self._showing_image:
            self._showing_image = False
            self.canvas.show_message("Datei wurde gelöscht oder verschoben")
        self._update_counter()

    # ------------------------------------------------------------ Drehen
    def _pending(self) -> bool:
        return self._showing_image and self.canvas.rotation() != 0

    def rotate(self, turns: int) -> None:
        if not self._showing_image:
            return
        self.canvas.rotate_by(turns)
        self._update_name()
        self._update_save_state()

    def _update_save_state(self) -> None:
        pending = self._pending()
        self.save_btn.setVisible(pending)
        if pending and self._path:
            ok, why = rotate_save.can_save(self._path, self._animated, self._scaled_down)
            self.save_btn.setEnabled(ok)
            self.save_btn.setToolTip("Drehung speichern (Strg+S)" if ok else why)

    def save_rotation_now(self) -> None:
        """Strg+S: Drehung sofort speichern (ohne Rückfrage)."""
        if not self._pending() or not self._path:
            return
        ok, why = rotate_save.can_save(self._path, self._animated, self._scaled_down)
        if not ok:
            self.canvas.toast(why)
            return
        self._do_save()

    def _do_save(self) -> bool:
        try:
            res = rotate_save.save_rotation(self._path, self.canvas.rotation())
        except rotate_save.SaveError as exc:
            QMessageBox.warning(self, "Speichern nicht möglich", str(exc))
            return False
        self.loader.invalidate(self._path)
        if res.method == "pillow-reencode":
            msg = "Gespeichert (leicht neu komprimiert)"
        else:
            msg = "Drehung gespeichert"
        self.canvas.reset_rotation()
        self._show_current()
        self.canvas.toast(msg)
        return True

    def _confirm_leave(self) -> bool:
        """Fragt bei ausstehender Drehung nach. False = Abbrechen (nicht verlassen)."""
        if not self._pending() or not self._path:
            return True
        ok, _why = rotate_save.can_save(self._path, self._animated, self._scaled_down)
        if not ok:
            return True            # nicht speicherbar: verwerfen, keine Rückfrage
        mode = self.settings.save_mode()
        if mode == "never":
            return True
        if mode == "always":
            self._silent_save()
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle("Drehung speichern?")
        box.setText(f"Die Drehung von „{os.path.basename(self._path)}“ dauerhaft speichern?")
        save = box.addButton("Speichern", QMessageBox.AcceptRole)
        discard = box.addButton("Nicht speichern", QMessageBox.DestructiveRole)
        box.addButton("Abbrechen", QMessageBox.RejectRole)
        box.setDefaultButton(save)
        remember = QCheckBox("Meine Wahl merken")
        box.setCheckBox(remember)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save:
            if remember.isChecked():
                self.settings.set_save_mode("always")
            return self._silent_save()
        if clicked is discard:
            if remember.isChecked():
                self.settings.set_save_mode("never")
            return True
        return False

    def _silent_save(self) -> bool:
        """Speichern beim Verlassen; bei Fehler Hinweis zeigen und trotzdem verlassen."""
        try:
            rotate_save.save_rotation(self._path, self.canvas.rotation())
            self.loader.invalidate(self._path)
        except rotate_save.SaveError as exc:
            QMessageBox.warning(self, "Speichern nicht möglich", str(exc))
        return True

    # ------------------------------------------------------------ Papierkorb
    def _confirm_trash(self) -> bool:
        """Rückfrage vor dem Verschieben; merkt sich nur „Papierkorb“ + Kästchen."""
        if not self.settings.trash_confirm():
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle("In den Papierkorb?")
        box.setText(f"Bist du sicher? Das Bild {os.path.basename(self._path)} "
                    "wird in den Papierkorb verschoben.")
        yes = box.addButton("Papierkorb", QMessageBox.AcceptRole)
        box.addButton("Abbrechen", QMessageBox.RejectRole)
        box.setDefaultButton(yes)
        remember = QCheckBox("Diese Entscheidung merken")
        box.setCheckBox(remember)
        box.exec()
        if box.clickedButton() is not yes:
            return False
        if remember.isChecked():
            self.settings.set_trash_confirm(False)
        return True

    def delete_current(self) -> None:
        """Entf: aktuelles Bild in den Papierkorb, danach nächstes (sonst vorheriges) Bild."""
        path = self._path
        if not path or not os.path.lexists(path):
            return
        if not self._confirm_trash():
            return
        ok, why = self._trash_func(path)
        if not ok:
            self.canvas.toast(f"Konnte nicht in den Papierkorb verschieben: {why}")
            return
        # Ungespeicherte Drehung wird verworfen (keine Rückfrage)
        self.canvas.reset_rotation()
        self.loader.invalidate(path)
        paths = self.model.paths() if self.model else []
        idx = paths.index(path) if path in paths else -1
        target = None
        if idx >= 0:
            if idx + 1 < len(paths):
                target = paths[idx + 1]
            elif idx > 0:
                target = paths[idx - 1]
        self._showing_image = False       # Ordnerüberwachung soll nicht „gelöscht“ melden
        if self.model:
            self.model.refresh()
        if target is not None:
            self.open_path(target)
            self.canvas.toast("In den Papierkorb verschoben")
        else:
            self._path = None
            self._last_index = -1
            self._animated = self._scaled_down = False
            self._set_info("", "")
            self._update_save_state()
            self.canvas.show_message("Keine Bilder mehr")

    # ------------------------------------------------------------ IPC / Fenster
    def handle_ipc(self, cmd: str, path: str | None, token: str | None) -> None:
        if cmd == "close":
            self.close()
            return
        if cmd == "toggle" and path and self._path and \
                os.path.realpath(path) == os.path.realpath(self._path):
            self.close()
            return
        if path:
            self.open_path(path)
        self.activate(token)

    def activate(self, token: str | None = None) -> None:
        """Fenster nach vorne holen (unter Wayland nur mit Aktivierungs-Token zuverlässig)."""
        if token:
            os.environ["XDG_ACTIVATION_TOKEN"] = token
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()
        handle = self.windowHandle()
        if handle is not None:
            handle.requestActivate()

    def closeEvent(self, ev):
        if not self._confirm_leave():
            ev.ignore()
            return
        if not self.isFullScreen():
            self.settings.set_geometry(self.saveGeometry())
        ev.accept()
