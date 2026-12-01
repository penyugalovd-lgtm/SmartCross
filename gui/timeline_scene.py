"""Динамика фаз светофора: диаграмма Ганта за последние 2 минуты (элементы QGraphicsScene)."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QPen
from PyQt6.QtWidgets import QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem

W, H = 760, 120
LEFT, RIGHT = 170, 20
ROW_Y = (28, 70)
ROW_H = 30
WINDOW = 120.0
PHASE_TITLES = ("Ф1  Север–Юг", "Ф2  Восток–Запад")
STAGE_COLORS = {"GREEN": "#2E7D32", "YELLOW": "#F9A825"}


class TimelineScene(QGraphicsScene):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSceneRect(0, 0, W, H)
        self.setBackgroundBrush(QBrush(QColor("#FAFAFA")))
        self._dyn = []

    def _add(self, item):
        self.addItem(item)
        self._dyn.append(item)
        return item

    def _rect(self, x, y, w, h, color):
        it = QGraphicsRectItem(x, y, max(w, 0.5), h)
        it.setBrush(QBrush(QColor(color)))
        it.setPen(QPen(Qt.PenStyle.NoPen))
        return self._add(it)

    def _text(self, x, y, text, size=9, bold=False):
        it = QGraphicsSimpleTextItem(text)
        it.setFont(QFont("Arial", size, QFont.Weight.Bold if bold else QFont.Weight.Normal))
        it.setBrush(QBrush(QColor("#263238")))
        it.setPos(x, y)
        return self._add(it)

    def update_from(self, t_now: float, phase_log) -> None:
        for it in self._dyn:
            self.removeItem(it)
        self._dyn = []
        end = max(WINDOW, t_now)
        start = end - WINDOW
        scale = (W - LEFT - RIGHT) / WINDOW

        def x_of(t):
            return LEFT + (t - start) * scale

        for row, title in enumerate(PHASE_TITLES):
            self._text(8, ROW_Y[row] + 6, title, 10, True)
            self._rect(LEFT, ROW_Y[row], W - LEFT - RIGHT, ROW_H, "#C62828")      # красный фон
        for t0, t1, ph, stage in phase_log:
            if t1 <= start or stage not in STAGE_COLORS:
                continue
            a, b = max(t0, start), min(t1, end)
            self._rect(x_of(a), ROW_Y[ph], (b - a) * scale, ROW_H, STAGE_COLORS[stage])
        tick = int(start // 20 * 20)
        while tick <= end:
            if tick >= start:
                self._text(x_of(tick) - 10, ROW_Y[1] + ROW_H + 4, f"{tick} с", 8)
            tick += 20
        self._text(LEFT, 4, "Динамика фаз (зелёный / жёлтый / красный), последние 2 мин", 9)
