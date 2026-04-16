import os
import shutil
from datetime import datetime

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFileDialog, QListWidget, QListWidgetItem, QAbstractItemView,
    QMenu, QMessageBox, QFrame,
)
from PyQt6.QtCore import Qt, pyqtSignal, QMimeData
from PyQt6.QtGui import QCursor, QDesktopServices
from PyQt6.QtCore import QUrl

from database.db_manager import DatabaseManager
from database.models import Attachment


class AttachmentManager(QWidget):
    attachment_added = pyqtSignal()

    def __init__(self, task_id: int, parent=None):
        super().__init__(parent)
        self.task_id = task_id
        self.db = DatabaseManager()
        self._build_ui()
        self._load_attachments()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        header = QHBoxLayout()
        header.addWidget(QLabel("拖拽文件到此处或点击上传"))
        header.addStretch()
        upload_btn = QPushButton("📎 上传附件")
        upload_btn.setObjectName("primaryBtn")
        upload_btn.clicked.connect(self._on_upload)
        upload_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        header.addWidget(upload_btn)
        layout.addLayout(header)

        drop_area = QFrame()
        drop_area.setObjectName("dropArea")
        drop_area.setStyleSheet("""
            QFrame#dropArea {
                border: 2px dashed #45475a;
                border-radius: 8px;
                background: #1e1e2e;
                min-height: 80px;
            }
            QFrame#dropArea:hover {
                border-color: #89b4fa;
                background: #313244;
            }
        """)
        drop_area.setAcceptDrops(True)
        drop_area.dragEnterEvent = self._drag_enter_event
        drop_area.dropEvent = self._drop_event
        drop_area.mousePressEvent = lambda e: self._on_upload()

        drop_layout = QVBoxLayout(drop_area)
        drop_icon = QLabel("📁")
        drop_icon.setStyleSheet("font-size: 32px;")
        drop_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        drop_layout.addWidget(drop_icon)
        drop_text = QLabel("点击或拖拽文件到此处上传")
        drop_text.setStyleSheet("color: #a6adc8;")
        drop_text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        drop_layout.addWidget(drop_text)
        layout.addWidget(drop_area)

        self._list = QListWidget()
        self._list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._list.customContextMenuRequested.connect(self._show_context_menu)
        self._list.itemDoubleClicked.connect(self._on_item_double_clicked)
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._list.setStyleSheet("""
            QListWidget {
                border: 1px solid #45475a;
                border-radius: 8px;
                background: #1e1e2e;
            }
            QListWidget::item {
                padding: 8px 12px;
                border-bottom: 1px solid #313244;
            }
            QListWidget::item:hover {
                background: #313244;
            }
            QListWidget::item:selected {
                background: #45475a;
            }
        """)
        layout.addWidget(self._list)

    def _drag_enter_event(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def _drop_event(self, event):
        for url in event.mimeData().urls():
            if url.isLocalFile():
                self._process_file(url.toLocalFile())

    def _on_upload(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择文件", "", "所有文件 (*.*)"
        )
        for f in files:
            self._process_file(f)

    def _process_file(self, file_path: str):
        if not os.path.exists(file_path):
            return

        file_name = os.path.basename(file_path)
        file_size = os.path.getsize(file_path)

        app_data_dir = os.path.join(os.path.expanduser("~"), ".taskflow", "attachments")
        os.makedirs(app_data_dir, exist_ok=True)

        base_name, ext = os.path.splitext(file_name)
        counter = 1
        target_name = file_name
        while os.path.exists(os.path.join(app_data_dir, target_name)):
            target_name = f"{base_name}_{counter}{ext}"
            counter += 1

        target_path = os.path.join(app_data_dir, target_name)
        shutil.copy2(file_path, target_path)

        attachment = Attachment(
            task_id=self.task_id,
            file_name=target_name,
            file_path=target_path,
            file_size=file_size,
        )
        self.db.create_attachment(attachment)
        self._load_attachments()
        self.attachment_added.emit()

    def _format_size(self, size: int) -> str:
        for unit in ["B", "KB", "MB", "GB"]:
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"

    def _load_attachments(self):
        self._list.clear()
        attachments = self.db.get_attachments_by_task(self.task_id)

        for att in attachments:
            created = datetime.fromisoformat(att.created_at).strftime("%Y-%m-%d %H:%M")
            size_str = self._format_size(att.file_size)

            item_widget = QWidget()
            item_layout = QHBoxLayout(item_widget)
            item_layout.setContentsMargins(4, 4, 4, 4)

            icon_label = QLabel("📄")
            icon_label.setStyleSheet("font-size: 20px;")
            item_layout.addWidget(icon_label)

            info_layout = QVBoxLayout()
            name_label = QLabel(att.file_name)
            name_label.setStyleSheet("font-weight: bold;")
            info_layout.addWidget(name_label)

            meta_label = QLabel(f"{size_str} • 上传于 {created}")
            meta_label.setStyleSheet("color: #a6adc8; font-size: 12px;")
            info_layout.addWidget(meta_label)

            item_layout.addLayout(info_layout, 1)
            item_layout.addStretch()

            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, att)
            item.setSizeHint(item_widget.sizeHint())
            self._list.addItem(item)
            self._list.setItemWidget(item, item_widget)

    def _show_context_menu(self, position):
        item = self._list.itemAt(position)
        if not item:
            return

        attachment = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)

        open_action = menu.addAction("📂 打开文件")
        open_folder_action = menu.addAction("📁 打开所在文件夹")
        menu.addSeparator()
        delete_action = menu.addAction("🗑️ 删除")

        action = menu.exec(QCursor.pos())

        if action == open_action:
            self._open_file(attachment)
        elif action == open_folder_action:
            self._open_folder(attachment)
        elif action == delete_action:
            self._delete_attachment(attachment)

    def _on_item_double_clicked(self, item):
        attachment = item.data(Qt.ItemDataRole.UserRole)
        self._open_file(attachment)

    def _open_file(self, attachment: Attachment):
        if os.path.exists(attachment.file_path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(attachment.file_path))

    def _open_folder(self, attachment: Attachment):
        if os.path.exists(attachment.file_path):
            folder = os.path.dirname(attachment.file_path)
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def _delete_attachment(self, attachment: Attachment):
        reply = QMessageBox.question(
            self, "确认删除", f"确定要删除附件「{attachment.file_name}」吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            if os.path.exists(attachment.file_path):
                os.remove(attachment.file_path)
            self.db.delete_attachment(attachment.id)
            self._load_attachments()
