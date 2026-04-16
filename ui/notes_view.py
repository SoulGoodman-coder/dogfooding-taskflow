from datetime import datetime
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QLineEdit, QMessageBox, QMenu, QAbstractItemView,
    QSplitter, QTextEdit, QFrame
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QAction

from database.db_manager import DatabaseManager
from database.models import Note
from widgets.markdown_editor import MarkdownEditor


class NotesView(QWidget):
    """笔记本视图 - 管理不关联任务的独立笔记"""
    
    note_selected = pyqtSignal(int)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._db = DatabaseManager()
        self._current_note_id = None
        self._build_ui()
        self._load_notes()
    
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        # 标题栏
        header = QHBoxLayout()
        
        title = QLabel("📝 笔记本")
        title.setStyleSheet("font-size: 18px; font-weight: bold; color: #333;")
        header.addWidget(title)
        
        header.addStretch()
        
        # 搜索框
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("🔍 搜索笔记...")
        self._search_edit.setFixedWidth(200)
        self._search_edit.textChanged.connect(self._on_search)
        header.addWidget(self._search_edit)
        
        # 新建按钮
        self._new_btn = QPushButton("➕ 新建笔记")
        self._new_btn.clicked.connect(self._on_new_note)
        header.addWidget(self._new_btn)
        
        layout.addLayout(header)
        
        # 分割线
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("background: #ddd;")
        line.setFixedHeight(1)
        layout.addWidget(line)
        
        # 分割器 - 左侧列表 + 右侧编辑器
        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # 左侧笔记列表
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        
        self._list_widget = QListWidget()
        self._list_widget.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._list_widget.customContextMenuRequested.connect(self._show_context_menu)
        self._list_widget.currentItemChanged.connect(self._on_item_changed)
        self._list_widget.setStyleSheet("""
            QListWidget {
                border: 1px solid #ddd;
                border-radius: 4px;
                background: white;
            }
            QListWidget::item {
                padding: 12px;
                border-bottom: 1px solid #eee;
            }
            QListWidget::item:selected {
                background: #e3f2fd;
                border-left: 3px solid #2196F3;
            }
            QListWidget::item:hover {
                background: #f5f5f5;
            }
        """)
        left_layout.addWidget(self._list_widget)
        
        # 删除按钮
        self._delete_btn = QPushButton("🗑️ 删除选中笔记")
        self._delete_btn.clicked.connect(self._on_delete_note)
        self._delete_btn.setEnabled(False)
        self._delete_btn.setStyleSheet("""
            QPushButton {
                background: #f44336;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background: #d32f2f;
            }
            QPushButton:disabled {
                background: #ccc;
            }
        """)
        left_layout.addWidget(self._delete_btn)
        
        self._splitter.addWidget(left_panel)
        
        # 右侧编辑器
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        # 笔记标题输入
        title_row = QHBoxLayout()
        title_row.addWidget(QLabel("笔记标题:"))
        self._title_edit = QLineEdit()
        self._title_edit.setPlaceholderText("输入笔记标题...")
        self._title_edit.textChanged.connect(self._on_title_changed)
        title_row.addWidget(self._title_edit)
        
        self._save_btn = QPushButton("💾 保存")
        self._save_btn.clicked.connect(self._on_save_note)
        self._save_btn.setEnabled(False)
        title_row.addWidget(self._save_btn)
        
        right_layout.addLayout(title_row)
        
        # Markdown 编辑器
        self._editor = MarkdownEditor()
        self._editor.content_changed.connect(self._on_content_changed)
        right_layout.addWidget(self._editor)
        
        # 状态栏
        self._status_label = QLabel("选择或创建一个笔记开始编辑")
        self._status_label.setStyleSheet("color: #888; font-size: 12px;")
        right_layout.addWidget(self._status_label)
        
        self._splitter.addWidget(right_panel)
        self._splitter.setSizes([300, 700])
        self._splitter.setStretchFactor(0, 0)
        self._splitter.setStretchFactor(1, 1)
        
        layout.addWidget(self._splitter)
        
        # 初始化编辑器状态
        self._editor.setEnabled(False)
        self._title_edit.setEnabled(False)
    
    def _load_notes(self):
        """加载所有独立笔记"""
        self._list_widget.clear()
        notes = self._db.get_standalone_notes()
        
        for note in notes:
            self._add_note_item(note)
        
        self._update_status(f"共 {len(notes)} 个笔记")
    
    def _add_note_item(self, note: Note):
        """添加笔记到列表"""
        item = QListWidgetItem()
        
        # 提取标题（第一行或前30个字符）
        content = note.content_md or ""
        lines = content.split('\n')
        title = ""
        
        # 尝试从 Markdown 标题提取
        for line in lines:
            line = line.strip()
            if line.startswith('# '):
                title = line[2:].strip()
                break
            elif line.startswith('## '):
                title = line[3:].strip()
                break
        
        if not title:
            # 使用第一行非空内容
            for line in lines:
                line = line.strip()
                if line:
                    title = line[:40] + "..." if len(line) > 40 else line
                    break
        
        if not title:
            title = "无标题笔记"
        
        # 格式化时间
        try:
            dt = datetime.fromisoformat(note.updated_at)
            time_str = dt.strftime("%Y-%m-%d %H:%M")
        except:
            time_str = note.updated_at[:16] if note.updated_at else ""
        
        # 获取内容预览
        preview = content.replace('\n', ' ').strip()
        preview = preview[:60] + "..." if len(preview) > 60 else preview
        
        item.setText(f"{title}\n   {preview}\n   🕐 {time_str}")
        item.setData(Qt.ItemDataRole.UserRole, note.id)
        item.setToolTip(f"更新于: {time_str}")
        
        self._list_widget.addItem(item)
    
    def _on_item_changed(self, current: QListWidgetItem, previous: QListWidgetItem):
        """切换选中的笔记"""
        if current:
            note_id = current.data(Qt.ItemDataRole.UserRole)
            self._load_note(note_id)
            self._delete_btn.setEnabled(True)
            self.note_selected.emit(note_id)
        else:
            self._current_note_id = None
            self._editor.clear()
            self._title_edit.clear()
            self._editor.setEnabled(False)
            self._title_edit.setEnabled(False)
            self._save_btn.setEnabled(False)
            self._delete_btn.setEnabled(False)
            self._update_status("选择或创建一个笔记开始编辑")
    
    def _load_note(self, note_id: int):
        """加载笔记内容"""
        note = self._db.get_note(note_id)
        if not note:
            return
        
        self._current_note_id = note_id
        
        # 启用编辑器
        self._editor.setEnabled(True)
        self._title_edit.setEnabled(True)
        
        # 设置内容
        self._editor.set_content(note.content_md or "")
        
        # 提取标题到标题输入框
        content = note.content_md or ""
        lines = content.split('\n')
        title = ""
        for line in lines:
            line = line.strip()
            if line.startswith('# '):
                title = line[2:].strip()
                break
            elif line.startswith('## '):
                title = line[3:].strip()
                break
        
        self._title_edit.setText(title)
        self._save_btn.setEnabled(False)
        
        try:
            dt = datetime.fromisoformat(note.updated_at)
            time_str = dt.strftime("%Y-%m-%d %H:%M")
        except:
            time_str = note.updated_at[:16] if note.updated_at else ""
        
        self._update_status(f"上次保存: {time_str}")
    
    def _on_new_note(self):
        """创建新笔记"""
        note = Note(task_id=None, content_md="# 新笔记\n\n开始编写内容...")
        note_id = self._db.create_note(note)
        note.id = note_id
        
        self._add_note_item(note)
        
        # 选中新创建的笔记
        for i in range(self._list_widget.count()):
            item = self._list_widget.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == note_id:
                self._list_widget.setCurrentItem(item)
                break
        
        self._update_status("新笔记已创建")
    
    def _on_save_note(self):
        """保存当前笔记"""
        if not self._current_note_id:
            return
        
        content = self._editor.get_content()
        
        # 如果标题输入框有内容，更新笔记的第一行标题
        title = self._title_edit.text().strip()
        if title:
            lines = content.split('\n')
            # 检查第一行是否已经是标题
            if lines and lines[0].startswith('# '):
                lines[0] = f"# {title}"
            else:
                lines.insert(0, f"# {title}")
            content = '\n'.join(lines)
            self._editor.set_content(content)
        
        note = Note(
            id=self._current_note_id,
            task_id=None,
            content_md=content,
        )
        
        self._db.update_note(note)
        self._save_btn.setEnabled(False)
        
        # 刷新列表中的显示
        self._refresh_list_item(self._current_note_id, content)
        
        self._update_status(f"已保存于 {datetime.now().strftime('%H:%M:%S')}")
    
    def _refresh_list_item(self, note_id: int, content: str):
        """刷新列表项的显示"""
        for i in range(self._list_widget.count()):
            item = self._list_widget.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == note_id:
                # 重新获取笔记以获取更新时间
                note = self._db.get_note(note_id)
                if note:
                    # 更新显示
                    lines = content.split('\n')
                    title = ""
                    for line in lines:
                        line = line.strip()
                        if line.startswith('# '):
                            title = line[2:].strip()
                            break
                        elif line.startswith('## '):
                            title = line[3:].strip()
                            break
                    
                    if not title:
                        for line in lines:
                            line = line.strip()
                            if line:
                                title = line[:40] + "..." if len(line) > 40 else line
                                break
                    
                    if not title:
                        title = "无标题笔记"
                    
                    try:
                        dt = datetime.fromisoformat(note.updated_at)
                        time_str = dt.strftime("%Y-%m-%d %H:%M")
                    except:
                        time_str = note.updated_at[:16] if note.updated_at else ""
                    
                    preview = content.replace('\n', ' ').strip()
                    preview = preview[:60] + "..." if len(preview) > 60 else preview
                    
                    item.setText(f"{title}\n   {preview}\n   🕐 {time_str}")
                break
    
    def _on_delete_note(self):
        """删除选中的笔记"""
        item = self._list_widget.currentItem()
        if not item:
            return
        
        reply = QMessageBox.question(
            self, "确认删除", "确定要删除这个笔记吗？此操作不可恢复。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            note_id = item.data(Qt.ItemDataRole.UserRole)
            self._db.delete_note(note_id)
            
            row = self._list_widget.row(item)
            self._list_widget.takeItem(row)
            
            self._current_note_id = None
            self._editor.clear()
            self._title_edit.clear()
            self._editor.setEnabled(False)
            self._title_edit.setEnabled(False)
            self._save_btn.setEnabled(False)
            self._delete_btn.setEnabled(False)
            
            self._update_status("笔记已删除")
    
    def _on_search(self, text: str):
        """搜索笔记"""
        text = text.lower()
        for i in range(self._list_widget.count()):
            item = self._list_widget.item(i)
            item_text = item.text().lower()
            item.setHidden(text not in item_text)
    
    def _on_title_changed(self, text: str):
        """标题改变时标记需要保存"""
        self._save_btn.setEnabled(True)
    
    def _on_content_changed(self, content: str):
        """内容改变时标记需要保存"""
        self._save_btn.setEnabled(True)
    
    def _show_context_menu(self, position):
        """显示右键菜单"""
        item = self._list_widget.itemAt(position)
        if not item:
            return
        
        menu = QMenu(self)
        
        edit_action = QAction("编辑", self)
        edit_action.triggered.connect(lambda: self._list_widget.setCurrentItem(item))
        menu.addAction(edit_action)
        
        menu.addSeparator()
        
        delete_action = QAction("删除", self)
        delete_action.triggered.connect(self._on_delete_note)
        menu.addAction(delete_action)
        
        menu.exec(self._list_widget.mapToGlobal(position))
    
    def _update_status(self, message: str):
        """更新状态栏"""
        self._status_label.setText(message)
    
    def refresh(self):
        """刷新笔记列表"""
        self._load_notes()
