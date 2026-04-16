from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QStackedWidget, QStatusBar, QSystemTrayIcon, QMenu, QApplication,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QAction, QCloseEvent

from database.db_manager import DatabaseManager
from widgets.sidebar import Sidebar
from widgets.notification_center import NotificationCenterWidget
from ui.search_bar import SearchBar
from ui.dashboard_view import DashboardView
from ui.project_view import ProjectView
from ui.calendar_view import CalendarView
from ui.kanban_view import KanbanView
from ui.rule_dialog import RuleManagerDialog
from utils.theme import toggle_theme, get_current_theme, load_theme
from utils.constants import APP_NAME
from utils.rule_engine import RuleEngine
from utils.notification_service import NotificationService
from utils.recurring_task_service import RecurringTaskService


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db = DatabaseManager()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1100, 700)
        self.resize(1280, 800)

        self._build_ui()
        self._build_tray()
        self._init_services()
        self._connect_signals()
        self._update_status_bar()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.sidebar = Sidebar()
        root_layout.addWidget(self.sidebar)

        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(24, 16, 24, 8)
        self.search_bar = SearchBar()
        header.addStretch()
        header.addWidget(self.search_bar)
        
        # 通知中心铃铛图标
        self.notification_center = NotificationCenterWidget(self.db, self)
        self.notification_center.notification_clicked.connect(self._on_notification_clicked)
        header.addWidget(self.notification_center)
        
        header.addStretch()
        right.addLayout(header)

        self.stack = QStackedWidget()
        self.dashboard_view = DashboardView()
        self.project_view = ProjectView()
        self.calendar_view = CalendarView()
        self.kanban_view = KanbanView()

        self.stack.addWidget(self.dashboard_view)  # 0
        self.stack.addWidget(self.project_view)     # 1
        self.stack.addWidget(self.calendar_view)    # 2
        self.stack.addWidget(self.kanban_view)      # 3

        right.addWidget(self.stack)
        root_layout.addLayout(right, 1)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)

        theme = get_current_theme()
        self.sidebar.set_theme_icon(theme)

    def _build_tray(self):
        self.tray = QSystemTrayIcon(self)
        self.tray.setToolTip(APP_NAME)

        tray_menu = QMenu()
        show_action = QAction("显示窗口", self)
        show_action.triggered.connect(self._show_from_tray)
        tray_menu.addAction(show_action)
        
        tray_menu.addSeparator()
        
        # 规则管理菜单项
        rules_action = QAction("自动化规则", self)
        rules_action.triggered.connect(self._open_rule_manager)
        tray_menu.addAction(rules_action)
        
        tray_menu.addSeparator()

        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self._quit_app)
        tray_menu.addAction(quit_action)

        self.tray.setContextMenu(tray_menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _init_services(self):
        """初始化后台服务"""
        # 规则引擎
        self.rule_engine = RuleEngine(self.db)
        
        # 通知服务
        self.notification_service = NotificationService(self.db, self.tray, self)
        self.notification_service.notification_created.connect(self._on_new_notification)
        
        # 周期性任务服务
        self.recurring_service = RecurringTaskService(self.db, self)
        self.recurring_service.task_generated.connect(self._on_recurring_task_generated)

    def _connect_signals(self):
        self.sidebar.page_changed.connect(self._on_page_changed)
        self.sidebar.theme_toggled.connect(self._on_theme_toggle)
        self.sidebar.rules_clicked.connect(self._open_rule_manager)
        self.search_bar.search_triggered.connect(self._on_search)
        self.project_view.open_kanban.connect(self._open_kanban_for_project)
        self.dashboard_view.open_kanban.connect(self._open_kanban_for_project)

    def _on_page_changed(self, index: int):
        self.stack.setCurrentIndex(index)
        if index == 0:
            self.dashboard_view.refresh()
        elif index == 1:
            self.project_view.refresh()
        elif index == 2:
            self.calendar_view.refresh()

    def _on_theme_toggle(self):
        app = QApplication.instance()
        new_theme = toggle_theme(app)
        self.sidebar.set_theme_icon(new_theme)

    def _on_search(self, keyword: str):
        if keyword:
            self.kanban_view.load_search_results(keyword)
            self.stack.setCurrentIndex(3)
        else:
            current = self.stack.currentIndex()
            if current == 3:
                self.stack.setCurrentIndex(0)
                self.dashboard_view.refresh()

    def _open_kanban_for_project(self, project_id: int):
        self.kanban_view.load_project(project_id)
        self.stack.setCurrentIndex(3)

    def _open_rule_manager(self):
        """打开规则管理器"""
        dialog = RuleManagerDialog(self.db, self)
        dialog.exec()

    def _on_notification_clicked(self, notification_id: int):
        """通知被点击"""
        from database.models import Notification
        notification = None
        for n in self.db.get_all_notifications():
            if n.id == notification_id:
                notification = n
                break
        
        if notification and notification.related_task_id:
            # 跳转到看板视图并高亮任务
            self.kanban_view.highlight_task(notification.related_task_id)
            self.stack.setCurrentIndex(3)

    def _on_new_notification(self, notification_id: int):
        """新通知创建"""
        self.notification_center.refresh()

    def _on_recurring_task_generated(self, task_id: int):
        """周期性任务生成"""
        # 刷新当前视图
        self.refresh_all()
        
        # 显示系统通知
        if self.tray:
            self.tray.showMessage(
                "周期性任务",
                "新的周期性任务已自动生成",
                QSystemTrayIcon.MessageIcon.Information,
                3000
            )

    def _update_status_bar(self):
        counts = self.db.get_task_counts()
        self.status_bar.showMessage(
            f"总任务: {counts['total']}  |  进行中: {counts['in_progress']}  |  "
            f"已完成: {counts['done']}  |  逾期: {counts['overdue']}"
        )

    def refresh_all(self):
        current = self.stack.currentIndex()
        if current == 0:
            self.dashboard_view.refresh()
        elif current == 1:
            self.project_view.refresh()
        elif current == 2:
            self.calendar_view.refresh()
        elif current == 3:
            self.kanban_view.refresh()
        self._update_status_bar()
        self.notification_center.refresh()

    def closeEvent(self, event: QCloseEvent):
        event.ignore()
        self.hide()
        self.tray.showMessage(APP_NAME, "应用已最小化到系统托盘", QSystemTrayIcon.MessageIcon.Information, 2000)

    def _show_from_tray(self):
        self.showNormal()
        self.activateWindow()
        self.refresh_all()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self._show_from_tray()

    def _quit_app(self):
        # 停止服务
        if hasattr(self, 'notification_service'):
            self.notification_service.stop()
        if hasattr(self, 'recurring_service'):
            self.recurring_service.stop()
        
        self.db.close()
        QApplication.instance().quit()
