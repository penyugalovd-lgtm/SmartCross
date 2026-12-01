"""Регуляторы светофора (паттерн «Стратегия»).

Интерфейс: on_phase_start(sim) — вызывается при включении зелёного;
           want_switch(sim)   — на каждом шаге в зелёной фазе: пора ли переключаться.
Режимы:
  FIXED     — фиксированный цикл (база для сравнения);
  ACTUATED  — детекторный: продление зелёного, пока идут машины, и gap-out;
  WEBSTER   — раз в цикл пересчитывает длину цикла и зелёные по формуле Вебстера;
  ADAPTIVE  — гибрид: план Вебстера + досрочное завершение по gap-out.
"""
from typing import List

from .config import APPROACHES, PHASES, SimConfig


class Controller:
    key = "base"
    title = "Базовый"

    def __init__(self, cfg: SimConfig):
        self.cfg = cfg
        self.green: List[float] = list(cfg.fixed_green)

    def on_phase_start(self, sim) -> None:
        pass

    def want_switch(self, sim) -> bool:
        raise NotImplementedError

    # ---- вспомогательные функции -------------------------------------------------
    def _detectors_ok(self, phase: int, sim) -> bool:
        return all(sim.approaches[a].detector.ok for a in PHASES[phase])

    def _fixed_rule(self, sim) -> bool:
        return sim.fsm.t_stage >= self.green[sim.fsm.phase]

    def _gap_out(self, sim) -> bool:
        """Правило детекторного регулятора: пора ли закончить зелёный досрочно."""
        fsm = sim.fsm
        p = fsm.phase
        other = (p + 1) % len(PHASES)
        elapsed = fsm.t_stage
        if elapsed < self.cfg.min_green:
            return False
        waiting = any(sim.approaches[a].length > 0 for a in PHASES[other])
        if not waiting:
            return False                       # некому уступать — держим зелёный
        active_q = sum(sim.approaches[a].length for a in PHASES[p])
        gap = min(sim.t - sim.approaches[a].detector.last_detect for a in PHASES[p])
        return active_q == 0 and gap >= self.cfg.gap_time


class FixedTime(Controller):
    key, title = "fixed", "Фиксированный цикл"

    def want_switch(self, sim) -> bool:
        return self._fixed_rule(sim)


class Actuated(Controller):
    key, title = "actuated", "Детекторный (gap-out)"

    def want_switch(self, sim) -> bool:
        fsm, p = sim.fsm, sim.fsm.phase
        if not self._detectors_ok(p, sim):
            return self._fixed_rule(sim)       # отказ детектора → безопасный фиксированный план
        elapsed = fsm.t_stage
        other = (p + 1) % len(PHASES)
        if elapsed >= self.cfg.max_green:
            return any(sim.approaches[a].length > 0 for a in PHASES[other])
        return self._gap_out(sim)


class Webster(Controller):
    key, title = "webster", "Адаптивный цикл по Вебстеру"

    def __init__(self, cfg: SimConfig):
        super().__init__(cfg)
        self.flow_est = {a: None for a in APPROACHES}   # авт/с, сглаженные
        self.cycle_start = 0.0
        self.last_cycle = sum(cfg.fixed_green) + len(PHASES) * cfg.intergreen
        self.history: List[tuple] = []                  # (t, цикл, g1, g2) для GUI/отчётов

    def on_phase_start(self, sim) -> None:
        if sim.fsm.phase != 0:
            return
        self._replan(sim)

    def _replan(self, sim) -> None:
        cfg = self.cfg
        if sim.t < 1.0:                                 # данных ещё нет: первый цикл — по фиксированному плану
            self.cycle_start = sim.t
            return
        if not all(ap.detector.ok for ap in sim.approaches.values()):
            # отказ детектора → безопасный (fail-safe) возврат к фиксированному плану
            self.green = list(cfg.fixed_green)
            self.last_cycle = sum(self.green) + len(PHASES) * cfg.intergreen
            self.cycle_start = sim.t
            for ap in sim.approaches.values():
                ap.detector.reset_count()
            self.flow_est = {a: None for a in APPROACHES}   # старые оценки недостоверны
            return
        cyc = max(sim.t - self.cycle_start, 1.0)
        for a in APPROACHES:
            ap = sim.approaches[a]
            if ap.detector.ok:
                meas = ap.detector.count / cyc
                old = self.flow_est[a]
                self.flow_est[a] = meas if old is None else cfg.ema_alpha * meas + (1 - cfg.ema_alpha) * old
            ap.detector.reset_count()
        self.cycle_start = sim.t
        if any(v is None for v in self.flow_est.values()):
            return                                      # первый цикл — работаем по фиксированному плану
        y = {}
        for a in APPROACHES:
            ap = sim.approaches[a]
            resid = ap.length / self.last_cycle if ap.detector.ok else 0.0   # остаток очереди «растягиваем» на цикл
            y[a] = (self.flow_est[a] + resid) / cfg.sat_flow
        yp = [max(y[a] for a in ph) for ph in PHASES]
        Y = sum(yp)
        lost = len(PHASES) * cfg.lost_per_phase           # эффективный зелёный = отображаемому (см. config)
        if Y < 0.9:
            c0 = (1.5 * lost + 5.0) / (1.0 - Y)
        else:
            c0 = cfg.cycle_max
        c = min(max(c0, cfg.cycle_min), cfg.cycle_max)
        g_tot = c - lost
        if Y <= 1e-9:
            greens = [g_tot / len(PHASES)] * len(PHASES)
        else:
            greens = [g_tot * v / Y for v in yp]
        greens = [min(max(g, cfg.min_green), cfg.max_green) for g in greens]
        self.green = greens
        self.last_cycle = sum(greens) + lost
        self.history.append((sim.t, self.last_cycle, greens[0], greens[1]))

    def want_switch(self, sim) -> bool:
        return self._fixed_rule(sim)


class Adaptive(Webster):
    key, title = "adaptive", "Адаптивный (гибрид)"

    def want_switch(self, sim) -> bool:
        p = sim.fsm.phase
        if not self._detectors_ok(p, sim):
            return self._fixed_rule(sim)
        if sim.fsm.t_stage >= self.green[p]:
            return True
        return self._gap_out(sim)


CONTROLLERS = {c.key: c for c in (FixedTime, Actuated, Webster, Adaptive)}
DEFAULT_CONTROLLER = "adaptive"


def make_controller(key: str, cfg: SimConfig) -> Controller:
    return CONTROLLERS[key](cfg)
