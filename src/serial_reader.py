"""USB serial reader (JSON lines from the ESP32) running in a background thread."""
import json
import serial
from serial.tools import list_ports
from PySide6.QtCore import QThread, Signal
from model import Reading


def available_ports():
    return [(p.device, p.description) for p in list_ports.comports()]


class SerialWorker(QThread):
    reading = Signal(object)
    status = Signal(str, bool)   # message, is_error

    def __init__(self, port, baud=115200):
        super().__init__()
        self.port, self.baud, self._run = port, baud, True

    def stop(self):
        self._run = False

    def run(self):
        try:
            ser = serial.Serial()
            ser.port, ser.baudrate, ser.timeout = self.port, self.baud, 0.2
            ser.dtr = False   # avoid auto-reset on open for most ESP32 boards
            ser.rts = False
            ser.open()
        except Exception as e:
            self.status.emit(f"Cannot open {self.port}: {e}", True)
            return
        self.status.emit(f"Connected {self.port} @ {self.baud}", False)
        try:
            while self._run:
                line = ser.readline().decode("utf-8", errors="ignore").strip()
                if not line.startswith("{"):
                    continue          # boot messages / debug text
                try:
                    d = json.loads(line)
                    if not isinstance(d, dict):
                        continue
                    if "status" in d:     # firmware status line, not a reading
                        if d["status"] == "no_ld2410_data":
                            self.status.emit(
                                f"NO DATA from LD2410 (rx_bytes={d.get('rx_bytes', '?')}, "
                                f"baud={d.get('baud', '?')}, OUT={d.get('out', '?')}) - check UART wiring/power", True)
                        continue
                    if "moving" not in d:
                        continue
                    self.reading.emit(Reading.from_json(d))
                except (ValueError, TypeError):
                    continue          # partial or corrupt line
        except Exception as e:
            self.status.emit(f"Serial error: {e}", True)
        finally:
            try:
                ser.close()
            except Exception:
                pass
