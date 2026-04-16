from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QFrame, QScrollArea, QMenu,
    QMessageBox, QCheckBox, QSpinBox, QDialog, QDialogButtonBox,
    QListView, QStyle
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QAction, QIcon, QPalette, QColor

from database.db_manager import DatabaseManager
from database.models import Notification


class NotificationCenter(QWidget):
    notification_clicked = pyqtSignal(int)
    notification_count_changed = pyqtSignal(int)

    def __init__(self, notification_manager, parent=None):
        super().__init__(parent)
        self.notification_manager = notification_manager
        self.db = DatabaseManager()
        self._build_ui()
        self._load_notifications()
        self.notification_manager.notification_created.connect(self._on_notification_created)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._header = QFrame()
        self._header.setStyleSheet("background-color: #2d2d30; border-bottom: 1px solid #3e3e42;")
        header_layout = QHBoxLayout(self._header)
        header_layout.setContentsMargins(16, 12, 16, 12)

        title = QLabel("通知中心")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #ffffff;")
        header_layout.addWidget(title)

        header_layout.addStretch()

        settings_btn = QPushButton("设置")
        settings_btn.setFixedSize(50, 28)
        settings_btn.clicked.connect(self._open_settings)
        header_layout.addWidget(settings_btn)

        clear_btn = QPushButton("清空")
        clear_btn.setFixedSize(50, 28)
        clear_btn.clicked.connect(self._clear_notifications)
        header_layout.addWidget(clear_btn)

        layout.addWidget(self._header)

        self._notification_list = QListWidget()
        self._notification_list.setStyleSheet("""
            QListWidget {
                background-color: #1e1e1e;
                border: none;
            }
            QListWidget::item {
                padding: 12px;
                border-bottom: 1px solid #2d2d30;
            }
            QListWidget::item:selected {
                background-color: #094771;
            }
        """)
        self._notification_list.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self._notification_list)

    def _load_notifications(self):
        self._notification_list.clear()
        notifications = self.notification_manager.get_unread_notifications()

        for notif in notifications:
            self._add_notification_item(notif)

        self.notification_count_changed.emit(len(notifications))

    def _add_notification_item(self, notif: Notification):
        item = QListWidgetItem()
        widget = NotificationItem(notif)
        item.setSizeHint(QSize(280, widget.sizeHint().height()))
        item.setData(Qt.ItemDataRole.UserRole, notif.id)
        self._notification_list.addItem(item)
        self._notification_list.setItemWidget(item, widget)

    def _on_item_clicked(self, item):
        notif_id = item.data(Qt.ItemDataRole.UserRole)
        if notif_id:
            self.notification_manager.mark_as_read(notif_id)
            self.notification_clicked.emit(notif_id)
            self._load_notifications()

    def _on_notification_created(self, notification_id: int):
        self._load_notifications()

    def _clear_notifications(self):
        reply = QMessageBox.question(
            self, "确认清空", "确定要清空所有通知吗?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.notification_manager.clear_all()
            self._load_notifications()

    def _open_settings(self):
        dialog = ReminderSettingsDialog(self.notification_manager, self)
        dialog.exec()

    def refresh(self):
        self._load_notifications()


class NotificationItem(QFrame):
    def __init__(self, notification: Notification, parent=None):
        super().__init__(parent)
        self._notification = notification
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("""
            QFrame {
                background-color: transparent;
            }
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        title_layout = QHBoxLayout()
        title_layout.setSpacing(8)

        icon_label = QLabel()
        if self._notification.notification_type == "warning":
            icon_label.setText("⚠")
            icon_label.setStyleSheet("color: #ff9800; font-size: 16px;")
        elif self._notification.notification_type == "error":
            icon_label.setText("✕")
            icon_label.setStyleSheet("color: #f44336; font-size: 16px;")
        else:
            icon_label.setText("ℹ")
            icon_label.setStyleSheet("color: #2196f3; font-size: 16px;")

        title_label = QLabel(self._notification.title)
        title_label.setStyleSheet("font-weight: bold; color: #ffffff; font-size: 14px;")
        title_layout.addWidget(icon_label)
        title_layout.addWidget(title_label)
        title_layout.addStretch()

        if not self._notification.is_read:
            unread_dot = QLabel("●")
            unread_dot.setStyleSheet("color: #2196f3; font-size: 12px;")
            title_layout.addWidget(unread_dot)

        layout.addLayout(title_layout)

        message_label = QLabel(self._notification.message)
        message_label.setStyleSheet("color: #cccccc; font-size: 12px;")
        message_label.setWordWrap(True)
        layout.addWidget(message_label)

        time_label = QLabel(self._format_time(self._notification.created_at))
        time_label.setStyleSheet("color: #888888; font-size: 11px;")
        layout.addWidget(time_label)

    def _format_time(self, created_at: str) -> str:
        from datetime import datetime
        try:
            dt = datetime.fromisoformat(created_at)
            now = datetime.now()
            diff = (now - dt).total_seconds()

            if diff < 60:
                return "刚刚"
            elif diff < 3600:
                return f"{int(diff / 60)} 分钟前"
            elif diff < 86400:
                return f"{int(diff / 3600)} 小时前"
            else:
                return dt.strftime("%Y-%m-%d %H:%M")
        except:
            return ""


class NotificationButton(QPushButton):
    def __init__(self, notification_manager, parent=None):
        super().__init__(parent)
        self.notification_manager = notification_manager
        self._build_ui()
        self.notification_manager.notification_count_changed.connect(self._update_badge)

    def _build_ui(self):
        self.setFixedSize(40, 40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._update_icon()

        self.clicked.connect(self._show_popup)

    def _update_icon(self):
        self.setText("🔔")
        self.setStyleSheet("""
            QPushButton {
                border: none;
                font-size: 20px;
                background-color: transparent;
            }
            QPushButton:hover {
                background-color: #3e3e42;
                border-radius: 20px;
            }
        """)

    def _update_badge(self, count: int):
        self._badge_count = count
        self.repaint()

        if count > 0:
            self.setToolTip(f"有 {count} 条未读通知")
        else:
            self.setToolTip("通知中心")

    def _show_popup(self):
        from PyQt6.QtWidgets import QWidget, QApplication
        from PyQt6.QtCore import QPoint, QTimer

        self._popup = NotificationPopup(self.notification_manager, self)
        pos = self.mapToGlobal(QPoint(0, self.height()))
        self._popup.move(pos)
        self._popup.show()

        def check_click_outside(event):
            if event.type() == event.Type.MouseButtonPress:
                if not self._popup.geometry().contains(event.globalPosition().toPoint()):
                    self._popup.close()
                    QApplication.instance().removeEventFilter(self)

        QApplication.instance().installEventFilter(self)
        self._popup.closed.connect(lambda: QApplication.instance().removeEventFilter(self))

    def eventFilter(self, obj, event):
        return False


class NotificationPopup(QFrame):
    closed = pyqtSignal()

    def __init__(self, notification_manager, parent=None):
        super().__init__(parent)
        self.notification_manager = notification_manager
        self.setWindowFlags(Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setFixedSize(320, 450)
        self.setStyleSheet("""
            QFrame {
                background-color: #2d2d30;
                border: 1px solid #3e3e42;
                border-radius: 8px;
            }
        """)
        self._build_ui()
        self._load_notifications()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setStyleSheet("background-color: #252526; border-bottom: 1px solid #3e3e42;")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(16, 12, 16, 12)

        title = QLabel("通知中心")
        title.setStyleSheet("font-weight: bold; color: #ffffff;")
        header_layout.addWidget(title)

        header_layout.addStretch()

        mark_read_btn = QPushButton("全部已读")
        mark_read_btn.setFixedSize(70, 24)
        mark_read_btn.setStyleSheet("""
            QPushButton {
                background-color: #0e639c;
                color: white;
                border: none;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #1177bb;
            }
        """)
        mark_read_btn.clicked.connect(self._mark_all_read)
        header_layout.addWidget(mark_read_btn)

        layout.addWidget(header)

        self._list = QListWidget()
        self._list.setStyleSheet("""
            QListWidget {
                background-color: transparent;
                border: none;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #3e3e42;
            }
        """)
        layout.addWidget(self._list)

    def _load_notifications(self):
        self._list.clear()
        notifications = self.notification_manager.get_all_notifications(20)

        for notif in notifications:
            item = QListWidgetItem()
            widget = NotificationItem(notif)
            item.setSizeHint(QSize(300, widget.sizeHint().height()))
            item.setData(Qt.ItemDataRole.UserRole, notif.id)
            self._list.addItem(item)
            self._list.setItemWidget(item, widget)

    def _mark_all_read(self):
        self.notification_manager.mark_all_as_read()
        self._load_notifications()

    def closeEvent(self, event):
        self.closed.emit()
        super().closeEvent(event)


class ReminderSettingsDialog(QDialog):
    def __init__(self, notification_manager, parent=None):
        super().__init__(parent)
        self.notification_manager = notification_manager
        self.db = DatabaseManager()
        self.setWindowTitle("提醒设置")
        self.setMinimumSize(400, 300)
        self._build_ui()
        self._load_settings()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        group = QGroupBox("截止日期提醒")
        form = QFormLayout()

        self._reminder_checkboxes = {}
        reminder_options = [
            ("1", "提前 1 天"),
            ("3", "提前 3 天"),
            ("7", "提前 7 天"),
            ("0", "当天"),
        ]

        for key, label in reminder_options:
            cb = QCheckBox(label)
            self._reminder_checkboxes[key] = cb
            form.addRow("", cb)

        form.addRow("", QLabel("提醒将显示在系统托盘通知中"))
        group.setLayout(form)
        layout.addWidget(group)

        layout.addStretch()

        btn_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        btn_box.accepted.connect(self._save_settings)
        btn_box.rejected.connect(self.reject)
        layout.addWidget(btn_box)

    def _load_settings(self):
        setting = self.db.get_setting("reminder_days", "1,3,0")
        days = [d.strip() for d in setting.split(",") if d.strip()]

        for key in self._reminder_checkboxes:
            self._reminder_checkboxes[key].setChecked(key in days)

    def _save_settings(self):
        selected = [key for key, cb in self._reminder_checkboxes.items() if cb.isChecked()]
        self.db.set_setting("reminder_days", ",".join(selected))
        self.accept()


from PyQt6.QtWidgets import QGroupBox
