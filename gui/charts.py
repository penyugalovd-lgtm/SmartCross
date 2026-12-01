"""Линейные графики на QtCharts (пакет PyQt6-Charts). Если пакета нет — показывается подсказка."""
import math

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPainter
from PyQt6.QtWidgets import QLabel

try:
    from PyQt6.QtCharts import QChart, QChartView, QLineSeries, QValueAxis
    HAVE_CHARTS = True
except ImportError:           # pragma: no cover
    HAVE_CHARTS = False

APPROACH_COLORS = {"N": "#1E66C2", "E": "#EF8F00", "S": "#00897B", "W": "#6A4FB3"}


class LineChart:
    """Обёртка: создаёт QChartView, вставляет в layout, обновляет серии по данным."""

    def __init__(self, layout, title, names, colors, x_title="время, с", y_title="авт."):
        self.ok = HAVE_CHARTS
        if not HAVE_CHARTS:
            hint = QLabel("Для графиков установите пакет:  pip install PyQt6-Charts")
            hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(hint)
            return
        self.chart = QChart()
        self.chart.setTitle(title)
        self.chart.legend().setVisible(True)
        self.ax = QValueAxis()
        self.ay = QValueAxis()
        self.ax.setTitleText(x_title)
        self.ay.setTitleText(y_title)
        self.ax.setLabelFormat("%.0f")
        self.ay.setLabelFormat("%.0f")
        self.chart.addAxis(self.ax, Qt.AlignmentFlag.AlignBottom)
        self.chart.addAxis(self.ay, Qt.AlignmentFlag.AlignLeft)
        self.series = []
        for name, color in zip(names, colors):
            s = QLineSeries()
            s.setName(name)
            s.setColor(QColor(color))
            self.chart.addSeries(s)
            s.attachAxis(self.ax)
            s.attachAxis(self.ay)
            self.series.append(s)
        view = QChartView(self.chart)
        view.setRenderHint(QPainter.RenderHint.Antialiasing)
        layout.addWidget(view)

    def set_data(self, xs_list, ys_list):
        if not self.ok:
            return
        top, x_max = 5.0, 1.0
        for s_, xs, ys in zip(self.series, xs_list, ys_list):
            s_.replace([QPointF(float(x), float(y)) for x, y in zip(xs, ys)])
            if ys:
                top = max(top, max(ys))
            if xs:
                x_max = max(x_max, xs[-1])
        starts = [xs[0] for xs in xs_list if xs]
        x_min = min(starts) if starts else 0.0
        x_max = max(x_max, x_min + 1)
        top = max(5, math.ceil(top))
        self.ax.setRange(x_min, x_max)
        self.ay.setRange(0, top)
        self._ticks(self.ax, x_min, x_max, 6)
        self._ticks(self.ay, 0, top, 6)

    @staticmethod
    def _ticks(axis, lo, hi, want):
        """«круглые» отметки на оси (1, 2, 5, 10, 20, 50 ...): целые числа вместо 176,5; 206,3."""
        raw = (hi - lo) / want
        step = 1.0
        for base in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000):
            step = float(base)
            if base >= raw:
                break
        try:
            axis.setTickType(type(axis).TickType.TicksDynamic)
            axis.setTickAnchor(math.ceil(lo / step) * step)
            axis.setTickInterval(step)
        except AttributeError:       # очень старый Qt: оставляем автоматические отметки
            pass
