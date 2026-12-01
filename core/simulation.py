"""Ядро имитационной модели перекрёстка (без зависимостей от GUI)."""
from dataclasses import dataclass
from typing import Dict, Optional

from .config import APPROACHES, PHASES, SimConfig
from .controllers import Controller, make_controller
from .metrics import Metrics, summarize
from .model import Approach, poisson
from .scenarios import SCENARIOS, Scenario
from .signal_fsm import GREEN, SignalFSM


@dataclass
class Disturbance:
    kind: str            # 'surge' | 'detector' | 'incident' | 'preempt'
    approach: Optional[str]
    until: float
    value: float = 1.0


class Simulation:
    """Один перекрёсток: поток → очереди → регулятор → фазы → отъезд → статистика."""

    def __init__(self, scenario: Scenario | str = "ns_peak", controller: str = "adaptive",
                 cfg: Optional[SimConfig] = None):
        self.cfg = cfg or SimConfig()
        self.scenario = SCENARIOS[scenario] if isinstance(scenario, str) else scenario
        self.t = 0.0
        self.approaches: Dict[str, Approach] = {
            a: Approach(a, seed=self.cfg.seed * 1000 + i) for i, a in enumerate(APPROACHES)}
        self.fsm = SignalFSM(self.cfg)
        self.metrics = Metrics()
        self.controller: Controller = make_controller(controller, self.cfg)
        self.disturbances: list[Disturbance] = []
        self._preempt_phase: Optional[int] = None
        self._preempt_until = 0.0
        self._stage_start = 0.0
        self._cur_key = (0, GREEN)
        self.controller.on_phase_start(self)

    # ---------------------------------------------------------------- управление
    def set_controller(self, key: str) -> None:
        self.controller = make_controller(key, self.cfg)
        self.controller.cycle_start = self.t if hasattr(self.controller, "cycle_start") else 0
        for a in self.approaches.values():
            a.detector.reset_count()

    def set_scenario(self, key: str) -> None:
        self.scenario = SCENARIOS[key]

    def inject(self, kind: str, approach: Optional[str] = None, duration: Optional[float] = None, value: float = 2.0) -> None:
        """Возмущения: surge — всплеск спроса, detector — отказ детектора,
        incident — блокировка полосы (падение пропускной способности), preempt — спецтранспорт."""
        if duration is None:
            duration = self.cfg.preempt_hold if kind == "preempt" else 120.0
        until = self.t + duration
        if kind == "preempt":
            phase = 0 if approach in PHASES[0] else 1
            self._preempt_phase, self._preempt_until = phase, until
            self.disturbances.append(Disturbance(kind, approach, until))
            return
        self.disturbances.append(Disturbance(kind, approach, until, value))
        self._apply_disturbances()

    def _apply_disturbances(self) -> None:
        for ap in self.approaches.values():
            ap.demand_mult, ap.sat_mult, ap.detector.ok = 1.0, 1.0, True
        self.disturbances = [d for d in self.disturbances if d.until > self.t]
        for d in self.disturbances:
            targets = [self.approaches[d.approach]] if d.approach else list(self.approaches.values())
            for ap in targets:
                if d.kind == "surge":
                    ap.demand_mult *= d.value
                elif d.kind == "incident":
                    ap.sat_mult *= 0.3
                elif d.kind == "detector":
                    ap.detector.ok = False

    # ---------------------------------------------------------------- один шаг
    def step(self) -> None:
        cfg, t = self.cfg, self.t
        if self.disturbances:
            self._apply_disturbances()
        rates = self.scenario.rates_at(t)
        for a, rate in zip(APPROACHES, rates):
            ap = self.approaches[a]
            ap.arrive(t, poisson(ap.rng, rate * ap.demand_mult / 3600.0 * cfg.dt))
        # приоритет спецтранспорта
        preempt = None
        if self._preempt_phase is not None:
            if t >= self._preempt_until:
                self._preempt_phase = None
            else:
                preempt = self._preempt_phase
        fsm = self.fsm
        prev_phase, prev_stage = fsm.phase, fsm.stage
        fsm.tick(cfg.dt)
        if fsm.stage == GREEN:
            if preempt is not None:
                want = fsm.phase != preempt
                if fsm.phase == preempt:
                    want = False
            else:
                want = self.controller.want_switch(self)
        else:
            want = False
        fsm.transition(want, preempt)
        for a in APPROACHES:
            ap = self.approaches[a]
            ap.discharge(t, fsm.can_discharge(a), cfg.sat_flow, cfg.dt)
            ap.queue_area += ap.length * cfg.dt
        # журнал фаз и счётчик переключений
        self.metrics.log_stage(t, t + cfg.dt, prev_phase, prev_stage)
        if fsm.phase != prev_phase:
            self.metrics.switches += 1
        if fsm.phase_started:
            self.controller.on_phase_start(self)
        self.t = t + cfg.dt
        self.metrics.sample(self.t, self.approaches)

    def run(self, duration: float) -> dict:
        end = self.t + duration
        while self.t < end - 1e-9:
            self.step()
        return self.summary()

    def summary(self) -> dict:
        return summarize(self)
