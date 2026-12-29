from dataclasses import dataclass
from typing import Tuple

@dataclass(frozen=True)
class SensingGeometry:
    res_cm: int = 75
    num_gates: int = 9
    half_fov_deg: float = 60.0  # Nominal LD2410C horizontal coverage: +/-60 deg

    @property
    def max_range_cm(self) -> int:
        return self.res_cm * self.num_gates

    @property
    def zone_ranges_cm(self) -> dict[str, Tuple[int, int]]:
        r = self.res_cm
        return {
            "NEAR": (0, 3 * r),
            "MIDDLE": (3 * r, 6 * r),
            "FAR": (6 * r, 9 * r),
        }

    def gate_bounds_cm(self, gate_idx: int) -> Tuple[int, int]:
        return (gate_idx * self.res_cm, (gate_idx + 1) * self.res_cm)
