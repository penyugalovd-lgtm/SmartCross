"""Сессия приложения: всё состояние GUI без зависимости от Qt."""
import csv
from typing import Dict, List, Tuple

from core import APPROACHES, SCENARIOS, SimConfig, Simulation
from core.scenarios import Scenario

MODES: List[Tuple[str, str]] = [
    ("fixed", "Фиксированный цикл"),
    ("actuated", "Детекторный"),
    ("webster", "Адаптивный цикл по Вебстеру"),
    ("adaptive", "Адаптивный (гибрид)"),
]
SPEEDS: List[Tuple[str, float]] = [("×1", 1.0), ("×5", 5.0), ("×20", 20.0), ("×60", 60.0), ("×120", 120.0)]
DISTURBANCE_TITLES = {"surge": "всплеск потока ×2", "detector": "отказ детектора",
                      "incident": "инцидент: полоса блокирована", "preempt": "спецтранспорт"}


class Session:
    MAX_STEPS_PER_TICK = 4000

    def __init__(self, scenario: str = "ns_peak", mode: str = "adaptive", seed: int = 1):
        self.scenario_key = scenario
        self.mode = mode
        self.seed = seed
        self.speed = 1.0
        self.running = False
        self.manual = False
        self.manual_rates: List[float] = [450.0] * 4
        self._accum = 0.0
        self.emergency = None
        self.sim: Simulation = self._new_sim()

    def _scenario(self) -> Scenario:
        if self.manual:
            rates = self.manual_rates
            return Scenario("manual", "Ручная интенсивность", "", lambda t, r=rates: tuple(r))
        return SCENARIOS[self.scenario_key]

    def _new_sim(self) -> Simulation:
        return Simulation(self._scenario(), self.mode, SimConfig(seed=self.seed))

    def reset(self) -> None:
        self.running = False
        self._accum = 0.0
        self.emergency = None
        self.sim = self._new_sim()

    def set_mode(self, key: str) -> None:
        self.mode = key
        self.sim.set_controller(key)

    def set_scenario(self, key: str) -> None:
        self.scenario_key = key
        self.manual = False
        self.sim.scenario = SCENARIOS[key]

    def set_manual(self, flag: bool) -> None:
        if flag and not self.manual:
            self.manual_rates[:] = [round(v) for v in self.sim.scenario.rates_at(self.sim.t)]
        self.manual = flag
        self.sim.scenario = self._scenario()

    def set_rate(self, index: int, value: float) -> None:
        self.manual_rates[index] = float(value)

    def set_speed(self, speed: float) -> None:
        self.speed = float(speed)


    def advance(self, wall_seconds: float) -> int:
        if not self.running:
            return 0
        self._accum += wall_seconds * self.speed
        n = min(int(self._accum / self.sim.cfg.dt), self.MAX_STEPS_PER_TICK)
        self._accum -= n * self.sim.cfg.dt
        for _ in range(n):
            self.sim.step()
        return n

    def inject(self, kind: str, approach: str, duration: float = 120.0) -> float:
        if kind == "preempt":
            duration = self.sim.cfg.preempt_hold
            self.sim.inject("preempt", approach, duration)
            self.emergency = (approach, self.sim.t, self.sim.t + duration)
        elif kind == "surge":
            self.sim.inject("surge", approach, duration, 2.0)
        else:
            self.sim.inject(kind, approach, duration)
        return duration

    def emergency_state(self):
        if not self.emergency:
            return None
        a, t0, t1 = self.emergency
        if self.sim.t >= t1:
            self.emergency = None
            return None
        return {"approach": a, "progress": (self.sim.t - t0) / (t1 - t0)}

    def active_disturbances(self) -> List[str]:
        out = []
        for d in self.sim.disturbances:
            left = max(0.0, d.until - self.sim.t)
            if left > 0:
                out.append(f"{DISTURBANCE_TITLES.get(d.kind, d.kind)} ({d.approach or 'все'}), ещё {left:.0f} с")
        return out


    def snapshot(self) -> dict:
        sim = self.sim
        fsm = sim.fsm
        s = sim.summary()
        return {
            "t": sim.t,
            "phase": fsm.phase,
            "stage": fsm.stage,
            "t_stage": fsm.t_stage,
            "queues": {a: sim.approaches[a].length for a in APPROACHES},
            "lights": {a: fsm.light(a) for a in APPROACHES},
            "departure_ages": {a: [sim.t - x for x in sim.approaches[a].recent_departures if 0 <= sim.t - x < 4.0]
                               for a in APPROACHES},
            "rates": list(sim.scenario.rates_at(sim.t)),
            "avg_delay_s": s["avg_delay_s"],
            "throughput_vph": s["throughput_vph"],
            "departed": s["departed"],
            "in_queue": s["in_queue"],
            "switches": s["switches"],
            "emergency": self.emergency_state(),
        }

    def recent_series(self, window: float = 120.0) -> Tuple[List[float], Dict[str, List[int]]]:
        m = self.sim.metrics
        n = int(window / m.sample_dt)
        times = m.times[-n:]
        return times, {a: m.queue_series[a][-n:] for a in APPROACHES}


    def export_csv(self, path: str) -> int:
        m = self.sim.metrics
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["time_s", "queue_N", "queue_E", "queue_S", "queue_W"])
            for i, t in enumerate(m.times):
                w.writerow([f"{t:.1f}"] + [m.queue_series[a][i] for a in APPROACHES])
        return len(m.times)
