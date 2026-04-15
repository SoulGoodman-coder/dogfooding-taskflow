import io
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
import numpy as np
from typing import List, Dict, Any, Optional
import warnings

warnings.filterwarnings('ignore', category=UserWarning)

plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'DejaVu Sans']
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['axes.unicode_minus'] = False


class ChartGenerator:
    def __init__(self, dark_mode: bool = False):
        self.dark_mode = dark_mode
        if dark_mode:
            plt.style.use('dark_background')
            self.bg_color = '#1e1e2e'
            self.text_color = '#cdd6f4'
            self.grid_color = '#45475a'
        else:
            plt.style.use('default')
            self.bg_color = '#ffffff'
            self.text_color = '#1e1e2e'
            self.grid_color = '#e5e7eb'

    def _create_figure(self, width: int = 8, height: int = 5) -> Figure:
        fig = Figure(figsize=(width, height), dpi=100, facecolor=self.bg_color)
        return fig

    def _save_to_buffer(self, fig: Figure) -> io.BytesIO:
        canvas = FigureCanvasAgg(fig)
        canvas.draw()
        buf = io.BytesIO()
        fig.savefig(buf, format='png', bbox_inches='tight', facecolor=fig.get_facecolor())
        buf.seek(0)
        plt.close(fig)
        return buf

    def plot_trend_chart(self, data: List[Dict[str, Any]], title: str = "任务完成趋势") -> io.BytesIO:
        fig = self._create_figure(10, 6)
        ax = fig.add_subplot(111)
        
        periods = [d['period'] for d in data]
        totals = [d['total'] for d in data]
        completed = [d['completed'] for d in data]
        
        x = np.arange(len(periods))
        width = 0.35
        
        ax.bar(x - width/2, totals, width, label='创建任务', color='#89b4fa', alpha=0.7)
        ax.bar(x + width/2, completed, width, label='完成任务', color='#a6e3a1', alpha=0.7)
        
        ax.plot(x, completed, color='#a6e3a1', marker='o', linewidth=2)
        
        ax.set_xlabel('时间段', color=self.text_color)
        ax.set_ylabel('任务数量', color=self.text_color)
        ax.set_title(title, color=self.text_color, fontsize=14, pad=20)
        ax.set_xticks(x)
        ax.set_xticklabels(periods, rotation=45)
        ax.legend()
        ax.grid(True, alpha=0.3, color=self.grid_color)
        ax.tick_params(colors=self.text_color)
        
        return self._save_to_buffer(fig)

    def plot_project_pie_chart(self, data: List[Dict[str, Any]], title: str = "项目任务分布") -> io.BytesIO:
        fig = self._create_figure(8, 8)
        ax = fig.add_subplot(111)
        
        labels = [d['name'] for d in data]
        sizes = [d['count'] for d in data]
        colors = [d['color'] for d in data]
        
        wedges, texts, autotexts = ax.pie(
            sizes, labels=labels, colors=colors, autopct='%1.1f%%',
            startangle=90, textprops={'color': self.text_color}
        )
        ax.axis('equal')
        ax.set_title(title, color=self.text_color, fontsize=14, pad=20)
        
        return self._save_to_buffer(fig)

    def plot_priority_bar_chart(self, data: List[Dict[str, Any]], title: str = "优先级分布") -> io.BytesIO:
        fig = self._create_figure(8, 6)
        ax = fig.add_subplot(111)
        
        priorities = [d['priority'] for d in data]
        counts = [d['count'] for d in data]
        colors = [d['color'] for d in data]
        
        bars = ax.bar(priorities, counts, color=colors, alpha=0.8, edgecolor='white')
        
        for bar in bars:
            height = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width()/2., height,
                f'{int(height)}', ha='center', va='bottom',
                color=self.text_color
            )
        
        ax.set_xlabel('优先级', color=self.text_color)
        ax.set_ylabel('任务数量', color=self.text_color)
        ax.set_title(title, color=self.text_color, fontsize=14, pad=20)
        ax.grid(True, alpha=0.3, axis='y', color=self.grid_color)
        ax.tick_params(colors=self.text_color)
        
        return self._save_to_buffer(fig)

    def plot_overdue_gauge(self, data: Dict[str, Any], title: str = "逾期率统计") -> io.BytesIO:
        fig = self._create_figure(8, 5)
        ax = fig.add_subplot(111)
        
        rate = data['rate']
        overdue = data['overdue']
        on_time = data['on_time']
        
        colors = ['#f38ba8' if rate > 20 else '#fab387' if rate > 10 else '#a6e3a1']
        
        ax.barh(['任务状态'], [on_time], color='#a6e3a1', label='按时', alpha=0.8)
        ax.barh(['任务状态'], [overdue], left=[on_time], color='#f38ba8', label='逾期', alpha=0.8)
        
        ax.set_xlabel('任务数量', color=self.text_color)
        ax.set_title(f"{title} - 逾期率: {rate}%", color=self.text_color, fontsize=14, pad=20)
        ax.legend()
        ax.grid(True, alpha=0.3, axis='x', color=self.grid_color)
        ax.tick_params(colors=self.text_color)
        
        text_color = '#f38ba8' if rate > 20 else '#fab387' if rate > 10 else '#a6e3a1'
        ax.text(
            0.5, 1.08,
            f"逾期: {overdue} 项  |  按时: {on_time} 项",
            ha='center', va='center', transform=ax.transAxes,
            color=self.text_color, fontsize=12
        )
        
        return self._save_to_buffer(fig)

    def plot_completion_trend_line(self, data: List[Dict[str, Any]], title: str = "完成趋势") -> io.BytesIO:
        fig = self._create_figure(10, 6)
        ax = fig.add_subplot(111)
        
        periods = [d['period'] for d in data]
        completion_rates = []
        for d in data:
            if d['total'] > 0:
                rate = (d['completed'] / d['total']) * 100
            else:
                rate = 0
            completion_rates.append(rate)
        
        ax.plot(periods, completion_rates, color='#cba6f7', marker='o', linewidth=3, markersize=8)
        ax.fill_between(periods, completion_rates, alpha=0.3, color='#cba6f7')
        
        ax.set_xlabel('时间段', color=self.text_color)
        ax.set_ylabel('完成率 (%)', color=self.text_color)
        ax.set_title(title, color=self.text_color, fontsize=14, pad=20)
        ax.grid(True, alpha=0.3, color=self.grid_color)
        ax.tick_params(colors=self.text_color)
        ax.set_ylim(0, 100)
        
        for i, rate in enumerate(completion_rates):
            ax.text(i, rate + 3, f'{rate:.1f}%', ha='center', color=self.text_color)
        
        return self._save_to_buffer(fig)
