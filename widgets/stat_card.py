from PyQt6.QtWidgets import QFrame, QVBoxLayout, QLabel, QDialog, QVBoxLayout as QVLayout, QHBoxLayout
from PyQt6.QtCore import Qt, pyqtSignal


class StatCard(QFrame):
    """统计卡片组件 - 支持点击展开详细图表"""
    clicked = pyqtSignal(str)  # 发送卡片标题
    
    def __init__(self, title: str, value: str = "0", color: str = "#cba6f7", parent=None):
        super().__init__(parent)
        self.setObjectName("statCard")
        self.setMinimumSize(160, 100)
        self._title = title
        self._color = color
        
        # 启用鼠标跟踪和点击
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(4)
        
        self._value_label = QLabel(value)
        self._value_label.setObjectName("statValue")
        self._value_label.setStyleSheet(f"color: {color};")
        self._value_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self._value_label)
        
        self._title_label = QLabel(title)
        self._title_label.setObjectName("statTitle")
        self._title_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self._title_label)
        
        # 添加提示文字
        hint = QLabel("点击查看详情")
        hint.setStyleSheet("font-size: 10px; color: #999;")
        hint.setAlignment(Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(hint)
        
    def set_value(self, value: str, color: str | None = None):
        self._value_label.setText(value)
        if color:
            self._value_label.setStyleSheet(f"color: {color};")
            
    def set_title(self, title: str):
        self._title_label.setText(title)
        self._title = title
        
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._title)
        super().mousePressEvent(event)
        
    def enterEvent(self, event):
        """鼠标进入时高亮"""
        self.setStyleSheet(f"""
            QFrame#statCard {{
                background-color: rgba(255, 255, 255, 0.1);
                border: 2px solid {self._color};
                border-radius: 12px;
            }}
        """)
        super().enterEvent(event)
        
    def leaveEvent(self, event):
        """鼠标离开时恢复"""
        self.setStyleSheet("")
        super().leaveEvent(event)


class StatDetailDialog(QDialog):
    """统计详情对话框 - 显示详细图表"""
    
    def __init__(self, title: str, db_manager, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"{title} - 详细分析")
        self.setMinimumSize(800, 600)
        self.db = db_manager
        self._title = title
        
        self._build_ui()
        self._load_data()
        
    def _build_ui(self):
        layout = QVLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(20)
        
        # 标题
        title_label = QLabel(self._title)
        title_label.setStyleSheet("font-size: 24px; font-weight: bold;")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)
        
        # 图表区域
        self._chart_container = QFrame()
        self._chart_container.setMinimumHeight(400)
        chart_layout = QVLayout(self._chart_container)
        chart_layout.setContentsMargins(0, 0, 0, 0)
        
        self._chart_layout = QVLayout()
        chart_layout.addLayout(self._chart_layout)
        
        layout.addWidget(self._chart_container)
        
        # 关闭按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        close_btn = QLabel("点击空白处或按 ESC 关闭")
        close_btn.setStyleSheet("color: #999; font-size: 12px;")
        btn_layout.addWidget(close_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
        
    def _load_data(self):
        """根据标题加载对应的详细数据"""
        try:
            from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
            from matplotlib.figure import Figure
            import matplotlib.pyplot as plt
            
            plt.rcParams['font.sans-serif'] = ['SimHei', 'DejaVu Sans']
            plt.rcParams['axes.unicode_minus'] = False
            
            if self._title == "总任务数":
                self._show_task_trend_chart()
            elif self._title == "已完成":
                self._show_completion_trend_chart()
            elif self._title == "进行中":
                self._show_in_progress_chart()
            elif self._title == "逾期":
                self._show_overdue_analysis_chart()
            else:
                self._show_default_chart()
                
        except Exception as e:
            error_label = QLabel(f"图表加载失败: {str(e)}")
            error_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._chart_layout.addWidget(error_label)
            
    def _show_task_trend_chart(self):
        """显示任务创建趋势图"""
        from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
        from matplotlib.figure import Figure
        from collections import defaultdict
        from datetime import datetime, timedelta
        
        tasks = self.db.get_all_tasks()
        
        # 按日期统计任务创建数量（最近30天）
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30)
        
        daily_counts = defaultdict(int)
        for task in tasks:
            if task.created_at:
                try:
                    created = datetime.fromisoformat(task.created_at)
                    if start_date <= created <= end_date:
                        date_key = created.strftime("%m-%d")
                        daily_counts[date_key] += 1
                except:
                    pass
        
        # 生成完整日期序列
        labels = []
        values = []
        current = start_date
        while current <= end_date:
            key = current.strftime("%m-%d")
            labels.append(key)
            values.append(daily_counts.get(key, 0))
            current += timedelta(days=1)
        
        fig = Figure(figsize=(10, 6), dpi=100)
        fig.patch.set_facecolor('none')
        ax = fig.add_subplot(111)
        ax.set_facecolor('none')
        
        ax.plot(labels, values, marker='o', linewidth=2, markersize=4, color='#2196F3')
        ax.fill_between(range(len(labels)), values, alpha=0.3, color='#2196F3')
        ax.set_xlabel('日期', fontsize=11)
        ax.set_ylabel('新建任务数', fontsize=11)
        ax.set_title('近30天任务创建趋势', fontsize=14, fontweight='bold')
        ax.grid(True, alpha=0.3)
        
        # 每5天显示一个标签
        ax.set_xticks(range(0, len(labels), 5))
        ax.set_xticklabels([labels[i] for i in range(0, len(labels), 5)], rotation=45)
        
        fig.tight_layout()
        
        canvas = FigureCanvas(fig)
        self._chart_layout.addWidget(canvas)
        
    def _show_completion_trend_chart(self):
        """显示任务完成趋势图"""
        from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
        from matplotlib.figure import Figure
        from collections import defaultdict
        from datetime import datetime, timedelta
        
        tasks = self.db.get_all_tasks()
        
        # 按周统计完成情况（最近12周）
        weekly_completed = defaultdict(int)
        weekly_created = defaultdict(int)
        
        end_date = datetime.now()
        start_date = end_date - timedelta(weeks=12)
        
        for task in tasks:
            if task.created_at:
                try:
                    created = datetime.fromisoformat(task.created_at)
                    if created >= start_date:
                        week_key = created.strftime("%Y-W%W")
                        weekly_created[week_key] += 1
                except:
                    pass
                    
            if task.status == 'DONE' and task.updated_at:
                try:
                    updated = datetime.fromisoformat(task.updated_at)
                    if updated >= start_date:
                        week_key = updated.strftime("%Y-W%W")
                        weekly_completed[week_key] += 1
                except:
                    pass
        
        # 生成周序列
        labels = []
        completed_values = []
        created_values = []
        
        current = start_date
        while current <= end_date:
            week_key = current.strftime("%Y-W%W")
            labels.append(week_key)
            completed_values.append(weekly_completed.get(week_key, 0))
            created_values.append(weekly_created.get(week_key, 0))
            current += timedelta(weeks=1)
        
        fig = Figure(figsize=(10, 6), dpi=100)
        fig.patch.set_facecolor('none')
        ax = fig.add_subplot(111)
        ax.set_facecolor('none')
        
        x = range(len(labels))
        width = 0.35
        
        ax.bar([i - width/2 for i in x], created_values, width, label='新建任务', color='#2196F3', alpha=0.8)
        ax.bar([i + width/2 for i in x], completed_values, width, label='完成任务', color='#4CAF50', alpha=0.8)
        
        ax.set_xlabel('周', fontsize=11)
        ax.set_ylabel('任务数', fontsize=11)
        ax.set_title('周任务创建与完成情况对比', fontsize=14, fontweight='bold')
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=45, ha='right')
        ax.legend()
        ax.grid(True, alpha=0.3, axis='y')
        
        fig.tight_layout()
        
        canvas = FigureCanvas(fig)
        self._chart_layout.addWidget(canvas)
        
    def _show_in_progress_chart(self):
        """显示进行中任务分析"""
        from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
        from matplotlib.figure import Figure
        from collections import defaultdict
        
        tasks = self.db.get_all_tasks(status='IN_PROGRESS')
        projects = self.db.get_all_projects()
        project_map = {p.id: p.name for p in projects}
        
        # 按项目统计
        project_counts = defaultdict(int)
        for task in tasks:
            if task.project_id:
                project_counts[project_map.get(task.project_id, '未知')] += 1
            else:
                project_counts['未分配'] += 1
        
        # 按优先级统计
        priority_counts = defaultdict(int)
        priority_labels = {1: '低', 2: '中', 3: '高', 4: '紧急'}
        for task in tasks:
            priority_counts[priority_labels.get(task.priority, str(task.priority))] += 1
        
        fig = Figure(figsize=(12, 5), dpi=100)
        fig.patch.set_facecolor('none')
        
        # 左图：项目分布
        ax1 = fig.add_subplot(121)
        ax1.set_facecolor('none')
        
        if project_counts:
            labels1 = list(project_counts.keys())
            values1 = list(project_counts.values())
            colors1 = ['#2196F3', '#4CAF50', '#FF9800', '#F44336', '#9C27B0', '#00BCD4']
            
            ax1.pie(values1, labels=labels1, autopct='%1.1f%%', 
                   colors=colors1[:len(labels1)], startangle=90)
            ax1.set_title('进行中任务的项目分布', fontsize=12, fontweight='bold')
        
        # 右图：优先级分布
        ax2 = fig.add_subplot(122)
        ax2.set_facecolor('none')
        
        if priority_counts:
            labels2 = ['低', '中', '高', '紧急']
            values2 = [priority_counts.get(l, 0) for l in labels2]
            colors2 = ['#4CAF50', '#2196F3', '#FF9800', '#F44336']
            
            bars = ax2.bar(labels2, values2, color=colors2, alpha=0.8)
            ax2.set_xlabel('优先级', fontsize=11)
            ax2.set_ylabel('任务数', fontsize=11)
            ax2.set_title('进行中任务的优先级分布', fontsize=12, fontweight='bold')
            ax2.grid(True, alpha=0.3, axis='y')
            
            for bar, value in zip(bars, values2):
                if value > 0:
                    ax2.text(bar.get_x() + bar.get_width()/2., bar.get_height(),
                           f'{int(value)}', ha='center', va='bottom')
        
        fig.tight_layout()
        
        canvas = FigureCanvas(fig)
        self._chart_layout.addWidget(canvas)
        
    def _show_overdue_analysis_chart(self):
        """显示逾期任务分析"""
        from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
        from matplotlib.figure import Figure
        from collections import defaultdict
        from datetime import date
        
        all_tasks = self.db.get_all_tasks()
        today = date.today().isoformat()
        
        # 筛选逾期任务
        overdue_tasks = [t for t in all_tasks 
                        if t.due_date and t.due_date < today 
                        and t.status not in ['DONE', 'ARCHIVED']]
        
        projects = self.db.get_all_projects()
        project_map = {p.id: p.name for p in projects}
        
        # 按项目统计
        project_counts = defaultdict(int)
        for task in overdue_tasks:
            if task.project_id:
                project_counts[project_map.get(task.project_id, '未知')] += 1
            else:
                project_counts['未分配'] += 1
        
        # 按逾期天数统计
        days_overdue = defaultdict(int)
        for task in overdue_tasks:
            try:
                due = date.fromisoformat(task.due_date)
                days = (date.today() - due).days
                if days <= 7:
                    days_overdue['1周内'] += 1
                elif days <= 30:
                    days_overdue['1月内'] += 1
                else:
                    days_overdue['1月以上'] += 1
            except:
                pass
        
        fig = Figure(figsize=(12, 5), dpi=100)
        fig.patch.set_facecolor('none')
        
        # 左图：项目分布
        ax1 = fig.add_subplot(121)
        ax1.set_facecolor('none')
        
        if project_counts:
            labels1 = list(project_counts.keys())
            values1 = list(project_counts.values())
            colors1 = ['#F44336', '#FF5722', '#FF9800', '#FFC107', '#795548']
            
            ax1.pie(values1, labels=labels1, autopct='%1.1f%%',
                   colors=colors1[:len(labels1)], startangle=90)
            ax1.set_title('逾期任务的项目分布', fontsize=12, fontweight='bold')
        
        # 右图：逾期天数分布
        ax2 = fig.add_subplot(122)
        ax2.set_facecolor('none')
        
        if days_overdue:
            labels2 = ['1周内', '1月内', '1月以上']
            values2 = [days_overdue.get(l, 0) for l in labels2]
            colors2 = ['#FFC107', '#FF9800', '#F44336']
            
            bars = ax2.bar(labels2, values2, color=colors2, alpha=0.8)
            ax2.set_xlabel('逾期时长', fontsize=11)
            ax2.set_ylabel('任务数', fontsize=11)
            ax2.set_title('逾期任务时长分布', fontsize=12, fontweight='bold')
            ax2.grid(True, alpha=0.3, axis='y')
            
            for bar, value in zip(bars, values2):
                if value > 0:
                    ax2.text(bar.get_x() + bar.get_width()/2., bar.get_height(),
                           f'{int(value)}', ha='center', va='bottom')
        
        # 添加统计信息
        total_overdue = len(overdue_tasks)
        fig.suptitle(f'逾期任务分析 - 共 {total_overdue} 个逾期任务', 
                    fontsize=14, fontweight='bold', y=0.98)
        
        fig.tight_layout(rect=[0, 0, 1, 0.95])
        
        canvas = FigureCanvas(fig)
        self._chart_layout.addWidget(canvas)
        
    def _show_default_chart(self):
        """显示默认图表"""
        label = QLabel("暂无详细数据")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("font-size: 16px; color: #999;")
        self._chart_layout.addWidget(label)
        
    def keyPressEvent(self, event):
        """ESC 键关闭对话框"""
        if event.key() == Qt.Key.Key_Escape:
            self.accept()
        super().keyPressEvent(event)
        
    def mousePressEvent(self, event):
        """点击空白处关闭"""
        # 如果点击的是对话框本身（不是子控件），则关闭
        if event.button() == Qt.MouseButton.LeftButton:
            child = self.childAt(event.pos())
            if child is None or child == self:
                self.accept()
        super().mousePressEvent(event)
