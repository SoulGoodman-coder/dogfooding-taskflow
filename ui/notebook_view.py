from datetime import datetime
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QSplitter, QMessageBox,
    QLineEdit, QFrame,
)
from PyQt6.QtCore import Qt, pyqtSignal

from database.db_manager import DatabaseManager
from database.models import Note
from widgets.markdown_editor import MarkdownEditor


class NotebookView(QWidget):
    note_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self._current_note: Note | None = None
        self._notes: list[Note] = []
        self._build_ui()
        self._load_notes()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel("笔记本")
        title.setObjectName("titleLabel")
        header.addWidget(title)
        header.addStretch()

        new_btn = QPushButton("+ 新建笔记")
        new_btn.setObjectName("primaryBtn")
        new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        new_btn.clicked.connect(self._on_new_note)
        header.addWidget(new_btn)

        layout.addLayout(header)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        list_frame = QFrame()
        list_frame.setMinimumWidth(200)
        list_frame.setMaximumWidth(300)
        list_layout = QVBoxLayout(list_frame)
        list_layout.setContentsMargins(0, 0, 0, 0)
        list_layout.setSpacing(8)

        search_layout = QHBoxLayout()
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("搜索笔记...")
        self._search_edit.textChanged.connect(self._on_search)
        search_layout.addWidget(self._search_edit)
        list_layout.addLayout(search_layout)

        self._note_list = QListWidget()
        self._note_list.setStyleSheet("""
            QListWidget {
                border: 1px solid #45475a;
                border-radius: 8px;
                background: #1e1e2e;
            }
            QListWidget::item {
                padding: 12px;
                border-bottom: 1px solid #313244;
            }
            QListWidget::item:selected {
                background: #313244;
            }
            QListWidget::item:hover {
                background: #313244;
            }
        """)
        self._note_list.currentRowChanged.connect(self._on_note_selected)
        list_layout.addWidget(self._note_list)

        splitter.addWidget(list_frame)

        editor_frame = QFrame()
        editor_layout = QVBoxLayout(editor_frame)
        editor_layout.setContentsMargins(0, 0, 0, 0)
        editor_layout.setSpacing(8)

        title_layout = QHBoxLayout()
        title_layout.addWidget(QLabel("标题:"))
        self._title_edit = QLineEdit()
        self._title_edit.setPlaceholderText("输入笔记标题...")
        self._title_edit.textChanged.connect(self._mark_modified)
        title_layout.addWidget(self._title_edit)

        self._save_btn = QPushButton("保存")
        self._save_btn.setObjectName("primaryBtn")
        self._save_btn.clicked.connect(self._on_save)
        self._save_btn.setEnabled(False)
        title_layout.addWidget(self._save_btn)

        self._delete_btn = QPushButton("删除")
        self._delete_btn.clicked.connect(self._on_delete)
        self._delete_btn.setEnabled(False)
        title_layout.addWidget(self._delete_btn)

        editor_layout.addLayout(title_layout)

        self._editor = MarkdownEditor()
        self._editor.content_changed.connect(self._mark_modified)
        editor_layout.addWidget(self._editor)

        self._info_label = QLabel()
        self._info_label.setStyleSheet("color: #6c7086; font-size: 12px;")
        editor_layout.addWidget(self._info_label)

        splitter.addWidget(editor_frame)

        splitter.setSizes([250, 650])

        layout.addWidget(splitter)

        self._set_editor_enabled(False)

    def _load_notes(self):
        self._notes = self.db.get_standalone_notes()
        self._refresh_list()

    def _refresh_list(self, filter_text: str = ""):
        self._note_list.clear()
        for note in self._notes:
            if filter_text and filter_text.lower() not in note.title.lower():
                continue
            item = QListWidgetItem(note.title if note.title else "无标题")
            item.setData(Qt.ItemDataRole.UserRole, note.id)
            item.setToolTip(f"创建于: {datetime.fromisoformat(note.created_at).strftime('%Y-%m-%d %H:%M')}")
            self._note_list.addItem(item)

    def _on_search(self, text: str):
        self._refresh_list(text)

    def _on_new_note(self):
        note = Note(title="新笔记", content_md="")
        note_id = self.db.create_note(note)
        note.id = note_id
        self._notes.insert(0, note)
        self._refresh_list()
        self._note_list.setCurrentRow(0)
        self._on_note_selected(0)

    def _on_note_selected(self, row: int):
        if row < 0 or row >= len(self._notes):
            self._current_note = None
            self._set_editor_enabled(False)
            return

        self._current_note = self._notes[row]
        self._title_edit.blockSignals(True)
        self._title_edit.setText(self._current_note.title)
        self._title_edit.blockSignals(False)

        self._editor.blockSignals(True)
        self._editor.set_content(self._current_note.content_md)
        self._editor.blockSignals(False)

        self._set_editor_enabled(True)
        self._save_btn.setEnabled(False)
        self._delete_btn.setEnabled(True)

        created = datetime.fromisoformat(self._current_note.created_at).strftime("%Y-%m-%d %H:%M")
        updated = datetime.fromisoformat(self._current_note.updated_at).strftime("%Y-%m-%d %H:%M")
        self._info_label.setText(f"创建于: {created}  |  更新于: {updated}")

    def _set_editor_enabled(self, enabled: bool):
        self._title_edit.setEnabled(enabled)
        self._editor.setEnabled(enabled)

    def _mark_modified(self):
        if self._current_note:
            self._save_btn.setEnabled(True)

    def _on_save(self):
        if not self._current_note:
            return

        self._current_note.title = self._title_edit.text().strip()
        self._current_note.content_md = self._editor.get_content()
        self.db.update_note(self._current_note)

        idx = self._notes.index(self._current_note)
        self._notes.pop(idx)
        self._notes.insert(0, self._current_note)
        self._refresh_list()
        self._note_list.setCurrentRow(0)

        self._save_btn.setEnabled(False)

        updated = datetime.fromisoformat(self._current_note.updated_at).strftime("%Y-%m-%d %H:%M")
        self._info_label.setText(
            f"创建于: {datetime.fromisoformat(self._current_note.created_at).strftime('%Y-%m-%d %H:%M')}  |  更新于: {updated}"
        )

        self.note_changed.emit()

    def _on_delete(self):
        if not self._current_note:
            return

        reply = QMessageBox.question(
            self, "确认删除",
            f"确定要删除笔记「{self._current_note.title or '无标题'}」吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_note(self._current_note.id)
            self._notes.remove(self._current_note)
            self._current_note = None
            self._refresh_list()
            self._set_editor_enabled(False)
            self._title_edit.clear()
            self._editor.clear()
            self._save_btn.setEnabled(False)
            self._delete_btn.setEnabled(False)
            self._info_label.clear()
            self.note_changed.emit()

    def refresh(self):
        self._load_notes()
