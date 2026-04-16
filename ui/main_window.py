from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QStackedWidget, QStatusBar, QSystemTrayIcon, QMenu, QApplication,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QAction, QCloseEvent

from database.db_manager import DatabaseManager
from widgets.sidebar import Sidebar
from widgets.notification_center import NotificationCenter
from ui.search_bar import SearchBar
from ui.dashboard_view import DashboardView
from ui.project_view import ProjectView
from ui.calendar_view import CalendarView
from ui.kanban_view import KanbanView
from ui.rules_view import RulesView
from utils.theme import toggle_theme, get_current_theme, load_theme
from utils.constants import APP_NAME
from engine import RuleEngine, ReminderEngine, CronScheduler
from engine.rule_engine import TriggerType


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.db = DatabaseManager()
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1100, 700)
        self.resize(1280, 800)

        self.rule_engine = RuleEngine()
        self.reminder_engine = ReminderEngine()
        self.cron_scheduler = CronScheduler()

        self._build_ui()
        self._build_tray()
        self._connect_signals()
        self._update_status_bar()
        self._setup_engines()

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
        header.addStretch()

        self.notification_center = NotificationCenter()
        header.addWidget(self.notification_center)
        right.addLayout(header)

        self.stack = QStackedWidget()
        self.dashboard_view = DashboardView()
        self.project_view = ProjectView()
        self.calendar_view = CalendarView()
        self.kanban_view = KanbanView()
        self.rules_view = RulesView()

        self.stack.addWidget(self.dashboard_view)  # 0
        self.stack.addWidget(self.project_view)     # 1
        self.stack.addWidget(self.calendar_view)    # 2
        self.stack.addWidget(self.kanban_view)      # 3
        self.stack.addWidget(self.rules_view)       # 4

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

        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self._quit_app)
        tray_menu.addAction(quit_action)

        self.tray.setContextMenu(tray_menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _connect_signals(self):
        self.sidebar.page_changed.connect(self._on_page_changed)
        self.sidebar.theme_toggled.connect(self._on_theme_toggle)
        self.search_bar.search_triggered.connect(self._on_search)
        self.project_view.open_kanban.connect(self._open_kanban_for_project)
        self.dashboard_view.open_kanban.connect(self._open_kanban_for_project)

    def _setup_engines(self):
        self.reminder_engine.system_notification.connect(
            lambda title, msg: self.reminder_engine.send_system_notification(title, msg, self.tray)
        )
        self.reminder_engine.notification_updated.connect(
            self.notification_center.refresh
        )

    def _on_page_changed(self, index: int):
        self.stack.setCurrentIndex(index)
        if index == 0:
            self.dashboard_view.refresh()
        elif index == 1:
            self.project_view.refresh()
        elif index == 2:
            self.calendar_view.refresh()
        elif index == 4:
            self.rules_view.refresh()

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
        self.db.close()
        QApplication.instance().quit()
