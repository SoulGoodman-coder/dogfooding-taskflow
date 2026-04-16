import os
import shutil
from datetime import datetime
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QFileDialog, QMessageBox, QMenu, QAbstractItemView
)
from PyQt6.QtCore import Qt, pyqtSignal, QUrl
from PyQt6.QtGui import QAction, QDesktopServices

from database.db_manager import DatabaseManager
from database.models import Attachment


class AttachmentWidget(QWidget):
    """附件管理组件 - 支持拖拽上传、文件列表展示、双击打开"""
    
    attachment_added = pyqtSignal(int)
    attachment_removed = pyqtSignal(int)
    
    def __init__(self, task_id: int = None, parent=None):
        super().__init__(parent)
        self._task_id = task_id
        self._db = DatabaseManager()
        # 使用项目目录下的 data/attachments 文件夹存储附件
        self._attachments_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "attachments")
        os.makedirs(self._attachments_dir, exist_ok=True)
        self._build_ui()
        if task_id:
            self.load_attachments()
    
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        
        # 顶部工具栏
        toolbar = QHBoxLayout()
        
        self._upload_btn = QPushButton("📎 添加附件")
        self._upload_btn.setToolTip("点击选择文件或拖拽文件到下方区域")
        self._upload_btn.clicked.connect(self._on_upload_clicked)
        toolbar.addWidget(self._upload_btn)
        
        self._count_label = QLabel("0 个附件")
        toolbar.addWidget(self._count_label)
        
        toolbar.addStretch()
        
        self._open_dir_btn = QPushButton("📁 打开目录")
        self._open_dir_btn.clicked.connect(self._open_attachments_dir)
        toolbar.addWidget(self._open_dir_btn)
        
        layout.addLayout(toolbar)
        
        # 拖拽提示标签
        self._drop_label = QLabel("📥 拖拽文件到此处上传")
        self._drop_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._drop_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #aaa;
                border-radius: 8px;
                padding: 20px;
                color: #888;
                background: #f9f9f9;
            }
            QLabel:hover {
                border-color: #2196F3;
                color: #2196F3;
                background: #e3f2fd;
            }
        """)
        self._drop_label.setAcceptDrops(True)
        layout.addWidget(self._drop_label)
        
        # 文件列表
        self._list_widget = QListWidget()
        self._list_widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._list_widget.customContextMenuRequested.connect(self._show_context_menu)
        self._list_widget.itemDoubleClicked.connect(self._on_item_double_clicked)
        self._list_widget.setStyleSheet("""
            QListWidget {
                border: 1px solid #ddd;
                border-radius: 4px;
                background: white;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #eee;
            }
            QListWidget::item:selected {
                background: #e3f2fd;
                color: #1976D2;
            }
            QListWidget::item:hover {
                background: #f5f5f5;
            }
        """)
        layout.addWidget(self._list_widget)
        
        # 设置拖拽
        self.setAcceptDrops(True)
        self._drop_label.setAcceptDrops(True)
        
        self._update_count()
    
    def set_task_id(self, task_id: int):
        """设置关联的任务 ID"""
        self._task_id = task_id
        self._list_widget.clear()
        if task_id:
            self.load_attachments()
    
    def load_attachments(self):
        """加载任务的所有附件"""
        self._list_widget.clear()
        if not self._task_id:
            return
        
        attachments = self._db.get_task_attachments(self._task_id)
        for attachment in attachments:
            self._add_attachment_item(attachment)
        
        self._update_count()
    
    def _add_attachment_item(self, attachment: Attachment):
        """添加附件到列表"""
        item = QListWidgetItem()
        
        # 格式化文件大小
        size_str = self._format_size(attachment.file_size)
        
        # 格式化时间
        try:
            dt = datetime.fromisoformat(attachment.created_at)
            time_str = dt.strftime("%Y-%m-%d %H:%M")
        except:
            time_str = attachment.created_at
        
        # 获取文件图标
        icon = self._get_file_icon(attachment.file_name)
        
        item.setText(f"{icon} {attachment.file_name}\n   📏 {size_str}  |  🕐 {time_str}")
        item.setData(Qt.ItemDataRole.UserRole, attachment.id)
        item.setToolTip(f"文件名: {attachment.file_name}\n大小: {size_str}\n路径: {attachment.file_path}")
        
        self._list_widget.addItem(item)
    
    def _format_size(self, size_bytes: int) -> str:
        """格式化文件大小"""
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        elif size_bytes < 1024 * 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
        else:
            return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"
    
    def _get_file_icon(self, file_name: str) -> str:
        """根据文件扩展名返回图标"""
        ext = os.path.splitext(file_name)[1].lower()
        
        icons = {
            '.txt': '📄',
            '.md': '📝',
            '.doc': '📘', '.docx': '📘',
            '.xls': '📗', '.xlsx': '📗',
            '.ppt': '📙', '.pptx': '📙',
            '.pdf': '📕',
            '.jpg': '🖼️', '.jpeg': '🖼️', '.png': '🖼️', '.gif': '🖼️', '.bmp': '🖼️',
            '.mp4': '🎬', '.avi': '🎬', '.mov': '🎬', '.mkv': '🎬',
            '.mp3': '🎵', '.wav': '🎵', '.flac': '🎵',
            '.zip': '📦', '.rar': '📦', '.7z': '📦', '.tar': '📦', '.gz': '📦',
            '.py': '🐍', '.js': '📜', '.html': '🌐', '.css': '🎨',
            '.exe': '⚙️', '.msi': '⚙️',
        }
        
        return icons.get(ext, '📎')
    
    def _on_upload_clicked(self):
        """点击上传按钮"""
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, "选择附件", "",
            "所有文件 (*.*);;"
            "文档 (*.txt *.md *.doc *.docx *.pdf);;"
            "图片 (*.jpg *.jpeg *.png *.gif *.bmp);;"
            "视频 (*.mp4 *.avi *.mov *.mkv);;"
            "音频 (*.mp3 *.wav *.flac);;"
            "压缩包 (*.zip *.rar *.7z)"
        )
        
        for file_path in file_paths:
            self._add_attachment(file_path)
    
    def _add_attachment(self, source_path: str) -> bool:
        """添加单个附件"""
        if not self._task_id:
            QMessageBox.warning(self, "警告", "请先保存任务后再添加附件")
            return False
        
        if not os.path.exists(source_path):
            return False
        
        try:
            # 生成目标路径
            file_name = os.path.basename(source_path)
            task_dir = os.path.join(self._attachments_dir, f"task_{self._task_id}")
            os.makedirs(task_dir, exist_ok=True)
            
            # 处理重名文件
            target_path = os.path.join(task_dir, file_name)
            base, ext = os.path.splitext(file_name)
            counter = 1
            while os.path.exists(target_path):
                target_path = os.path.join(task_dir, f"{base}_{counter}{ext}")
                counter += 1
            
            # 复制文件
            shutil.copy2(source_path, target_path)
            
            # 保存到数据库
            attachment = Attachment(
                task_id=self._task_id,
                file_name=os.path.basename(target_path),
                file_path=target_path,
                file_size=os.path.getsize(target_path),
            )
            attachment_id = self._db.create_attachment(attachment)
            
            # 刷新列表
            attachment.id = attachment_id
            self._add_attachment_item(attachment)
            self._update_count()
            
            self.attachment_added.emit(attachment_id)
            return True
            
        except Exception as e:
            QMessageBox.critical(self, "错误", f"添加附件失败: {str(e)}")
            return False
    
    def _remove_attachment(self, attachment_id: int):
        """删除附件"""
        reply = QMessageBox.question(
            self, "确认删除", "确定要删除这个附件吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self._db.delete_attachment(attachment_id)
                
                # 从列表中移除
                for i in range(self._list_widget.count()):
                    item = self._list_widget.item(i)
                    if item.data(Qt.ItemDataRole.UserRole) == attachment_id:
                        self._list_widget.takeItem(i)
                        break
                
                self._update_count()
                self.attachment_removed.emit(attachment_id)
                
            except Exception as e:
                QMessageBox.critical(self, "错误", f"删除附件失败: {str(e)}")
    
    def _on_item_double_clicked(self, item: QListWidgetItem):
        """双击打开文件"""
        attachment_id = item.data(Qt.ItemDataRole.UserRole)
        attachment = self._db.get_attachment(attachment_id)
        
        if attachment and os.path.exists(attachment.file_path):
            # 使用系统默认程序打开
            QDesktopServices.openUrl(QUrl.fromLocalFile(attachment.file_path))
        else:
            QMessageBox.warning(self, "警告", "文件不存在或已被删除")
    
    def _show_context_menu(self, position):
        """显示右键菜单"""
        item = self._list_widget.itemAt(position)
        if not item:
            return
        
        menu = QMenu(self)
        
        open_action = QAction("打开", self)
        open_action.triggered.connect(lambda: self._on_item_double_clicked(item))
        menu.addAction(open_action)
        
        open_folder_action = QAction("打开所在文件夹", self)
        open_folder_action.triggered.connect(lambda: self._open_containing_folder(item))
        menu.addAction(open_folder_action)
        
        menu.addSeparator()
        
        delete_action = QAction("删除", self)
        delete_action.triggered.connect(lambda: self._remove_attachment(item.data(Qt.ItemDataRole.UserRole)))
        menu.addAction(delete_action)
        
        menu.exec(self._list_widget.mapToGlobal(position))
    
    def _open_containing_folder(self, item: QListWidgetItem):
        """打开文件所在文件夹"""
        attachment_id = item.data(Qt.ItemDataRole.UserRole)
        attachment = self._db.get_attachment(attachment_id)
        
        if attachment and os.path.exists(attachment.file_path):
            folder_path = os.path.dirname(attachment.file_path)
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder_path))
    
    def _open_attachments_dir(self):
        """打开附件根目录"""
        QDesktopServices.openUrl(QUrl.fromLocalFile(self._attachments_dir))
    
    def _update_count(self):
        """更新附件数量显示"""
        count = self._list_widget.count()
        self._count_label.setText(f"{count} 个附件")
    
    # ===== 拖拽支持 =====
    
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._drop_label.setStyleSheet("""
                QLabel {
                    border: 2px dashed #2196F3;
                    border-radius: 8px;
                    padding: 20px;
                    color: #2196F3;
                    background: #e3f2fd;
                }
            """)
    
    def dragLeaveEvent(self, event):
        self._drop_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #aaa;
                border-radius: 8px;
                padding: 20px;
                color: #888;
                background: #f9f9f9;
            }
            QLabel:hover {
                border-color: #2196F3;
                color: #2196F3;
                background: #e3f2fd;
            }
        """)
    
    def dropEvent(self, event):
        self._drop_label.setStyleSheet("""
            QLabel {
                border: 2px dashed #aaa;
                border-radius: 8px;
                padding: 20px;
                color: #888;
                background: #f9f9f9;
            }
            QLabel:hover {
                border-color: #2196F3;
                color: #2196F3;
                background: #e3f2fd;
            }
        """)
        
        if not self._task_id:
            QMessageBox.warning(self, "警告", "请先保存任务后再添加附件")
            return
        
        urls = event.mimeData().urls()
        success_count = 0
        
        for url in urls:
            file_path = url.toLocalFile()
            if os.path.isfile(file_path):
                if self._add_attachment(file_path):
                    success_count += 1
        
        if success_count > 0:
            QMessageBox.information(self, "成功", f"成功添加 {success_count} 个附件")
