"""Data model + activity index. Pure Python (no Qt) so it can be tested headless."""
from dataclasses import dataclass
import time

MAX_RANGE_CM = 675  # 9 gates x 75 cm (default; overridden dynamically by res_cm)


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


@dataclass
class Reading:
    """One LD2410 sample. Fields map 1:1 to what the sensor and ESP32 v3.4 report."""
    t: float
    moving: bool
    stationary: bool
    move_dist_cm: int = 0
    move_energy: int = 0          # 0-100 as reported by LD2410
    stat_dist_cm: int = 0
    stat_energy: int = 0          # 0-100 as reported by LD2410
    detect_dist_cm: int = 0
    gate_move: list = None        # per-gate energy (engineering mode only), else None
    gate_stat: list = None
    simulated: bool = False
    # Stage 3/4 firmware telemetry fields (defaults preserve Stage 2 & simulator compatibility)
    res_cm: int = 75              # 75 cm or 20 cm queried via 0x00AB
    seq: int = 0
    ms: int = 0
    fw: str = ""
    out_pin: int = 0
    eng: int = 0

    @property
    def presence(self):
        return self.moving or self.stationary

    @property
    def distance_cm(self):
        if self.moving and self.move_dist_cm:
            return self.move_dist_cm
        if self.stationary and self.stat_dist_cm:
            return self.stat_dist_cm
        return self.detect_dist_cm

    @property
    def distance_source(self):
        if self.moving and self.move_dist_cm:
            return "move_dist"
        if self.stationary and self.stat_dist_cm:
            return "stat_dist"
        if self.detect_dist_cm:
            return "detect_dist"
        return "none"

    def to_frame_dict(self) -> dict:
        return {
            "t": self.t,
            "ms": self.ms,
            "seq": self.seq,
            "res_cm": self.res_cm,
            "fw": self.fw,
            "moving": int(self.moving),
            "stationary": int(self.stationary),
            "move_dist": self.move_dist_cm,
            "move_energy": self.move_energy,
            "stat_dist": self.stat_dist_cm,
            "stat_energy": self.stat_energy,
            "detect_dist": self.detect_dist_cm,
            "out": self.out_pin,
            "eng": self.eng,
            "gate_move": self.gate_move,
            "gate_stat": self.gate_stat,
        }

    @classmethod
    def from_json(cls, d, simulated=False):
        """Parse one JSON line from the ESP32 (v2.x or v3.4)."""
        def gates(key):
            g = d.get(key)
            return [int(_clamp(x, 0, 100)) for x in g] if isinstance(g, list) else None

        raw_res = int(d.get("res_cm", 75))
        res_cm = raw_res if raw_res in (20, 75) else 75

        return cls(
            t=time.time(),
            moving=bool(d.get("moving", 0)),
            stationary=bool(d.get("stationary", 0)),
            move_dist_cm=int(_clamp(d.get("move_dist", 0), 0, 1000)),
            move_energy=int(_clamp(d.get("move_energy", 0), 0, 100)),
            stat_dist_cm=int(_clamp(d.get("stat_dist", 0), 0, 1000)),
            stat_energy=int(_clamp(d.get("stat_energy", 0), 0, 100)),
            detect_dist_cm=int(_clamp(d.get("detect_dist", 0), 0, 1000)),
            gate_move=gates("gate_move"),
            gate_stat=gates("gate_stat"),
            simulated=simulated,
            res_cm=res_cm,
            seq=int(d.get("seq", 0)),
            ms=int(d.get("ms", 0)),
            fw=str(d.get("fw", "")),
            out_pin=int(bool(d.get("out", 0))),
            eng=int(bool(d.get("eng", 0))),
        )


class ActivityIndex:
    """RADAR ACTIVITY INDEX (0-100): smoothed blend of the sensor's moving and
    stationary energies. A display metric, not a physical unit."""

    def __init__(self, attack=0.55, decay=0.12):
        self.attack, self.decay, self.value = attack, decay, 0.0

    def reset(self):
        self.value = 0.0

    def update(self, move_energy, stat_energy):
        raw = max(move_energy, 0.85 * stat_energy)
        raw = min(100.0, raw + 0.15 * min(move_energy, stat_energy))
        k = self.attack if raw > self.value else self.decay
        self.value += k * (raw - self.value)
        return self.value
