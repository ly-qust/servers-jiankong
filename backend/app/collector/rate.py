from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CounterSample:
    monotonic_at: float
    boot_time: float
    counters: dict[str, int]


class CounterRateTracker:
    """Calculate rates without leaking bogus values across resets or boots."""

    def __init__(self, max_rate: float | None = None):
        self.max_rate = max_rate
        self._samples: dict[str, CounterSample] = {}

    def sample(
        self,
        key: str,
        counters: dict[str, int],
        monotonic_at: float,
        boot_time: float,
    ) -> dict[str, float | None]:
        previous = self._samples.get(key)
        self._samples[key] = CounterSample(
            monotonic_at=monotonic_at,
            boot_time=boot_time,
            counters=dict(counters),
        )
        empty = {name: None for name in counters}
        if previous is None or previous.boot_time != boot_time:
            return empty

        elapsed = monotonic_at - previous.monotonic_at
        if elapsed <= 0:
            return empty

        rates: dict[str, float | None] = {}
        for name, current in counters.items():
            old = previous.counters.get(name)
            if old is None or current < old:
                rates[name] = None
                continue
            rate = (current - old) / elapsed
            if rate < 0 or (self.max_rate is not None and rate > self.max_rate):
                rates[name] = None
            else:
                rates[name] = rate
        return rates

    def reset(self) -> None:
        self._samples.clear()
