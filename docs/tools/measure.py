import csv
import json
import statistics as st
import time

from core import SimConfig, Simulation, SCENARIOS, CONTROLLERS, PHASES
from core.controllers import Webster

out = {}

# 1. Снижение задержки относительно фиксированного цикла (по results.csv, 20 прогонов)
rows = list(csv.DictReader(open("data/results.csv", encoding="utf-8")))
delay = {(r["scenario"], r["controller"]): float(r["avg_delay_s"]) for r in rows}
red = {}
for sc in SCENARIOS:
    for ct in ("actuated", "webster", "adaptive"):
        red[f"{sc}/{ct}"] = 1 - delay[(sc, ct)] / delay[(sc, "fixed")]
out["reduction_vs_fixed"] = red
normal = [s for s in SCENARIOS if s != "overload"]
out["mean_reduction_normal"] = {ct: st.mean(red[f"{s}/{ct}"] for s in normal) for ct in ("actuated", "webster", "adaptive")}

# 2. Скорость моделирования и время пересчёта плана
t0 = time.perf_counter(); Simulation("ns_peak", "adaptive").run(3600); wall = time.perf_counter() - t0
out["sim_speedup"] = 3600 / wall
times = []
sim = Simulation("ns_peak", "adaptive"); ctl: Webster = sim.controller
orig = ctl._replan
def timed(s):
    a = time.perf_counter(); orig(s); times.append(time.perf_counter() - a)
ctl._replan = timed
sim.run(3600)
out["replan_ms_max"] = max(times) * 1000
out["replan_ms_mean"] = st.mean(times) * 1000
out["replans"] = len(times)

# 3. Безопасность: конфликтные зелёные во всех сочетаниях сценарий × регулятор
violations, steps = 0, 0
for sc in SCENARIOS:
    for ct in CONTROLLERS:
        s = Simulation(sc, ct)
        for _ in range(int(3600 / s.cfg.dt)):
            s.step()
            ph = {0 if a in PHASES[0] else 1 for a in "NESW" if s.fsm.light(a) == "G"}
            violations += len(ph) > 1
            steps += 1
out["conflict_steps_checked"] = steps
out["conflict_violations"] = violations

# 4. Отказ всех детекторов: адаптивный регулятор должен деградировать до фиксированного плана
fd, ad = [], []
for seed in range(1, 11):
    f = Simulation("ns_peak", "fixed", SimConfig(seed=seed)).run(3600)["avg_delay_s"]
    s = Simulation("ns_peak", "adaptive", SimConfig(seed=seed)); s.inject("detector", None, 3600); a = s.run(3600)["avg_delay_s"]
    fd.append(f); ad.append(a)
out["detector_failure"] = {"fixed": st.mean(fd), "adaptive_all_detectors_failed": st.mean(ad)}

# 5. Время адаптации при смене спроса (rush_day, t=600: ровно → пик Север–Юг)
adapt = []
for seed in range(1, 11):
    s = Simulation("rush_day", "adaptive", SimConfig(seed=seed)); s.run(1500)
    h = [x for x in s.controller.history]
    final = st.mean(x[2] for x in h if 1100 <= x[0] <= 1500)
    t_hit = next((x[0] for x in h if x[0] >= 600 and abs(x[2] - final) / final <= 0.10), None)
    if t_hit is not None:
        adapt.append(t_hit - 600)
out["adaptation_time_s"] = {"mean": st.mean(adapt), "max": max(adapt), "n": len(adapt)}

# 6. Стохастичность входа: индекс дисперсии (Fano) числа прибытий за 10 с (для Пуассона ≈ 1)
fan = []
for seed in range(1, 6):
    s = Simulation("balanced", "fixed", SimConfig(seed=seed)); counts = []
    prev = 0
    for k in range(360):
        for _ in range(20):
            s.step()
        c = s.approaches["N"].arrived; counts.append(c - prev); prev = c
    fan.append(st.pvariance(counts) / st.mean(counts))
out["fano_factor"] = st.mean(fan)

# 7. Закон Эшби: разнообразие среды и регуляторов (число различимых «ситуаций» / «планов»)
cfg = SimConfig()
levels, disturbance_modes = 4, 5            # уровни спроса на подходе; режимы возмущений (нет + 4 вида)
v_obj = levels ** 4 * disturbance_modes
g_range = range(int(cfg.min_green), int(cfg.max_green) + 1)
plans = [(a, b) for a in g_range for b in g_range if cfg.cycle_min <= a + b + 2 * cfg.intergreen <= cfg.cycle_max]
out["ashby"] = {"V_env": v_obj, "V_fixed": 1, "V_adaptive_plans": len(plans),
                "bits_env": __import__("math").log2(v_obj), "bits_adaptive": __import__("math").log2(len(plans))}

json.dump(out, open("data/measurements.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(json.dumps(out, ensure_ascii=False, indent=2))
