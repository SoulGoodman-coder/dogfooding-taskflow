from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QListWidget, QListWidgetItem, QSplitter, QMessageBox,
    QInputDialog, QFrame,
)
from PyQt6.QtCore import Qt, pyqtSignal

from database.db_manager import DatabaseManager
from database.models import Note
from widgets.markdown_editor import MarkdownEditor


class NoteView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self._current_note = None
        self._build_ui()
        self._load_notes()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setStyleSheet("border-bottom: 1px solid #45475a; padding: 16px;")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)

        title = QLabel("📒 我的笔记本")
        title.setStyleSheet("font-size: 20px; font-weight: bold;")
        header_layout.addWidget(title)

        header_layout.addStretch()

        new_btn = QPushButton("+ 新建笔记")
        new_btn.setObjectName("primaryBtn")
        new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        new_btn.clicked.connect(self._on_new_note)
        header_layout.addWidget(new_btn)

        layout.addWidget(header)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(1)
        splitter.setStyleSheet("QSplitter::handle { background: #45475a; }")

        sidebar = QWidget()
        sidebar.setMinimumWidth(240)
        sidebar.setMaximumWidth(320)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(16, 16, 16, 16)
        sidebar_layout.setSpacing(12)

        search_edit = QLineEdit()
        search_edit.setPlaceholderText("🔍 搜索笔记...")
        search_edit.textChanged.connect(self._on_search)
        search_edit.setStyleSheet("padding: 8px 12px; border-radius: 6px;")
        sidebar_layout.addWidget(search_edit)

        self._notes_list = QListWidget()
        self._notes_list.setStyleSheet("""
            QListWidget {
                border: 1px solid #45475a;
                border-radius: 8px;
                background: #1e1e2e;
            }
            QListWidget::item {
                padding: 12px;
                border-bottom: 1px solid #313244;
            }
            QListWidget::item:hover {
                background: #313244;
            }
            QListWidget::item:selected {
                background: #45475a;
            }
        """)
        self._notes_list.currentItemChanged.connect(self._on_note_selected)
        sidebar_layout.addWidget(self._notes_list)

        splitter.addWidget(sidebar)

        editor_panel = QWidget()
        editor_layout = QVBoxLayout(editor_panel)
        editor_layout.setContentsMargins(24, 16, 24, 16)
        editor_layout.setSpacing(12)

        editor_header = QHBoxLayout()
        self._note_title_edit = QLineEdit()
        self._note_title_edit.setPlaceholderText("输入笔记标题...")
        self._note_title_edit.setStyleSheet("""
            font-size: 18px;
            font-weight: bold;
            padding: 10px 12px;
            border: none;
            border-bottom: 2px solid transparent;
            background: transparent;
        """)
        editor_header.addWidget(self._note_title_edit, 1)

        self._save_btn = QPushButton("💾 保存")
        self._save_btn.setObjectName("primaryBtn")
        self._save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._save_btn.clicked.connect(self._on_save_note)
        self._save_btn.setEnabled(False)
        editor_header.addWidget(self._save_btn)

        self._delete_btn = QPushButton("🗑️")
        self._delete_btn.setFixedSize(40, 36)
        self._delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._delete_btn.clicked.connect(self._on_delete_note)
        self._delete_btn.setEnabled(False)
        editor_header.addWidget(self._delete_btn)

        editor_layout.addLayout(editor_header)

        self._md_editor = MarkdownEditor()
        self._md_editor.content_changed.connect(self._on_content_changed)
        editor_layout.addWidget(self._md_editor, 1)

        splitter.addWidget(editor_panel)
        splitter.setStretchFactor(1, 1)

        layout.addWidget(splitter, 1)

    def _load_notes(self):
        self._notes_list.clear()
        notes = self.db.get_independent_notes()

        for note in notes:
            title = note.title or "无标题"
            preview = note.content_md[:50] + "..." if len(note.content_md) > 50 else note.content_md

            item = QListWidgetItem()
            item_widget = QWidget()
            item_layout = QVBoxLayout(item_widget)
            item_layout.setContentsMargins(4, 4, 4, 4)
            item_layout.setSpacing(4)

            title_label = QLabel(title)
            title_label.setStyleSheet("font-weight: bold;")
            item_layout.addWidget(title_label)

            if preview:
                preview_label = QLabel(preview)
                preview_label.setStyleSheet("color: #a6adc8; font-size: 12px;")
                item_layout.addWidget(preview_label)

            item.setSizeHint(item_widget.sizeHint())
            item.setData(Qt.ItemDataRole.UserRole, note)
            self._notes_list.addItem(item)
            self._notes_list.setItemWidget(item, item_widget)

    def _on_search(self, text: str):
        for i in range(self._notes_list.count()):
            item = self._notes_list.item(i)
            note = item.data(Qt.ItemDataRole.UserRole)
            search_text = text.lower()
            if not search_text:
                item.setHidden(False)
            else:
                matched = search_text in note.title.lower() or search_text in note.content_md.lower()
                item.setHidden(not matched)

    def _on_new_note(self):
        self._notes_list.clearSelection()
        self._current_note = None
        self._note_title_edit.clear()
        self._md_editor.set_content("")
        self._save_btn.setEnabled(True)
        self._delete_btn.setEnabled(False)
        self._note_title_edit.setFocus()

    def _on_note_selected(self, current, previous):
        if not current:
            return
        note = current.data(Qt.ItemDataRole.UserRole)
        self._current_note = note
        self._note_title_edit.setText(note.title)
        self._md_editor.set_content(note.content_md)
        self._save_btn.setEnabled(True)
        self._delete_btn.setEnabled(True)

    def _on_content_changed(self):
        self._save_btn.setEnabled(True)

    def _on_save_note(self):
        title = self._note_title_edit.text().strip()
        content = self._md_editor.get_content()

        if not title and not content:
            QMessageBox.warning(self, "提示", "标题或内容不能为空")
            return

        if self._current_note:
            self._current_note.title = title
            self._current_note.content_md = content
            self.db.update_note(self._current_note)
        else:
            note = Note(
                task_id=None,
                title=title,
                content_md=content,
            )
            note_id = self.db.create_note(note)
            self._current_note = self.db.get_note(note_id)

        self._load_notes()
        self._save_btn.setEnabled(False)
        QMessageBox.information(self, "成功", "笔记已保存")

    def _on_delete_note(self):
        if not self._current_note:
            return
        reply = QMessageBox.question(
            self, "确认删除", "确定要删除这条笔记吗？此操作不可撤销。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_note(self._current_note.id)
            self._current_note = None
            self._note_title_edit.clear()
            self._md_editor.set_content("")
            self._save_btn.setEnabled(False)
            self._delete_btn.setEnabled(False)
            self._load_notes()

    def refresh(self):
        self._load_notes()
