# TaskFlow - 个人项目与任务管理桌面应用

基于 Python + PyQt6 构建的现代化桌面任务管理工具，支持项目管理、看板视图、日历视图和数据仪表盘。

## 功能特性

- **仪表盘**: 任务统计卡片、今日待办、最近活动、项目进度一览
- **项目管理**: 项目卡片网格展示，支持创建/编辑/删除
- **看板视图**: 四列看板 (待办/进行中/已完成/已归档)，支持拖拽切换状态
- **日历视图**: 月历网格展示任务截止日期，逾期任务红色高亮
- **标签系统**: 任务支持多标签，标签可自定义颜色
- **全局搜索**: 按任务标题、标签、项目名搜索
- **主题切换**: 深色/浅色两套主题，一键切换
- **系统托盘**: 关闭窗口最小化到托盘

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 启动应用
python main.py
```

## 技术栈

- Python 3.10+
- PyQt6
- SQLite (内置 sqlite3)

## 项目结构

```
taskflow/
├── main.py                  # 应用入口
├── database/
│   ├── db_manager.py        # 数据库 CRUD
│   └── models.py            # 数据模型
├── ui/
│   ├── main_window.py       # 主窗口
│   ├── dashboard_view.py    # 仪表盘
│   ├── project_view.py      # 项目列表
│   ├── kanban_view.py       # 看板
│   ├── calendar_view.py     # 日历
│   ├── task_dialog.py       # 任务对话框
│   ├── project_dialog.py    # 项目对话框
│   └── search_bar.py        # 搜索组件
├── widgets/
│   ├── task_card.py          # 任务卡片
│   ├── stat_card.py          # 统计卡片
│   ├── sidebar.py            # 侧边栏
│   ├── tag_widget.py         # 标签组件
│   └── calendar_cell.py      # 日历单元格
├── utils/
│   ├── theme.py              # 主题管理
│   └── constants.py          # 常量定义
└── resources/styles/
    ├── dark.qss              # 深色主题
    └── light.qss             # 浅色主题
```
