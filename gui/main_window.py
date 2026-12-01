"""Главное окно (Controller). Разметка — в ui/main_window.ui (Qt Designer), логика — здесь.

Паттерн MVC:
  Model      — core/ (имитационная модель) + gui/session.py (состояние приложения без Qt);
  View       — ui/main_window.ui + сцены gui/intersection_scene.py, gui/timeline_scene.py, графики gui/charts.py;
  Controller — этот класс: связывает сигналы виджетов с Session и обновляет View.
"""
import os

from PyQt6 import uic
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QFileDialog, QHeaderView, QMainWindow,
                             QTableWidgetItem)

from core import APPROACH_NAMES, APPROACHES, PHASE_NAMES, SCENARIOS
from core.experiments import compare_modes
from gui.charts import APPROACH_COLORS, LineChart
from gui.intersection_scene import IntersectionScene
from gui.session import DISTURBANCE_TITLES, MODES, SPEEDS, Session
from gui.timeline_scene import TimelineScene

UI_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ui", "main_window.ui")
STAGE_TITLES = {"GREEN": "зелёный", "YELLOW": "жёлтый", "ALL_RED": "все красные"}
TICK_MS = 50

# имена виджетов, которые код ожидает найти в .ui (проверяется тестом tests/test_ui_contract.py)
REQUIRED_WIDGETS = [
    "tabs", "btnStartPause", "btnReset", "comboMode", "comboScenario", "comboSpeed",
    "viewIntersection", "viewTimeline", "lblTime", "lblPhase", "lblQueueTotal", "lblDelay", "lblThroughput",
    "lblDeparted", "chartHost",
    "comboCompareScenario", "spinCompareRuns", "btnRunCompare", "lblCompareStatus", "tableCompare",
    "chartHostCompare",
    "chkManual", "sliderN", "spinN", "sliderE", "spinE", "sliderS", "spinS", "sliderW", "spinW",
    "comboDisturbApproach", "btnSurge", "btnDetector", "btnIncident", "btnPreempt", "lblDisturbInfo", "btnExport",
    "statusbar",
]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi(UI_PATH, self)
        self.session = Session()

        self.scene_int = IntersectionScene(self)
        self.scene_tl = TimelineScene(self)
        self.viewIntersection.setScene(self.scene_int)
        self.viewTimeline.setScene(self.scene_tl)
        self.chart_queues = LineChart(self.chartHost.layout(), "Длины очередей", list(APPROACH_NAMES.values()),
                                      [APPROACH_COLORS[a] for a in APPROACHES])
        self.chart_compare = LineChart(self.chartHostCompare.layout(), "Суммарная очередь, авт.",
                                       [t for _, t in MODES], ["#78909C", "#EF8F00", "#6A4FB3", "#00897B"])

        self._fill_controls()
        self._connect()
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self.on_tick)
        self.timer.start()
        self.refresh()

    # ------------------------------------------------------------------ инициализация
    def _fill_controls(self):
        for key, title in MODES:
            self.comboMode.addItem(title, key)
        self.comboMode.setCurrentIndex([k for k, _ in MODES].index(self.session.mode))
        for key, sc in SCENARIOS.items():
            self.comboScenario.addItem(sc.title, key)
            self.comboCompareScenario.addItem(sc.title, key)
        self.comboScenario.setCurrentIndex(list(SCENARIOS).index(self.session.scenario_key))
        for title, value in SPEEDS:
            self.comboSpeed.addItem(title, value)
        self.comboSpeed.setCurrentIndex(1)
        self.session.set_speed(self.comboSpeed.currentData())
        for a in APPROACHES:
            self.comboDisturbApproach.addItem(APPROACH_NAMES[a], a)
        for i, a in enumerate(APPROACHES):
            val = int(self.session.manual_rates[i])
            getattr(self, f"slider{a}").setValue(val)
            getattr(self, f"spin{a}").setValue(val)
        self.tableCompare.setColumnCount(7)
        self.tableCompare.setHorizontalHeaderLabels(
            ["Режим", "Задержка, с", "Ср. очередь", "Макс. очередь", "Пропуск., авт/ч", "Переключений", "Δ к фикс., %"])
        self.tableCompare.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tableCompare.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

    def _connect(self):
        self.btnStartPause.clicked.connect(self.on_start_pause)
        self.btnReset.clicked.connect(self.on_reset)
        self.comboMode.currentIndexChanged.connect(self.on_mode)
        self.comboScenario.currentIndexChanged.connect(self.on_scenario)
        self.comboSpeed.currentIndexChanged.connect(self.on_speed)
        self.chkManual.toggled.connect(self.on_manual)
        for i, a in enumerate(APPROACHES):
            slider, spin = getattr(self, f"slider{a}"), getattr(self, f"spin{a}")
            slider.valueChanged.connect(spin.setValue)
            spin.valueChanged.connect(slider.setValue)
            spin.valueChanged.connect(lambda v, idx=i: self.session.set_rate(idx, v))
        self.btnSurge.clicked.connect(lambda *_: self.on_disturbance("surge"))
        self.btnDetector.clicked.connect(lambda *_: self.on_disturbance("detector"))
        self.btnIncident.clicked.connect(lambda *_: self.on_disturbance("incident"))
        self.btnPreempt.clicked.connect(lambda *_: self.on_disturbance("preempt"))
        self.btnExport.clicked.connect(self.on_export)
        self.btnRunCompare.clicked.connect(self.on_compare)

    # ------------------------------------------------------------------ обработчики
    def on_tick(self):
        if self.session.running:
            self.session.advance(TICK_MS / 1000.0)
            self.refresh()

    def on_start_pause(self, *_):
        self.session.running = not self.session.running
        self.btnStartPause.setText("Пауза" if self.session.running else "Старт")
        self.statusbar.showMessage("Моделирование запущено" if self.session.running else "Пауза")

    def on_reset(self, *_):
        self.session.reset()
        self.btnStartPause.setText("Старт")
        self.statusbar.showMessage("Сброшено")
        self.refresh()

    def on_mode(self, *_):
        self.session.set_mode(self.comboMode.currentData())
        self.statusbar.showMessage(f"Режим регулирования: {self.comboMode.currentText()}")
        self.refresh()

    def on_scenario(self, *_):
        self.chkManual.setChecked(False)
        self.session.set_scenario(self.comboScenario.currentData())
        self.statusbar.showMessage(f"Сценарий: {self.comboScenario.currentText()}")
        self.refresh()

    def on_speed(self, *_):
        self.session.set_speed(self.comboSpeed.currentData())

    def on_manual(self, checked):
        self.session.set_manual(checked)
        for i, a in enumerate(APPROACHES):          # показать текущие интенсивности в полях
            getattr(self, f"spin{a}").setValue(int(self.session.manual_rates[i]))
        for a in APPROACHES:
            getattr(self, f"slider{a}").setEnabled(checked)
            getattr(self, f"spin{a}").setEnabled(checked)

    def on_disturbance(self, kind):
        approach = self.comboDisturbApproach.currentData()
        duration = self.session.inject(kind, approach)
        title = DISTURBANCE_TITLES.get(kind, kind)
        self.statusbar.showMessage(f"Возмущение: {title}, подход {self.comboDisturbApproach.currentText()}, {duration:.0f} с")
        self.refresh()

    def on_export(self, *_):
        path, _ = QFileDialog.getSaveFileName(self, "Экспорт очередей", "queues.csv", "CSV (*.csv)")
        if path:
            n = self.session.export_csv(path)
            self.statusbar.showMessage(f"Сохранено {n} строк: {path}")

    def on_compare(self, *_):
        key = self.comboCompareScenario.currentData()
        runs = self.spinCompareRuns.value()
        self.lblCompareStatus.setText("Расчёт…")
        QApplication.setOverrideCursor(QCursor(Qt.CursorShape.WaitCursor))
        try:
            rows, series = compare_modes(key, runs)
        finally:
            QApplication.restoreOverrideCursor()
        titles = dict(MODES)
        self.tableCompare.setRowCount(len(rows))
        for r, row in enumerate(rows):
            values = [titles[row["controller"]], f"{row['avg_delay_s']:.1f}", f"{row['mean_queue']:.1f}",
                      f"{row['max_queue']:.1f}", f"{row['throughput_vph']:.0f}", f"{row['switches']:.0f}",
                      f"{row['delta_vs_fixed_pct']:+.0f}"]
            for c, text in enumerate(values):
                item = QTableWidgetItem(text)
                if c:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tableCompare.setItem(r, c, item)
        order = [k for k, _ in MODES]
        self.chart_compare.set_data([series[k][0] for k in order], [series[k][1] for k in order])
        self.lblCompareStatus.setText(f"Готово: {runs} прогонов × 1 ч на каждый режим")

    # ------------------------------------------------------------------ обновление View
    def refresh(self):
        snap = self.session.snapshot()
        self.scene_int.update_from(snap)
        self.scene_tl.update_from(snap["t"], self.session.sim.metrics.phase_log)
        times, series = self.session.recent_series()
        self.chart_queues.set_data([times] * 4, [series[a] for a in APPROACHES])
        self.lblTime.setText(f"{int(snap['t'] // 60):02d}:{int(snap['t'] % 60):02d}")
        self.lblPhase.setText(f"{PHASE_NAMES[snap['phase']]}, {STAGE_TITLES[snap['stage']]} ({snap['t_stage']:.0f} с)")
        self.lblQueueTotal.setText(f"{snap['in_queue']} авт.")
        self.lblDelay.setText(f"{snap['avg_delay_s']:.1f} с")
        self.lblThroughput.setText(f"{snap['throughput_vph']:.0f} авт/ч")
        self.lblDeparted.setText(f"{snap['departed']} авт.")
        info = self.session.active_disturbances()
        self.lblDisturbInfo.setText("Активные возмущения: " + ("; ".join(info) if info else "нет"))

    def fit_views(self):
        self.viewIntersection.fitInView(self.scene_int.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        self.viewTimeline.fitInView(self.scene_tl.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def showEvent(self, event):
        super().showEvent(event)
        self.fit_views()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_views()
