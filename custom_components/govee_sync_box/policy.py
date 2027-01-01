"""Pure, deterministic source selection policy."""
from dataclasses import dataclass
from .protocol import PORTS, signal_present


@dataclass(frozen=True)
class Policy:
    enabled: bool = False
    mode: str = "recent"
    activation: tuple[int, ...] = PORTS
    returns: tuple[int, ...] = PORTS
    priority: tuple[int, ...] = PORTS
    fallback: int = 1
    gain_delay: float = 3
    loss_delay: float = 8

    def choose(self, old: int, new: int, source: int,
               recency: dict[int, float], *, reconcile: bool = False) -> int | None:
        """Return one target, or no change. Unknown masks never reach here."""
        if not self.enabled:
            return None
        rising = [p for p in self.priority if p in self.activation
                  and signal_present(new, p) and not signal_present(old, p)]
        if rising and not reconcile:
            if self.mode == "priority":
                # A higher-priority currently active source cannot be displaced.
                if signal_present(new, source) and source in self.priority:
                    rising = [p for p in rising if self.priority.index(p) < self.priority.index(source)]
                target = rising[0] if rising else None
            else:
                target = max(rising, key=lambda p: (recency.get(p, 0), -self.priority.index(p)))
            if target is not None:
                return target if target != source else None
        lost = signal_present(old, source) and not signal_present(new, source)
        if not lost and not (reconcile and not signal_present(new, source)):
            return None
        candidates = [p for p in self.priority if p in self.returns and signal_present(new, p)]
        if self.mode == "recent":
            candidates.sort(key=lambda p: recency.get(p, 0), reverse=True)
        target = candidates[0] if candidates else self.fallback
        return target if target != source else None


def parse_ports(value: str, *, all_ports: bool = False) -> tuple[int, ...]:
    ports = tuple(int(p.strip()) for p in value.split(",") if p.strip())
    if len(set(ports)) != len(ports) or any(p not in PORTS for p in ports):
        raise ValueError("Ports must be unique numbers 1–4")
    if all_ports and set(ports) != set(PORTS):
        raise ValueError("Priority must include all four ports")
    return ports
