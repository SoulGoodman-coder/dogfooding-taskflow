"""
通知中心组件
铃铛图标 + 未读数量 badge + 通知列表下拉面板
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QFrame, QGraphicsDropShadowEffect, QApplication, QToolButton, QMenu,
    QListWidget, QListWidgetItem, QAbstractItemView
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize, QTimer
from PyQt6.QtGui import QFont, QIcon, QColor, QPainter, QBrush, QPen

from database.db_manager import DatabaseManager
from database.models import Notification
from utils.notification_service import NotificationCenter


class NotificationBadge(QLabel):
    """未读数量徽章"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(18, 18)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("""
            NotificationBadge {
                background-color: #F44336;
                color: white;
                border-radius: 9px;
                font-size: 10px;
                font-weight: bold;
            }
        """)
        self.hide()
    
    def set_count(self, count: int):
        """设置未读数量"""
        if count > 0:
            self.setText(str(count) if count < 100 else "99+")
            self.show()
        else:
            self.hide()


class NotificationItemWidget(QFrame):
    """通知项组件"""
    
    clicked = pyqtSignal(int)  # 通知ID
    mark_read = pyqtSignal(int)  # 通知ID
    delete = pyqtSignal(int)  # 通知ID
    
    def __init__(self, notification: Notification, parent=None):
        super().__init__(parent)
        self.notification_id = notification.id
        self.is_read = notification.is_read
        self._build_ui(notification)
    
    def _build_ui(self, notification: Notification):
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        
        # 根据是否已读设置样式
        self._update_style()
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)
        
        # 标题行
        header_layout = QHBoxLayout()
        
        # 未读指示点
        self.unread_dot = QLabel("●")
        self.unread_dot.setStyleSheet("color: #2196F3; font-size: 8px;")
        self.unread_dot.setVisible(not notification.is_read)
        header_layout.addWidget(self.unread_dot)
        
        # 标题
        title = QLabel(notification.title)
        title_font = QFont()
        title_font.setBold(not notification.is_read)
        title.setFont(title_font)
        title.setWordWrap(True)
        header_layout.addWidget(title, 1)
        
        # 时间
        time_str = notification.created_at[11:16] if notification.created_at else ""
        time_label = QLabel(time_str)
        time_label.setStyleSheet("color: gray; font-size: 11px;")
        header_layout.addWidget(time_label)
        
        layout.addLayout(header_layout)
        
        # 内容
        content = QLabel(notification.message)
        content.setWordWrap(True)
        content.setStyleSheet("color: #666; font-size: 12px;")
        layout.addWidget(content)
        
        # 操作按钮
        actions_layout = QHBoxLayout()
        actions_layout.addStretch()
        
        if not notification.is_read:
            mark_read_btn = QPushButton("标记已读")
            mark_read_btn.setFlat(True)
            mark_read_btn.setStyleSheet("color: #2196F3; font-size: 11px;")
            mark_read_btn.clicked.connect(lambda: self.mark_read.emit(self.notification_id))
            actions_layout.addWidget(mark_read_btn)
        
        delete_btn = QPushButton("删除")
        delete_btn.setFlat(True)
        delete_btn.setStyleSheet("color: #999; font-size: 11px;")
        delete_btn.clicked.connect(lambda: self.delete.emit(self.notification_id))
        actions_layout.addWidget(delete_btn)
        
        layout.addLayout(actions_layout)
    
    def _update_style(self):
        """更新样式"""
        if self.is_read:
            self.setStyleSheet("""
                NotificationItemWidget {
                    background-color: transparent;
                    border: none;
                    border-bottom: 1px solid #eee;
                }
            """)
        else:
            self.setStyleSheet("""
                NotificationItemWidget {
                    background-color: #E3F2FD;
                    border: none;
                    border-bottom: 1px solid #eee;
                }
                NotificationItemWidget:hover {
                    background-color: #BBDEFB;
                }
            """)
    
    def mark_as_read(self):
        """标记为已读"""
        self.is_read = True
        self.unread_dot.hide()
        self._update_style()
    
    def mousePressEvent(self, event):
        """鼠标点击事件"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.notification_id)
        super().mousePressEvent(event)


class NotificationPanel(QFrame):
    """通知下拉面板"""
    
    notification_clicked = pyqtSignal(int)  # 通知ID
    
    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self.db = db
        self.notification_center = NotificationCenter(db)
        self.setWindowFlags(Qt.WindowType.Popup)
        self.setFixedWidth(380)
        self.setMaximumHeight(500)
        self._build_ui()
        self._load_notifications()
    
    def _build_ui(self):
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setStyleSheet("""
            NotificationPanel {
                background-color: white;
                border: 1px solid #ddd;
                border-radius: 8px;
            }
        """)
        
        # 阴影效果
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20)
        shadow.setColor(QColor(0, 0, 0, 60))
        shadow.setOffset(0, 4)
        self.setGraphicsEffect(shadow)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # 头部
        header = QWidget()
        header.setStyleSheet("background-color: #f5f5f5; border-radius: 8px 8px 0 0;")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 12, 16, 12)
        
        title = QLabel("通知中心")
        title_font = QFont()
        title_font.setBold(True)
        title.setFont(title_font)
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        self.mark_all_btn = QPushButton("全部已读")
        self.mark_all_btn.setFlat(True)
        self.mark_all_btn.setStyleSheet("color: #2196F3;")
        self.mark_all_btn.clicked.connect(self._on_mark_all_read)
        header_layout.addWidget(self.mark_all_btn)
        
        layout.addWidget(header)
        
        # 通知列表
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setStyleSheet("border: none;")
        
        self.list_widget = QWidget()
        self.list_layout = QVBoxLayout(self.list_widget)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(0)
        self.list_layout.addStretch()
        
        self.scroll_area.setWidget(self.list_widget)
        layout.addWidget(self.scroll_area)
        
        # 底部
        footer = QWidget()
        footer.setStyleSheet("border-top: 1px solid #eee;")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(16, 8, 16, 8)
        
        self.clear_btn = QPushButton("清空通知")
        self.clear_btn.setFlat(True)
        self.clear_btn.setStyleSheet("color: #999;")
        self.clear_btn.clicked.connect(self._on_clear_notifications)
        footer_layout.addWidget(self.clear_btn)
        
        footer_layout.addStretch()
        
        settings_btn = QPushButton("提醒设置")
        settings_btn.setFlat(True)
        settings_btn.setStyleSheet("color: #666;")
        settings_btn.clicked.connect(self._on_settings)
        footer_layout.addWidget(settings_btn)
        
        layout.addWidget(footer)
    
    def _load_notifications(self):
        """加载通知列表"""
        # 清除现有通知项（保留stretch）
        while self.list_layout.count() > 1:
            item = self.list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        notifications = self.notification_center.get_all_notifications(limit=20)
        
        if not notifications:
            empty_label = QLabel("暂无通知")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_label.setStyleSheet("color: #999; padding: 40px;")
            self.list_layout.insertWidget(0, empty_label)
        else:
            for notification in notifications:
                item_widget = NotificationItemWidget(notification)
                item_widget.clicked.connect(self._on_notification_clicked)
                item_widget.mark_read.connect(self._on_mark_read)
                item_widget.delete.connect(self._on_delete_notification)
                self.list_layout.insertWidget(self.list_layout.count() - 1, item_widget)
    
    def _on_notification_clicked(self, notification_id: int):
        """通知被点击"""
        self.notification_clicked.emit(notification_id)
        self.close()
    
    def _on_mark_read(self, notification_id: int):
        """标记单个通知已读"""
        self.notification_center.mark_as_read(notification_id)
        self._load_notifications()
    
    def _on_mark_all_read(self):
        """标记所有通知已读"""
        self.notification_center.mark_all_as_read()
        self._load_notifications()
    
    def _on_delete_notification(self, notification_id: int):
        """删除通知"""
        self.notification_center.delete_notification(notification_id)
        self._load_notifications()
    
    def _on_clear_notifications(self):
        """清空所有通知"""
        self.notification_center.clear_old_notifications(days=0)
        self._load_notifications()
    
    def _on_settings(self):
        """打开设置"""
        self.close()
        # 触发设置对话框的信号


class NotificationBellButton(QToolButton):
    """通知铃铛按钮"""
    
    notification_clicked = pyqtSignal(int)  # 通知ID
    
    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self.db = db
        self.notification_center = NotificationCenter(db)
        self.panel = None
        
        self.setFixedSize(40, 40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("""
            NotificationBellButton {
                background-color: transparent;
                border: none;
                border-radius: 20px;
            }
            NotificationBellButton:hover {
                background-color: rgba(0, 0, 0, 0.1);
            }
        """)
        
        # 设置铃铛图标
        self.setText("🔔")
        font = QFont()
        font.setPointSize(16)
        self.setFont(font)
        
        # 创建徽章
        self.badge = NotificationBadge(self)
        self.badge.move(24, 4)
        
        # 更新未读数量
        self._update_badge()
        
        # 定时刷新
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self._update_badge)
        self.refresh_timer.start(30000)  # 每30秒刷新一次
        
        self.clicked.connect(self._on_clicked)
    
    def _update_badge(self):
        """更新徽章数量"""
        count = self.notification_center.get_unread_count()
        self.badge.set_count(count)
    
    def _on_clicked(self):
        """点击铃铛按钮"""
        if self.panel and self.panel.isVisible():
            self.panel.close()
            return
        
        # 创建面板
        self.panel = NotificationPanel(self.db, self)
        self.panel.notification_clicked.connect(self.notification_clicked)
        
        # 计算位置
        global_pos = self.mapToGlobal(self.rect().bottomRight())
        panel_x = global_pos.x() - self.panel.width() + 10
        panel_y = global_pos.y() + 8
        
        self.panel.move(panel_x, panel_y)
        self.panel.show()
        
        # 刷新徽章
        self._update_badge()
    
    def refresh(self):
        """刷新通知状态"""
        self._update_badge()


class NotificationCenterWidget(QWidget):
    """通知中心完整组件（用于集成到主窗口）"""
    
    notification_clicked = pyqtSignal(int)  # 通知ID
    
    def __init__(self, db: DatabaseManager, parent=None):
        super().__init__(parent)
        self.db = db
        self._build_ui()
    
    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        
        self.bell_button = NotificationBellButton(self.db, self)
        self.bell_button.notification_clicked.connect(self.notification_clicked)
        layout.addWidget(self.bell_button)
    
    def refresh(self):
        """刷新通知状态"""
        self.bell_button.refresh()
