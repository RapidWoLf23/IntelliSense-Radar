"""IntelliSense-Radar Stage 3 + Stage 4 Dashboard (Main Window)."""
import time
from collections import deque
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame,
    QGridLayout, QHBoxLayout, QHeaderView, QLabel, QMainWindow,
    QPushButton, QSlider, QSpinBox, QSplitter, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget
)

from apce import AdaptivePresenceEstimator
from audio import GeigerAudio
from events import ContextEventDetector, EventLog
from geiger_widget import GeigerWidget
from model import ActivityIndex
from recorder import GroundTruthRecorder, LABELS
from sector_widget import SectorWidget
from serial_reader import SerialWorker, available_ports
from simulator import Simulator
from zones import MultiZoneEstimator

GRAPH_WINDOW_S = 60


class Card(QFrame):
    def __init__(self, title):
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(0)
        t = QLabel(title)
        t.setObjectName("cardTitle")
        self.v = QLabel("—")
        self.v.setObjectName("cardValue")
        self.v.setWordWrap(True)
        lay.addWidget(t)
        lay.addWidget(self.v)

    def set(self, text, color="#00ffa0"):
        self.v.setText(text)
        self.v.setStyleSheet(f"color:{color};")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IntelliSense-Radar Dashboard (Stage 3 & 4)")
        self.resize(1560, 980)

        self.sim = Simulator()
        self.worker = None
        self.running = False
        self.banner_kind = "idle"
        self.last_data = 0.0
        self.current_res_cm = 75

        # Stage 2 + Stage 3/4 engines
        self.activity = ActivityIndex()
        self.apce = AdaptivePresenceEstimator()
        self.zones = MultiZoneEstimator()
        self.ctx_events = ContextEventDetector(prolonged_sec=60.0)
        self.events = EventLog(Path(__file__).parent / "logs")
        self.recorder = GroundTruthRecorder(str(Path(__file__).parent / "logs"))
        self.recording = False
        self._calibrating = False
        self._cal_move = []
        self._cal_stat = []

        self.audio = GeigerAudio()
        self.audio.set_muted(True)  # Optional Geiger audio muted by default

        self.buf = {k: deque(maxlen=1500) for k in ("t", "score", "me", "se", "dist")}

        self.sim_timer = QTimer(self)
        self.sim_timer.setInterval(100)
        self.sim_timer.timeout.connect(lambda: self.on_reading(self.sim.read()))
        self.gui_timer = QTimer(self)
        self.gui_timer.timeout.connect(self.refresh_graphs)
        self.gui_timer.start(100)

        self._build_ui()
        self.audio.clicked.connect(self.geiger.click)
        self.events.event_added.connect(self.add_event_row)
        self.refresh_ports()
        self.on_mode_changed()

    # ------------------------------------------------------------- UI
    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        v = QVBoxLayout(root)
        v.setContentsMargins(10, 8, 10, 8)

        # Top control bar
        top = QHBoxLayout()
        title = QLabel("INTELLISENSE-RADAR  //  STAGE 3+4 DASHBOARD")
        title.setObjectName("appTitle")
        top.addWidget(title)
        top.addStretch(1)

        self.mode = QComboBox()
        self.mode.addItems(["Simulation", "Live Hardware"])
        self.mode.currentIndexChanged.connect(self.on_mode_changed)
        self.port = QComboBox()
        self.port.setMinimumWidth(220)
        self.btn_refresh = QPushButton("⟳")
        self.btn_refresh.setFixedWidth(34)
        self.btn_refresh.clicked.connect(self.refresh_ports)
        self.baud = QComboBox()
        self.baud.addItems(["115200", "921600", "460800", "256000", "9600"])
        self.btn_connect = QPushButton("START")
        self.btn_connect.setMinimumWidth(100)
        self.btn_connect.clicked.connect(self.toggle_source)

        for w in (QLabel("MODE"), self.mode, QLabel("PORT"), self.port, self.btn_refresh,
                  QLabel("BAUD"), self.baud, self.btn_connect):
            top.addWidget(w)
        v.addLayout(top)

        self.banner = QLabel()
        self.banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.banner)

        # Research & validation bar (calibration + GT recording + optional Geiger toggle)
        tools = QHBoxLayout()
        self.btn_cal = QPushButton("Calibrate Empty Room (30 frames)")
        self.btn_cal.clicked.connect(self.start_calibration)
        self.btn_rec = QPushButton("Start GT Recording")
        self.btn_rec.setCheckable(True)
        self.btn_rec.clicked.connect(self.toggle_recording)
        self.lbl_gt = QLabel("GT LABEL [Keys 0-4]: EMPTY")
        self.lbl_gt.setStyleSheet("color:#00e5ff; font-weight:bold; padding:0 8px;")
        self.chk_geiger = QCheckBox("Show Optional Activity Meter (Geiger-style)")
        self.chk_geiger.setChecked(False)
        self.chk_geiger.toggled.connect(self.toggle_geiger_panel)

        tools.addWidget(self.btn_cal)
        tools.addWidget(self.btn_rec)
        tools.addWidget(self.lbl_gt)
        tools.addStretch(1)
        tools.addWidget(self.chk_geiger)
        v.addLayout(tools)

        # Main splitter
        split = QSplitter(Qt.Orientation.Vertical)
        v.addWidget(split, 1)
        upper = QSplitter(Qt.Orientation.Horizontal)
        self.sector = SectorWidget()
        upper.addWidget(self.sector)
        upper.addWidget(self._right_panel())
        upper.setStretchFactor(0, 3)
        upper.setStretchFactor(1, 2)
        split.addWidget(upper)
        split.addWidget(self._bottom_tabs())
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)

    def _right_panel(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)

        # Optional Geiger panel (disabled/hidden by default)
        self.geiger_container = QWidget()
        gl = QVBoxLayout(self.geiger_container)
        gl.setContentsMargins(0, 0, 0, 0)
        self.geiger = GeigerWidget()
        gl.addWidget(self.geiger, 1)
        row = QHBoxLayout()
        self.chk_mute = QCheckBox("Mute")
        self.chk_mute.setChecked(True)
        self.chk_mute.toggled.connect(self.audio.set_muted)
        self.vol = QSlider(Qt.Orientation.Horizontal)
        self.vol.setRange(0, 100)
        self.vol.setValue(40)
        self.vol.valueChanged.connect(lambda x: self.audio.set_volume(x / 100))
        row.addWidget(QLabel("ACTIVITY CLICK"))
        row.addWidget(self.vol, 1)
        row.addWidget(self.chk_mute)
        gl.addLayout(row)
        self.geiger_container.setVisible(False)
        lay.addWidget(self.geiger_container, 2)

        # Engineering status cards
        g = QGridLayout()
        g.setSpacing(6)
        self.c = {k: Card(t) for k, t in (
            ("conn", "SYSTEM / UART STATUS"),
            ("pres", "APCE PRESENCE STATE"),
            ("conf", "ADAPTIVE CONFIDENCE SCORE"),
            ("dist", "TARGET DISTANCE (SOURCE)"),
            ("mv",   "SENSOR TARGET FLAGS"),
            ("res",  "GATE RESOLUTION / RANGE"),
            ("me",   "MOVING ENERGY (0-100)"),
            ("se",   "STATIONARY ENERGY (0-100)"),
            ("zones", "MULTI-ZONE OCCUPANCY (NEAR / MID / FAR)"),
        )}
        order = ["conn", "pres", "conf", "dist", "mv", "res", "me", "se"]
        for i, k in enumerate(order):
            g.addWidget(self.c[k], i // 2, i % 2)
        g.addWidget(self.c["zones"], 4, 0, 1, 2)
        lay.addLayout(g, 3)
        return w

    def _bottom_tabs(self):
        tabs = QTabWidget()
        gw = pg.GraphicsLayoutWidget()
        gw.setBackground("#050d12")
        self.curves = {}
        self.plots = {}
        specs = [
            ("score", "Adaptive Confidence Score (APCE) vs time", "score (0-100)", (0, 100), "#00ffa0"),
            ("me",    "Moving Energy vs time", "index (0-100)", (0, 100), "#00e5ff"),
            ("se",    "Stationary Energy vs time", "index (0-100)", (0, 100), "#ffb300"),
            ("dist",  "Reported Distance vs time", "cm", (0, 700), "#c77dff"),
        ]
        for i, (key, ttl, unit, yr, col) in enumerate(specs):
            pl = gw.addPlot(row=i // 2, col=i % 2, title=ttl)
            pl.showGrid(x=True, y=True, alpha=0.2)
            pl.setYRange(*yr, padding=0)
            pl.setXRange(-GRAPH_WINDOW_S, 0, padding=0)
            pl.setLabel("left", unit)
            pl.setLabel("bottom", "seconds ago")
            pl.setMouseEnabled(False, False)
            pl.hideButtons()
            self.plots[key] = pl
            self.curves[key] = pl.plot(pen=pg.mkPen(col, width=2))
        tabs.addTab(gw, "LIVE GRAPHS")

        ev = QWidget()
        el = QVBoxLayout(ev)
        bar = QHBoxLayout()
        self.spin_prolonged = QSpinBox()
        self.spin_prolonged.setRange(5, 36000)
        self.spin_prolonged.setValue(60)
        self.spin_prolonged.setSuffix(" s")
        self.spin_prolonged.valueChanged.connect(self._on_prolonged_changed)
        self.alert = QLabel("")
        btn_exp = QPushButton("Export CSV…")
        btn_exp.clicked.connect(self.export_csv)
        btn_clr = QPushButton("Clear view")
        btn_clr.clicked.connect(lambda: self.table.setRowCount(0))
        bar.addWidget(QLabel("PROLONGED STATIONARY ALERT AFTER"))
        bar.addWidget(self.spin_prolonged)
        bar.addWidget(self.alert, 1)
        bar.addWidget(btn_clr)
        bar.addWidget(btn_exp)
        el.addLayout(bar)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Timestamp", "Source", "Event", "Distance / Detail", "Score"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        el.addWidget(self.table)
        tabs.addTab(ev, "CONTEXT & EVENT HISTORY")
        return tabs

    # ------------------------------------------------------------- controls
    def toggle_geiger_panel(self, visible: bool):
        self.geiger_container.setVisible(visible)
        if not visible:
            self.chk_mute.setChecked(True)
            self.audio.set_muted(True)

    def _on_prolonged_changed(self, val: int):
        self.events.prolonged_s = float(val)
        self.ctx_events.prolonged_sec = float(val)

    def start_calibration(self):
        self._calibrating = True
        self._cal_move.clear()
        self._cal_stat.clear()
        self.btn_cal.setText("Calibrating (0/30)…")
        self.btn_cal.setEnabled(False)

    def toggle_recording(self, checked: bool):
        if checked:
            path = self.recorder.start("session")
            self.recording = True
            self.btn_rec.setText(f"Stop Recording ({path.name})")
        else:
            self.recorder.stop()
            self.recording = False
            self.btn_rec.setText("Start GT Recording")

    def keyPressEvent(self, event):
        ch = event.text()
        if ch in LABELS:
            self.recorder.set_label(ch)
            self.lbl_gt.setText(f"GT LABEL [Keys 0-4]: {self.recorder.active_label}")
        super().keyPressEvent(event)

    def refresh_ports(self):
        self.port.clear()
        for dev, desc in available_ports():
            self.port.addItem(f"{dev} — {desc}", dev)
        if self.port.count() == 0:
            self.port.addItem("(no serial ports found)", None)

    def on_mode_changed(self):
        if self.running:
            self.stop_source()
        live = self.mode.currentIndex() == 1
        for w in (self.port, self.btn_refresh, self.baud):
            w.setEnabled(live)
        self.set_banner("idle")
        self.c["conn"].set("IDLE", "#4fa48f")

    def set_banner(self, kind):
        styles = {
            "idle": ("IDLE — press START", "#4fa48f", "#07151b"),
            "sim":  ("⚠ SIMULATED DATA — NOT FROM THE SENSOR", "#050d12", "#ffb300"),
            "live": ("LIVE DATA FROM LD2410C VIA ESP32", "#050d12", "#00ffa0"),
            "err":  ("CONNECTION PROBLEM", "#ffffff", "#b3261e"),
        }
        txt, fg, bg = styles[kind]
        self.banner_kind = kind
        self.banner.setText(txt)
        self.banner.setStyleSheet(f"background:{bg}; color:{fg}; font-weight:bold; padding:3px; letter-spacing:2px;")

    def toggle_source(self):
        self.stop_source() if self.running else self.start_source()

    def start_source(self):
        self.reset_state()
        if self.mode.currentIndex() == 0:
            self.sim.t0 = time.time()
            self.sim_timer.start()
            self.set_banner("sim")
            self.c["conn"].set("SIMULATION", "#ffb300")
        else:
            port = self.port.currentData()
            if not port:
                self.set_banner("err")
                self.c["conn"].set("NO PORT", "#ff523c")
                return
            self.worker = SerialWorker(port, int(self.baud.currentText()))
            self.worker.reading.connect(self.on_reading)
            self.worker.status.connect(self.on_serial_status)
            self.worker.finished.connect(self.on_worker_finished)
            self.worker.start()
            self.set_banner("live")
            self.c["conn"].set("CONNECTING…", "#ffb300")
        self.running = True
        self.btn_connect.setText("STOP")
        self.mode.setEnabled(False)

    def stop_source(self):
        self.sim_timer.stop()
        if self.worker:
            self.worker.stop()
            self.worker.wait(1500)
            self.worker = None
        if self.recording:
            self.btn_rec.setChecked(False)
            self.toggle_recording(False)
        self.running = False
        self.btn_connect.setText("START")
        self.mode.setEnabled(True)
        self.sector.clear()
        self.c["conn"].set("IDLE", "#4fa48f")
        self.set_banner("idle")

    def on_serial_status(self, msg, is_err):
        self.c["conn"].set(msg, "#ff523c" if is_err else "#00ffa0")
        if is_err:
            self.set_banner("err")

    def on_worker_finished(self):
        if self.running and self.mode.currentIndex() == 1:
            self.running = False
            self.btn_connect.setText("START")
            self.mode.setEnabled(True)
            self.sector.clear()

    def reset_state(self):
        self.activity.reset()
        self.events.reset()
        self.apce = AdaptivePresenceEstimator()
        self.zones = MultiZoneEstimator()
        self.ctx_events = ContextEventDetector(prolonged_sec=float(self.spin_prolonged.value()))
        for b in self.buf.values():
            b.clear()
        self.last_data = 0.0

    # ------------------------------------------------------------- data in
    def on_reading(self, r):
        self.last_data = time.time()
        if not r.simulated and self.banner_kind == "err":
            self.set_banner("live")

        if r.res_cm != self.current_res_cm:
            self.current_res_cm = r.res_cm
            self.plots["dist"].setYRange(0, r.res_cm * 9 + 25, padding=0)

        frame = r.to_frame_dict()

        # Optional empty-room baseline calibration capture
        if self._calibrating and isinstance(r.gate_move, list) and len(r.gate_move) == 9:
            self._cal_move.append(r.gate_move)
            self._cal_stat.append(r.gate_stat or [0] * 9)
            self.btn_cal.setText(f"Calibrating ({len(self._cal_move)}/30)…")
            if len(self._cal_move) >= 30:
                self.apce.calibrate_empty_room(np.asarray(self._cal_move), np.asarray(self._cal_stat))
                self._calibrating = False
                self.btn_cal.setText("Calibrate Empty Room (30 frames)")
                self.btn_cal.setEnabled(True)

        apce_res = self.apce.update(frame)
        zone_res = self.zones.update(frame, self.apce.base_move_mean, self.apce.base_stat_mean)
        zone_tuple = (zone_res.near, zone_res.middle, zone_res.far)

        # Optional activity meter (only updates audio if visible)
        rai = self.activity.update(r.move_energy, r.stat_energy)
        if self.geiger_container.isVisible():
            self.geiger.set_values(rai, r.move_energy, r.stat_energy)
            self.audio.set_index(rai)

        # Sector visualization
        self.sector.update_state(
            r.res_cm, apce_res.state, apce_res.score, zone_tuple,
            r.move_dist_cm, r.stat_dist_cm, int(r.moving), int(r.stationary),
            simulated=r.simulated
        )

        # Graph buffers
        b = self.buf
        b["t"].append(r.t)
        b["score"].append(apce_res.score)
        b["me"].append(r.move_energy)
        b["se"].append(r.stat_energy)
        b["dist"].append(r.distance_cm if r.presence else np.nan)

        # Cards
        if r.simulated:
            self.c["conn"].set("SIMULATION", "#ffb300")
        elif self.running:
            fw_tag = f" v{r.fw}" if r.fw else ""
            self.c["conn"].set(f"LIVE{fw_tag} · seq {r.seq}", "#00ffa0")

        st_col = "#00ffa0" if apce_res.state == "PRESENT" else ("#ffb300" if apce_res.state == "UNCERTAIN" else "#4fa48f")
        self.c["pres"].set(apce_res.state, st_col)
        self.c["conf"].set(f"{apce_res.score:.1f} / 100", st_col)
        self.c["dist"].set(f"{r.distance_cm / 100:.2f} m ({r.distance_source})" if r.presence else "—")
        mv_state = ("MOVING+STATIONARY" if (r.moving and r.stationary) else
                    "MOVING" if r.moving else "STATIONARY" if r.stationary else "NONE")
        self.c["mv"].set(mv_state, "#00e5ff" if r.moving else "#ffb300" if r.stationary else "#4fa48f")
        self.c["res"].set(f"{r.res_cm} cm/gate ({r.res_cm * 9 / 100:.2f} m)", "#00e5ff")
        self.c["me"].set(str(r.move_energy), "#00e5ff")
        self.c["se"].set(str(r.stat_energy), "#ffb300")
        self.c["zones"].set(
            f"NEAR: {zone_res.near}  |  MID: {zone_res.middle}  |  FAR: {zone_res.far}",
            "#00ffa0" if "OCCUPIED" in zone_tuple else ("#ffb300" if "UNCERTAIN" in zone_tuple else "#4fa48f")
        )

        # Context events
        for ce in self.ctx_events.update(apce_res.state, zone_tuple, int(r.moving), int(r.stationary)):
            self.add_event_row({
                "timestamp": time.strftime("%H:%M:%S", time.localtime(ce.ts)),
                "source": "SIM" if r.simulated else "LIVE",
                "event": ce.event_type,
                "distance_cm": ce.detail,
                "confidence": f"{apce_res.score:.1f}",
            })
            if ce.event_type == "PROLONGED_PRESENCE":
                QApplication.beep()
                self.alert.setText(f"⚠ {ce.detail}")
                self.alert.setStyleSheet("color:#ff523c; font-weight:bold;")
                QTimer.singleShot(8000, lambda: self.alert.setText(""))

        # Ground-truth CSV logging
        if self.recording:
            self.recorder.log(frame, apce_res.score, apce_res.state, zone_tuple)

    # ------------------------------------------------------------- periodic
    def refresh_graphs(self):
        if self.running and not self.sim_timer.isActive() and self.last_data and time.time() - self.last_data > 2.0:
            self.c["conn"].set("NO DATA (>2 s)", "#ff523c")
            self.c["pres"].set("STALE / NO DATA", "#ff523c")
        t = self.buf["t"]
        if len(t) < 2:
            for c in self.curves.values():
                c.setData([], [])
            return
        ta = np.fromiter(t, float)
        x = ta - ta[-1]
        m = x >= -GRAPH_WINDOW_S
        for k, c in self.curves.items():
            y = np.fromiter(self.buf[k], float)
            c.setData(x[m], y[m], connect="finite")

    def add_event_row(self, ev):
        self.table.insertRow(0)
        vals = [ev["timestamp"], ev["source"], ev["event"], str(ev["distance_cm"]), str(ev["confidence"])]
        for i, s in enumerate(vals):
            self.table.setItem(0, i, QTableWidgetItem(s))
        if self.table.rowCount() > 1000:
            self.table.removeRow(self.table.rowCount() - 1)

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export events", "intellisense_events.csv", "CSV (*.csv)")
        if path:
            self.events.export_csv(path)

    def closeEvent(self, e):
        self.stop_source()
        super().closeEvent(e)
