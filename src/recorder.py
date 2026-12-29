import csv, time
from pathlib import Path

LABELS = {"0": "EMPTY", "1": "NEAR", "2": "MIDDLE", "3": "FAR", "4": "MULTI"}

class GroundTruthRecorder:
    def __init__(self, out_dir: str = "logs"):
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.active_label = "EMPTY"
        self._file = None
        self._writer = None

    def start(self, tag: str = "session"):
        ts = time.strftime("%Y%m%d_%H%M%S")
        path = self.out_dir / f"gt_{tag}_{ts}.csv"
        self._file = open(path, "w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._file)
        self._writer.writerow([
            "pc_ts", "ms", "seq", "res_cm", "gt_label",
            "fixed_present", "apce_score", "apce_state",
            "z_near", "z_mid", "z_far", "move_dist", "stat_dist", "move_energy", "stat_energy"
        ])
        return path

    def set_label(self, key: str):
        if key in LABELS:
            self.active_label = LABELS[key]

    def log(self, frame: dict, apce_score: float, apce_state: str, zones: tuple[str, str, str]):
        if not self._writer:
            return
        fixed = 1 if (frame.get("moving") or frame.get("stationary")) else 0
        self._writer.writerow([
            f"{time.time():.3f}", frame.get("ms", 0), frame.get("seq", 0), frame.get("res_cm", 75),
            self.active_label, fixed, apce_score, apce_state,
            zones[0], zones[1], zones[2],
            frame.get("move_dist", 0), frame.get("stat_dist", 0),
            frame.get("move_energy", 0), frame.get("stat_energy", 0)
        ])

    def stop(self):
        if self._file:
            self._file.close()
            self._file = None
            self._writer = None
