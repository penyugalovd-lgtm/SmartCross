"""Конфигурация модели перекрёстка (все параметры в одном месте)."""
from dataclasses import dataclass

APPROACHES = ("N", "E", "S", "W")           # подходы: север, восток, юг, запад
APPROACH_NAMES = {"N": "Север", "E": "Восток", "S": "Юг", "W": "Запад"}
PHASES = (("N", "S"), ("E", "W"))           # фаза 0: Север–Юг, фаза 1: Восток–Запад
PHASE_NAMES = ("Ф1: Север–Юг", "Ф2: Восток–Запад")


@dataclass
class SimConfig:
    dt: float = 0.5                  # шаг моделирования, с
    sat_flow: float = 0.5            # поток насыщения одной полосы, авт/с (= 1800 авт/ч)
    startup_lost: float = 2.0        # потеря времени на старт в начале зелёного, с
    yellow: float = 3.0              # жёлтый, с
    all_red: float = 1.0             # «все красные», с
    amber_discharge: float = 2.0     # сколько секунд жёлтого ещё проезжают машины
    min_green: float = 8.0           # минимальный зелёный, с
    max_green: float = 50.0          # максимальный зелёный, с
    gap_time: float = 3.0            # интервал без машин для «gap-out», с
    fixed_green: tuple = (26.0, 26.0)  # план фиксированного цикла (зелёные по фазам), с
    cycle_min: float = 40.0          # границы цикла для адаптивного расчёта, с
    cycle_max: float = 120.0
    ema_alpha: float = 0.5           # сглаживание оценки интенсивности по детекторам
    preempt_hold: float = 15.0       # сколько держать зелёный для спецтранспорта, с
    seed: int = 1                    # зерно случайных чисел (общее для всех режимов)

    @property
    def intergreen(self) -> float:
        return self.yellow + self.all_red

    @property
    def lost_per_phase(self) -> float:
        """Потерянное время на фазу: старт + (межзелёное − использованный жёлтый)."""
        return self.startup_lost + (self.intergreen - self.amber_discharge)
