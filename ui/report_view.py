from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QPushButton, QComboBox, QDateEdit, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal, QDate
from PyQt6.QtGui import QPixmap
from database.db_manager import DatabaseManager
from utils.chart_utils import ChartGenerator
from utils.export_utils import ExportManager
from utils.theme import get_current_theme


class ReportView(QWidget):
    export_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self.chart_gen = ChartGenerator(dark_mode=(get_current_theme() == "dark"))
        self.export_mgr = ExportManager(self)
        self._date_filter = "week"
        self._trend_period = "weekly"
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

        header = QHBoxLayout()
        title = QLabel("📊 数据报告")
        title.setObjectName("titleLabel")
        header.addWidget(title)
        header.addStretch()

        export_btn = QPushButton("📥 导出")
        export_btn.setStyleSheet("padding: 8px 16px;")
        export_btn.clicked.connect(self._show_export_menu)
        header.addWidget(export_btn)
        self._layout.addLayout(header)

        filter_row = QHBoxLayout()
        filter_row.setSpacing(16)
        filter_row.addWidget(QLabel("日期范围:"))

        self._date_combo = QComboBox()
        self._date_combo.addItems(["本周", "本月", "自定义"])
        self._date_combo.currentIndexChanged.connect(self._on_date_filter_changed)
        filter_row.addWidget(self._date_combo)

        self._start_date = QDateEdit()
        self._start_date.setCalendarPopup(True)
        self._start_date.setDate(QDate.currentDate().addDays(-7))
        self._start_date.setVisible(False)
        self._start_date.dateChanged.connect(self.refresh)
        filter_row.addWidget(self._start_date)

        self._end_date = QDateEdit()
        self._end_date.setCalendarPopup(True)
        self._end_date.setDate(QDate.currentDate())
        self._end_date.setVisible(False)
        self._end_date.dateChanged.connect(self.refresh)
        filter_row.addWidget(self._end_date)

        filter_row.addStretch()

        filter_row.addWidget(QLabel("统计周期:"))
        self._period_combo = QComboBox()
        self._period_combo.addItems(["按周", "按月"])
        self._period_combo.currentIndexChanged.connect(self._on_period_changed)
        filter_row.addWidget(self._period_combo)

        self._layout.addLayout(filter_row)

        charts_row1 = QHBoxLayout()
        charts_row1.setSpacing(16)

        self._trend_frame = self._create_chart_frame("任务完成趋势")
        charts_row1.addWidget(self._trend_frame, 1)

        self._project_frame = self._create_chart_frame("项目任务分布")
        charts_row1.addWidget(self._project_frame, 1)

        self._layout.addLayout(charts_row1)

        charts_row2 = QHBoxLayout()
        charts_row2.setSpacing(16)

        self._priority_frame = self._create_chart_frame("优先级分布")
        charts_row2.addWidget(self._priority_frame, 1)

        self._overdue_frame = self._create_chart_frame("逾期率统计")
        charts_row2.addWidget(self._overdue_frame, 1)

        self._layout.addLayout(charts_row2)

        self._layout.addStretch()
        scroll.setWidget(container)
        outer.addWidget(scroll)

    def _create_chart_frame(self, title: str) -> QFrame:
        frame = QFrame()
        frame.setObjectName("chartFrame")
        frame.setStyleSheet("""
            QFrame#chartFrame {
                border: 1px solid #45475a;
                border-radius: 8px;
                background-color: #1e1e2e;
            }
        """ if get_current_theme() == "dark" else """
            QFrame#chartFrame {
                border: 1px solid #e5e7eb;
                border-radius: 8px;
                background-color: white;
            }
        """)
        frame.setMinimumHeight(350)
        frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)

        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("font-size: 14px; font-weight: bold; color: #cdd6f4;" if get_current_theme() == "dark" else "font-size: 14px; font-weight: bold;")
        layout.addWidget(title_lbl)

        chart_lbl = QLabel()
        chart_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chart_lbl.setObjectName("chartLabel")
        layout.addWidget(chart_lbl, 1)

        return frame

    def _on_date_filter_changed(self, index: int):
        filters = ["week", "month", "custom"]
        self._date_filter = filters[index]
        is_custom = index == 2
        self._start_date.setVisible(is_custom)
        self._end_date.setVisible(is_custom)
        self.refresh()

    def _on_period_changed(self, index: int):
        self._trend_period = "weekly" if index == 0 else "monthly"
        self.refresh()

    def _show_export_menu(self):
        from PyQt6.QtWidgets import QMenu
        menu = QMenu(self)

        csv_action = menu.addAction("导出 CSV (任务列表)")
        pdf_action = menu.addAction("导出 PDF 报告")
        md_action = menu.addAction("导出 Markdown 报告")

        pos = self.sender().mapToGlobal(self.sender().rect().bottomLeft())
        action = menu.exec(pos)

        if action == csv_action:
            self.export_mgr.export_tasks_csv()
        elif action == pdf_action:
            self.export_mgr.export_pdf_report()
        elif action == md_action:
            self.export_mgr.export_markdown()

    def refresh(self):
        self.chart_gen = ChartGenerator(dark_mode=(get_current_theme() == "dark"))
        self._load_trend_chart()
        self._load_project_chart()
        self._load_priority_chart()
        self._load_overdue_chart()

    def _load_trend_chart(self):
        data = self.db.get_task_completion_trend(self._trend_period)
        buf = self.chart_gen.plot_trend_chart(data)
        self._set_chart_pixmap(self._trend_frame, buf)

    def _load_project_chart(self):
        data = self.db.get_tasks_by_project()
        if data:
            buf = self.chart_gen.plot_project_pie_chart(data)
            self._set_chart_pixmap(self._project_frame, buf)

    def _load_priority_chart(self):
        data = self.db.get_tasks_by_priority()
        if data:
            buf = self.chart_gen.plot_priority_bar_chart(data)
            self._set_chart_pixmap(self._priority_frame, buf)

    def _load_overdue_chart(self):
        data = self.db.get_overdue_statistics()
        buf = self.chart_gen.plot_overdue_gauge(data)
        self._set_chart_pixmap(self._overdue_frame, buf)

    def _set_chart_pixmap(self, frame: QFrame, buf):
        chart_lbl = frame.findChild(QLabel, "chartLabel")
        if chart_lbl:
            pixmap = QPixmap()
            pixmap.loadFromData(buf.getvalue())
            scaled = pixmap.scaled(
                chart_lbl.width(), chart_lbl.height(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            chart_lbl.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.refresh()
