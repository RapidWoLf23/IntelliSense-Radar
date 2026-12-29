"""Event detection + CSV logging. Qt used only for the signal."""
import csv
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import QObject, Signal

FIELDS = ["timestamp", "source", "event", "distance_cm", "confidence"]


class EventLog(QObject):
    event_added = Signal(dict)

    def __init__(self, log_dir):
        super().__init__()
        Path(log_dir).mkdir(parents=True, exist_ok=True)
        self.path = Path(log_dir) / "events.csv"   # auto-appended on every event
        self.events = []
        self.prolonged_s = 60.0
        self.reset()

    def reset(self):
        self._presence = self._moving = self._stationary = False
        self._stat_since = None
        self._alerted = False

    def _emit(self, name, r, confidence=None):
        ev = {
            "timestamp": datetime.fromtimestamp(r.t).isoformat(timespec="milliseconds"),
            "source": "SIM" if r.simulated else "LIVE",
            "event": name,
            "distance_cm": r.distance_cm if r.presence else "",
            "confidence": "" if confidence is None else round(confidence, 1),
        }
        self.events.append(ev)
        new = not self.path.exists()
        with open(self.path, "a", newline="") as f:
            w = csv.DictWriter(f, FIELDS)
            if new:
                w.writeheader()
            w.writerow(ev)
        self.event_added.emit(ev)

    def update(self, r, confidence=None):
        if r.presence != self._presence:
            self._emit("HUMAN_DETECTED" if r.presence else "HUMAN_NOT_DETECTED", r, confidence)
        if r.moving and not self._moving:
            self._emit("MOVING_TARGET", r, confidence)
        if r.stationary and not self._stationary:
            self._emit("STATIONARY_TARGET", r, confidence)
        self._presence, self._moving, self._stationary = r.presence, r.moving, r.stationary

        # prolonged stationary presence: stationary target, no motion, continuously
        if r.stationary and not r.moving:
            if self._stat_since is None:
                self._stat_since, self._alerted = r.t, False
            elif not self._alerted and r.t - self._stat_since >= self.prolonged_s:
                self._alerted = True
                self._emit("PROLONGED_STATIONARY_PRESENCE", r, confidence)
                return True   # caller may raise an alert
        elif not r.stationary:
            self._stat_since, self._alerted = None, False
        return False

    def export_csv(self, path):
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, FIELDS)
            w.writeheader()
            w.writerows(self.events)


# ---------------- Stage 4B Context-Aware Event Detector ----------------
import time as _time
from collections import deque as _deque
from dataclasses import dataclass as _dataclass

@_dataclass
class ContextEvent:
    ts: float
    event_type: str
    detail: str

class ContextEventDetector:
    def __init__(self, prolonged_sec: float = 60.0):
        self.prolonged_sec = prolonged_sec
        self._prev_state = "ABSENT"
        self._prev_zones = ("UNOCCUPIED", "UNOCCUPIED", "UNOCCUPIED")
        self._present_since = None
        self._prolonged_fired = False
        self._flips = _deque(maxlen=20)

    def update(self, apce_state: str, zones: tuple, moving: int, stationary: int):
        now = _time.time()
        out = []

        if apce_state != self._prev_state:
            self._flips.append(now)
            if apce_state == "PRESENT" and self._prev_state != "PRESENT":
                out.append(ContextEvent(now, "NEW_PRESENCE", "Presence confirmed"))
                self._present_since = now
                self._prolonged_fired = False
            elif apce_state == "ABSENT" and self._prev_state != "ABSENT":
                out.append(ContextEvent(now, "PRESENCE_LOST", "Area cleared"))
                self._present_since = None
                self._prolonged_fired = False

            recent_flips = [t for t in self._flips if now - t <= 10.0]
            if len(recent_flips) >= 5:
                out.append(ContextEvent(now, "UNSTABLE_DETECTION", f"{len(recent_flips)} state flips in 10s"))
            self._prev_state = apce_state

        if zones != self._prev_zones:
            out.append(ContextEvent(now, "ZONE_CHANGED", f"N:{zones[0]} M:{zones[1]} F:{zones[2]}"))
            self._prev_zones = zones

        if apce_state == "PRESENT" and stationary and not moving:
            if self._present_since and (now - self._present_since) >= self.prolonged_sec and not self._prolonged_fired:
                out.append(ContextEvent(now, "PROLONGED_PRESENCE", f"Stationary > {int(self.prolonged_sec)}s"))
                self._prolonged_fired = True

        return out
