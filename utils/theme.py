import os

from PyQt6.QtWidgets import QApplication

from database.db_manager import DatabaseManager


THEME_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "resources", "styles")


def load_theme(app: QApplication, theme_name: str = "dark"):
    path = os.path.join(THEME_DIR, f"{theme_name}.qss")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            app.setStyleSheet(f.read())


def toggle_theme(app: QApplication) -> str:
    db = DatabaseManager()
    current = db.get_setting("theme", "dark")
    new_theme = "light" if current == "dark" else "dark"
    db.set_setting("theme", new_theme)
    load_theme(app, new_theme)
    return new_theme


def get_current_theme() -> str:
    db = DatabaseManager()
    return db.get_setting("theme", "dark")
