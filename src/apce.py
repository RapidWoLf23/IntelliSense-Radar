from dataclasses import dataclass
import numpy as np

@dataclass
class APCEResult:
    score: float          # 0..100 detection confidence score (not a calibrated probability)
    state: str            # "ABSENT" | "UNCERTAIN" | "PRESENT"
    max_move_z: float
    max_stat_z: float

class AdaptivePresenceEstimator:
    """Per-gate z-score adaptive presence estimator with stationary protection."""
    def __init__(self, on_thresh: float = 52.0, off_thresh: float = 28.0,
                 on_persist: int = 3, off_persist: int = 6):
        self.on_thresh = on_thresh
        self.off_thresh = off_thresh
        self.on_persist = on_persist
        self.off_persist = off_persist

        self.base_move_mean = np.full(9, 10.0, dtype=float)
        self.base_move_std  = np.full(9, 5.0, dtype=float)
        self.base_stat_mean = np.full(9, 15.0, dtype=float)
        self.base_stat_std  = np.full(9, 6.0, dtype=float)

        self.ema_score = 0.0
        self.state = "ABSENT"
        self._on_cnt = 0
        self._off_cnt = 0

    def calibrate_empty_room(self, move_frames: np.ndarray, stat_frames: np.ndarray):
        if len(move_frames) >= 10:
            self.base_move_mean = np.mean(move_frames, axis=0)
            self.base_move_std  = np.maximum(np.std(move_frames, axis=0), 3.0)
        if len(stat_frames) >= 10:
            self.base_stat_mean = np.mean(stat_frames, axis=0)
            self.base_stat_std  = np.maximum(np.std(stat_frames, axis=0), 3.0)

    def update(self, frame: dict) -> APCEResult:
        gm = frame.get("gate_move")
        gs = frame.get("gate_stat")

        if isinstance(gm, list) and len(gm) == 9 and isinstance(gs, list) and len(gs) == 9:
            gm_arr = np.asarray(gm, dtype=float)
            gs_arr = np.asarray(gs, dtype=float)
            z_move = np.maximum(0.0, (gm_arr - self.base_move_mean) / self.base_move_std)
            z_stat = np.maximum(0.0, (gs_arr - self.base_stat_mean) / self.base_stat_std)
            max_mz, max_sz = float(np.max(z_move)), float(np.max(z_stat))

            if self.state == "ABSENT":
                self.base_move_mean = 0.995 * self.base_move_mean + 0.005 * gm_arr
                self.base_stat_mean = 0.995 * self.base_stat_mean + 0.005 * gs_arr
        else:
            max_mz = float(frame.get("move_energy", 0)) / 10.0
            max_sz = float(frame.get("stat_energy", 0)) / 10.0

        raw_score = min(100.0, max(max_mz * 16.0, max_sz * 15.0))
        if not frame.get("moving") and not frame.get("stationary") and raw_score < 15.0:
            raw_score *= 0.5

        alpha = 0.35 if raw_score > self.ema_score else 0.15
        self.ema_score = alpha * raw_score + (1.0 - alpha) * self.ema_score

        if self.ema_score >= self.on_thresh:
            self._on_cnt = min(self._on_cnt + 1, 10)
            self._off_cnt = 0
            if self._on_cnt >= self.on_persist:
                self.state = "PRESENT"
            elif self.state == "ABSENT":
                self.state = "UNCERTAIN"
        elif self.ema_score >= self.off_thresh:
            self._on_cnt = 0
            self._off_cnt = 0
            if self.state != "PRESENT":
                self.state = "UNCERTAIN"
        else:
            self._off_cnt = min(self._off_cnt + 1, 15)
            self._on_cnt = 0
            if self._off_cnt >= self.off_persist:
                self.state = "ABSENT"
            elif self.state == "PRESENT":
                self.state = "UNCERTAIN"

        return APCEResult(round(self.ema_score, 1), self.state, round(max_mz, 2), round(max_sz, 2))
