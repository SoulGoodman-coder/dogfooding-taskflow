import csv
import io
from datetime import datetime
from typing import List, Dict, Any, Optional
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from PyQt6.QtWidgets import QFileDialog, QMessageBox
from database.db_manager import DatabaseManager
from utils.chart_utils import ChartGenerator
from utils.theme import get_current_theme


class ExportManager:
    def __init__(self, parent=None):
        self.parent = parent
        self.db = DatabaseManager()
        self.chart_gen = ChartGenerator(dark_mode=(get_current_theme() == "dark"))

    def get_save_path(self, title: str, default_name: str, filter_str: str) -> Optional[str]:
        path, _ = QFileDialog.getSaveFileName(
            self.parent, title, default_name, filter_str
        )
        return path if path else None

    def export_tasks_csv(self) -> bool:
        path = self.get_save_path(
            "导出任务列表", 
            f"tasks_export_{datetime.now().strftime('%Y%m%d')}.csv",
            "CSV 文件 (*.csv)"
        )
        if not path:
            return False

        tasks = self.db.get_all_tasks()
        
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow([
                'ID', '项目ID', '标题', '描述', '优先级',
                '状态', '截止日期', '创建时间', '更新时间'
            ])
            
            for task in tasks:
                writer.writerow([
                    task.id, task.project_id, task.title, task.description,
                    task.priority, task.status, task.due_date,
                    task.created_at, task.updated_at
                ])

        QMessageBox.information(self.parent, "导出成功", f"任务列表已导出到:\n{path}")
        return True

    def export_pdf_report(self, start_date: str = "", end_date: str = "") -> bool:
        path = self.get_save_path(
            "导出PDF报告",
            f"task_report_{datetime.now().strftime('%Y%m%d')}.pdf",
            "PDF 文件 (*.pdf)"
        )
        if not path:
            return False

        doc = SimpleDocTemplate(path, pagesize=A4, topMargin=2*cm, bottomMargin=2*cm)
        story = []
        styles = getSampleStyleSheet()
        
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            spaceAfter=30,
            alignment=1
        )
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=16,
            spaceAfter=12,
            spaceBefore=20
        )
        normal_style = styles['Normal']

        story.append(Paragraph("TaskFlow 任务分析报告", title_style))
        story.append(Paragraph(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", normal_style))
        story.append(Spacer(1, 1*cm))

        counts = self.db.get_task_counts()
        summary_data = [
            ["统计项", "数值"],
            ["总任务数", str(counts['total'])],
            ["进行中", str(counts['in_progress'])],
            ["已完成", str(counts['done'])],
            ["逾期任务", str(counts['overdue'])],
        ]
        
        summary_table = Table(summary_data, colWidths=[8*cm, 4*cm])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.lightblue),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ]))
        story.append(Paragraph("一、统计摘要", heading_style))
        story.append(summary_table)
        story.append(Spacer(1, 0.5*cm))

        story.append(Paragraph("二、任务完成趋势", heading_style))
        trend_data = self.db.get_task_completion_trend("weekly")
        if trend_data:
            trend_buf = self.chart_gen.plot_trend_chart(trend_data)
            trend_img = Image(trend_buf, width=16*cm, height=10*cm)
            story.append(trend_img)
        story.append(Spacer(1, 0.5*cm))

        story.append(PageBreak())
        story.append(Paragraph("三、项目任务分布", heading_style))
        project_data = self.db.get_tasks_by_project()
        if project_data:
            pie_buf = self.chart_gen.plot_project_pie_chart(project_data)
            pie_img = Image(pie_buf, width=12*cm, height=12*cm)
            story.append(pie_img)
            
            project_table_data = [["项目名称", "任务数量"]]
            for proj in project_data:
                project_table_data.append([proj['name'], str(proj['count'])])
            project_table = Table(project_table_data, colWidths=[10*cm, 4*cm])
            project_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.lightgreen),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ]))
            story.append(project_table)
        story.append(Spacer(1, 0.5*cm))

        story.append(Paragraph("四、优先级分布", heading_style))
        priority_data = self.db.get_tasks_by_priority()
        if priority_data:
            priority_buf = self.chart_gen.plot_priority_bar_chart(priority_data)
            priority_img = Image(priority_buf, width=14*cm, height=9*cm)
            story.append(priority_img)
        story.append(Spacer(1, 0.5*cm))

        story.append(Paragraph("五、逾期统计", heading_style))
        overdue_data = self.db.get_overdue_statistics()
        overdue_buf = self.chart_gen.plot_overdue_gauge(overdue_data)
        overdue_img = Image(overdue_buf, width=14*cm, height=8*cm)
        story.append(overdue_img)
        story.append(Paragraph(f"逾期率: {overdue_data['rate']}%", normal_style))
        story.append(Paragraph(f"逾期任务数: {overdue_data['overdue']}", normal_style))
        story.append(Paragraph(f"按时任务数: {overdue_data['on_time']}", normal_style))

        doc.build(story)
        QMessageBox.information(self.parent, "导出成功", f"PDF报告已导出到:\n{path}")
        return True

    def export_markdown(self, start_date: str = "", end_date: str = "") -> bool:
        path = self.get_save_path(
            "导出Markdown报告",
            f"task_report_{datetime.now().strftime('%Y%m%d')}.md",
            "Markdown 文件 (*.md)"
        )
        if not path:
            return False

        counts = self.db.get_task_counts()
        completion = self.db.get_completion_rate()
        overdue = self.db.get_overdue_statistics()
        projects = self.db.get_tasks_by_project()
        priorities = self.db.get_tasks_by_priority()

        md_content = f"""# TaskFlow 任务分析报告

> 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

## 📊 统计摘要

| 指标 | 数值 |
|------|------|
| 总任务数 | {counts['total']} |
| 进行中 | {counts['in_progress']} |
| 已完成 | {counts['done']} |
| 逾期 | {counts['overdue']} |
| **完成率** | **{completion['rate']}%** |
| **逾期率** | **{overdue['rate']}%** |

---

## 📈 项目任务分布

"""
        for proj in projects:
            percentage = (proj['count'] / counts['total'] * 100) if counts['total'] > 0 else 0
            md_content += f"- **{proj['name']}**: {proj['count']} 个任务 ({percentage:.1f}%)\n"

        md_content += """
---

## 🎯 优先级分布

| 优先级 | 任务数 |
|--------|--------|
"""
        for p in priorities:
            md_content += f"| {p['priority']} | {p['count']} |\n"

        md_content += f"""
---

## ⚠️ 逾期分析

- **逾期任务**: {overdue['overdue']} 个
- **逾期率**: {overdue['rate']}%
- **按时完成**: {overdue['on_time']} 个

---

*此报告由 TaskFlow 自动生成*
"""

        with open(path, 'w', encoding='utf-8') as f:
            f.write(md_content)

        QMessageBox.information(self.parent, "导出成功", f"Markdown报告已导出到:\n{path}")
        return True
