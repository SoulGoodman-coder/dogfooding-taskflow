import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

from database.db_manager import DatabaseManager
from ui.main_window import MainWindow
from utils.theme import load_theme, get_current_theme
from utils.constants import APP_NAME


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)

    DatabaseManager()

    theme = get_current_theme()
    load_theme(app, theme)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
