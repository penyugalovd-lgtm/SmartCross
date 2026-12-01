import csv
import os
import tempfile
import unittest

from gui.session import MODES, Session


class TestSession(unittest.TestCase):
    def test_advance_respects_speed_and_pause(self):
        s = Session()
        self.assertEqual(s.advance(1.0), 0)               # на паузе время не идёт
        s.running = True
        s.set_speed(10)
        n = s.advance(1.0)                                 # 1 с реального времени × 10 = 10 с модельного = 20 шагов
        self.assertEqual(n, 20)
        self.assertAlmostEqual(s.sim.t, 10.0)

    def test_fractional_ticks_accumulate(self):
        s = Session(); s.running = True; s.set_speed(1)
        total = sum(s.advance(0.05) for _ in range(40))    # 40 тиков по 50 мс = 2 с реального времени
        self.assertAlmostEqual(s.sim.t, total * s.sim.cfg.dt)
        self.assertAlmostEqual(s.sim.t, 2.0, delta=0.5)

    def test_mode_switch_keeps_queues(self):
        s = Session(); s.running = True; s.set_speed(60); s.advance(2.0)
        before = s.snapshot()["in_queue"]
        s.set_mode("fixed")
        self.assertEqual(s.mode, "fixed")
        self.assertEqual(s.sim.controller.key, "fixed")
        self.assertEqual(s.snapshot()["in_queue"], before)

    def test_all_modes_available(self):
        self.assertEqual([k for k, _ in MODES], ["fixed", "actuated", "webster", "adaptive"])

    def test_manual_rates_change_arrivals_live(self):
        s = Session(); s.set_manual(True)
        for i in range(4):
            s.set_rate(i, 0)
        s.running = True; s.set_speed(60); s.advance(2.0)
        self.assertEqual(sum(a.arrived for a in s.sim.approaches.values()), 0)
        s.set_rate(0, 1500)
        s.advance(2.0)
        self.assertGreater(s.sim.approaches["N"].arrived, 0)

    def test_scenario_switch_turns_manual_off(self):
        s = Session(); s.set_manual(True)
        s.set_scenario("night")
        self.assertFalse(s.manual)
        self.assertEqual(s.sim.scenario.key, "night")

    def test_manual_starts_from_current_scenario_rates(self):
        s = Session(scenario="ns_peak"); s.set_manual(True)
        self.assertEqual(s.manual_rates, [800, 300, 700, 250])

    def test_disturbances_listed_and_expire(self):
        s = Session(); s.inject("surge", "N", 10); s.inject("detector", "E", 10)
        self.assertEqual(len(s.active_disturbances()), 2)
        s.running = True; s.set_speed(60); s.advance(1.0)   # 60 с модельного времени
        s.sim.step()
        self.assertEqual(s.active_disturbances(), [])

    def test_preempt_changes_phase(self):
        s = Session(mode="fixed"); s.running = True; s.set_speed(1); s.advance(5.0)
        s.inject("preempt", "E")
        s.set_speed(10); s.advance(1.5)
        snap = s.snapshot()
        self.assertEqual((snap["phase"], snap["stage"]), (1, "GREEN"))

    def test_preempt_lasts_hold_time_not_two_minutes(self):
        s = Session(mode="fixed"); s.running = True; s.set_speed(1); s.advance(5.0)
        duration = s.inject("preempt", "E")
        self.assertEqual(duration, s.sim.cfg.preempt_hold)
        s.set_speed(10); s.advance(2.5)                      # +25 с модельного времени
        self.assertEqual(s.active_disturbances(), [])        # приоритет уже закончился
        self.assertIsNone(s.snapshot()["emergency"])

    def test_emergency_progress_for_view(self):
        s = Session(mode="fixed"); s.running = True; s.set_speed(1); s.advance(5.0)
        self.assertIsNone(s.snapshot()["emergency"])
        s.inject("preempt", "S")
        s.set_speed(2); s.advance(2.0)                       # +4 с из 15
        em = s.snapshot()["emergency"]
        self.assertEqual(em["approach"], "S")
        self.assertGreater(em["progress"], 0.2); self.assertLess(em["progress"], 0.35)
        s.reset()
        self.assertIsNone(s.snapshot()["emergency"])

    def test_snapshot_keys_and_export(self):
        s = Session(); s.running = True; s.set_speed(60); s.advance(3.0)
        snap = s.snapshot()
        for k in ("t", "phase", "stage", "queues", "lights", "departure_ages", "avg_delay_s", "throughput_vph", "in_queue"):
            self.assertIn(k, snap)
        self.assertEqual(set(snap["queues"]), set("NESW"))
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "q.csv")
            n = s.export_csv(path)
            with open(path, encoding="utf-8") as f:
                rows = list(csv.reader(f))
            self.assertEqual(rows[0], ["time_s", "queue_N", "queue_E", "queue_S", "queue_W"])
            self.assertEqual(len(rows) - 1, n)
            self.assertGreater(n, 100)

    def test_reset_clears_state(self):
        s = Session(); s.running = True; s.set_speed(60); s.advance(2.0)
        s.reset()
        self.assertEqual(s.sim.t, 0.0)
        self.assertFalse(s.running)

    def test_recent_series_window(self):
        s = Session(); s.running = True; s.set_speed(60); s.advance(4.0)   # 240 с
        times, series = s.recent_series(120)
        self.assertLessEqual(len(times), 120)
        self.assertEqual(len(series["N"]), len(times))


if __name__ == "__main__":
    unittest.main()
