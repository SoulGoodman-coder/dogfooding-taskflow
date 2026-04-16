from datetime import datetime
from PyQt6.QtWidgets import (
    QWidget, QPushButton, QVBoxLayout, QHBoxLayout, QLabel,
    QScrollArea, QFrame, QWidgetAction, QMenu
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QPainter, QColor, QBrush, QPen, QFont
from PyQt6.QtSvg import QSvgRenderer

from database.db_manager import DatabaseManager
from database.models import Notification, NotificationType


class NotificationBadge(QWidget):
    def __init__(self, count: int = 0):
        super().__init__()
        self.count = count
        self.setFixedSize(20, 20)

    def set_count(self, count: int):
        self.count = count
        self.update()

    def paintEvent(self, event):
        if self.count <= 0:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.setBrush(QBrush(QColor("#F44336")))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(0, 0, 18, 18)

        painter.setPen(QPen(QColor("white")))
        font = QFont()
        font.setBold(True)
        font.setPointSize(8)
        painter.setFont(font)
        text = str(min(self.count, 99))
        painter.drawText(0, 0, 18, 18, Qt.AlignmentFlag.AlignCenter, text)


class NotificationItem(QFrame):
    def __init__(self, notification: Notification):
        super().__init__()
        self.notification = notification
        self.db = DatabaseManager()
        self._build_ui()

    def _build_ui(self):
        self.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)

        if not self.notification.read:
            self.setStyleSheet("background-color: rgba(33, 150, 243, 0.1);")

        title_layout = QHBoxLayout()
        title_label = QLabel(self.notification.title)
        title_font = title_label.font()
        title_font.setBold(not self.notification.read)
        title_label.setFont(title_font)
        title_layout.addWidget(title_label, 1)

        try:
            created_at = datetime.fromisoformat(self.notification.created_at)
            time_label = QLabel(created_at.strftime("%H:%M"))
            time_label.setStyleSheet("color: #888; font-size: 11px;")
            title_layout.addWidget(time_label)
        except:
            pass

        layout.addLayout(title_layout)

        msg_label = QLabel(self.notification.message)
        msg_label.setWordWrap(True)
        msg_label.setStyleSheet("color: #666;")
        layout.addWidget(msg_label)

    def mousePressEvent(self, event):
        if not self.notification.read:
            self.db.mark_notification_read(self.notification.id)


class BellIcon(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(24, 24)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(QColor("#666"))
        pen.setWidth(1)
        painter.setPen(pen)
        painter.setBrush(QBrush(QColor("#666")))

        painter.drawEllipse(10, 2, 4, 2)
        painter.drawRect(8, 4, 8, 2)
        painter.drawRect(6, 6, 12, 8)
        painter.drawRect(4, 14, 16, 2)
        painter.drawRect(3, 16, 18, 2)
        painter.drawRect(9, 18, 6, 2)


class NotificationCenter(QWidget):
    count_changed = None

    def __init__(self):
        super().__init__()
        self.db = DatabaseManager()
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.bell_button = QPushButton()
        self.bell_button.setFixedSize(40, 40)
        self.bell_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bell_button.setStyleSheet("""
            QPushButton {
                border: none;
                border-radius: 20px;
                background: transparent;
            }
            QPushButton:hover {
                background: rgba(0, 0, 0, 0.05);
            }
        """)

        bell_layout = QHBoxLayout(self.bell_button)
        bell_layout.setContentsMargins(10, 8, 10, 8)
        bell_layout.addWidget(BellIcon())

        self.badge = NotificationBadge(0)
        self.badge.setParent(self.bell_button)
        self.badge.move(22, 2)

        layout.addWidget(self.bell_button)

        self._setup_menu()
        self.bell_button.clicked.connect(self._show_menu)

    def _setup_menu(self):
        self.menu = QMenu(self)
        self.menu.setFixedWidth(350)

    def _show_menu(self):
        self.menu.clear()
        self.refresh()

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 8, 16, 8)

        title = QLabel("通知")
        title_font = title.font()
        title_font.setBold(True)
        title.setFont(title_font)
        header_layout.addWidget(title, 1)

        read_all_btn = QPushButton("全部已读")
        read_all_btn.setStyleSheet("color: #2196F3; border: none;")
        read_all_btn.clicked.connect(self._mark_all_read)
        header_layout.addWidget(read_all_btn)

        header_action = QWidgetAction(self.menu)
        header_action.setDefaultWidget(header)
        self.menu.addAction(header_action)

        self.menu.addSeparator()

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border: none;")
        scroll.setMinimumHeight(400)

        container = QWidget()
        scroll_layout = QVBoxLayout(container)
        scroll_layout.setContentsMargins(0, 0, 0, 0)
        scroll_layout.setSpacing(2)

        notifications = self.db.get_all_notifications(limit=20)

        if not notifications:
            empty_label = QLabel("暂无通知")
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_label.setStyleSheet("color: #888; padding: 40px;")
            scroll_layout.addWidget(empty_label)
        else:
            for n in notifications:
                scroll_layout.addWidget(NotificationItem(n))

        scroll_layout.addStretch()
        scroll.setWidget(container)

        scroll_action = QWidgetAction(self.menu)
        scroll_action.setDefaultWidget(scroll)
        self.menu.addAction(scroll_action)

        pos = self.bell_button.mapToGlobal(self.bell_button.rect().bottomRight())
        pos.setX(pos.x() - 350)
        self.menu.popup(pos)

    def _mark_all_read(self):
        self.db.mark_all_notifications_read()
        self.refresh()
        self.menu.close()

    def refresh(self):
        count = self.db.get_unread_notifications_count()
        self.badge.set_count(count)
