import os
import shutil
from datetime import datetime
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QFileDialog, QAbstractItemView, QFrame,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QDragEnterEvent, QDropEvent

from database.db_manager import DatabaseManager
from database.models import Attachment


class AttachmentWidget(QWidget):
    attachment_changed = pyqtSignal()

    def __init__(self, task_id: int | None = None, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self._task_id = task_id
        self._attachments: list[Attachment] = []
        self.setAcceptDrops(True)
        self._build_ui()
        if task_id:
            self.load_attachments(task_id)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.addWidget(QLabel("附件列表"))

        self._upload_btn = QPushButton("上传文件")
        self._upload_btn.setMinimumHeight(32)
        self._upload_btn.clicked.connect(self._on_upload)
        header.addWidget(self._upload_btn)

        header.addStretch()
        layout.addLayout(header)

        self._drop_hint = QLabel("拖拽文件到此处上传\n或点击上方「上传文件」按钮")
        self._drop_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._drop_hint.setStyleSheet("""
            QLabel {
                border: 2px dashed #45475a;
                border-radius: 8px;
                padding: 40px;
                color: #6c7086;
                font-size: 14px;
            }
        """)
        layout.addWidget(self._drop_hint)

        self._table = QTableWidget()
        self._table.setColumnCount(4)
        self._table.setHorizontalHeaderLabels(["文件名", "大小", "上传时间", "操作"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.doubleClicked.connect(self._on_double_click)
        self._table.hide()
        layout.addWidget(self._table)

        if not self._task_id:
            self._drop_hint.setText("请先保存任务后再上传附件")
            self._upload_btn.setEnabled(False)

    def load_attachments(self, task_id: int):
        self._task_id = task_id
        self._attachments = self.db.get_attachments_by_task(task_id)
        self._upload_btn.setEnabled(True)
        self._drop_hint.setText("拖拽文件到此处上传\n或点击上方「上传文件」按钮")
        self._refresh_table()

    def _refresh_table(self):
        if not self._attachments:
            self._drop_hint.show()
            self._table.hide()
            return

        self._drop_hint.hide()
        self._table.show()
        self._table.setRowCount(len(self._attachments))

        for row, att in enumerate(self._attachments):
            name_item = QTableWidgetItem(att.file_name)
            name_item.setData(Qt.ItemDataRole.UserRole, att.id)
            self._table.setItem(row, 0, name_item)

            size_str = self._format_size(att.file_size)
            self._table.setItem(row, 1, QTableWidgetItem(size_str))

            created = datetime.fromisoformat(att.created_at).strftime("%Y-%m-%d %H:%M")
            self._table.setItem(row, 2, QTableWidgetItem(created))

            btn_widget = QWidget()
            btn_layout = QHBoxLayout(btn_widget)
            btn_layout.setContentsMargins(4, 2, 4, 2)
            btn_layout.setSpacing(4)

            open_btn = QPushButton("打开")
            open_btn.setFixedSize(60, 26)
            open_btn.clicked.connect(lambda checked, a=att: self._open_file(a))
            btn_layout.addWidget(open_btn)

            delete_btn = QPushButton("删除")
            delete_btn.setFixedSize(60, 26)
            delete_btn.clicked.connect(lambda checked, aid=att.id: self._delete_attachment(aid))
            btn_layout.addWidget(delete_btn)

            self._table.setCellWidget(row, 3, btn_widget)

    def _format_size(self, size: int) -> str:
        for unit in ["B", "KB", "MB", "GB"]:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"

    def _get_attachments_dir(self) -> str:
        base_dir = os.path.join(os.path.expanduser("~"), ".taskflow", "attachments")
        os.makedirs(base_dir, exist_ok=True)
        return base_dir

    def _save_file(self, source_path: str) -> str | None:
        try:
            attachments_dir = self._get_attachments_dir()
            file_name = os.path.basename(source_path)
            dest_path = os.path.join(attachments_dir, file_name)

            counter = 1
            while os.path.exists(dest_path):
                name, ext = os.path.splitext(file_name)
                dest_path = os.path.join(attachments_dir, f"{name}_{counter}{ext}")
                counter += 1

            shutil.copy2(source_path, dest_path)
            return dest_path
        except Exception as e:
            QMessageBox.critical(self, "错误", f"保存文件失败: {e}")
            return None

    def _upload_file(self, file_path: str):
        if not self._task_id:
            QMessageBox.warning(self, "警告", "请先保存任务后再上传附件")
            return

        dest_path = self._save_file(file_path)
        if not dest_path:
            return

        file_name = os.path.basename(dest_path)
        file_size = os.path.getsize(dest_path)

        attachment = Attachment(
            task_id=self._task_id,
            file_name=file_name,
            file_path=dest_path,
            file_size=file_size,
        )

        self.db.create_attachment(attachment)
        self.load_attachments(self._task_id)
        self.attachment_changed.emit()

    def _on_upload(self):
        file_paths, _ = QFileDialog.getOpenFileNames(self, "选择文件")
        for path in file_paths:
            self._upload_file(path)

    def _open_file(self, attachment: Attachment):
        if not os.path.exists(attachment.file_path):
            QMessageBox.warning(self, "警告", "文件不存在，可能已被移动或删除")
            return

        import subprocess
        import platform
        try:
            if platform.system() == "Windows":
                os.startfile(attachment.file_path)
            elif platform.system() == "Darwin":
                subprocess.run(["open", attachment.file_path])
            else:
                subprocess.run(["xdg-open", attachment.file_path])
        except Exception as e:
            QMessageBox.critical(self, "错误", f"无法打开文件: {e}")

    def _delete_attachment(self, attachment_id: int):
        reply = QMessageBox.question(
            self, "确认删除", "确定要删除此附件吗？", 
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_attachment(attachment_id)
            if self._task_id:
                self.load_attachments(self._task_id)
            self.attachment_changed.emit()

    def _on_double_click(self, index):
        row = index.row()
        if 0 <= row < len(self._attachments):
            self._open_file(self._attachments[row])

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        for url in urls:
            file_path = url.toLocalFile()
            if os.path.isfile(file_path):
                self._upload_file(file_path)
        event.acceptProposedAction()

    def set_task_id(self, task_id: int):
        self._task_id = task_id
        self._upload_btn.setEnabled(True)
        self._drop_hint.setText("拖拽文件到此处上传\n或点击上方「上传文件」按钮")
        self.load_attachments(task_id)
