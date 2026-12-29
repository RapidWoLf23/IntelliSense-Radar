"""Geiger-counter-inspired RADAR ACTIVITY INDEX meter (0-100, not a dose unit)."""
import math
from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QWidget

from theme import AMBER, BG, CYAN, DIM, GREEN, RED, mono, rgba


def _col(frac):
    return GREEN if frac < 0.55 else (AMBER if frac < 0.82 else RED)


class GeigerWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(360, 330)
        self.target = 0.0
        self.needle = 0.0
        self.me = self.se = 0
        self.hist = deque([0.0] * 48, maxlen=48)
        self.led = 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)

    def set_values(self, rai, me, se):
        self.target, self.me, self.se = rai, me, se
        self.hist.append(rai)

    def click(self):
        self.led = 1.0

    def _tick(self):
        k = 0.35 if self.target > self.needle else 0.12
        self.needle += (self.target - self.needle) * k
        self.led *= 0.82
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()
        p.fillRect(self.rect(), BG)

        p.setFont(mono(12, True))
        p.setPen(CYAN)
        p.drawText(QRectF(0, 4, W, 20), Qt.AlignmentFlag.AlignCenter, "RADAR ACTIVITY INDEX")

        # gauge
        gh = H * 0.46
        R = min(W * 0.40, gh * 0.95)
        cx, cy = W / 2, 30 + R + 4
        box = QRectF(cx - R, cy - R, 2 * R, 2 * R)
        start, span = 210.0, -240.0
        p.setPen(QPen(rgba(DIM, 120), 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        p.drawArc(box, int(start * 16), int(span * 16))
        v = max(0.0, min(100.0, self.needle))
        for i in range(0, int(v) + 1, 2):             # coloured value arc in small steps
            a0 = start + span * i / 100
            p.setPen(QPen(_col(i / 100), 10, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
            p.drawArc(box, int(a0 * 16), int(-2.4 * 2 * 16))
        p.setFont(mono(9))
        for i in range(0, 101, 10):                   # tick labels
            a = math.radians(start + span * i / 100)
            p.setPen(rgba(GREEN, 170))
            p.drawText(QRectF(cx + (R - 22) * math.cos(a) - 12, cy - (R - 22) * math.sin(a) - 7, 24, 14),
                       Qt.AlignmentFlag.AlignCenter, str(i))
        a = math.radians(start + span * v / 100)       # needle
        p.setPen(QPen(rgba(CYAN, 255), 3))
        p.drawLine(QPointF(cx, cy), QPointF(cx + (R - 6) * math.cos(a), cy - (R - 6) * math.sin(a)))
        p.setBrush(CYAN)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), 5, 5)

        # click LED
        p.setBrush(rgba(AMBER, 60 + 195 * self.led))
        p.drawEllipse(QPointF(W - 18, 18), 6, 6)
        p.setFont(mono(8))
        p.setPen(rgba(GREEN, 140))
        p.drawText(QRectF(W - 70, 26, 62, 12), Qt.AlignmentFlag.AlignRight, "CLICK")

        # big number
        p.setFont(mono(38, True))
        p.setPen(_col(v / 100))
        p.drawText(QRectF(0, cy + 2, W, 48), Qt.AlignmentFlag.AlignCenter, f"{self.target:5.1f}")

        # scrolling pulse bars (recent activity history)
        by0, bh = cy + 56, H - (cy + 56) - 58
        n = len(self.hist)
        bw = (W - 20) / n
        for i, h in enumerate(self.hist):
            hh = max(1.0, bh * h / 100)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(rgba(_col(h / 100), 90 + 165 * i / n))
            p.drawRect(QRectF(10 + i * bw + 1, by0 + bh - hh, bw - 2, hh))

        # energy bars
        for j, (lab, val, col) in enumerate((("MOVING EN.", self.me, CYAN), ("STATIONARY EN.", self.se, AMBER))):
            y = H - 50 + j * 22
            p.setFont(mono(10))
            p.setPen(rgba(col, 230))
            p.drawText(QRectF(10, y, 110, 16), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, lab)
            p.setPen(QPen(rgba(DIM, 160), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(124, y + 2, W - 190, 12))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(rgba(col, 200))
            p.drawRect(QRectF(125, y + 3, (W - 192) * val / 100, 10))
            p.setPen(rgba(col, 255))
            p.drawText(QRectF(W - 60, y, 50, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(val))
        p.end()
