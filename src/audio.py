"""Geiger-style click generator. Click rate follows the Radar Activity Index."""
import math
import random
import tempfile
import time
import wave
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QTimer, QUrl, Signal

try:
    from PySide6.QtMultimedia import QSoundEffect
except Exception:  # pragma: no cover
    QSoundEffect = None


def _make_click_wav():
    path = Path(tempfile.gettempdir()) / "intellisense_geiger_click.wav"
    sr = 22050
    n = int(sr * 0.016)
    t = np.arange(n) / sr
    env = np.exp(-t * 420)
    rng = np.random.default_rng(1)
    sig = (rng.uniform(-1, 1, n) * 0.7 + np.sin(2 * np.pi * 2800 * t) * 0.5) * env
    pcm = (np.clip(sig, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return path


class GeigerAudio(QObject):
    clicked = Signal()   # emitted for every click (also when muted, for the visual LED)

    def __init__(self):
        super().__init__()
        self.muted, self.volume, self.rate = False, 0.5, 0.0
        self.effects, self._i = [], 0
        if QSoundEffect is not None:
            try:
                url = QUrl.fromLocalFile(str(_make_click_wav()))
                for _ in range(6):
                    e = QSoundEffect(self)
                    e.setSource(url)
                    e.setVolume(self.volume)
                    self.effects.append(e)
            except Exception:
                self.effects = []
        self._last = time.perf_counter()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(8)

    @property
    def available(self):
        return bool(self.effects)

    def set_index(self, rai):
        # ~0.5 clicks/s background -> ~60 clicks/s at full activity
        self.rate = 0.5 + 60.0 * (max(0.0, rai) / 100.0) ** 1.6

    def set_volume(self, v):   # 0..1
        self.volume = v
        for e in self.effects:
            e.setVolume(v)

    def set_muted(self, m):
        self.muted = m

    def _tick(self):
        now = time.perf_counter()
        dt, self._last = now - self._last, now
        if random.random() < 1 - math.exp(-self.rate * dt):
            self.clicked.emit()
            if self.effects and not self.muted and self.volume > 0:
                e = self.effects[self._i]
                self._i = (self._i + 1) % len(self.effects)
                e.play()
