"""Конечный автомат светофора: зелёный → жёлтый → «все красные» → следующая фаза."""
from .config import PHASES, SimConfig

GREEN, YELLOW, ALL_RED = "GREEN", "YELLOW", "ALL_RED"


class SignalFSM:
    def __init__(self, cfg: SimConfig):
        self.cfg = cfg
        self.phase = 0
        self.stage = GREEN
        self.t_stage = 0.0
        self.next_phase = 1
        self.phase_started = False   # True в шаге, когда включился зелёный (хук для регулятора)

    def tick(self, dt: float) -> None:
        """Время в текущей стадии идёт вперёд (до принятия решения регулятором)."""
        self.phase_started = False
        self.t_stage += dt

    def transition(self, want_switch: bool, preempt_phase=None) -> None:
        """Переходы автомата (вызывается после tick)."""
        if self.stage == GREEN:
            if want_switch:
                if preempt_phase is not None and preempt_phase != self.phase:
                    self.next_phase = preempt_phase
                else:
                    self.next_phase = (self.phase + 1) % len(PHASES)
                self.stage, self.t_stage = YELLOW, 0.0
        elif self.stage == YELLOW:
            if self.t_stage >= self.cfg.yellow:
                self.stage, self.t_stage = ALL_RED, 0.0
        else:  # ALL_RED
            if self.t_stage >= self.cfg.all_red:
                self.phase, self.stage, self.t_stage = self.next_phase, GREEN, 0.0
                self.phase_started = True

    def can_discharge(self, approach: str) -> bool:
        if approach not in PHASES[self.phase]:
            return False
        if self.stage == GREEN:
            return self.t_stage >= self.cfg.startup_lost
        if self.stage == YELLOW:
            return self.t_stage < self.cfg.amber_discharge
        return False

    def light(self, approach: str) -> str:
        """'G' / 'Y' / 'R' для отрисовки светофора."""
        if approach not in PHASES[self.phase]:
            return "R"
        return {GREEN: "G", YELLOW: "Y", ALL_RED: "R"}[self.stage]
