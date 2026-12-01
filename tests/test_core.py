import unittest

from core import PHASES, SimConfig, Simulation
from core.controllers import Webster
from core.signal_fsm import GREEN, YELLOW, ALL_RED


def run(sc="ns_peak", ct="adaptive", dur=1800, seed=1):
    sim = Simulation(sc, ct, SimConfig(seed=seed))
    sim.run(dur)
    return sim


class TestConservation(unittest.TestCase):
    def test_vehicles_conserved(self):
        for ct in ("fixed", "actuated", "webster", "adaptive"):
            sim = run(ct=ct)
            arrived = sum(a.arrived for a in sim.approaches.values())
            departed = sum(a.departed for a in sim.approaches.values())
            queued = sum(a.length for a in sim.approaches.values())
            self.assertEqual(arrived, departed + queued, ct)

    def test_same_arrivals_for_all_controllers(self):
        arrived = {ct: [run(ct=ct, dur=900).approaches[a].arrived for a in "NESW"]
                   for ct in ("fixed", "actuated", "webster", "adaptive")}
        base = arrived["fixed"]
        for ct, v in arrived.items():
            self.assertEqual(v, base, ct)           # общие случайные числа → честное сравнение


class TestSignal(unittest.TestCase):
    def test_no_conflicting_greens_and_timings(self):
        sim = Simulation("balanced", "adaptive")
        last_stage, last_t = None, 0.0
        for _ in range(4000):
            sim.step()
            greens = [a for a in "NESW" if sim.fsm.light(a) == "G"]
            phases = {0 if a in PHASES[0] else 1 for a in greens}
            self.assertLessEqual(len(phases), 1)    # одновременно зелёный только у одной фазы
        durations = {YELLOW: set(), ALL_RED: set()}
        for t0, t1, ph, stage in sim.metrics.phase_log:
            if stage in durations:
                durations[stage].add(round(t1 - t0, 1))
        self.assertEqual(durations[YELLOW], {3.0})
        self.assertEqual(durations[ALL_RED], {1.0})

    def test_fixed_cycle_is_60s(self):
        sim = run("balanced", "fixed", 1200)
        starts = [t0 for t0, t1, ph, st in sim.metrics.phase_log if st == GREEN and ph == 0]
        gaps = {round(b - a, 1) for a, b in zip(starts, starts[1:])}
        self.assertEqual(gaps, {60.0})

    def test_green_limits_for_actuated(self):
        cfg = SimConfig()
        sim = run("ns_peak", "actuated", 3600)
        greens = [t1 - t0 for t0, t1, ph, st in sim.metrics.phase_log if st == GREEN]
        self.assertGreaterEqual(min(greens[1:-1]), cfg.min_green - 1e-6)
        self.assertLessEqual(max(greens), cfg.max_green + cfg.dt + 1e-6)


class TestCapacity(unittest.TestCase):
    def test_saturation_flow_during_green(self):
        sim = Simulation("overload", "fixed")
        sim.run(600)
        # NS-подход при перегрузке всегда с очередью → отъезд ≈ s·(g_eff/C)
        g_eff, c = 26.0, 60.0
        expected = 0.5 * g_eff / c * 600
        got = sim.approaches["N"].departed
        self.assertAlmostEqual(got, expected, delta=0.1 * expected)


class TestStability(unittest.TestCase):
    def test_subcritical_bounded_overload_grows(self):
        from core.experiments import queue_growth
        ok = queue_growth("balanced", "adaptive")
        bad = queue_growth("overload", "adaptive")
        self.assertLess(ok["second_half"], 2.0 * ok["first_half"] + 5)
        self.assertGreater(bad["second_half"], 1.5 * bad["first_half"])


class TestControllers(unittest.TestCase):
    def test_webster_formula(self):
        sim = Simulation("balanced", "webster")
        ctl: Webster = sim.controller
        sim.t = 60.0
        for a, f in zip("NESW", (0.3 * 0.5, 0.2 * 0.5, 0.3 * 0.5, 0.2 * 0.5)):   # y_NS=0.3, y_EW=0.2
            ctl.flow_est[a] = f
            sim.approaches[a].detector.count = int(f * 60)
        ctl.cycle_start = 0.0
        ctl.flow_est = {a: f for a, f in zip("NESW", (0.15, 0.1, 0.15, 0.1))}
        ctl.cfg.ema_alpha = 1.0
        for a in "NESW":
            sim.approaches[a].detector.count = int(ctl.flow_est[a] * 60)
        ctl._replan(sim)
        # Y = 0.3 + 0.2 = 0.5, L = 8 → C0 = (1.5·8+5)/(1−0.5) = 34 → не меньше cycle_min = 40
        self.assertAlmostEqual(ctl.last_cycle, 40.0, delta=0.5)
        self.assertGreater(ctl.green[0], ctl.green[1])             # у загруженной фазы зелёный длиннее

    def test_adaptive_beats_fixed_on_asymmetric_load(self):
        fixed = run("ns_peak", "fixed", 3600).summary()["avg_delay_s"]
        adapt = run("ns_peak", "adaptive", 3600).summary()["avg_delay_s"]
        self.assertLess(adapt, 0.5 * fixed)


class TestDisturbances(unittest.TestCase):
    def test_detector_failure_falls_back_to_fixed_and_recovers(self):
        sim = Simulation("ns_peak", "adaptive")
        sim.run(200)
        sim.inject("detector", "N", duration=100)
        sim.step()
        self.assertFalse(sim.approaches["N"].detector.ok)
        sim.run(120)
        self.assertTrue(sim.approaches["N"].detector.ok)

    def test_all_detectors_failed_degrades_to_fixed_plan(self):
        fixed = Simulation("ns_peak", "fixed")
        fixed.run(3600)
        for ct in ("adaptive", "webster", "actuated"):
            sim = Simulation("ns_peak", ct)
            sim.inject("detector", None, duration=3600)
            sim.run(3600)
            self.assertAlmostEqual(sim.summary()["avg_delay_s"], fixed.summary()["avg_delay_s"],
                                   delta=0.05 * fixed.summary()["avg_delay_s"], msg=ct)

    def test_surge_increases_arrivals(self):
        a = Simulation("balanced", "fixed"); a.run(600)
        b = Simulation("balanced", "fixed"); b.inject("surge", "N", duration=600, value=3.0); b.run(600)
        self.assertGreater(b.approaches["N"].arrived, 1.8 * a.approaches["N"].arrived)

    def test_incident_reduces_capacity(self):
        sim = Simulation("ns_peak", "fixed"); sim.inject("incident", "N", duration=600); sim.run(600)
        base = Simulation("ns_peak", "fixed"); base.run(600)
        self.assertLess(sim.approaches["N"].departed, 0.6 * base.approaches["N"].departed)

    def test_preemption_gives_green_to_requested_phase(self):
        sim = Simulation("balanced", "fixed")
        sim.run(5)                                   # идёт фаза 0 (Север–Юг)
        sim.inject("preempt", "E")                   # спецтранспорт с востока → нужна фаза 1
        for _ in range(int(12 / sim.cfg.dt)):
            sim.step()
        self.assertEqual((sim.fsm.phase, sim.fsm.stage), (1, GREEN))


if __name__ == "__main__":
    unittest.main()
