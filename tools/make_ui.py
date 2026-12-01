from xml.sax.saxutils import escape

def S(t): return f"<string>{escape(t)}</string>"
def N(n): return f"<number>{n}</number>"
def E(e): return f"<enum>{e}</enum>"
def B(b): return f"<bool>{'true' if b else 'false'}</bool>"
def SIZE(w, h): return f"<size><width>{w}</width><height>{h}</height></size>"

def prop(name, value): return f'<property name="{name}">{value}</property>'

def widget(cls, name, props=None, children="", attrs=None):
    ps = "".join(prop(k, v) for k, v in (props or {}).items())
    at = "".join(f'<attribute name="{k}">{v}</attribute>' for k, v in (attrs or {}).items())
    return f'<widget class="{cls}" name="{name}">{ps}{at}{children}</widget>'

def layout(cls, name, items, stretch=None, props=None):
    st = f' stretch="{stretch}"' if stretch else ""
    ps = "".join(prop(k, v) for k, v in (props or {}).items())
    return f'<layout class="{cls}" name="{name}"{st}>{ps}{items}</layout>'

def item(content, row=None, col=None, span=None):
    a = ""
    if row is not None: a += f' row="{row}"'
    if col is not None: a += f' column="{col}"'
    if span: a += f' colspan="{span}"'
    return f"<item{a}>{content}</item>"

def label(name, text, extra=None):
    return widget("QLabel", name, {"text": S(text), **(extra or {})})

def spacer(name, orient="Qt::Horizontal"):
    return (f'<spacer name="{name}"><property name="orientation">{E(orient)}</property>'
            f'<property name="sizeHint" stdset="0">{SIZE(40, 20)}</property></spacer>')

BOLD = {}
H = lambda name, items, **kw: layout("QHBoxLayout", name, items, **kw)
V = lambda name, items, **kw: layout("QVBoxLayout", name, items, **kw)

# ---------------- верхняя панель управления (общая для всех вкладок)
control_row = H("controlRow", "".join([
    item(widget("QPushButton", "btnStartPause", {"text": S("Старт")})),
    item(widget("QPushButton", "btnReset", {"text": S("Сброс")})),
    item(label("labelMode", "Режим:")),
    item(widget("QComboBox", "comboMode", {"minimumSize": SIZE(210, 0)})),
    item(label("labelScenario", "Сценарий:")),
    item(widget("QComboBox", "comboScenario", {"minimumSize": SIZE(210, 0)})),
    item(label("labelSpeed", "Скорость:")),
    item(widget("QComboBox", "comboSpeed", {"minimumSize": SIZE(80, 0)})),
    item(spacer("spacerControl")),
]))

# ---------------- вкладка 1: дашборд
state_form = layout("QFormLayout", "formState", "".join(
    item(label(f"cap{n}", cap), i, 0) + item(label(n, "—", {"font": "<font><pointsize>11</pointsize><bold>true</bold></font>"}), i, 1)
    for i, (n, cap) in enumerate([("lblTime", "Время модели:"), ("lblPhase", "Фаза светофора:"),
                                  ("lblQueueTotal", "В очередях сейчас:"), ("lblDelay", "Средняя задержка:"),
                                  ("lblThroughput", "Пропускная способность:"), ("lblDeparted", "Проехало всего:")])))
group_state = widget("QGroupBox", "groupState", {"title": S("Состояние перекрёстка")}, state_form)
chart_host = widget("QFrame", "chartHost", {"minimumSize": SIZE(380, 250)}, V("chartHostLayout", ""))
group_chart = widget("QGroupBox", "groupChart", {"title": S("Статистика очередей (последние 2 мин)")},
                     V("vGroupChart", item(chart_host)))
left = V("vLeft", item(widget("QGraphicsView", "viewIntersection", {"minimumSize": SIZE(480, 480)})) +
         item(widget("QGraphicsView", "viewTimeline", {"minimumSize": SIZE(480, 120), "maximumSize": SIZE(16777215, 150)})),
         stretch="5,1")
right = V("vRight", item(group_state) + item(group_chart), stretch="0,1")
tab_dashboard = widget("QWidget", "tabDashboard", {}, H("hDashboard", item(left) + item(right), stretch="3,2"),
                       {"title": S("Дашборд")})

# ---------------- вкладка 2: сравнение режимов
cmp_row = H("hCompare", "".join([
    item(label("labelCmpScenario", "Сценарий:")),
    item(widget("QComboBox", "comboCompareScenario", {"minimumSize": SIZE(210, 0)})),
    item(label("labelCmpRuns", "Прогонов на режим:")),
    item(widget("QSpinBox", "spinCompareRuns", {"minimum": N(1), "maximum": N(20), "value": N(5)})),
    item(widget("QPushButton", "btnRunCompare", {"text": S("Сравнить режимы")})),
    item(label("lblCompareStatus", "Нажмите «Сравнить режимы»: каждый режим моделируется 1 час.")),
    item(spacer("spacerCompare")),
]))
chart_host_cmp = widget("QFrame", "chartHostCompare", {"minimumSize": SIZE(400, 260)}, V("chartHostCompareLayout", ""))
tab_compare = widget("QWidget", "tabCompare", {}, V("vCompare", item(cmp_row) +
                     item(widget("QTableWidget", "tableCompare", {"maximumSize": SIZE(16777215, 170)})) + item(chart_host_cmp),
                     stretch="0,0,1"), {"title": S("Сравнение режимов")})

# ---------------- вкладка 3: настройки и возмущения
def rate_row(i, a, title):
    return (item(label(f"labelRate{a}", f"{title}:"), i, 0) +
            item(widget("QSlider", f"slider{a}", {"minimum": N(0), "maximum": N(1500), "orientation": E("Qt::Horizontal"),
                                                  "enabled": B(False)}), i, 1) +
            item(widget("QSpinBox", f"spin{a}", {"minimum": N(0), "maximum": N(1500), "suffix": S(" авт/ч"),
                                                 "enabled": B(False)}), i, 2))

rates_grid = layout("QGridLayout", "gridRates", "".join(rate_row(i, a, t) for i, (a, t) in
                    enumerate([("N", "Север"), ("E", "Восток"), ("S", "Юг"), ("W", "Запад")])))
group_rates = widget("QGroupBox", "groupRates", {"title": S("Интенсивность потоков по направлениям")},
                     V("vRates", item(widget("QCheckBox", "chkManual",
                                             {"text": S("Задать интенсивность вручную (вместо выбранного сценария)")})) + item(rates_grid)))
dist_grid = layout("QGridLayout", "gridDist", "".join([
    item(label("labelDistApproach", "Подход:"), 0, 0),
    item(widget("QComboBox", "comboDisturbApproach"), 0, 1),
    item(widget("QPushButton", "btnSurge", {"text": S("Всплеск потока ×2 (2 мин)")}), 1, 0),
    item(widget("QPushButton", "btnDetector", {"text": S("Отказ детектора (2 мин)")}), 1, 1),
    item(widget("QPushButton", "btnIncident", {"text": S("Инцидент: полоса блокирована (2 мин)")}), 2, 0),
    item(widget("QPushButton", "btnPreempt", {"text": S("Спецтранспорт: приоритет подходу")}), 2, 1),
]))
group_dist = widget("QGroupBox", "groupDisturb", {"title": S("Возмущения")},
                    V("vDist", item(dist_grid) + item(label("lblDisturbInfo", "Активные возмущения: нет"))))
group_data = widget("QGroupBox", "groupData", {"title": S("Данные")},
                    V("vData", item(widget("QPushButton", "btnExport", {"text": S("Экспорт очередей в CSV…")}))))
tab_settings = widget("QWidget", "tabSettings", {}, V("vSettings", item(group_rates) + item(group_dist) + item(group_data) +
                      item(spacer("spacerSettings", "Qt::Vertical"))), {"title": S("Настройки и возмущения")})

tabs = widget("QTabWidget", "tabs", {"currentIndex": N(0)}, tab_dashboard + tab_compare + tab_settings)
central = widget("QWidget", "centralwidget", {}, V("vMain", item(control_row) + item(tabs), stretch="0,1"))
main = widget("QMainWindow", "MainWindow", {
    "geometry": "<rect><x>0</x><y>0</y><width>1280</width><height>820</height></rect>",
    "windowTitle": S("SmartCross — адаптивное управление перекрёстком")},
    central + widget("QStatusBar", "statusbar"))
ui_xml = f'<?xml version="1.0" encoding="UTF-8"?>\n<ui version="4.0"><class>MainWindow</class>{main}<resources/><connections/></ui>\n'
from xml.dom import minidom
open("ui/main_window.ui", "w", encoding="utf-8").write(minidom.parseString(ui_xml.encode("utf-8")).toprettyxml(indent=" ", encoding="UTF-8").decode("utf-8"))
print("ui written", len(ui_xml))
