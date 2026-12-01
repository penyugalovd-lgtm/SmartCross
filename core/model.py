"""Модель подхода к перекрёстку: очередь, прибытие и отъезд машин, детектор."""
import math
import random
from collections import deque
from typing import Deque, List

from .detector import Detector


def poisson(rng: random.Random, lam: float) -> int:
    """Число событий пуассоновского потока за шаг (метод Кнута; lam мало)."""
    if lam <= 0:
        return 0
    limit = math.exp(-lam)
    k, p = 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


class Approach:
    """Один подход (одна полоса, прямо + поворот направо)."""

    def __init__(self, name: str, seed: int):
        self.name = name
        self.rng = random.Random(seed)       # свой генератор: одинаковые прибытия для любого регулятора
        self.queue: Deque[float] = deque()   # времена прибытия машин в очереди
        self.credit = 0.0                    # накопленный «кредит» отъезда (поток насыщения)
        self.arrived = 0
        self.departed = 0
        self.delay_sum = 0.0
        self.max_queue = 0
        self.queue_area = 0.0                # интеграл длины очереди по времени
        self.recent_departures: List[float] = []  # для анимации в GUI
        # возмущения
        self.demand_mult = 1.0
        self.sat_mult = 1.0
        # детектор подхода
        self.detector = Detector()

    @property
    def length(self) -> int:
        return len(self.queue)

    def arrive(self, t: float, n: int) -> None:
        for _ in range(n):
            self.queue.append(t)
        self.arrived += n
        self.detector.observe(t, n)
        self.max_queue = max(self.max_queue, len(self.queue))

    def discharge(self, t: float, allowed: bool, sat_flow: float, dt: float) -> int:
        if not allowed:
            self.credit = 0.0
            return 0
        self.credit += sat_flow * self.sat_mult * dt
        out = 0
        while self.credit >= 1.0 and self.queue:
            arr = self.queue.popleft()
            self.delay_sum += t - arr
            self.departed += 1
            self.recent_departures.append(t)
            self.credit -= 1.0
            out += 1
        if not self.queue:
            self.credit = 0.0
        self.recent_departures = [x for x in self.recent_departures if t - x < 4.0]
        return out
