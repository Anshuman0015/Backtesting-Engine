from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class Bar:
    index: int
    open: float
    close: float
    high: float
    low: float
    volume: float