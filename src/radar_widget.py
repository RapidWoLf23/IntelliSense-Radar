"""Animated radar display.

HONESTY NOTES (also shown on screen):
  * The LD2410 reports RANGE only. It gives no angle/bearing and cannot track
    individuals, so targets are drawn as full range RINGS, not dots on a map.
  * The rotating sweep line is a display animation, not a measurement.
"""
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QColor, QConicalGradient, QPainter, QPen,
                           QRadialGradient)
from PySide6.QtWidgets import QWidget

from model import MAX_RANGE_CM
from theme import AMBER, BG, CYAN, DIM, GREEN, RED, mono, rgba


class RadarWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(440, 440)
        self.angle = 90.0
        self.pulse = 0.0
        self.rai = 0.0
        self.simulated = False
        self.active = False           # receiving data
        self.presence = False
        self.distance_cm = 0
        # per-target display state: target distance, displayed distance, alpha, energy
        self.mov = dict(tgt=None, d=0.0, a=0.0, e=0)
        self.sta = dict(tgt=None, d=0.0, a=0.0, e=0)
        self._last = time.perf_counter()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    # ---- data in ----
    def set_reading(self, r, rai):
        self.rai, self.simulated, self.active = rai, r.simulated, True
        self.presence, self.distance_cm = r.presence, r.distance_cm
        self.mov.update(tgt=r.move_dist_cm if (r.moving and r.move_dist_cm) else None, e=r.move_energy)
        self.sta.update(tgt=r.stat_dist_cm if (r.stationary and r.stat_dist_cm) else None, e=r.stat_energy)

    def clear(self):
        self.active = self.presence = False
        self.rai, self.distance_cm = 0.0, 0
        self.mov.update(tgt=None, e=0)
        self.sta.update(tgt=None, e=0)

    # ---- animation ----
    def _tick(self):
        now = time.perf_counter()
        dt, self._last = min(0.1, now - self._last), now
        self.angle = (self.angle - 100.0 * dt) % 360.0
        self.pulse += dt
        k = 1 - math.exp(-9 * dt)
        for t in (self.mov, self.sta):
            if t["tgt"] is not None:
                if t["a"] < 0.05:
                    t["d"] = float(t["tgt"])      # snap when (re)appearing
                t["d"] += (t["tgt"] - t["d"]) * k
                t["a"] += (1 - t["a"]) * k
            else:
                t["a"] *= math.exp(-5 * dt)
        self.update()

    # ---- drawing ----
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        W, H = self.width(), self.height()
        p.fillRect(self.rect(), BG)
        R = max(60.0, min(W, H) / 2 - 46)
        p.translate(W / 2, H / 2 + 6)

        # dish
        bg = QRadialGradient(0, 0, R)
        bg.setColorAt(0, QColor(0, 46, 38))
        bg.setColorAt(1, QColor(0, 14, 16))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawEllipse(QPointF(0, 0), R, R)

        # range rings (1 m steps) + labels
        n_rings = MAX_RANGE_CM // 100
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setFont(mono(10))
        for i in range(1, n_rings + 1):
            rr = R * i / n_rings
            p.setPen(QPen(rgba(GREEN, 70 if i < n_rings else 140), 1))
            p.drawEllipse(QPointF(0, 0), rr, rr)
            p.setPen(rgba(GREEN, 150))
            p.drawText(QPointF(5, -rr + 12), f"{i} m")
        p.setPen(QPen(rgba(GREEN, 45), 1))
        p.drawLine(QPointF(-R, 0), QPointF(R, 0))
        p.drawLine(QPointF(0, -R), QPointF(0, R))
        d = R * 0.7071
        p.drawLine(QPointF(-d, -d), QPointF(d, d))
        p.drawLine(QPointF(-d, d), QPointF(d, -d))

        # bezel activity ticks (lit portion follows Radar Activity Index)
        ticks, lit = 72, int(round(self.rai / 100 * 72))
        for i in range(ticks):
            a = math.radians(90 - i * 360 / ticks)
            frac = i / ticks
            col = GREEN if frac < 0.55 else (AMBER if frac < 0.82 else RED)
            on = i < lit
            p.setPen(QPen(col if on else rgba(DIM, 90), 3 if on else 1.5))
            r1, r2 = R + 6, R + (20 if on else 13)
            p.drawLine(QPointF(r1 * math.cos(a), -r1 * math.sin(a)),
                       QPointF(r2 * math.cos(a), -r2 * math.sin(a)))

        # sweep trail + line (decorative)
        g = QConicalGradient(0, 0, self.angle)
        g.setColorAt(0.0, rgba(GREEN, 120))
        g.setColorAt(0.14, rgba(GREEN, 0))
        g.setColorAt(1.0, rgba(GREEN, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(0, 0), R, R)
        a = math.radians(self.angle)
        p.setPen(QPen(rgba(CYAN, 220), 2))
        p.drawLine(QPointF(0, 0), QPointF(R * math.cos(a), -R * math.sin(a)))

        # targets: range rings only (no bearing is available from the sensor)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for t, col, tag, off in ((self.sta, AMBER, "STATIONARY", 14), (self.mov, CYAN, "MOVING", -4)):
            if t["a"] > 0.03:
                rr = min(R, R * t["d"] / MAX_RANGE_CM)
                e = t["e"] / 100.0
                for w, al in ((12 + 8 * e, 28), (6, 70), (2.5, 230)):   # glow layers
                    p.setPen(QPen(rgba(col, al * t["a"]), w))
                    p.drawEllipse(QPointF(0, 0), rr, rr)
                p.setFont(mono(11, True))
                p.setPen(rgba(col, 255 * t["a"]))
                p.drawText(QPointF(8, -rr + off + 14), f"{tag} {t['d'] / 100:.2f} m")

        # centre indicator
        pr = 4 + 9 * (self.rai / 100) * (0.6 + 0.4 * math.sin(self.pulse * 7))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(rgba(GREEN, 200))
        p.drawEllipse(QPointF(0, 0), pr, pr)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(rgba(CYAN, 120), 1))
        p.drawEllipse(QPointF(0, 0), pr + 5, pr + 5)

        # overlays (screen space)
        p.resetTransform()
        p.setFont(mono(11, True))
        if not self.active:
            badge, bc = "NO DATA", DIM
        elif self.simulated:
            badge, bc = "SIMULATED DATA", AMBER
        else:
            badge, bc = "LIVE LD2410 DATA", GREEN
        p.setPen(bc)
        p.drawText(QRectF(10, 6, W - 20, 20), Qt.AlignmentFlag.AlignRight, badge)
        p.setFont(mono(10))
        p.setPen(rgba(GREEN, 150))
        p.drawText(QRectF(10, 6, W * 0.7, 16), Qt.AlignmentFlag.AlignLeft,
                   "RANGE-ONLY VIEW · LD2410 provides no bearing/angle")
        p.drawText(QRectF(10, 20, W * 0.7, 16), Qt.AlignmentFlag.AlignLeft,
                   "Sweep line = display animation, not measured")
        p.setFont(mono(22, True))
        if self.active and self.presence:
            p.setPen(CYAN)
            txt = f"DETECTION DISTANCE  {self.distance_cm / 100:.2f} m"
        else:
            p.setPen(rgba(GREEN, 120))
            txt = "NO TARGET" if self.active else "STANDBY"
        p.drawText(QRectF(0, H - 38, W, 32), Qt.AlignmentFlag.AlignCenter, txt)
        p.end()
