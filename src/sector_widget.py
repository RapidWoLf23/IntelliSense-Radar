"""Accurate +/-60 deg (120 deg) LD2410C sensing sector without fabricated angles."""
import math
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QPen, QBrush, QColor, QFont, QPainterPath
from PySide6.QtWidgets import QWidget

from geometry import SensingGeometry
from theme import AMBER, BG, CYAN, DIM, GREEN, mono


class SectorWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(460, 380)
        self.geom = SensingGeometry(res_cm=75)
        self.active = False
        self.simulated = False
        self.apce_state = "ABSENT"
        self.apce_score = 0.0
        self.zones = ("UNOCCUPIED", "UNOCCUPIED", "UNOCCUPIED")
        self.move_dist = 0
        self.stat_dist = 0
        self.moving = 0
        self.stationary = 0

    def update_state(self, res_cm: int, apce_state: str, apce_score: float,
                     zones: tuple[str, str, str], move_dist: int, stat_dist: int,
                     moving: int, stationary: int, simulated: bool = False):
        if res_cm in (20, 75) and res_cm != self.geom.res_cm:
            self.geom = SensingGeometry(res_cm=res_cm)
        self.active = True
        self.simulated = simulated
        self.apce_state = apce_state
        self.apce_score = apce_score
        self.zones = zones
        self.move_dist = move_dist
        self.stat_dist = stat_dist
        self.moving = moving
        self.stationary = stationary
        self.update()

    def clear(self):
        self.active = False
        self.simulated = False
        self.apce_state = "ABSENT"
        self.apce_score = 0.0
        self.zones = ("UNOCCUPIED", "UNOCCUPIED", "UNOCCUPIED")
        self.move_dist = 0
        self.stat_dist = 0
        self.moving = 0
        self.stationary = 0
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), BG)

        radius = max(80.0, min(w * 0.44, h * 0.72))
        origin = QPointF(w / 2.0, h * 0.84)
        start_deg, span_deg = 30.0, 120.0

        zone_colors = {
            "UNOCCUPIED": QColor(15, 45, 55, 110),
            "UNCERTAIN":  QColor(210, 160, 20, 95),
            "OCCUPIED":   QColor(0, 200, 140, 110),
        }
        for idx, frac_outer, frac_inner in [(2, 1.0, 2 / 3), (1, 2 / 3, 1 / 3), (0, 1 / 3, 0.0)]:
            r_out = radius * frac_outer
            r_in = radius * frac_inner
            path = QPainterPath()
            rect_out = QRectF(origin.x() - r_out, origin.y() - r_out, 2 * r_out, 2 * r_out)
            rect_in = QRectF(origin.x() - r_in, origin.y() - r_in, 2 * r_in, 2 * r_in)
            path.arcMoveTo(rect_out, start_deg)
            path.arcTo(rect_out, start_deg, span_deg)
            if r_in > 0:
                path.arcTo(rect_in, start_deg + span_deg, -span_deg)
            else:
                path.lineTo(origin)
            path.closeSubpath()
            p.fillPath(path, QBrush(zone_colors.get(self.zones[idx], zone_colors["UNOCCUPIED"])))

        # Range arcs & zone labels
        p.setPen(QPen(QColor("#1f5a66"), 1))
        p.setFont(mono(10))
        max_r = self.geom.max_range_cm
        zone_names = ("NEAR", "MIDDLE", "FAR")
        for i in range(1, 4):
            r = radius * (i / 3.0)
            rect = QRectF(origin.x() - r, origin.y() - r, 2 * r, 2 * r)
            p.drawArc(rect, int(start_deg * 16), int(span_deg * 16))
            cm_val = int(max_r * (i / 3.0))
            p.drawText(int(origin.x() + 6), int(origin.y() - r + 14),
                       f"{cm_val / 100:.2f} m ({zone_names[i - 1]})")

        # Sector boundary rays (-60, 0, +60 deg)
        for ang_deg, label in [(150, "-60°"), (90, "0° (Forward)"), (30, "+60°")]:
            rad = math.radians(ang_deg)
            end = QPointF(origin.x() + radius * math.cos(rad), origin.y() - radius * math.sin(rad))
            style = Qt.PenStyle.DashLine if ang_deg == 90 else Qt.PenStyle.SolidLine
            p.setPen(QPen(QColor("#2c7a88"), 1.5 if ang_deg != 90 else 1.0, style))
            p.drawLine(origin, end)
            p.drawText(int(end.x() - 22), int(end.y() - 6), label)

        # Range-only arcs for moving & stationary targets
        if self.active and self.moving and 0 < self.move_dist <= max_r:
            r = radius * (self.move_dist / max_r)
            p.setPen(QPen(CYAN, 3))
            p.drawArc(QRectF(origin.x() - r, origin.y() - r, 2 * r, 2 * r),
                      int(start_deg * 16), int(span_deg * 16))
            p.setFont(mono(10, True))
            p.drawText(int(origin.x() - 120), int(origin.y() - r - 4),
                       f"MOVING {self.move_dist / 100:.2f} m")

        if self.active and self.stationary and 0 < self.stat_dist <= max_r:
            r = radius * (self.stat_dist / max_r)
            p.setPen(QPen(AMBER, 3, Qt.PenStyle.DotLine))
            p.drawArc(QRectF(origin.x() - r, origin.y() - r, 2 * r, 2 * r),
                      int(start_deg * 16), int(span_deg * 16))
            p.setFont(mono(10, True))
            p.drawText(int(origin.x() - 135), int(origin.y() - r + 14),
                       f"STATIONARY {self.stat_dist / 100:.2f} m")

        # Sensor origin dot
        p.setBrush(QBrush(CYAN))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(origin, 5, 5)

        # Header & status badges
        p.setFont(mono(10))
        p.setPen(QColor("#8ab4bf"))
        p.drawText(12, 20, f"LD2410C +/-60° SECTOR | Gate Res: {self.geom.res_cm} cm | Max: {max_r / 100:.2f} m")
        p.drawText(12, 36, "Range-only arcs (sensor provides no target bearing/angle)")

        p.setFont(mono(11, True))
        if not self.active:
            badge, bc = "NO DATA", DIM
        elif self.simulated:
            badge, bc = "SIMULATED DATA", AMBER
        else:
            badge, bc = "LIVE LD2410 DATA", GREEN
        p.setPen(bc)
        p.drawText(QRectF(10, 6, w - 20, 20), Qt.AlignmentFlag.AlignRight, badge)

        # Bottom summary
        p.setFont(mono(18, True))
        st_col = GREEN if self.apce_state == "PRESENT" else (AMBER if self.apce_state == "UNCERTAIN" else DIM)
        p.setPen(st_col)
        summary = f"STATE: {self.apce_state}  |  SCORE: {self.apce_score:.1f}/100" if self.active else "STANDBY"
        p.drawText(QRectF(0, h - 36, w, 30), Qt.AlignmentFlag.AlignCenter, summary)
        p.end()
