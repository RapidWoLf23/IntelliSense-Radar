import sys
import pyqtgraph as pg
from PySide6.QtWidgets import QApplication

from main_window import MainWindow
from theme import STYLE


def main():
    pg.setConfigOptions(antialias=True, background="#050d12", foreground="#6fcfb4")
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
