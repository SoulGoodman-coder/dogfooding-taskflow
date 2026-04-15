from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QPushButton, QComboBox, QDateEdit, QFileDialog,
    QGridLayout, QSizePolicy, QDialog, QDialogButtonBox,
    QTabWidget, QTableWidget, QTableWidgetItem, QHeaderView,
    QMessageBox, QProgressDialog, QApplication,
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal, QTimer
from PyQt6.QtGui import QPixmap, QImage
from datetime import datetime, date, timedelta
from collections import defaultdict
import csv
import io

from database.db_manager import DatabaseManager
from database.models import Task
from utils.constants import TaskStatus, TaskPriority


class ReportView(QWidget):
    """报告视图页面 - 包含数据图表分析和导出功能"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self._build_ui()
        self._load_data()
        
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
        
        # 标题和筛选区域
        header = QHBoxLayout()
        title = QLabel("📊 数据分析报告")
        title.setObjectName("titleLabel")
        header.addWidget(title)
        header.addStretch()
        
        # 日期范围筛选
        self._date_filter = QComboBox()
        self._date_filter.addItems(["全部时间", "本周", "本月", "本季度", "本年", "自定义"])
        self._date_filter.currentIndexChanged.connect(self._on_date_filter_changed)
        header.addWidget(QLabel("时间范围:"))
        header.addWidget(self._date_filter)
        
        # 自定义日期范围
        self._start_date = QDateEdit()
        self._start_date.setCalendarPopup(True)
        self._start_date.setDate(QDate.currentDate().addDays(-30))
        self._start_date.setEnabled(False)
        self._end_date = QDateEdit()
        self._end_date.setCalendarPopup(True)
        self._end_date.setDate(QDate.currentDate())
        self._end_date.setEnabled(False)
        
        header.addWidget(QLabel("从:"))
        header.addWidget(self._start_date)
        header.addWidget(QLabel("至:"))
        header.addWidget(self._end_date)
        
        # 应用筛选按钮
        self._apply_btn = QPushButton("应用筛选")
        self._apply_btn.setObjectName("primaryBtn")
        self._apply_btn.clicked.connect(self._apply_filter)
        header.addWidget(self._apply_btn)
        
        self._layout.addLayout(header)
        
        # 导出按钮区域
        export_layout = QHBoxLayout()
        export_layout.addStretch()
        
        self._export_csv_btn = QPushButton("📄 导出 CSV")
        self._export_csv_btn.clicked.connect(self._export_csv)
        export_layout.addWidget(self._export_csv_btn)
        
        self._export_pdf_btn = QPushButton("📑 导出 PDF")
        self._export_pdf_btn.clicked.connect(self._export_pdf)
        export_layout.addWidget(self._export_pdf_btn)
        
        self._export_md_btn = QPushButton("📝 导出 Markdown")
        self._export_md_btn.clicked.connect(self._export_markdown)
        export_layout.addWidget(self._export_md_btn)
        
        self._layout.addLayout(export_layout)
        
        # 统计概览卡片
        stats_grid = QGridLayout()
        stats_grid.setSpacing(16)
        
        self._stat_cards = {}
        stats_data = [
            ("总任务数", "0", "#cba6f7"),
            ("已完成", "0", "#a6e3a1"),
            ("进行中", "0", "#89b4fa"),
            ("逾期任务", "0", "#f38ba8"),
            ("完成率", "0%", "#fab387"),
            ("逾期率", "0%", "#f5c2e7"),
        ]
        
        for i, (title, value, color) in enumerate(stats_data):
            card = self._create_stat_card(title, value, color)
            self._stat_cards[title] = card
            stats_grid.addWidget(card, i // 3, i % 3)
            
        self._layout.addLayout(stats_grid)
        
        # 图表区域
        charts_grid = QGridLayout()
        charts_grid.setSpacing(20)
        
        # 任务完成趋势图
        self._trend_chart = ChartWidget("任务完成趋势", "line")
        charts_grid.addWidget(self._trend_chart, 0, 0)
        
        # 项目任务分布饼图
        self._project_chart = ChartWidget("项目任务分布", "pie")
        charts_grid.addWidget(self._project_chart, 0, 1)
        
        # 优先级分布柱状图
        self._priority_chart = ChartWidget("优先级分布", "bar")
        charts_grid.addWidget(self._priority_chart, 1, 0)
        
        # 状态分布图
        self._status_chart = ChartWidget("任务状态分布", "bar")
        charts_grid.addWidget(self._status_chart, 1, 1)
        
        self._layout.addLayout(charts_grid)
        
        # 详细数据表格
        table_title = QLabel("📋 任务明细")
        table_title.setObjectName("sectionTitle")
        self._layout.addWidget(table_title)
        
        self._task_table = QTableWidget()
        self._task_table.setColumnCount(7)
        self._task_table.setHorizontalHeaderLabels([
            "任务标题", "项目", "优先级", "状态", "截止日期", "创建时间", "更新时间"
        ])
        self._task_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._task_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._task_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._task_table.setAlternatingRowColors(True)
        self._task_table.setMinimumHeight(300)
        self._layout.addWidget(self._task_table)
        
        self._layout.addStretch()
        scroll.setWidget(container)
        outer.addWidget(scroll)
        
    def _create_stat_card(self, title: str, value: str, color: str) -> QFrame:
        """创建统计卡片"""
        card = QFrame()
        card.setObjectName("statCard")
        card.setMinimumHeight(100)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(8)
        
        value_label = QLabel(value)
        value_label.setObjectName("statValue")
        value_label.setStyleSheet(f"color: {color}; font-size: 32px; font-weight: bold;")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(value_label)
        
        title_label = QLabel(title)
        title_label.setObjectName("statTitle")
        title_label.setStyleSheet("font-size: 14px; color: #666;")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)
        
        card.value_label = value_label
        return card
        
    def _on_date_filter_changed(self, index: int):
        """日期筛选改变时触发"""
        is_custom = index == 5  # "自定义"
        self._start_date.setEnabled(is_custom)
        self._end_date.setEnabled(is_custom)
        
        if not is_custom:
            self._apply_filter()
            
    def _get_date_range(self) -> tuple[date, date]:
        """获取当前选择的日期范围"""
        filter_idx = self._date_filter.currentIndex()
        today = date.today()
        
        if filter_idx == 0:  # 全部时间
            return date.min, today
        elif filter_idx == 1:  # 本周
            start = today - timedelta(days=today.weekday())
            return start, today
        elif filter_idx == 2:  # 本月
            start = today.replace(day=1)
            return start, today
        elif filter_idx == 3:  # 本季度
            quarter = (today.month - 1) // 3
            start = today.replace(month=quarter * 3 + 1, day=1)
            return start, today
        elif filter_idx == 4:  # 本年
            start = today.replace(month=1, day=1)
            return start, today
        else:  # 自定义
            start = self._start_date.date().toPyDate()
            end = self._end_date.date().toPyDate()
            return start, end
            
    def _apply_filter(self):
        """应用筛选并刷新数据"""
        self._load_data()
        
    def _load_data(self):
        """加载并显示数据"""
        start_date, end_date = self._get_date_range()
        
        # 获取所有任务
        all_tasks = self.db.get_all_tasks()
        
        # 筛选日期范围内的任务
        filtered_tasks = []
        for task in all_tasks:
            task_date = None
            if task.created_at:
                try:
                    task_date = datetime.fromisoformat(task.created_at).date()
                except:
                    pass
            
            if task_date and start_date <= task_date <= end_date:
                filtered_tasks.append(task)
                
        self._current_tasks = filtered_tasks
        
        # 更新统计卡片
        self._update_stat_cards(filtered_tasks)
        
        # 更新图表
        self._update_charts(filtered_tasks, start_date, end_date)
        
        # 更新表格
        self._update_task_table(filtered_tasks)
        
    def _update_stat_cards(self, tasks: list[Task]):
        """更新统计卡片"""
        total = len(tasks)
        done = sum(1 for t in tasks if t.status == TaskStatus.DONE.value)
        in_progress = sum(1 for t in tasks if t.status == TaskStatus.IN_PROGRESS.value)
        
        today = date.today().isoformat()
        overdue = sum(1 for t in tasks if t.due_date and t.due_date < today 
                     and t.status not in [TaskStatus.DONE.value, TaskStatus.ARCHIVED.value])
        
        completion_rate = (done / total * 100) if total > 0 else 0
        overdue_rate = (overdue / total * 100) if total > 0 else 0
        
        self._stat_cards["总任务数"].value_label.setText(str(total))
        self._stat_cards["已完成"].value_label.setText(str(done))
        self._stat_cards["进行中"].value_label.setText(str(in_progress))
        self._stat_cards["逾期任务"].value_label.setText(str(overdue))
        self._stat_cards["完成率"].value_label.setText(f"{completion_rate:.1f}%")
        self._stat_cards["逾期率"].value_label.setText(f"{overdue_rate:.1f}%")
        
    def _update_charts(self, tasks: list[Task], start_date: date, end_date: date):
        """更新所有图表"""
        # 任务完成趋势
        self._update_trend_chart(tasks, start_date, end_date)
        
        # 项目分布
        self._update_project_chart(tasks)
        
        # 优先级分布
        self._update_priority_chart(tasks)
        
        # 状态分布
        self._update_status_chart(tasks)
        
    def _update_trend_chart(self, tasks: list[Task], start_date: date, end_date: date):
        """更新任务完成趋势图"""
        # 按周或按月聚合
        days_diff = (end_date - start_date).days
        
        if days_diff <= 31:
            # 按天显示
            date_format = "%m-%d"
            completed_by_date = defaultdict(int)
            for task in tasks:
                if task.status == TaskStatus.DONE.value and task.updated_at:
                    try:
                        d = datetime.fromisoformat(task.updated_at).date()
                        if start_date <= d <= end_date:
                            key = d.strftime(date_format)
                            completed_by_date[key] += 1
                    except:
                        pass
            
            # 生成完整的日期序列
            labels = []
            values = []
            current = start_date
            while current <= end_date:
                key = current.strftime(date_format)
                labels.append(key)
                values.append(completed_by_date.get(key, 0))
                current += timedelta(days=1)
                
        elif days_diff <= 90:
            # 按周显示
            completed_by_week = defaultdict(int)
            for task in tasks:
                if task.status == TaskStatus.DONE.value and task.updated_at:
                    try:
                        d = datetime.fromisoformat(task.updated_at).date()
                        if start_date <= d <= end_date:
                            week = d.isocalendar()[1]
                            year = d.isocalendar()[0]
                            key = f"{year}-W{week:02d}"
                            completed_by_week[key] += 1
                    except:
                        pass
            
            labels = sorted(completed_by_week.keys())
            values = [completed_by_week[k] for k in labels]
            
        else:
            # 按月显示
            completed_by_month = defaultdict(int)
            for task in tasks:
                if task.status == TaskStatus.DONE.value and task.updated_at:
                    try:
                        d = datetime.fromisoformat(task.updated_at).date()
                        if start_date <= d <= end_date:
                            key = d.strftime("%Y-%m")
                            completed_by_month[key] += 1
                    except:
                        pass
            
            labels = sorted(completed_by_month.keys())
            values = [completed_by_month[k] for k in labels]
            
        self._trend_chart.set_data(labels, values, "完成任务数")
        
    def _update_project_chart(self, tasks: list[Task]):
        """更新项目任务分布饼图"""
        projects = self.db.get_all_projects()
        project_map = {p.id: p.name for p in projects}
        
        project_counts = defaultdict(int)
        for task in tasks:
            if task.project_id:
                name = project_map.get(task.project_id, "未知项目")
                project_counts[name] += 1
            else:
                project_counts["未分配"] += 1
                
        labels = list(project_counts.keys())
        values = list(project_counts.values())
        
        self._project_chart.set_pie_data(labels, values)
        
    def _update_priority_chart(self, tasks: list[Task]):
        """更新优先级分布柱状图"""
        priority_counts = defaultdict(int)
        priority_labels = {1: "低", 2: "中", 3: "高", 4: "紧急"}
        
        for task in tasks:
            priority_counts[task.priority] += 1
            
        labels = [priority_labels.get(i, str(i)) for i in range(1, 5)]
        values = [priority_counts.get(i, 0) for i in range(1, 5)]
        colors = ["#4CAF50", "#2196F3", "#FF9800", "#F44336"]
        
        self._priority_chart.set_bar_data(labels, values, colors)
        
    def _update_status_chart(self, tasks: list[Task]):
        """更新状态分布柱状图"""
        status_counts = defaultdict(int)
        status_labels = {
            TaskStatus.TODO.value: "待办",
            TaskStatus.IN_PROGRESS.value: "进行中",
            TaskStatus.DONE.value: "已完成",
            TaskStatus.ARCHIVED.value: "已归档",
        }
        
        for task in tasks:
            status_counts[task.status] += 1
            
        labels = [status_labels.get(s, s) for s in 
                  [TaskStatus.TODO.value, TaskStatus.IN_PROGRESS.value, 
                   TaskStatus.DONE.value, TaskStatus.ARCHIVED.value]]
        values = [status_counts.get(s, 0) for s in 
                  [TaskStatus.TODO.value, TaskStatus.IN_PROGRESS.value,
                   TaskStatus.DONE.value, TaskStatus.ARCHIVED.value]]
        colors = ["#9e9e9e", "#2196F3", "#4CAF50", "#757575"]
        
        self._status_chart.set_bar_data(labels, values, colors)
        
    def _update_task_table(self, tasks: list[Task]):
        """更新任务明细表格"""
        projects = self.db.get_all_projects()
        project_map = {p.id: p.name for p in projects}
        
        priority_map = {1: "低", 2: "中", 3: "高", 4: "紧急"}
        status_map = {
            TaskStatus.TODO.value: "待办",
            TaskStatus.IN_PROGRESS.value: "进行中",
            TaskStatus.DONE.value: "已完成",
            TaskStatus.ARCHIVED.value: "已归档",
        }
        
        self._task_table.setRowCount(len(tasks))
        
        for i, task in enumerate(tasks):
            self._task_table.setItem(i, 0, QTableWidgetItem(task.title))
            self._task_table.setItem(i, 1, QTableWidgetItem(
                project_map.get(task.project_id, "未分配")))
            self._task_table.setItem(i, 2, QTableWidgetItem(
                priority_map.get(task.priority, str(task.priority))))
            self._task_table.setItem(i, 3, QTableWidgetItem(
                status_map.get(task.status, task.status)))
            self._task_table.setItem(i, 4, QTableWidgetItem(
                task.due_date or "-"))
            self._task_table.setItem(i, 5, QTableWidgetItem(
                task.created_at[:10] if task.created_at else "-"))
            self._task_table.setItem(i, 6, QTableWidgetItem(
                task.updated_at[:10] if task.updated_at else "-"))
                
    def _export_csv(self):
        """导出为 CSV 格式"""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出 CSV", "task_report.csv", "CSV Files (*.csv)")
        
        if not file_path:
            return
            
        try:
            projects = self.db.get_all_projects()
            project_map = {p.id: p.name for p in projects}
            priority_map = {1: "低", 2: "中", 3: "高", 4: "紧急"}
            status_map = {
                TaskStatus.TODO.value: "待办",
                TaskStatus.IN_PROGRESS.value: "进行中",
                TaskStatus.DONE.value: "已完成",
                TaskStatus.ARCHIVED.value: "已归档",
            }
            
            with open(file_path, 'w', newline='', encoding='utf-8-sig') as f:
                writer = csv.writer(f)
                writer.writerow(["任务标题", "项目", "优先级", "状态", 
                                "截止日期", "描述", "创建时间", "更新时间"])
                
                for task in self._current_tasks:
                    writer.writerow([
                        task.title,
                        project_map.get(task.project_id, "未分配"),
                        priority_map.get(task.priority, str(task.priority)),
                        status_map.get(task.status, task.status),
                        task.due_date or "",
                        task.description or "",
                        task.created_at or "",
                        task.updated_at or "",
                    ])
                    
            QMessageBox.information(self, "导出成功", f"CSV 文件已保存到:\n{file_path}")
        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"导出 CSV 时出错:\n{str(e)}")
            
    def _export_pdf(self):
        """导出为 PDF 报告"""
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
            from reportlab.graphics.shapes import Drawing
            from reportlab.graphics.charts.barcharts import VerticalBarChart
            from reportlab.graphics.charts.piecharts import Pie
            from reportlab.graphics.charts.linecharts import HorizontalLineChart
        except ImportError:
            QMessageBox.warning(self, "缺少依赖", "请先安装 reportlab 库:\npip install reportlab")
            return
            
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出 PDF", "task_report.pdf", "PDF Files (*.pdf)")
        
        if not file_path:
            return
            
        try:
            doc = SimpleDocTemplate(file_path, pagesize=A4,
                                   rightMargin=72, leftMargin=72,
                                   topMargin=72, bottomMargin=18)
            
            elements = []
            styles = getSampleStyleSheet()
            
            # 标题
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=24,
                spaceAfter=30,
                alignment=1  # 居中
            )
            elements.append(Paragraph("TaskFlow 任务分析报告", title_style))
            
            # 报告日期
            date_style = ParagraphStyle(
                'DateStyle',
                parent=styles['Normal'],
                fontSize=10,
                textColor=colors.grey,
                alignment=1
            )
            elements.append(Paragraph(f"生成日期: {datetime.now().strftime('%Y-%m-%d %H:%M')}", date_style))
            elements.append(Spacer(1, 20))
            
            # 统计摘要
            elements.append(Paragraph("统计摘要", styles['Heading2']))
            elements.append(Spacer(1, 12))
            
            total = len(self._current_tasks)
            done = sum(1 for t in self._current_tasks if t.status == TaskStatus.DONE.value)
            in_progress = sum(1 for t in self._current_tasks if t.status == TaskStatus.IN_PROGRESS.value)
            today = date.today().isoformat()
            overdue = sum(1 for t in self._current_tasks if t.due_date and t.due_date < today 
                         and t.status not in [TaskStatus.DONE.value, TaskStatus.ARCHIVED.value])
            
            summary_data = [
                ["指标", "数值"],
                ["总任务数", str(total)],
                ["已完成", str(done)],
                ["进行中", str(in_progress)],
                ["逾期任务", str(overdue)],
                ["完成率", f"{(done/total*100) if total > 0 else 0:.1f}%"],
                ["逾期率", f"{(overdue/total*100) if total > 0 else 0:.1f}%"],
            ]
            
            summary_table = Table(summary_data, colWidths=[200, 150])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2196F3')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 12),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 10),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
            ]))
            elements.append(summary_table)
            elements.append(Spacer(1, 30))
            
            # 任务明细
            elements.append(Paragraph("任务明细", styles['Heading2']))
            elements.append(Spacer(1, 12))
            
            projects = self.db.get_all_projects()
            project_map = {p.id: p.name for p in projects}
            priority_map = {1: "低", 2: "中", 3: "高", 4: "紧急"}
            status_map = {
                TaskStatus.TODO.value: "待办",
                TaskStatus.IN_PROGRESS.value: "进行中",
                TaskStatus.DONE.value: "已完成",
                TaskStatus.ARCHIVED.value: "已归档",
            }
            
            task_data = [["任务标题", "项目", "优先级", "状态", "截止日期"]]
            for task in self._current_tasks[:50]:  # 限制显示前50条
                task_data.append([
                    task.title[:30] + "..." if len(task.title) > 30 else task.title,
                    project_map.get(task.project_id, "未分配"),
                    priority_map.get(task.priority, str(task.priority)),
                    status_map.get(task.status, task.status),
                    task.due_date or "-",
                ])
                
            task_table = Table(task_data, colWidths=[150, 100, 60, 60, 80])
            task_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#4CAF50')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),
            ]))
            elements.append(task_table)
            
            doc.build(elements)
            QMessageBox.information(self, "导出成功", f"PDF 报告已保存到:\n{file_path}")
            
        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"导出 PDF 时出错:\n{str(e)}")
            
    def _export_markdown(self):
        """导出为 Markdown 格式"""
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出 Markdown", "task_report.md", "Markdown Files (*.md)")
        
        if not file_path:
            return
            
        try:
            projects = self.db.get_all_projects()
            project_map = {p.id: p.name for p in projects}
            priority_map = {1: "低", 2: "中", 3: "高", 4: "紧急"}
            status_map = {
                TaskStatus.TODO.value: "待办",
                TaskStatus.IN_PROGRESS.value: "进行中",
                TaskStatus.DONE.value: "已完成",
                TaskStatus.ARCHIVED.value: "已归档",
            }
            
            total = len(self._current_tasks)
            done = sum(1 for t in self._current_tasks if t.status == TaskStatus.DONE.value)
            in_progress = sum(1 for t in self._current_tasks if t.status == TaskStatus.IN_PROGRESS.value)
            today = date.today().isoformat()
            overdue = sum(1 for t in self._current_tasks if t.due_date and t.due_date < today 
                         and t.status not in [TaskStatus.DONE.value, TaskStatus.ARCHIVED.value])
            
            md_content = f"""# TaskFlow 任务分析报告

> 生成日期: {datetime.now().strftime('%Y-%m-%d %H:%M')}

## 📊 统计摘要

| 指标 | 数值 |
|------|------|
| 总任务数 | {total} |
| 已完成 | {done} |
| 进行中 | {in_progress} |
| 逾期任务 | {overdue} |
| 完成率 | {(done/total*100) if total > 0 else 0:.1f}% |
| 逾期率 | {(overdue/total*100) if total > 0 else 0:.1f}% |

## 📋 任务明细

| 任务标题 | 项目 | 优先级 | 状态 | 截止日期 |
|----------|------|--------|------|----------|
"""
            
            for task in self._current_tasks:
                title = task.title.replace("|", "\\|")
                md_content += f"| {title} | {project_map.get(task.project_id, '未分配')} | {priority_map.get(task.priority, str(task.priority))} | {status_map.get(task.status, task.status)} | {task.due_date or '-'} |\n"
                
            md_content += f"""
## 📈 图表说明

### 任务完成趋势
- 显示了所选时间范围内任务完成的趋势
- 帮助了解工作效率的变化

### 项目任务分布
- 展示了各项目的任务数量占比
- 有助于识别工作重心

### 优先级分布
- 统计了不同优先级任务的数量
- 帮助评估任务分配的合理性

### 状态分布
- 展示了任务在各状态的分布情况
- 有助于了解整体工作进度

---
*报告由 TaskFlow 自动生成*
"""
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(md_content)
                
            QMessageBox.information(self, "导出成功", f"Markdown 文件已保存到:\n{file_path}")
            
        except Exception as e:
            QMessageBox.critical(self, "导出失败", f"导出 Markdown 时出错:\n{str(e)}")
            
    def refresh(self):
        """刷新报告数据"""
        self._load_data()


class ChartWidget(QFrame):
    """图表控件 - 使用 matplotlib 绘制图表"""
    
    def __init__(self, title: str, chart_type: str, parent=None):
        super().__init__(parent)
        self.title = title
        self.chart_type = chart_type
        self.setObjectName("chartWidget")
        self.setMinimumHeight(280)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        
        self._build_ui()
        
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        
        title_label = QLabel(self.title)
        title_label.setObjectName("sectionTitle")
        title_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        layout.addWidget(title_label)
        
        self._chart_container = QWidget()
        self._chart_container.setMinimumHeight(200)
        layout.addWidget(self._chart_container, 1)
        
        self._chart_layout = QVBoxLayout(self._chart_container)
        self._chart_layout.setContentsMargins(0, 0, 0, 0)
        
        # 初始化占位标签
        self._show_placeholder()
        
    def set_data(self, labels: list, values: list, ylabel: str = ""):
        """设置折线图数据"""
        self._clear_chart()
        
        if not labels or not values or all(v == 0 for v in values):
            self._show_placeholder()
            return
            
        try:
            from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
            from matplotlib.figure import Figure
            import matplotlib.pyplot as plt
            
            # 设置中文字体
            plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
            plt.rcParams['axes.unicode_minus'] = False
            
            fig = Figure(figsize=(6, 3), dpi=100)
            fig.patch.set_facecolor('none')
            ax = fig.add_subplot(111)
            ax.set_facecolor('none')
            
            # 绘制折线图
            ax.plot(labels, values, marker='o', linewidth=2, markersize=6, 
                   color='#2196F3', markerfacecolor='#FF9800')
            ax.fill_between(range(len(labels)), values, alpha=0.3, color='#2196F3')
            
            ax.set_xlabel('日期', fontsize=10)
            if ylabel:
                ax.set_ylabel(ylabel, fontsize=10)
            ax.set_title(self.title, fontsize=12, fontweight='bold')
            ax.grid(True, alpha=0.3)
            
            # 旋转x轴标签
            plt.setp(ax.xaxis.get_majorticklabels(), rotation=45, ha='right')
            
            # 调整布局
            fig.tight_layout()
            
            canvas = FigureCanvas(fig)
            self._chart_layout.addWidget(canvas)
            
        except Exception as e:
            error_label = QLabel(f"图表加载失败: {str(e)}")
            error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._chart_layout.addWidget(error_label)
            
    def set_pie_data(self, labels: list, values: list):
        """设置饼图数据"""
        self._clear_chart()
        
        if not labels or not values or all(v == 0 for v in values):
            self._show_placeholder()
            return
            
        try:
            from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
            from matplotlib.figure import Figure
            import matplotlib.pyplot as plt
            
            plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
            plt.rcParams['axes.unicode_minus'] = False
            
            fig = Figure(figsize=(6, 3), dpi=100)
            fig.patch.set_facecolor('none')
            ax = fig.add_subplot(111)
            ax.set_facecolor('none')
            
            # 颜色方案
            colors = ['#2196F3', '#4CAF50', '#FF9800', '#F44336', 
                     '#9C27B0', '#00BCD4', '#FFEB3B', '#795548']
            
            # 绘制饼图
            wedges, texts, autotexts = ax.pie(values, labels=labels, autopct='%1.1f%%',
                                              colors=colors[:len(labels)],
                                              startangle=90, textprops={'fontsize': 9})
            
            # 设置百分比文字样式
            for autotext in autotexts:
                autotext.set_color('white')
                autotext.set_fontweight('bold')
                
            ax.set_title(self.title, fontsize=12, fontweight='bold')
            
            fig.tight_layout()
            
            canvas = FigureCanvas(fig)
            self._chart_layout.addWidget(canvas)
            
        except Exception as e:
            error_label = QLabel(f"图表加载失败: {str(e)}")
            error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._chart_layout.addWidget(error_label)
            
    def set_bar_data(self, labels: list, values: list, colors: list = None):
        """设置柱状图数据"""
        self._clear_chart()
        
        if not labels or not values or all(v == 0 for v in values):
            self._show_placeholder()
            return
            
        try:
            from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
            from matplotlib.figure import Figure
            import matplotlib.pyplot as plt
            
            plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
            plt.rcParams['axes.unicode_minus'] = False
            
            fig = Figure(figsize=(6, 3), dpi=100)
            fig.patch.set_facecolor('none')
            ax = fig.add_subplot(111)
            ax.set_facecolor('none')
            
            # 默认颜色
            if colors is None:
                colors = ['#2196F3'] * len(labels)
                
            # 绘制柱状图
            bars = ax.bar(labels, values, color=colors, alpha=0.8, edgecolor='white', linewidth=1)
            
            # 在柱子上显示数值
            for bar, value in zip(bars, values):
                height = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2., height,
                       f'{int(value)}',
                       ha='center', va='bottom', fontsize=9)
            
            ax.set_xlabel('类别', fontsize=10)
            ax.set_ylabel('数量', fontsize=10)
            ax.set_title(self.title, fontsize=12, fontweight='bold')
            ax.grid(True, alpha=0.3, axis='y')
            
            fig.tight_layout()
            
            canvas = FigureCanvas(fig)
            self._chart_layout.addWidget(canvas)
            
        except Exception as e:
            error_label = QLabel(f"图表加载失败: {str(e)}")
            error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._chart_layout.addWidget(error_label)
            
    def _clear_chart(self):
        """清除当前图表"""
        while self._chart_layout.count():
            item = self._chart_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
                
    def _show_placeholder(self):
        """显示暂无数据占位符"""
        placeholder = QLabel("暂无数据")
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder.setStyleSheet("color: #999; font-size: 14px;")
        self._chart_layout.addWidget(placeholder)
