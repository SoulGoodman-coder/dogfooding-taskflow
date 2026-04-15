from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QProgressBar, QSizePolicy,
)
from PyQt6.QtCore import pyqtSignal, Qt, QPointF
from PyQt6.QtGui import QPainter, QPen, QColor, QBrush

from database.db_manager import DatabaseManager
from utils.constants import TaskPriority
from widgets.stat_card import StatCard


class DashboardView(QWidget):
    open_kanban = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self._build_ui()
        self.refresh()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        self._layout = QVBoxLayout(container)
        self._layout.setContentsMargins(32, 16, 32, 32)
        self._layout.setSpacing(24)

        title = QLabel("仪表盘")
        title.setObjectName("titleLabel")
        self._layout.addWidget(title)

        # stat cards row
        stats_row = QHBoxLayout()
        stats_row.setSpacing(16)
        self._card_total = StatCard("总任务数", "0", "#cba6f7")
        self._card_progress = StatCard("进行中", "0", "#89b4fa")
        self._card_done = StatCard("已完成", "0", "#a6e3a1")
        self._card_overdue = StatCard("逾期", "0", "#f38ba8")
        self._card_focus = StatCard("今日专注", "0分钟", "#fab387")
        for card in (self._card_total, self._card_progress, self._card_done, self._card_overdue, self._card_focus):
            card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            stats_row.addWidget(card)
        self._layout.addLayout(stats_row)

        focus_chart_title = QLabel("本周专注趋势")
        focus_chart_title.setObjectName("sectionTitle")
        self._layout.addWidget(focus_chart_title)
        self._focus_chart = FocusChart()
        self._layout.addWidget(self._focus_chart)

        # two-column area: today tasks + recent activity
        cols = QHBoxLayout()
        cols.setSpacing(24)

        # today tasks
        left_col = QVBoxLayout()
        left_col.setSpacing(8)
        today_title = QLabel("今日待办")
        today_title.setObjectName("sectionTitle")
        left_col.addWidget(today_title)
        self._today_container = QVBoxLayout()
        self._today_container.setSpacing(6)
        left_col.addLayout(self._today_container)
        left_col.addStretch()
        cols.addLayout(left_col, 1)

        # recent activity
        right_col = QVBoxLayout()
        right_col.setSpacing(8)
        recent_title = QLabel("最近活动")
        recent_title.setObjectName("sectionTitle")
        right_col.addWidget(recent_title)
        self._recent_container = QVBoxLayout()
        self._recent_container.setSpacing(6)
        right_col.addLayout(self._recent_container)
        right_col.addStretch()
        cols.addLayout(right_col, 1)

        self._layout.addLayout(cols)

        # project progress
        progress_title = QLabel("项目进度")
        progress_title.setObjectName("sectionTitle")
        self._layout.addWidget(progress_title)
        self._progress_container = QVBoxLayout()
        self._progress_container.setSpacing(10)
        self._layout.addLayout(self._progress_container)

        self._layout.addStretch()
        scroll.setWidget(container)
        outer.addWidget(scroll)

    def refresh(self):
        counts = self.db.get_task_counts()
        self._card_total.set_value(str(counts["total"]))
        self._card_progress.set_value(str(counts["in_progress"]))
        self._card_done.set_value(str(counts["done"]))
        self._card_overdue.set_value(str(counts["overdue"]))

        focus_seconds = self.db.get_today_focus_time()
        focus_minutes = focus_seconds // 60
        self._card_focus.set_value(f"{focus_minutes}分钟")

        weekly_data = self.db.get_weekly_focus_time()
        self._focus_chart.set_data(weekly_data)

        self._refresh_today()
        self._refresh_recent()
        self._refresh_progress()

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                self._clear_layout(item.layout())

    def _refresh_today(self):
        self._clear_layout(self._today_container)
        tasks = self.db.get_today_tasks()
        if not tasks:
            empty = QLabel("今天没有待办任务 \U0001f389")
            empty.setObjectName("subtitleLabel")
            self._today_container.addWidget(empty)
            return
        for task in tasks[:8]:
            row = self._make_task_row(task)
            self._today_container.addWidget(row)

    def _refresh_recent(self):
        self._clear_layout(self._recent_container)
        tasks = self.db.get_recent_tasks(8)
        if not tasks:
            empty = QLabel("暂无任务记录")
            empty.setObjectName("subtitleLabel")
            self._recent_container.addWidget(empty)
            return
        for task in tasks:
            row = self._make_activity_row(task)
            self._recent_container.addWidget(row)

    def _refresh_progress(self):
        self._clear_layout(self._progress_container)
        projects = self.db.get_all_projects()
        if not projects:
            empty = QLabel("还没有项目，去创建一个吧")
            empty.setObjectName("subtitleLabel")
            self._progress_container.addWidget(empty)
            return
        for project in projects:
            prog = self.db.get_project_progress(project.id)
            row = self._make_progress_row(project, prog)
            self._progress_container.addWidget(row)

    def _make_task_row(self, task) -> QFrame:
        frame = QFrame()
        frame.setObjectName("taskCard")
        frame.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(12, 8, 12, 8)

        try:
            color = TaskPriority(task.priority).color
        except ValueError:
            color = "#9e9e9e"
        dot = QLabel("\u25cf")
        dot.setStyleSheet(f"color: {color}; font-size: 12px;")
        dot.setFixedWidth(14)
        layout.addWidget(dot)

        title = QLabel(task.title)
        title.setStyleSheet("font-size: 13px;")
        layout.addWidget(title, 1)

        if task.due_date:
            due = QLabel(task.due_date)
            due.setObjectName("subtitleLabel")
            due.setStyleSheet("font-size: 11px;")
            layout.addWidget(due)

        if task.project_id:
            frame.mousePressEvent = lambda e, pid=task.project_id: self.open_kanban.emit(pid)

        return frame

    def _make_activity_row(self, task) -> QFrame:
        frame = QFrame()
        frame.setObjectName("taskCard")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(12, 6, 12, 6)

        from utils.constants import TaskStatus
        try:
            status_text = TaskStatus(task.status).display_name
        except ValueError:
            status_text = task.status

        title = QLabel(f"{task.title}")
        title.setStyleSheet("font-size: 13px;")
        layout.addWidget(title, 1)

        status_lbl = QLabel(status_text)
        status_lbl.setStyleSheet("font-size: 11px; padding: 2px 6px; border-radius: 4px;")
        layout.addWidget(status_lbl)

        time_str = task.updated_at[:16].replace("T", " ") if task.updated_at else ""
        time_lbl = QLabel(time_str)
        time_lbl.setObjectName("subtitleLabel")
        time_lbl.setStyleSheet("font-size: 11px;")
        layout.addWidget(time_lbl)
        return frame

    def _make_progress_row(self, project, prog) -> QFrame:
        frame = QFrame()
        frame.setObjectName("projectCard")
        frame.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        header = QHBoxLayout()
        color_dot = QLabel("\u25cf")
        color_dot.setStyleSheet(f"color: {project.color}; font-size: 14px;")
        color_dot.setFixedWidth(16)
        header.addWidget(color_dot)

        name = QLabel(project.name)
        name.setStyleSheet("font-size: 14px; font-weight: bold;")
        header.addWidget(name, 1)

        total = prog["total"]
        done = prog["done"]
        count_lbl = QLabel(f"{done}/{total}")
        count_lbl.setObjectName("subtitleLabel")
        header.addWidget(count_lbl)
        layout.addLayout(header)

        bar = QProgressBar()
        bar.setMaximum(max(total, 1))
        bar.setValue(done)
        bar.setTextVisible(False)
        bar.setFixedHeight(8)
        layout.addWidget(bar)

        frame.mousePressEvent = lambda e, pid=project.id: self.open_kanban.emit(pid)
        return frame


class FocusChart(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(180)
        self.setObjectName("projectCard")
        self._data = {}
        self._day_labels = []

    def set_data(self, data: dict[str, int]):
        self._data = data
        self._day_labels = list(data.keys())
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self._data:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()
        padding = 40
        chart_w = w - padding * 2
        chart_h = h - padding * 2

        values = [v // 60 for v in self._data.values()]
        max_val = max(max(values), 60)

        days = list(self._data.keys())
        n = len(days)
        if n == 0:
            return

        x_step = chart_w / max(n - 1, 1)

        points = []
        for i, val in enumerate(values):
            x = padding + i * x_step
            y = padding + chart_h - (val / max_val) * chart_h
            points.append(QPointF(x, y))

        grid_pen = QPen(QColor("#45475a"), 1)
        painter.setPen(grid_pen)
        for i in range(5):
            y = int(padding + i * (chart_h / 4))
            painter.drawLine(int(padding), y, int(w - padding), y)

        line_pen = QPen(QColor("#fab387"), 3)
        painter.setPen(line_pen)
        for i in range(len(points) - 1):
            painter.drawLine(points[i], points[i + 1])

        dot_brush = QBrush(QColor("#fab387"))
        painter.setBrush(dot_brush)
        for p in points:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(p, 5, 5)

        text_pen = QPen(QColor("#a6adc8"), 1)
        painter.setPen(text_pen)
        font = painter.font()
        font.setPointSize(9)
        painter.setFont(font)

        for i, day in enumerate(days):
            x = padding + i * x_step
            day_short = day[5:]
            painter.drawText(int(x) - 15, h - 15, day_short)

            y_val = padding + chart_h + 15
            painter.drawText(int(x) - 15, int(points[i].y()) - 10, f"{values[i]}m")
