"""Сбор статистики: очереди, задержки, пропускная способность, лог фаз."""
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from .config import APPROACHES


@dataclass
class Metrics:
    sample_dt: float = 1.0
    times: List[float] = field(default_factory=list)
    queue_series: Dict[str, List[int]] = field(default_factory=lambda: {a: [] for a in APPROACHES})
    phase_log: List[Tuple[float, float, int, str]] = field(default_factory=list)  # (t0, t1, фаза, стадия)
    switches: int = 0
    _last_sample: float = -1e9

    def sample(self, t: float, approaches) -> None:
        if t - self._last_sample >= self.sample_dt - 1e-9:
            self._last_sample = t
            self.times.append(t)
            for a in APPROACHES:
                self.queue_series[a].append(approaches[a].length)

    def log_stage(self, t0: float, t1: float, phase: int, stage: str) -> None:
        if self.phase_log and self.phase_log[-1][2] == phase and self.phase_log[-1][3] == stage \
                and abs(self.phase_log[-1][1] - t0) < 1e-6:
            last = self.phase_log[-1]
            self.phase_log[-1] = (last[0], t1, phase, stage)
        else:
            self.phase_log.append((t0, t1, phase, stage))


def summarize(sim) -> dict:
    """Итоговые показатели прогона."""
    aps = sim.approaches
    arrived = sum(a.arrived for a in aps.values())
    departed = sum(a.departed for a in aps.values())
    delay_sum = sum(a.delay_sum for a in aps.values())
    # задержка тех, кто ещё стоит в очереди, тоже считается (иначе перегрузка выглядит «хорошо»)
    for a in aps.values():
        delay_sum += sum(sim.t - x for x in a.queue)
    served_or_waiting = departed + sum(a.length for a in aps.values())
    t = max(sim.t, 1e-9)
    return {
        "time_s": sim.t,
        "arrived": arrived,
        "departed": departed,
        "in_queue": sum(a.length for a in aps.values()),
        "avg_delay_s": delay_sum / max(served_or_waiting, 1),
        "mean_queue": sum(a.queue_area for a in aps.values()) / t,
        "max_queue": max(a.max_queue for a in aps.values()),
        "max_queue_by_approach": {k: a.max_queue for k, a in aps.items()},
        "throughput_vph": departed / t * 3600.0,
        "switches": sim.metrics.switches,
    }
