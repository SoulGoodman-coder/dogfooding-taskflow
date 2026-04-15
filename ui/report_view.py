import io
from datetime import date, timedelta
from typing import Optional

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea,
    QFrame, QPushButton, QComboBox, QDateEdit, QFileDialog,
    QMessageBox, QSizePolicy, QGroupBox, QGridLayout,
)
from PyQt6.QtCore import Qt, QDate, pyqtSignal
from PyQt6.QtGui import QFont
import matplotlib
matplotlib.use('QtAgg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'WenQuanYi Micro Hei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False

from database.db_manager import DatabaseManager
from utils.constants import TaskPriority, TaskStatus


class ChartCanvas(FigureCanvas):
    def __init__(self, parent=None, width=5, height=4, dpi=100):
        self.fig = Figure(figsize=(width, height), dpi=dpi)
        self.fig.patch.set_facecolor('#1e1e2e')
        super().__init__(self.fig)
        self.setParent(parent)
        self.axes = self.fig.add_subplot(111)
        self.axes.set_facecolor('#1e1e2e')
        self._style_axes()

    def _style_axes(self):
        self.axes.tick_params(colors='#cdd6f4', labelsize=9)
        for spine in self.axes.spines.values():
            spine.set_color('#45475a')
        self.axes.xaxis.label.set_color('#cdd6f4')
        self.axes.yaxis.label.set_color('#cdd6f4')

    def clear_chart(self):
        self.fig.clear()
        self.axes = self.fig.add_subplot(111)
        self.axes.set_facecolor('#1e1e2e')
        self._style_axes()


class ReportView(QWidget):
    export_requested = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.db = DatabaseManager()
        self._start_date: Optional[str] = None
        self._end_date: Optional[str] = None
        self._trend_mode = "weekly"
        self._charts_data = {}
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
        self._layout.setSpacing(20)

        self._build_header()
        self._build_filter_bar()
        self._build_summary_cards()
        self._build_charts()
        self._build_export_section()

        self._layout.addStretch()
        scroll.setWidget(container)
        outer.addWidget(scroll)

    def _build_header(self):
        header = QHBoxLayout()
        title = QLabel("报告分析")
        title.setObjectName("titleLabel")
        header.addWidget(title)
        header.addStretch()
        self._layout.addLayout(header)

    def _build_filter_bar(self):
        filter_row = QHBoxLayout()
        filter_row.setSpacing(12)

        filter_label = QLabel("日期范围:")
        filter_label.setStyleSheet("font-size: 13px; color: #cdd6f4;")
        filter_row.addWidget(filter_label)

        self._preset_combo = QComboBox()
        self._preset_combo.addItems(["本周", "本月", "最近3个月", "自定义"])
        self._preset_combo.setFixedWidth(120)
        self._preset_combo.currentTextChanged.connect(self._on_preset_changed)
        filter_row.addWidget(self._preset_combo)

        self._start_date_edit = QDateEdit()
        self._start_date_edit.setCalendarPopup(True)
        self._start_date_edit.setDisplayFormat("yyyy-MM-dd")
        self._start_date_edit.setDate(QDate.currentDate().addDays(-7))
        self._start_date_edit.setFixedWidth(120)
        self._start_date_edit.setEnabled(False)
        self._start_date_edit.dateChanged.connect(self._on_date_changed)
        filter_row.addWidget(self._start_date_edit)

        date_separator = QLabel("至")
        date_separator.setStyleSheet("color: #cdd6f4;")
        filter_row.addWidget(date_separator)

        self._end_date_edit = QDateEdit()
        self._end_date_edit.setCalendarPopup(True)
        self._end_date_edit.setDisplayFormat("yyyy-MM-dd")
        self._end_date_edit.setDate(QDate.currentDate())
        self._end_date_edit.setFixedWidth(120)
        self._end_date_edit.setEnabled(False)
        self._end_date_edit.dateChanged.connect(self._on_date_changed)
        filter_row.addWidget(self._end_date_edit)

        apply_btn = QPushButton("应用筛选")
        apply_btn.setFixedWidth(100)
        apply_btn.clicked.connect(self._apply_filter)
        filter_row.addWidget(apply_btn)

        filter_row.addStretch()
        self._layout.addLayout(filter_row)

    def _build_summary_cards(self):
        cards_row = QHBoxLayout()
        cards_row.setSpacing(16)

        self._card_total = self._create_stat_card("总任务数", "0", "#cba6f7")
        self._card_completed = self._create_stat_card("已完成", "0", "#a6e3a1")
        self._card_overdue = self._create_stat_card("逾期任务", "0", "#f38ba8")
        self._card_rate = self._create_stat_card("完成率", "0%", "#89b4fa")

        for card in (self._card_total, self._card_completed, self._card_overdue, self._card_rate):
            cards_row.addWidget(card)
        cards_row.addStretch()
        self._layout.addLayout(cards_row)

    def _create_stat_card(self, title: str, value: str, color: str) -> QFrame:
        card = QFrame()
        card.setObjectName("statCard")
        card.setMinimumSize(150, 90)
        card.setStyleSheet(f"""
            QFrame#statCard {{
                background-color: #313244;
                border-radius: 8px;
                padding: 12px;
            }}
        """)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)

        value_label = QLabel(value)
        value_label.setStyleSheet(f"font-size: 24px; font-weight: bold; color: {color};")
        value_label.setObjectName(f"_value_{title}")
        layout.addWidget(value_label)

        title_label = QLabel(title)
        title_label.setStyleSheet("font-size: 12px; color: #a6adc8;")
        layout.addWidget(title_label)

        setattr(self, f"_lbl_{title}", value_label)
        return card

    def _build_charts(self):
        trend_group = QGroupBox("任务完成趋势")
        trend_group.setStyleSheet("""
            QGroupBox {
                font-size: 14px;
                font-weight: bold;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 8px;
            }
        """)
        trend_layout = QVBoxLayout(trend_group)
        trend_layout.setContentsMargins(12, 16, 12, 12)

        trend_header = QHBoxLayout()
        self._trend_combo = QComboBox()
        self._trend_combo.addItems(["按周统计", "按月统计"])
        self._trend_combo.setFixedWidth(100)
        self._trend_combo.currentTextChanged.connect(self._on_trend_mode_changed)
        trend_header.addStretch()
        trend_header.addWidget(self._trend_combo)
        trend_layout.addLayout(trend_header)

        self._trend_canvas = ChartCanvas(self, width=8, height=3.5)
        self._trend_canvas.setMinimumHeight(250)
        trend_layout.addWidget(self._trend_canvas)

        self._layout.addWidget(trend_group)

        charts_row = QHBoxLayout()
        charts_row.setSpacing(16)

        pie_group = QGroupBox("项目任务分布")
        pie_group.setStyleSheet("""
            QGroupBox {
                font-size: 14px;
                font-weight: bold;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 8px;
            }
        """)
        pie_layout = QVBoxLayout(pie_group)
        pie_layout.setContentsMargins(12, 16, 12, 12)
        self._pie_canvas = ChartCanvas(self, width=4, height=3.5)
        self._pie_canvas.setMinimumHeight(250)
        pie_layout.addWidget(self._pie_canvas)
        charts_row.addWidget(pie_group, 1)

        bar_group = QGroupBox("优先级分布")
        bar_group.setStyleSheet("""
            QGroupBox {
                font-size: 14px;
                font-weight: bold;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 8px;
            }
        """)
        bar_layout = QVBoxLayout(bar_group)
        bar_layout.setContentsMargins(12, 16, 12, 12)
        self._bar_canvas = ChartCanvas(self, width=4, height=3.5)
        self._bar_canvas.setMinimumHeight(250)
        bar_layout.addWidget(self._bar_canvas)
        charts_row.addWidget(bar_group, 1)

        self._layout.addLayout(charts_row)

        overdue_group = QGroupBox("逾期率统计")
        overdue_group.setStyleSheet("""
            QGroupBox {
                font-size: 14px;
                font-weight: bold;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 8px;
            }
        """)
        overdue_layout = QVBoxLayout(overdue_group)
        overdue_layout.setContentsMargins(12, 16, 12, 12)
        self._overdue_canvas = ChartCanvas(self, width=8, height=3)
        self._overdue_canvas.setMinimumHeight(200)
        overdue_layout.addWidget(self._overdue_canvas)
        self._layout.addWidget(overdue_group)

    def _build_export_section(self):
        export_group = QGroupBox("导出报告")
        export_group.setStyleSheet("""
            QGroupBox {
                font-size: 14px;
                font-weight: bold;
                color: #cdd6f4;
                border: 1px solid #45475a;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 8px;
            }
        """)
        export_layout = QHBoxLayout(export_group)
        export_layout.setContentsMargins(16, 20, 16, 16)
        export_layout.setSpacing(12)

        csv_btn = QPushButton("导出 CSV")
        csv_btn.setFixedWidth(120)
        csv_btn.clicked.connect(lambda: self._export_csv())
        export_layout.addWidget(csv_btn)

        pdf_btn = QPushButton("导出 PDF 报告")
        pdf_btn.setFixedWidth(120)
        pdf_btn.clicked.connect(lambda: self._export_pdf())
        export_layout.addWidget(pdf_btn)

        md_btn = QPushButton("导出 Markdown")
        md_btn.setFixedWidth(120)
        md_btn.clicked.connect(lambda: self._export_markdown())
        export_layout.addWidget(md_btn)

        export_layout.addStretch()
        self._layout.addWidget(export_group)

    def _on_preset_changed(self, text: str):
        custom_mode = text == "自定义"
        self._start_date_edit.setEnabled(custom_mode)
        self._end_date_edit.setEnabled(custom_mode)

        if not custom_mode:
            today = QDate.currentDate()
            if text == "本周":
                start = today.addDays(-today.dayOfWeek() + 1)
            elif text == "本月":
                start = today.addDays(-today.day() + 1)
            elif text == "最近3个月":
                start = today.addMonths(-3)
            else:
                return
            self._start_date_edit.setDate(start)
            self._end_date_edit.setDate(today)
            self._apply_filter()

    def _on_date_changed(self):
        pass

    def _on_trend_mode_changed(self, text: str):
        self._trend_mode = "weekly" if "周" in text else "monthly"
        self._refresh_trend_chart()

    def _apply_filter(self):
        self._start_date = self._start_date_edit.date().toString("yyyy-MM-dd")
        self._end_date = self._end_date_edit.date().toString("yyyy-MM-dd")
        self.refresh()

    def refresh(self):
        self._refresh_summary()
        self._refresh_trend_chart()
        self._refresh_pie_chart()
        self._refresh_bar_chart()
        self._refresh_overdue_chart()

    def _refresh_summary(self):
        tasks = self.db.get_tasks_by_date_range(
            self._start_date or "1970-01-01",
            self._end_date or "2100-12-31"
        )
        total = len(tasks)
        completed = sum(1 for t in tasks if t.status == TaskStatus.DONE.value)
        overdue_stats = self.db.get_overdue_statistics(self._start_date, self._end_date)
        rate = (completed / total * 100) if total > 0 else 0

        self._lbl_总任务数.setText(str(total))
        self._lbl_已完成.setText(str(completed))
        self._lbl_逾期任务.setText(str(overdue_stats["overdue_count"]))
        self._lbl_完成率.setText(f"{rate:.1f}%")

        self._charts_data["summary"] = {
            "total": total,
            "completed": completed,
            "overdue": overdue_stats["overdue_count"],
            "rate": rate,
        }

    def _refresh_trend_chart(self):
        self._trend_canvas.clear_chart()
        if self._trend_mode == "weekly":
            data = self.db.get_completion_trend_weekly(8)
        else:
            data = self.db.get_completion_trend_monthly(6)

        if not data:
            return

        labels = [d["label"] for d in data]
        counts = [d["count"] for d in data]

        self._trend_canvas.axes.plot(labels, counts, color='#89b4fa', marker='o', linewidth=2, markersize=6)
        self._trend_canvas.axes.fill_between(labels, counts, alpha=0.3, color='#89b4fa')
        self._trend_canvas.axes.set_xlabel('时间' if self._trend_mode == "monthly" else '周', fontsize=10)
        self._trend_canvas.axes.set_ylabel('完成任务数', fontsize=10)
        self._trend_canvas.axes.tick_params(axis='x', rotation=45)
        self._trend_canvas.fig.tight_layout()
        self._trend_canvas.draw()

        self._charts_data["trend"] = data

    def _refresh_pie_chart(self):
        self._pie_canvas.clear_chart()
        data = self.db.get_project_task_distribution()

        if not data:
            self._pie_canvas.axes.text(0.5, 0.5, '暂无数据', ha='center', va='center',
                                       fontsize=12, color='#a6adc8')
            self._pie_canvas.draw()
            return

        labels = [d["name"] for d in data]
        sizes = [d["count"] for d in data]
        colors = [d["color"] for d in data]

        wedges, texts, autotexts = self._pie_canvas.axes.pie(
            sizes, labels=labels, colors=colors, autopct='%1.1f%%',
            startangle=90, textprops={'color': '#cdd6f4', 'fontsize': 9}
        )
        for autotext in autotexts:
            autotext.set_color('#1e1e2e')
            autotext.set_fontsize(8)
        self._pie_canvas.fig.tight_layout()
        self._pie_canvas.draw()

        self._charts_data["project_distribution"] = data

    def _refresh_bar_chart(self):
        self._bar_canvas.clear_chart()
        data = self.db.get_priority_distribution()

        if not data:
            return

        labels = [d["name"] for d in data]
        counts = [d["count"] for d in data]
        colors = [d["color"] for d in data]

        bars = self._bar_canvas.axes.bar(labels, counts, color=colors, edgecolor='#45475a')
        self._bar_canvas.axes.set_xlabel('优先级', fontsize=10)
        self._bar_canvas.axes.set_ylabel('任务数', fontsize=10)

        for bar, count in zip(bars, counts):
            if count > 0:
                self._bar_canvas.axes.text(
                    bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                    str(count), ha='center', va='bottom', color='#cdd6f4', fontsize=9
                )
        self._bar_canvas.fig.tight_layout()
        self._bar_canvas.draw()

        self._charts_data["priority_distribution"] = data

    def _refresh_overdue_chart(self):
        self._overdue_canvas.clear_chart()
        stats = self.db.get_overdue_statistics(self._start_date, self._end_date)

        labels = ['逾期', '未逾期']
        sizes = [stats["overdue_count"], stats["total_count"] - stats["overdue_count"]]
        colors = ['#f38ba8', '#a6e3a1']

        if stats["total_count"] == 0:
            self._overdue_canvas.axes.text(0.5, 0.5, '暂无数据', ha='center', va='center',
                                           fontsize=12, color='#a6adc8')
            self._overdue_canvas.draw()
            return

        wedges, texts, autotexts = self._overdue_canvas.axes.pie(
            sizes, labels=labels, colors=colors, autopct='%1.1f%%',
            startangle=90, textprops={'color': '#cdd6f4', 'fontsize': 10}
        )
        for autotext in autotexts:
            autotext.set_color('#1e1e2e')
            autotext.set_fontsize(9)
        self._overdue_canvas.axes.set_title(f'逾期率: {stats["rate"]}%', color='#cdd6f4', fontsize=11)
        self._overdue_canvas.fig.tight_layout()
        self._overdue_canvas.draw()

        self._charts_data["overdue"] = stats

    def _get_chart_images(self) -> dict:
        images = {}
        for name, canvas in [
            ("trend", self._trend_canvas),
            ("pie", self._pie_canvas),
            ("bar", self._bar_canvas),
            ("overdue", self._overdue_canvas),
        ]:
            buf = io.BytesIO()
            canvas.fig.savefig(buf, format='png', dpi=150, facecolor='#1e1e2e',
                              edgecolor='none', bbox_inches='tight')
            buf.seek(0)
            images[name] = buf
        return images

    def _export_csv(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出 CSV", "tasks_export.csv", "CSV 文件 (*.csv)"
        )
        if not file_path:
            return

        import csv
        tasks = self.db.get_tasks_by_date_range(
            self._start_date or "1970-01-01",
            self._end_date or "2100-12-31"
        )

        with open(file_path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(['ID', '标题', '描述', '优先级', '状态', '截止日期', '创建时间', '更新时间'])
            for task in tasks:
                priority_name = TaskPriority(task.priority).display_name if task.priority else "中"
                status_name = TaskStatus(task.status).display_name if task.status else "待办"
                writer.writerow([
                    task.id, task.title, task.description,
                    priority_name, status_name,
                    task.due_date or '', task.created_at, task.updated_at
                ])

        QMessageBox.information(self, "导出成功", f"CSV 文件已保存到:\n{file_path}")

    def _export_pdf(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出 PDF 报告", "report.pdf", "PDF 文件 (*.pdf)"
        )
        if not file_path:
            return

        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, letter
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import inch, cm
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont

        try:
            pdfmetrics.registerFont(TTFont('SimHei', 'simhei.ttf'))
            font_name = 'SimHei'
        except:
            font_name = 'Helvetica'

        doc = SimpleDocTemplate(file_path, pagesize=A4,
                               rightMargin=1.5*cm, leftMargin=1.5*cm,
                               topMargin=2*cm, bottomMargin=2*cm)

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontName=font_name,
            fontSize=18,
            spaceAfter=20,
            alignment=1
        )
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontName=font_name,
            fontSize=14,
            spaceAfter=10
        )
        normal_style = ParagraphStyle(
            'CustomNormal',
            parent=styles['Normal'],
            fontName=font_name,
            fontSize=10
        )

        story = []
        story.append(Paragraph("TaskFlow 任务报告", title_style))
        story.append(Paragraph(f"报告日期: {self._start_date or '全部'} 至 {self._end_date or '全部'}", normal_style))
        story.append(Spacer(1, 20))

        summary = self._charts_data.get("summary", {})
        summary_data = [
            ['统计项', '数值'],
            ['总任务数', str(summary.get('total', 0))],
            ['已完成', str(summary.get('completed', 0))],
            ['逾期任务', str(summary.get('overdue', 0))],
            ['完成率', f"{summary.get('rate', 0):.1f}%"],
        ]
        summary_table = Table(summary_data, colWidths=[4*cm, 4*cm])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, -1), font_name),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        story.append(Paragraph("统计摘要", heading_style))
        story.append(summary_table)
        story.append(Spacer(1, 20))

        images = self._get_chart_images()
        chart_titles = {
            "trend": "任务完成趋势图",
            "pie": "项目任务分布图",
            "bar": "优先级分布图",
            "overdue": "逾期率统计图",
        }

        for name, title in chart_titles.items():
            if name in images:
                story.append(Paragraph(title, heading_style))
                img = Image(images[name], width=14*cm, height=8*cm)
                story.append(img)
                story.append(Spacer(1, 15))

        doc.build(story)
        QMessageBox.information(self, "导出成功", f"PDF 报告已保存到:\n{file_path}")

    def _export_markdown(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出 Markdown", "report.md", "Markdown 文件 (*.md)"
        )
        if not file_path:
            return

        summary = self._charts_data.get("summary", {})
        trend = self._charts_data.get("trend", [])
        project_dist = self._charts_data.get("project_distribution", [])
        priority_dist = self._charts_data.get("priority_distribution", [])
        overdue = self._charts_data.get("overdue", {})

        md_content = f"""# TaskFlow 任务报告

**报告日期**: {self._start_date or '全部'} 至 {self._end_date or '全部'}

## 统计摘要

| 统计项 | 数值 |
|--------|------|
| 总任务数 | {summary.get('total', 0)} |
| 已完成 | {summary.get('completed', 0)} |
| 逾期任务 | {summary.get('overdue', 0)} |
| 完成率 | {summary.get('rate', 0):.1f}% |

## 任务完成趋势

"""
        if trend:
            md_content += "| 时间段 | 完成任务数 |\n|--------|------------|\n"
            for item in trend:
                md_content += f"| {item['label']} | {item['count']} |\n"
        else:
            md_content += "暂无数据\n"

        md_content += "\n## 项目任务分布\n\n"
        if project_dist:
            md_content += "| 项目 | 任务数 | 占比 |\n|------|--------|------|\n"
            total_tasks = sum(p['count'] for p in project_dist)
            for item in project_dist:
                pct = (item['count'] / total_tasks * 100) if total_tasks > 0 else 0
                md_content += f"| {item['name']} | {item['count']} | {pct:.1f}% |\n"
        else:
            md_content += "暂无数据\n"

        md_content += "\n## 优先级分布\n\n"
        if priority_dist:
            md_content += "| 优先级 | 任务数 |\n|--------|--------|\n"
            for item in priority_dist:
                md_content += f"| {item['name']} | {item['count']} |\n"
        else:
            md_content += "暂无数据\n"

        md_content += f"""
## 逾期率统计

- 逾期任务: {overdue.get('overdue_count', 0)}
- 总任务数: {overdue.get('total_count', 0)}
- 逾期率: {overdue.get('rate', 0)}%

---
*报告由 TaskFlow 自动生成*
"""

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(md_content)

        QMessageBox.information(self, "导出成功", f"Markdown 文件已保存到:\n{file_path}")
