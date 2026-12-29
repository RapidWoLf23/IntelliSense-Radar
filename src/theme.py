from PySide6.QtGui import QColor, QFont

BG = QColor(4, 10, 14)
GREEN = QColor(0, 255, 150)
CYAN = QColor(0, 229, 255)
AMBER = QColor(255, 179, 0)
RED = QColor(255, 82, 60)
DIM = QColor(0, 120, 90)

MONO = ["Consolas", "Menlo", "DejaVu Sans Mono", "Courier New", "monospace"]


def mono(size, bold=False):
    f = QFont()
    f.setFamilies(MONO)
    f.setPixelSize(int(size))
    f.setBold(bold)
    return f


def rgba(c, a):
    c = QColor(c)
    c.setAlpha(int(a))
    return c


STYLE = """
QWidget { background:#050d12; color:#9fe9d0; font-family:Consolas,Menlo,'DejaVu Sans Mono',monospace; font-size:12px; }
QMainWindow { background:#03080b; }
QFrame#card { background:#07151b; border:1px solid #0b3a33; border-radius:6px; }
QLabel#cardTitle { color:#4fa48f; font-size:10px; letter-spacing:2px; background:transparent; }
QLabel#cardValue { color:#00ffa0; font-size:20px; font-weight:bold; background:transparent; }
QLabel#appTitle { color:#00e5ff; font-size:18px; font-weight:bold; letter-spacing:3px; }
QPushButton { background:#08242a; border:1px solid #0f6b5c; border-radius:4px; padding:5px 12px; color:#00ffa0; }
QPushButton:hover { background:#0c3a3f; border-color:#00e5ff; }
QPushButton:checked { background:#0f5a4d; }
QComboBox, QSpinBox { background:#07151b; border:1px solid #0f6b5c; border-radius:4px; padding:3px 6px; }
QComboBox QAbstractItemView { background:#07151b; selection-background-color:#0f5a4d; }
QTabWidget::pane { border:1px solid #0b3a33; }
QTabBar::tab { background:#07151b; padding:6px 16px; border:1px solid #0b3a33; color:#4fa48f; }
QTabBar::tab:selected { background:#0b2b30; color:#00ffa0; }
QTableWidget { background:#050d12; gridline-color:#0b3a33; border:1px solid #0b3a33; }
QHeaderView::section { background:#08242a; color:#00e5ff; border:1px solid #0b3a33; padding:3px; }
QSlider::groove:horizontal { height:4px; background:#0b3a33; }
QSlider::handle:horizontal { background:#00ffa0; width:12px; margin:-5px 0; border-radius:6px; }
QCheckBox { background:transparent; }
QSplitter::handle { background:#0b3a33; }
"""
