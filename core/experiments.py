"""Воспроизводимые эксперименты: сравнение регуляторов по сценариям, несколько прогонов.

Запуск:  python -m core.experiments            → data/results.csv и таблица в консоли
Все числа в отчётах (П2, П4, П5, П6) берутся отсюда, а не придумываются.
"""
import csv
import statistics as st
from pathlib import Path
from typing import Dict, List

from .config import SimConfig
from .controllers import CONTROLLERS
from .scenarios import SCENARIOS
from .simulation import Simulation

METRICS = ("avg_delay_s", "mean_queue", "max_queue", "throughput_vph", "switches")


def run_once(scenario: str, controller: str, seed: int, duration: float = 3600.0) -> dict:
    cfg = SimConfig(seed=seed)
    return Simulation(scenario, controller, cfg).run(duration)


def compare(scenarios=None, controllers=None, seeds=range(1, 21), duration: float = 3600.0) -> List[dict]:
    rows = []
    for sc in scenarios or SCENARIOS:
        for ct in controllers or CONTROLLERS:
            runs = [run_once(sc, ct, s, duration) for s in seeds]
            row = {"scenario": sc, "controller": ct, "runs": len(runs)}
            for m in METRICS:
                vals = [r[m] for r in runs]
                row[m] = st.mean(vals)
                row[m + "_std"] = st.pstdev(vals)
            rows.append(row)
    return rows


def save_csv(rows: List[dict], path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def queue_growth(scenario: str, controller: str, seed: int = 1, duration: float = 3600.0) -> Dict[str, float]:
    """Устойчивость: средняя длина очереди в 1-й и 2-й половине прогона (рост → неустойчивость)."""
    sim = Simulation(scenario, controller, SimConfig(seed=seed))
    sim.run(duration)
    tot = [sum(sim.metrics.queue_series[a][i] for a in sim.metrics.queue_series) for i in range(len(sim.metrics.times))]
    half = len(tot) // 2
    return {"first_half": st.mean(tot[:half]), "second_half": st.mean(tot[half:])}


def compare_modes(scenario: str, runs: int = 5, duration: float = 3600.0, series_step: int = 10):
    """Для экрана «Сравнение режимов»: средние показатели по runs прогонам и ряд суммарной очереди (seed = 1)."""
    rows, series = [], {}
    for ct in CONTROLLERS:
        res = [run_once(scenario, ct, seed, duration) for seed in range(1, runs + 1)]
        rows.append({"controller": ct, **{m: st.mean(r[m] for r in res) for m in METRICS}})
        sim = Simulation(scenario, ct, SimConfig(seed=1))
        sim.run(duration)
        q = sim.metrics.queue_series
        total = [sum(q[a][i] for a in q) for i in range(len(sim.metrics.times))]
        series[ct] = (sim.metrics.times[::series_step], total[::series_step])
    base = next(r for r in rows if r["controller"] == "fixed")["avg_delay_s"]
    for r in rows:
        r["delta_vs_fixed_pct"] = 100.0 * (r["avg_delay_s"] / base - 1.0) if base else 0.0
    return rows, series


if __name__ == "__main__":
    rows = compare()
    save_csv(rows, "data/results.csv")
    print(f"{'сценарий':10s} {'регулятор':10s} {'задержка, с':>14s} {'ср.очередь':>11s} {'пропуск, авт/ч':>15s}")
    for r in rows:
        print(f"{r['scenario']:10s} {r['controller']:10s} {r['avg_delay_s']:8.1f}±{r['avg_delay_s_std']:<5.1f} "
              f"{r['mean_queue']:11.1f} {r['throughput_vph']:15.0f}")
