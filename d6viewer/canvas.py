"""ImageCanvas: Bildanzeige mit Zoom, Verschieben, Anpassen, Drehen und Animation."""
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QMovie, QPainter, QPixmap
from PySide6.QtWidgets import (QFrame, QGraphicsPixmapItem, QGraphicsRectItem,
                               QGraphicsScene, QGraphicsView, QLabel)

MIN_ZOOM = 0.02
MAX_ZOOM = 32.0
WHEEL_STEP = 1.2
FAST_ABOVE = 3.0          # ab 300 % Pixel sichtbar (kein Glätten)
MOVIE_CACHE_LIMIT = 200 * 1024 * 1024


def _checker_brush() -> QBrush:
    """Dezentes dunkles Schachbrett für transparente Bilder."""
    pm = QPixmap(16, 16)
    pm.fill(QColor("#2a2a2a"))
    from PySide6.QtGui import QPainter as P
    p = P(pm)
    p.fillRect(0, 0, 8, 8, QColor("#333333"))
    p.fillRect(8, 8, 8, 8, QColor("#333333"))
    p.end()
    return QBrush(pm)


class ImageCanvas(QGraphicsView):
    zoomChanged = Signal(float)
    navigateRequested = Signal(int)      # -1 zurück, +1 vor (Maus-Zusatztasten)
    mouseActivity = Signal()
    fitChanged = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setBackgroundBrush(QColor("#1a1a1a"))
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setRenderHints(QPainter.SmoothPixmapTransform | QPainter.Antialiasing)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)

        # Wurzel-Item (Schachbrett + Drehung), darin das eigentliche Bild
        self._root = QGraphicsRectItem()
        self._root.setPen(Qt.NoPen)
        self._root.setBrush(Qt.NoBrush)
        self._pix = QGraphicsPixmapItem(self._root)
        self._pix.setTransformationMode(Qt.SmoothTransformation)
        self._scene.addItem(self._root)
        self._checker = _checker_brush()

        self._rot = 0
        self._fit_mode = True
        self._has_image = False
        self._movie: QMovie | None = None

        self._msg = QLabel(self)
        self._msg.setAlignment(Qt.AlignCenter)
        self._msg.setWordWrap(True)
        self._msg.setStyleSheet("color: #9a9a9a; font-size: 15px; background: transparent;")
        self._msg.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._msg.hide()

        self._toast = QLabel(self)
        self._toast.setAlignment(Qt.AlignCenter)
        self._toast.setStyleSheet("color: #e6e6e6; background: rgba(40,40,40,220);"
                                  "border-radius: 6px; padding: 6px 14px; font-size: 13px;")
        self._toast.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._toast.hide()
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.setInterval(2500)
        self._toast_timer.timeout.connect(self._toast.hide)

    # ---------- Anzeige ----------
    def _clear_movie(self) -> None:
        if self._movie is not None:
            self._movie.stop()
            try:
                self._movie.frameChanged.disconnect(self._on_frame)
            except (RuntimeError, TypeError):
                pass
            self._movie.deleteLater()
            self._movie = None

    def _setup_item(self, pm: QPixmap, display_size=None) -> None:
        """Pixmap ins Item setzen und Geometrie (inkl. Skalierung auf Originalgröße) anpassen."""
        self._pix.setPixmap(pm)
        s = 1.0
        if display_size is not None and pm.width() > 0:
            s = display_size.width() / pm.width()
        self._pix.setScale(s)
        rect = QRectF(0, 0, pm.width() * s, pm.height() * s)
        self._root.setRect(rect)
        self._root.setTransformOriginPoint(rect.center())
        self._root.setBrush(self._checker if pm.hasAlphaChannel() else Qt.NoBrush)

    def set_image(self, image: QImage, scaled_down: bool = False, original_size=None) -> None:
        self._clear_movie()
        self._msg.hide()
        self._setup_item(QPixmap.fromImage(image), original_size if scaled_down else None)
        self._has_image = True
        self.reset_rotation()
        self._fit_mode = True
        self._update_scene_rect()
        self.fit()

    def set_movie(self, movie: QMovie) -> None:
        """Animiertes Bild (GIF/WEBP) anzeigen."""
        self._clear_movie()
        self._msg.hide()
        self._movie = movie
        movie.setParent(self)
        movie.jumpToFrame(0)
        try:
            frames = movie.frameCount()
            sz = movie.currentPixmap().size()
            if frames > 0 and frames * sz.width() * sz.height() * 4 < MOVIE_CACHE_LIMIT:
                movie.setCacheMode(QMovie.CacheAll)
        except Exception:
            pass
        movie.frameChanged.connect(self._on_frame)
        self._setup_item(movie.currentPixmap())
        self._has_image = True
        self.reset_rotation()
        self._fit_mode = True
        self._update_scene_rect()
        self.fit()
        movie.start()

    def _on_frame(self, _n: int) -> None:
        if self._movie is not None:
            self._pix.setPixmap(self._movie.currentPixmap())

    def clear(self) -> None:
        self._clear_movie()
        self._pix.setPixmap(QPixmap())
        self._root.setRect(QRectF())
        self._has_image = False
        self._rot = 0

    def has_image(self) -> bool:
        return self._has_image

    def show_message(self, text: str) -> None:
        """Zentrierte Fehler-/Leermeldung anstelle des Bildes."""
        self.clear()
        self._msg.setText(text)
        self._msg.show()
        self._place_overlays()

    def toast(self, text: str) -> None:
        """Kurzer Hinweis unten mittig (2,5 s)."""
        self._toast.setText(text)
        self._toast.adjustSize()
        self._toast.show()
        self._toast.raise_()
        self._place_overlays()
        self._toast_timer.start()

    def _place_overlays(self) -> None:
        w, h = self.viewport().width(), self.viewport().height()
        self._msg.setGeometry(40, 0, max(10, w - 80), h)
        self._toast.adjustSize()
        self._toast.move((w - self._toast.width()) // 2, h - self._toast.height() - 24)

    # ---------- Drehung (nur Anzeige) ----------
    def rotation(self) -> int:
        return self._rot

    def rotate_by(self, quarter_turns: int) -> None:
        if not self._has_image:
            return
        self._rot = (self._rot + quarter_turns) % 4
        self._root.setRotation(90 * self._rot)
        self._update_scene_rect()
        if self._fit_mode:
            self.fit()
        else:
            self.centerOn(self._root.sceneBoundingRect().center())

    def reset_rotation(self) -> None:
        self._rot = 0
        self._root.setRotation(0)

    # ---------- Zoom ----------
    def _update_scene_rect(self) -> None:
        r = self._root.sceneBoundingRect()
        self.setSceneRect(r.adjusted(-r.width(), -r.height(), r.width(), r.height()))

    def zoom_factor(self) -> float:
        return self.transform().m11()

    def is_fit(self) -> bool:
        return self._fit_mode

    def _set_fit_mode(self, on: bool) -> None:
        if on != self._fit_mode:
            self._fit_mode = on
            self.fitChanged.emit(on)

    def _emit_zoom(self) -> None:
        z = self.zoom_factor()
        self._pix.setTransformationMode(
            Qt.FastTransformation if z > FAST_ABOVE else Qt.SmoothTransformation)
        self.zoomChanged.emit(z)

    def fit(self) -> None:
        """An Fenster anpassen; kleine Bilder werden nicht über 100 % vergrößert."""
        self._set_fit_mode(True)
        if not self._has_image:
            return
        r = self._root.sceneBoundingRect()
        vp = self.viewport().rect()
        if r.isEmpty() or vp.isEmpty():
            return
        z = min(1.0, vp.width() / r.width(), vp.height() / r.height())
        self.resetTransform()
        self.scale(z, z)
        self.centerOn(r.center())
        self._emit_zoom()

    def zoom_to(self, factor: float, anchor_view_pos: QPointF | None = None) -> None:
        """Zoom auf absoluten Faktor; ohne Ankerpunkt um die Fenstermitte."""
        if not self._has_image:
            return
        self._set_fit_mode(False)
        factor = max(MIN_ZOOM, min(MAX_ZOOM, factor))
        cur = self.zoom_factor()
        if cur <= 0:
            return
        ratio = factor / cur
        if anchor_view_pos is None:
            self.setTransformationAnchor(QGraphicsView.AnchorViewCenter)
            self.scale(ratio, ratio)
        else:
            self.setTransformationAnchor(QGraphicsView.NoAnchor)
            before = self.mapToScene(anchor_view_pos.toPoint())
            self.scale(ratio, ratio)
            after = self.mapToScene(anchor_view_pos.toPoint())
            d = after - before
            self.translate(d.x(), d.y())
        self._emit_zoom()

    def zoom_in(self) -> None:
        self.zoom_to(self.zoom_factor() * WHEEL_STEP)

    def zoom_out(self) -> None:
        self.zoom_to(self.zoom_factor() / WHEEL_STEP)

    # ---------- Ereignisse ----------
    def wheelEvent(self, e):
        if not self._has_image:
            return
        pd, ad = e.pixelDelta(), e.angleDelta()
        if not pd.isNull():
            f = 1.0015 ** pd.y()
        else:
            f = WHEEL_STEP ** (ad.y() / 120.0)
        if f != 1.0:
            self.zoom_to(self.zoom_factor() * f, e.position())
        e.accept()

    def mouseDoubleClickEvent(self, e):
        if e.button() != Qt.LeftButton or not self._has_image:
            return super().mouseDoubleClickEvent(e)
        if self._fit_mode:
            self.zoom_to(1.0, e.position())
        else:
            self.fit()
        e.accept()

    def mousePressEvent(self, e):
        if e.button() == Qt.BackButton:
            self.navigateRequested.emit(-1)
            return
        if e.button() == Qt.ForwardButton:
            self.navigateRequested.emit(1)
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        self.mouseActivity.emit()
        super().mouseMoveEvent(e)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self._fit_mode and self._has_image:
            self.fit()
        self._place_overlays()

    def keyPressEvent(self, e):
        # Tastenkürzel behandelt das Hauptfenster; Pfeiltasten nicht zum Scrollen nutzen
        e.ignore()
