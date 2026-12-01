"""Единый источник правды об архитектуре SmartCross: модули L0, подсистемы L1, связи.

Каждый модуль L0 — реальный класс или модуль кода (колонка «Файл»). Связь «A → B» означает,
что модуль A использует модуль B (вызывает его или читает его данные) — это можно проверить по коду.
Используется отчётами П2 (иерархия, связность), П3 (граф, матрица смежности), П5 (декомпозиция).
"""

SUBSYSTEMS = {
    "S1": "Детекторы и оценка состояния",
    "S2": "Регулятор (адаптивное ядро)",
    "S3": "Сигнализация и безопасность",
    "S4": "Имитационная среда",
    "S5": "Мониторинг (GUI и статистика)",
}
# (код, класс/модуль, подсистема, файл, назначение)
MODULES = [
    ("D", "Detector", "S1", "core/detector.py", "счёт прибытий, интервалы между машинами, признак отказа"),
    ("FT", "FixedTime", "S2", "core/controllers.py", "фиксированный цикл (база для сравнения)"),
    ("AC", "Actuated", "S2", "core/controllers.py", "детекторный: продление зелёного и gap-out"),
    ("WB", "Webster", "S2", "core/controllers.py", "пересчёт цикла и зелёных по формуле Вебстера, оценка потока (EMA)"),
    ("AD", "Adaptive", "S2", "core/controllers.py", "гибрид: план Вебстера + досрочное завершение по детекторам"),
    ("FSM", "SignalFSM", "S3", "core/signal_fsm.py", "автомат сигнала: зелёный → жёлтый → все красные"),
    ("AP", "Approach", "S4", "core/model.py", "подход: очередь, прибытие и отъезд машин"),
    ("SC", "Scenario", "S4", "core/scenarios.py", "профили спроса (6 сценариев)"),
    ("SIM", "Simulation", "S4", "core/simulation.py", "шаг модели, пуассоновский поток, возмущения, приоритет спецтранспорта"),
    ("MC", "Metrics", "S5", "core/metrics.py", "ряды очередей, лог фаз, итоговые показатели"),
    ("ER", "experiments", "S5", "core/experiments.py", "модуль воспроизводимых прогонов и сравнения режимов"),
    ("SS", "Session", "S5", "gui/session.py", "состояние приложения без Qt (время, режим, возмущения, экспорт)"),
    ("MW", "MainWindow", "S5", "gui/main_window.py + ui/main_window.ui", "главное окно (Qt Designer), контроллер GUI"),
    ("IS", "IntersectionScene", "S5", "gui/intersection_scene.py", "схема перекрёстка (QGraphicsScene)"),
    ("TS", "TimelineScene", "S5", "gui/timeline_scene.py", "диаграмма фаз (QGraphicsScene)"),
    ("LC", "LineChart", "S5", "gui/charts.py", "графики очередей (QtCharts)"),
]
# направленные связи «A использует B»
EDGES = [
    ("SIM", "SC"), ("SIM", "AP"), ("SIM", "FSM"), ("SIM", "MC"),
    ("SIM", "FT"), ("SIM", "AC"), ("SIM", "WB"), ("SIM", "AD"),
    ("AP", "D"),
    ("AC", "D"), ("WB", "D"), ("AD", "D"),
    ("AC", "AP"), ("WB", "AP"), ("AD", "AP"),
    ("FT", "FSM"), ("AC", "FSM"), ("WB", "FSM"), ("AD", "FSM"),
    ("AD", "WB"),
    ("MC", "AP"),
    ("ER", "SIM"),
    ("SS", "SIM"), ("SS", "SC"),
    ("MW", "SS"), ("MW", "IS"), ("MW", "TS"), ("MW", "LC"), ("MW", "ER"),
]

n = len(MODULES)
E = len(EDGES)
PAIRS = len({frozenset(e) for e in EDGES})            # связи без учёта направления
COUPLING = PAIRS / (n * (n - 1) / 2)
_codes = {m[0] for m in MODULES}
assert len(_codes) == n and all(a in _codes and b in _codes for a, b in EDGES)
assert PAIRS == E                                      # нет «встречных» дублей
