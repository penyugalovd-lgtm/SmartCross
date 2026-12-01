import sys
import types
import unittest
from unittest.mock import MagicMock

try:
    import PyQt6  # noqa: F401
    HAVE_QT = True
except ImportError:
    HAVE_QT = False


class _Meta(type):
    def __getattr__(cls, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return MagicMock()


class _Stub(metaclass=_Meta):
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        v = MagicMock()
        object.__setattr__(self, name, v)
        return v


def _module(name):
    mod = types.ModuleType(name)

    def getter(attr):
        if attr.startswith("__"):
            raise AttributeError(attr)
        cls = _Meta(attr, (_Stub,), {})
        setattr(mod, attr, cls)
        return cls
    mod.__getattr__ = getter
    return mod


class TestGuiSmoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._saved = {k: sys.modules.get(k) for k in list(sys.modules) if k.startswith(("PyQt6", "gui."))}
        names = ["PyQt6", "PyQt6.QtCore", "PyQt6.QtGui", "PyQt6.QtWidgets", "PyQt6.QtCharts"]
        mods = {n: _module(n) for n in names}
        uic = types.ModuleType("PyQt6.uic")
        uic.loadUi = lambda path, widget: None
        mods["PyQt6"].uic = uic
        for n, m in mods.items():
            sys.modules[n] = m
        sys.modules["PyQt6.uic"] = uic
        for k in [k for k in sys.modules if k.startswith("gui.")]:
            del sys.modules[k]

    @classmethod
    def tearDownClass(cls):
        for k in [k for k in sys.modules if k.startswith(("PyQt6", "gui."))]:
            del sys.modules[k]

    def test_scenes_update(self):
        from gui.intersection_scene import IntersectionScene
        from gui.session import Session
        from gui.timeline_scene import TimelineScene
        s = Session(); s.running = True; s.set_speed(60); s.advance(3.0)
        IntersectionScene().update_from(s.snapshot())
        TimelineScene().update_from(s.sim.t, s.sim.metrics.phase_log)

    def test_main_window_flow(self):
        from gui.main_window import MainWindow
        w = MainWindow()
        w.session.running = True
        w.session.set_speed(60)
        w.on_tick()
        w.on_start_pause()
        w.on_reset()
        w.comboDisturbApproach.currentData.return_value = "N"
        w.on_disturbance("surge")
        w.on_disturbance("detector")
        w.on_disturbance("preempt")
        w.on_manual(True)
        w.spinCompareRuns.value.return_value = 2
        w.comboCompareScenario.currentData.return_value = "night"
        w.comboMode.currentData.return_value = "fixed"
        w.on_mode()
        w.on_compare()
        self.assertEqual(w.session.mode, "fixed")
        w.fit_views()


if __name__ == "__main__":
    unittest.main()
