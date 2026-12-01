import ast
import os
import re
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.join(os.path.dirname(__file__), "..")
UI = os.path.join(ROOT, "ui", "main_window.ui")
KNOWN_CLASSES = {"QMainWindow", "QWidget", "QTabWidget", "QPushButton", "QComboBox", "QLabel", "QGroupBox", "QFrame",
                 "QGraphicsView", "QTableWidget", "QSpinBox", "QSlider", "QCheckBox", "QStatusBar"}
KNOWN_LAYOUTS = {"QVBoxLayout", "QHBoxLayout", "QGridLayout", "QFormLayout"}


def required_widgets():
    with open(os.path.join(ROOT, "gui", "main_window.py"), encoding="utf-8") as fh:
        src = fh.read()
    node = next(n for n in ast.parse(src).body if isinstance(n, ast.Assign) and n.targets[0].id == "REQUIRED_WIDGETS")
    return ast.literal_eval(node.value)


class TestUiContract(unittest.TestCase):
    def setUp(self):
        self.tree = ET.parse(UI)                           # файл — корректный XML
        self.names = {}
        for el in self.tree.iter():
            if el.tag in ("widget", "layout", "spacer"):
                self.names.setdefault(el.get("name"), el.get("class", el.tag))

    def test_required_widgets_exist(self):
        missing = [n for n in required_widgets() if n not in self.names]
        self.assertEqual(missing, [])

    def test_object_names_unique(self):
        all_names = [el.get("name") for el in self.tree.iter() if el.tag in ("widget", "layout", "spacer")]
        self.assertEqual(len(all_names), len(set(all_names)))

    def test_only_known_qt_classes(self):
        for name, cls in self.names.items():
            self.assertTrue(cls in KNOWN_CLASSES or cls in KNOWN_LAYOUTS or cls == "spacer", f"{name}: {cls}")

    def test_widget_types_match_code_usage(self):
        types = {"btnStartPause": "QPushButton", "comboMode": "QComboBox", "viewIntersection": "QGraphicsView",
                 "viewTimeline": "QGraphicsView", "tableCompare": "QTableWidget", "sliderN": "QSlider",
                 "spinN": "QSpinBox", "chkManual": "QCheckBox", "chartHost": "QFrame", "chartHostCompare": "QFrame", "statusbar": "QStatusBar", "tabs": "QTabWidget"}
        for n, c in types.items():
            self.assertEqual(self.names[n], c, n)

    def test_three_tabs(self):
        tabs = next(el for el in self.tree.iter("widget") if el.get("name") == "tabs")
        pages = [w for w in tabs.findall("widget")]
        self.assertGreaterEqual(len(pages), 3)             # требование: минимум 3 экрана

    def test_all_getattr_widgets_exist(self):
        with open(os.path.join(ROOT, "gui", "main_window.py"), encoding="utf-8") as fh:
            src = fh.read()
        for prefix in re.findall(r'getattr\(self, f"(\w+?)\{a\}"\)', src):
            for a in "NESW":
                self.assertIn(prefix + a, self.names)


if __name__ == "__main__":
    unittest.main()
