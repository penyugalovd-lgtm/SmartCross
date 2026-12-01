from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QPen
from PyQt6.QtWidgets import (QGraphicsEllipseItem, QGraphicsLineItem, QGraphicsRectItem,
                             QGraphicsScene, QGraphicsSimpleTextItem)

SIZE = 800
C = SIZE // 2           # центр сцены
HALF_ROAD = 50          # половина ширины дороги
CAR_STEP = 34           # шаг между машинами в очереди
MAX_QUEUE_DRAWN = 11
DEP_POOL = 6

LIGHT_COLORS = {"G": "#2E7D32", "Y": "#F9A825", "R": "#C62828"}
NAMES = {"N": "Север", "E": "Восток", "S": "Юг", "W": "Запад"}


def _stop_geometry(a: str):
    """(x, y) первой машины, шаг по x, шаг по y, вертикальная ли полоса, направление отъезда (dx, dy)."""
    if a == "N":
        return (C - 25, C - HALF_ROAD - 20), 0, -CAR_STEP, True, (0, 1)
    if a == "S":
        return (C + 25, C + HALF_ROAD + 20), 0, CAR_STEP, True, (0, -1)
    if a == "E":
        return (C + HALF_ROAD + 20, C - 25), CAR_STEP, 0, False, (-1, 0)
    return (C - HALF_ROAD - 20, C + 25), -CAR_STEP, 0, False, (1, 0)   # W


def _stop_point(a: str):
    """Точка на стоп-линии в полосе подхода (откуда стартуют уезжающие машины)."""
    (x0, y0), _, _, vertical, _ = _stop_geometry(a)
    if a == "N":
        return x0, C - HALF_ROAD
    if a == "S":
        return x0, C + HALF_ROAD
    if a == "E":
        return C + HALF_ROAD, y0
    return C - HALF_ROAD, y0


class IntersectionScene(QGraphicsScene):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSceneRect(0, 0, SIZE, SIZE)
        self.setBackgroundBrush(QBrush(QColor("#CFD8DC")))
        self._build_roads()
        self.cars = {}        # очередь: по подходам список прямоугольников
        self.deps = {}        # уезжающие машины
        self.lights = {}
        self.labels = {}
        self.more = {}
        for a in "NESW":
            _, _, _, vertical, _ = _stop_geometry(a)
            w, h = (16, 28) if vertical else (28, 16)
            self.cars[a] = [self._car(w, h, "#546E7A") for _ in range(MAX_QUEUE_DRAWN)]
            self.deps[a] = [self._car(w, h, "#26A69A") for _ in range(DEP_POOL)]
            lamp = QGraphicsEllipseItem(-11, -11, 22, 22)
            lamp.setPen(QPen(QColor("#263238"), 2))
            lamp.setZValue(5)
            self.addItem(lamp)
            self.lights[a] = lamp
            lab = QGraphicsSimpleTextItem("")
            lab.setFont(QFont("Arial", 11, QFont.Weight.Bold))
            lab.setBrush(QBrush(QColor("#263238")))
            self.addItem(lab)
            self.labels[a] = lab
            more = QGraphicsSimpleTextItem("")
            more.setFont(QFont("Arial", 10, QFont.Weight.Bold))
            more.setBrush(QBrush(QColor("#B71C1C")))
            self.addItem(more)
            self.more[a] = more
        self.emg = QGraphicsRectItem(-10, -18, 20, 36)         # спецтранспорт: мигает красным / синим
        self.emg.setPen(QPen(QColor("#FFFFFF"), 2))
        self.emg.setZValue(8)
        self.emg.setVisible(False)
        self.addItem(self.emg)
        self.emg_label = QGraphicsSimpleTextItem("СПЕЦТРАНСПОРТ")
        self.emg_label.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        self.emg_label.setBrush(QBrush(QColor("#D32F2F")))
        self.emg_label.setZValue(9)
        self.emg_label.setVisible(False)
        self.addItem(self.emg_label)
        self.lights["N"].setPos(C - HALF_ROAD - 16, C - HALF_ROAD - 16)
        self.lights["S"].setPos(C + HALF_ROAD + 16, C + HALF_ROAD + 16)
        self.lights["E"].setPos(C + HALF_ROAD + 16, C - HALF_ROAD - 16)
        self.lights["W"].setPos(C - HALF_ROAD - 16, C + HALF_ROAD + 16)
        self.labels["N"].setPos(C + 60, 12)
        self.labels["S"].setPos(C + 60, SIZE - 44)
        self.labels["E"].setPos(SIZE - 150, C - 85)
        self.labels["W"].setPos(12, C + 62)

    # ---------------------------------------------------------------- статика
    def _rect(self, x, y, w, h, color, z=0):
        it = QGraphicsRectItem(x, y, w, h)
        it.setBrush(QBrush(QColor(color)))
        it.setPen(QPen(Qt.PenStyle.NoPen))
        it.setZValue(z)
        self.addItem(it)
        return it

    def _car(self, w, h, color):
        it = QGraphicsRectItem(-w / 2, -h / 2, w, h)
        it.setBrush(QBrush(QColor(color)))
        it.setPen(QPen(QColor("#102027"), 1))
        it.setZValue(4)
        it.setVisible(False)
        self.addItem(it)
        return it

    def _build_roads(self):
        ext = 2500                                                            # дороги уходят за пределы сцены
        self._rect(C - HALF_ROAD, -ext, 2 * HALF_ROAD, SIZE + 2 * ext, "#455A64")    # вертикальная дорога
        self._rect(-ext, C - HALF_ROAD, SIZE + 2 * ext, 2 * HALF_ROAD, "#455A64")    # горизонтальная дорога
        self._rect(C - HALF_ROAD, C - HALF_ROAD, 2 * HALF_ROAD, 2 * HALF_ROAD, "#37474F", 1)
        dash = QPen(QColor("#ECEFF1"), 2, Qt.PenStyle.DashLine)
        for x1, y1, x2, y2 in ((C, -ext, C, C - HALF_ROAD), (C, C + HALF_ROAD, C, SIZE + ext),
                               (-ext, C, C - HALF_ROAD, C), (C + HALF_ROAD, C, SIZE + ext, C)):
            ln = QGraphicsLineItem(x1, y1, x2, y2)
            ln.setPen(dash)
            ln.setZValue(2)
            self.addItem(ln)
        for x, y, w, h in ((C - HALF_ROAD, C - HALF_ROAD - 4, HALF_ROAD, 4), (C, C + HALF_ROAD, HALF_ROAD, 4),
                           (C + HALF_ROAD, C - HALF_ROAD, 4, HALF_ROAD), (C - HALF_ROAD - 4, C, 4, HALF_ROAD)):
            self._rect(x, y, w, h, "#FFFFFF", 3)                                   # стоп-линии

    # ---------------------------------------------------------------- динамика
    def update_from(self, snap: dict) -> None:
        for a in "NESW":
            (x0, y0), sx, sy, vertical, (dx, dy) = _stop_geometry(a)
            q = snap["queues"][a]
            for k, car in enumerate(self.cars[a]):
                car.setVisible(k < q)
                if k < q:
                    car.setPos(x0 + sx * k, y0 + sy * k)
            self.more[a].setText(f"+{q - MAX_QUEUE_DRAWN}" if q > MAX_QUEUE_DRAWN else "")
            mx, my = x0 + sx * MAX_QUEUE_DRAWN, y0 + sy * MAX_QUEUE_DRAWN
            self.more[a].setPos(mx - 12, my - 10)
            ages = snap["departure_ages"][a]
            sx0, sy0 = _stop_point(a)
            for k, car in enumerate(self.deps[a]):
                car.setVisible(k < len(ages))
                if k < len(ages):
                    d = ages[k] / 4.0 * 340.0                  # 4 с на проезд перекрёстка и выезд
                    car.setPos(sx0 + dx * d, sy0 + dy * d)
            self.lights[a].setBrush(QBrush(QColor(LIGHT_COLORS[snap["lights"][a]])))
            self.labels[a].setText(f"{NAMES[a]}: очередь {q}")
        self._update_emergency(snap)

    def _update_emergency(self, snap: dict) -> None:
        em = snap.get("emergency")
        self.emg.setVisible(bool(em))
        self.emg_label.setVisible(bool(em))
        if not em:
            return
        a = em["approach"]
        _, _, _, vertical, (dx, dy) = _stop_geometry(a)
        sx0, sy0 = _stop_point(a)
        dist = em["progress"] * 640.0 - 300.0                  # от 300 px до стоп-линии → через перекрёсток и дальше
        self.emg.setRect(*((-10, -18, 20, 36) if vertical else (-18, -10, 36, 20)))
        flash = int(snap["t"] * 3) % 2
        self.emg.setBrush(QBrush(QColor("#D32F2F" if flash else "#1565C0")))
        x, y = sx0 + dx * dist, sy0 + dy * dist
        self.emg.setPos(x, y)
        self.emg_label.setPos(x + 18, y - 28)
