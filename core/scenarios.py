"""Сценарии транспортного спроса: интенсивность потоков (авт/ч) по подходам N, E, S, W."""
from dataclasses import dataclass
from typing import Callable, Dict, Tuple

Rates = Tuple[float, float, float, float]


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    description: str
    rates_at: Callable[[float], Rates]
    duration: float = 3600.0


def _const(r: Rates) -> Callable[[float], Rates]:
    return lambda t: r


def _rush(t: float) -> Rates:
    if t < 600:
        return (350, 350, 350, 350)
    if t < 1500:
        return (850, 300, 750, 250)      # утренний пик: Север–Юг
    if t < 2400:
        return (300, 850, 250, 750)      # вечерний пик: Восток–Запад
    return (400, 400, 400, 400)


SCENARIOS: Dict[str, Scenario] = {s.key: s for s in [
    Scenario("balanced", "Ровный поток", "450 авт/ч на каждом подходе", _const((450, 450, 450, 450))),
    Scenario("night", "Ночь (малый поток)", "150 авт/ч на каждом подходе", _const((150, 150, 150, 150))),
    Scenario("ns_peak", "Пик Север–Юг", "Главная дорога Север–Юг загружена, поперечная слабая",
             _const((800, 300, 700, 250))),
    Scenario("ew_skew", "Перекос Восток–Запад", "Поток с востока и запада втрое выше",
             _const((250, 750, 200, 650))),
    Scenario("rush_day", "Суточный профиль (1 ч)", "Ровно → пик Север–Юг → пик Восток–Запад → ровно",
             _rush),
    Scenario("overload", "Перегрузка", "900 авт/ч на каждом подходе: суммарная загрузка > 1",
             _const((900, 900, 900, 900))),
]}
DEFAULT_SCENARIO = "ns_peak"
