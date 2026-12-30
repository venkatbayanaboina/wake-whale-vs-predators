"""Every parameter in one place. Prices are ticks (1 tick = 1 basis point of
the opening price), quantities are lots."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    # session
    ticks: int = 2000
    open_price: int = 10_000
    exec_every: int = 10
    predator_every: int = 5
    collar: int = 60            # how far a market order may reach through the book
    fee: float = 0.1            # ticks per lot, paid by the aggressor

    # hidden fair value: a driftless walk switching between calm and busy
    fair_sigma: tuple = (0.5, 1.3)
    regime_switch: float = 0.004
    jump_prob: float = 0.001
    jump_size: float = 15.0

    # crowd
    makers: int = 4
    maker_levels: int = 5
    maker_size: int = 6
    maker_every: int = 2
    maker_impact: float = 0.13  # ticks of belief per lot of one-sided flow
    maker_foresight: float = 0.5  # share of expected flow that is not news
    maker_pull: float = 0.3     # how fast a maker follows the current price
    # A limit order near the best price moves quotes about a quarter as much as a
    # trade of the same size; deeper orders hardly at all (Hautsch and Huang, 2009).
    # Makers and value investors both use this. Zero gives the first version,
    # where nobody noticed waiting orders.
    waiting_weight: float = 0.25
    near_best: int = 2          # ticks behind the best price that still count
    maker_skew: float = 0.01    # ticks of quote shift per lot of inventory
    noise_rate: float = 1.6     # orders per tick, before the time-of-day curve
    value_threshold: float = 4.0
    value_impact: float = 0.012
    momentum_window: int = 40
    momentum_trigger: float = 14.0

    # mandate
    average_volume: int = 13_400  # crowd-only lots per session; see calibrate.py
    mandate: float = 0.05

    # predators
    predators: int = 3
    predator_unit: int = 20
    predator_limit: int = 60
    predator_window: int = 800  # ticks of tape it remembers
    predator_enter: float = 5.0
    predator_leave: float = 3.0

    @property
    def mandate_lots(self):
        return round(self.average_volume * self.mandate)


def volume_curve(x):
    """Busier near the open and close. x runs 0..1; averages 1 over a session."""
    return 0.7 + 0.9 * (2 * x - 1) ** 2
