import os
import re
import unittest

from docs.tools import arch_graph as ag

ROOT = os.path.join(os.path.dirname(__file__), "..")


def source(path):
    with open(os.path.join(ROOT, path.split(" + ")[0]), encoding="utf-8") as f:
        return f.read()


class TestArchitectureMatchesCode(unittest.TestCase):
    def test_every_module_exists_in_code(self):
        for code, name, sub, path, _ in ag.MODULES:
            src = source(path)
            if name[0].isupper():                                    # класс
                self.assertRegex(src, rf"(?m)^class {name}\b", f"{name} не найден в {path}")
            else:                                                    # модуль целиком (файл существует)
                self.assertTrue(src)

    def test_every_class_of_core_is_described(self):
        described = {m[1] for m in ag.MODULES}
        for path in ("core/model.py", "core/detector.py", "core/signal_fsm.py", "core/metrics.py", "core/scenarios.py",
                     "core/simulation.py", "gui/session.py", "gui/main_window.py", "gui/charts.py",
                     "gui/intersection_scene.py", "gui/timeline_scene.py"):
            for cls in re.findall(r"^class (\w+)", source(path), re.M):
                if cls in ("Disturbance",):                          # служебная dataclass внутри Simulation
                    continue
                self.assertIn(cls, described, f"класс {cls} ({path}) не описан в архитектуре")
        for cls in ("FixedTime", "Actuated", "Webster", "Adaptive"):
            self.assertIn(cls, described)

    def test_key_dependencies_present_in_code(self):
        checks = {
            ("SIM", "SC"): ("core/simulation.py", "rates_at"),
            ("SIM", "FSM"): ("core/simulation.py", "SignalFSM"),
            ("SIM", "MC"): ("core/simulation.py", "Metrics"),
            ("AP", "D"): ("core/model.py", "Detector"),
            ("AC", "D"): ("core/controllers.py", "detector"),
            ("MC", "AP"): ("core/metrics.py", "approaches"),
            ("SS", "SIM"): ("gui/session.py", "Simulation"),
            ("MW", "SS"): ("gui/main_window.py", "Session"),
            ("MW", "ER"): ("gui/main_window.py", "compare_modes"),
            ("MW", "IS"): ("gui/main_window.py", "IntersectionScene"),
            ("MW", "TS"): ("gui/main_window.py", "TimelineScene"),
            ("MW", "LC"): ("gui/main_window.py", "LineChart"),
        }
        for edge, (path, token) in checks.items():
            self.assertIn(edge, ag.EDGES)
            self.assertIn(token, source(path), f"{edge}: в {path} нет {token}")

    def test_core_does_not_depend_on_qt(self):
        for name in os.listdir(os.path.join(ROOT, "core")):
            if name.endswith(".py"):
                self.assertNotIn("PyQt", source("core/" + name), name)

    def test_numbers(self):
        self.assertEqual((ag.n, ag.E), (16, 29))
        self.assertLessEqual(ag.COUPLING, 0.4)


if __name__ == "__main__":
    unittest.main()
