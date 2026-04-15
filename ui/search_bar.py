from PyQt6.QtWidgets import QLineEdit
from PyQt6.QtCore import pyqtSignal, QTimer


class SearchBar(QLineEdit):
    search_triggered = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("searchBar")
        self.setPlaceholderText("\U0001f50d  搜索任务、项目、标签...")
        self.setMinimumWidth(280)
        self.setMaximumWidth(400)

        self._debounce = QTimer()
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(350)
        self._debounce.timeout.connect(self._emit_search)
        self.textChanged.connect(self._on_text_changed)

    def _on_text_changed(self):
        self._debounce.start()

    def _emit_search(self):
        self.search_triggered.emit(self.text().strip())
