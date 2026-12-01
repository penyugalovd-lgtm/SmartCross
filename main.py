import sys

from PyQt6.QtWidgets import QApplication

from gui.main_window import MainWindow

STYLE = """
QMainWindow, QWidget { font-size: 13px; }
QPushButton { padding: 6px 14px; border: 1px solid #00897B; border-radius: 5px; background: #E0F2F1; }
QPushButton:hover { background: #B2DFDB; }
QPushButton:pressed { background: #80CBC4; }
QGroupBox { font-weight: bold; border: 1px solid #B0BEC5; border-radius: 6px; margin-top: 10px; padding-top: 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #00695C; }
QTabBar::tab { padding: 8px 18px; }
QTabBar::tab:selected { font-weight: bold; color: #00695C; }
"""


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
