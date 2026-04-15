from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QWidget
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from database.db_manager import DatabaseManager
from utils.chart_utils import ChartGenerator
from utils.theme import get_current_theme


class ChartDetailDialog(QDialog):
    def __init__(self, card_id: str, parent=None):
        super().__init__(parent)
        self.card_id = card_id
        self.db = DatabaseManager()
        self.chart_gen = ChartGenerator(dark_mode=(get_current_theme() == "dark"))
        self._build_ui()

    def _build_ui(self):
        self.setWindowTitle("统计详情")
        self.setMinimumSize(800, 600)
        self.setStyleSheet("background-color: #1e1e2e;" if get_current_theme() == "dark" else "")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)

        title = QLabel(self._get_title())
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #cdd6f4;" if get_current_theme() == "dark" else "font-size: 20px; font-weight: bold;")
        layout.addWidget(title)

        self._chart_label = QLabel()
        self._chart_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._chart_label, 1)

        self._summary_label = QLabel()
        self._summary_label.setStyleSheet("color: #cdd6f4;" if get_current_theme() == "dark" else "")
        layout.addWidget(self._summary_label)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        close_btn.setStyleSheet("padding: 8px 24px;")
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)

        self._load_chart()

    def _get_title(self) -> str:
        titles = {
            "总任务数": "任务总量趋势分析",
            "进行中": "进行中任务分析",
            "已完成": "任务完成趋势",
            "逾期": "逾期任务分析"
        }
        return titles.get(self.card_id, "统计详情")

    def _load_chart(self):
        if self.card_id == "总任务数":
            data = self.db.get_task_completion_trend("weekly")
            buf = self.chart_gen.plot_trend_chart(data, "任务总量趋势")
            summary = self.db.get_completion_rate()
            self._summary_label.setText(
                f"总任务数: {summary['total']}  |  "
                f"已完成: {summary['completed']}  |  "
                f"完成率: {summary['rate']}%"
            )
        elif self.card_id == "进行中":
            data = self.db.get_tasks_by_priority()
            buf = self.chart_gen.plot_priority_bar_chart(data, "进行中任务 - 优先级分布")
            counts = self.db.get_task_counts()
            self._summary_label.setText(f"当前进行中任务数: {counts['in_progress']}")
        elif self.card_id == "已完成":
            data = self.db.get_task_completion_trend("monthly")
            buf = self.chart_gen.plot_completion_trend_line(data, "月度完成率趋势")
            summary = self.db.get_completion_rate()
            self._summary_label.setText(
                f"累计完成: {summary['completed']} 项任务  |  "
                f"总体完成率: {summary['rate']}%"
            )
        elif self.card_id == "逾期":
            data = self.db.get_overdue_statistics()
            buf = self.chart_gen.plot_overdue_gauge(data, "逾期率分析")
            self._summary_label.setText(
                f"逾期任务: {data['overdue']} 项  |  "
                f"逾期率: {data['rate']}%  |  "
                f"按时: {data['on_time']} 项"
            )
        else:
            return

        pixmap = QPixmap()
        pixmap.loadFromData(buf.getvalue())
        scaled_pixmap = pixmap.scaled(
            750, 500,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self._chart_label.setPixmap(scaled_pixmap)
