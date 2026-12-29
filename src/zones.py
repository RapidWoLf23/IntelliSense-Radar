from dataclasses import dataclass
import numpy as np

@dataclass
class ZoneStatus:
    near: str    # "UNOCCUPIED" | "UNCERTAIN" | "OCCUPIED"
    middle: str
    far: str
    energies: tuple[float, float, float]

class MultiZoneEstimator:
    """
    Divides the 9 LD2410C gates into Near (0-2), Middle (3-5), and Far (6-8).
    Limitation: Multiple occupied zones do not guarantee multiple people;
    one person can span adjacent gates, and two people can share a gate.
    """
    def __init__(self, occ_thresh: float = 35.0, unc_thresh: float = 18.0):
        self.occ_thresh = occ_thresh
        self.unc_thresh = unc_thresh
        self._hold = [0, 0, 0]
        self._states = ["UNOCCUPIED", "UNOCCUPIED", "UNOCCUPIED"]

    def update(self, frame: dict, base_move: np.ndarray, base_stat: np.ndarray) -> ZoneStatus:
        gm = frame.get("gate_move")
        gs = frame.get("gate_stat")
        peaks = [0.0, 0.0, 0.0]

        if isinstance(gm, list) and len(gm) == 9 and isinstance(gs, list) and len(gs) == 9:
            for z in range(3):
                sl = slice(z * 3, z * 3 + 3)
                em = np.maximum(0.0, np.asarray(gm[sl], float) - base_move[sl])
                es = np.maximum(0.0, np.asarray(gs[sl], float) - base_stat[sl])
                peaks[z] = float(max(np.max(em), np.max(es) * 0.9))

        for z in range(3):
            if peaks[z] >= self.occ_thresh:
                self._hold[z] = min(self._hold[z] + 1, 6)
                self._states[z] = "OCCUPIED" if self._hold[z] >= 2 else "UNCERTAIN"
            elif peaks[z] >= self.unc_thresh:
                self._states[z] = "UNCERTAIN"
            else:
                self._hold[z] = max(0, self._hold[z] - 1)
                self._states[z] = "UNOCCUPIED" if self._hold[z] == 0 else "UNCERTAIN"

        return ZoneStatus(self._states[0], self._states[1], self._states[2],
                          (round(peaks[0], 1), round(peaks[1], 1), round(peaks[2], 1)))
