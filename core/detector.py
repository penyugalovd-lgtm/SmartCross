"""Детектор прибытия на подходе (модуль подсистемы «Детекторы и оценка состояния»)."""


class Detector:
    """Считает прибывающие машины, помнит момент последней машины (для gap-out) и может отказать."""

    def __init__(self):
        self.ok = True                 # исправен ли детектор
        self.count = 0                 # прибытия, замеченные с начала текущего цикла
        self.last_detect = -1e9        # время последней замеченной машины, с

    def observe(self, t: float, n: int) -> None:
        """Зарегистрировать n машин, прибывших в момент t (отказавший детектор ничего не видит)."""
        if self.ok and n:
            self.count += n
            self.last_detect = t

    def reset_count(self) -> None:
        self.count = 0
