import re
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QSplitter,
    QToolBar, QPushButton, QLabel, QFileDialog, QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QAction, QIcon, QFont


class MarkdownEditor(QWidget):
    """Markdown 编辑器组件 - 左侧编辑 + 右侧实时预览"""
    
    content_changed = pyqtSignal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._content = ""
        self._build_ui()
        
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # 工具栏
        self._toolbar = self._create_toolbar()
        layout.addWidget(self._toolbar)
        
        # 分割器 - 左右分屏
        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # 左侧编辑区
        self._edit = QTextEdit()
        self._edit.setPlaceholderText("在此输入 Markdown 内容...")
        font = QFont("Consolas", 11)
        self._edit.setFont(font)
        self._edit.textChanged.connect(self._on_text_changed)
        
        # 右侧预览区
        self._preview = QTextEdit()
        self._preview.setReadOnly(True)
        self._preview.setPlaceholderText("预览区域")
        
        self._splitter.addWidget(self._edit)
        self._splitter.addWidget(self._preview)
        self._splitter.setSizes([400, 400])
        self._splitter.setStretchFactor(0, 1)
        self._splitter.setStretchFactor(1, 1)
        
        layout.addWidget(self._splitter)
        
    def _create_toolbar(self) -> QToolBar:
        toolbar = QToolBar()
        toolbar.setMovable(False)
        
        # 加粗
        bold_btn = QPushButton("B")
        bold_btn.setToolTip("加粗 (Ctrl+B)")
        bold_btn.setFixedSize(28, 28)
        bold_btn.setStyleSheet("font-weight: bold;")
        bold_btn.clicked.connect(self._insert_bold)
        toolbar.addWidget(bold_btn)
        
        # 斜体
        italic_btn = QPushButton("I")
        italic_btn.setToolTip("斜体 (Ctrl+I)")
        italic_btn.setFixedSize(28, 28)
        italic_btn.setStyleSheet("font-style: italic;")
        italic_btn.clicked.connect(self._insert_italic)
        toolbar.addWidget(italic_btn)
        
        toolbar.addSeparator()
        
        # 标题
        h1_btn = QPushButton("H1")
        h1_btn.setToolTip("一级标题")
        h1_btn.setFixedSize(32, 28)
        h1_btn.clicked.connect(lambda: self._insert_heading(1))
        toolbar.addWidget(h1_btn)
        
        h2_btn = QPushButton("H2")
        h2_btn.setToolTip("二级标题")
        h2_btn.setFixedSize(32, 28)
        h2_btn.clicked.connect(lambda: self._insert_heading(2))
        toolbar.addWidget(h2_btn)
        
        h3_btn = QPushButton("H3")
        h3_btn.setToolTip("三级标题")
        h3_btn.setFixedSize(32, 28)
        h3_btn.clicked.connect(lambda: self._insert_heading(3))
        toolbar.addWidget(h3_btn)
        
        toolbar.addSeparator()
        
        # 列表
        ul_btn = QPushButton("• 列表")
        ul_btn.setToolTip("无序列表")
        ul_btn.setFixedSize(50, 28)
        ul_btn.clicked.connect(self._insert_unordered_list)
        toolbar.addWidget(ul_btn)
        
        ol_btn = QPushButton("1. 列表")
        ol_btn.setToolTip("有序列表")
        ol_btn.setFixedSize(50, 28)
        ol_btn.clicked.connect(self._insert_ordered_list)
        toolbar.addWidget(ol_btn)
        
        toolbar.addSeparator()
        
        # 代码
        code_btn = QPushButton("</>")
        code_btn.setToolTip("代码块")
        code_btn.setFixedSize(36, 28)
        code_btn.clicked.connect(self._insert_code_block)
        toolbar.addWidget(code_btn)
        
        # 引用
        quote_btn = QPushButton('" 引用')
        quote_btn.setToolTip("引用")
        quote_btn.setFixedSize(40, 28)
        quote_btn.clicked.connect(self._insert_quote)
        toolbar.addWidget(quote_btn)
        
        toolbar.addSeparator()
        
        # 链接
        link_btn = QPushButton("🔗 链接")
        link_btn.setToolTip("插入链接")
        link_btn.setFixedSize(50, 28)
        link_btn.clicked.connect(self._insert_link)
        toolbar.addWidget(link_btn)
        
        # 表格
        table_btn = QPushButton("⊞ 表格")
        table_btn.setToolTip("插入表格")
        table_btn.setFixedSize(50, 28)
        table_btn.clicked.connect(self._insert_table)
        toolbar.addWidget(table_btn)
        
        toolbar.addSeparator()
        
        # 分隔线
        hr_btn = QPushButton("— 分隔线")
        hr_btn.setToolTip("插入分隔线")
        hr_btn.setFixedSize(60, 28)
        hr_btn.clicked.connect(self._insert_horizontal_rule)
        toolbar.addWidget(hr_btn)
        
        return toolbar
    
    def _on_text_changed(self):
        self._content = self._edit.toPlainText()
        self._update_preview()
        self.content_changed.emit(self._content)
    
    def _update_preview(self):
        html = self._markdown_to_html(self._content)
        self._preview.setHtml(html)
    
    def _markdown_to_html(self, text: str) -> str:
        """简单的 Markdown 转 HTML"""
        if not text:
            return ""
        
        html = text
        
        # 转义 HTML 特殊字符
        html = html.replace("&", "&amp;")
        html = html.replace("<", "&lt;")
        html = html.replace(">", "&gt;")
        
        # 代码块 (```code```)
        def code_block_replacer(match):
            lang = match.group(1) or ""
            code = match.group(2)
            return f'<pre style="background:#f5f5f5;padding:10px;border-radius:4px;overflow-x:auto;"><code style="font-family:Consolas,monospace;">{code}</code></pre>'
        
        html = re.sub(r'```(\w*)?\n(.*?)```', code_block_replacer, html, flags=re.DOTALL)
        
        # 行内代码 (`code`)
        html = re.sub(r'`([^`]+)`', r'<code style="background:#f5f5f5;padding:2px 4px;border-radius:3px;font-family:Consolas,monospace;">\1</code>', html)
        
        # 标题
        html = re.sub(r'^###### (.*?)$', r'<h6 style="margin:8px 0;">\1</h6>', html, flags=re.MULTILINE)
        html = re.sub(r'^##### (.*?)$', r'<h5 style="margin:8px 0;">\1</h5>', html, flags=re.MULTILINE)
        html = re.sub(r'^#### (.*?)$', r'<h4 style="margin:8px 0;">\1</h4>', html, flags=re.MULTILINE)
        html = re.sub(r'^### (.*?)$', r'<h3 style="margin:10px 0;">\1</h3>', html, flags=re.MULTILINE)
        html = re.sub(r'^## (.*?)$', r'<h2 style="margin:12px 0;">\1</h2>', html, flags=re.MULTILINE)
        html = re.sub(r'^# (.*?)$', r'<h1 style="margin:14px 0;">\1</h1>', html, flags=re.MULTILINE)
        
        # 粗体和斜体
        html = re.sub(r'\*\*\*(.+?)\*\*\*', r'<strong><em>\1</em></strong>', html)
        html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
        html = re.sub(r'\*(.+?)\*', r'<em>\1</em>', html)
        html = re.sub(r'___(.+?)___', r'<strong><em>\1</em></strong>', html)
        html = re.sub(r'__(.+?)__', r'<strong>\1</strong>', html)
        html = re.sub(r'_(.+?)_', r'<em>\1</em>', html)
        
        # 删除线
        html = re.sub(r'~~(.+?)~~', r'<del>\1</del>', html)
        
        # 引用
        def quote_replacer(match):
            lines = match.group(1).strip().split('\n')
            content = '<br>'.join(line.lstrip('>').strip() for line in lines)
            return f'<blockquote style="border-left:4px solid #ddd;padding-left:10px;margin:10px 0;color:#666;">{content}</blockquote>'
        
        html = re.sub(r'(^>.*(?:\n>.*)*)', quote_replacer, html, flags=re.MULTILINE)
        
        # 无序列表
        def ul_replacer(match):
            items = match.group(0).strip().split('\n')
            lis = ''.join(f'<li style="margin:4px 0;">{item.lstrip("- *+").strip()}</li>' for item in items if item.strip())
            return f'<ul style="margin:10px 0;padding-left:20px;">{lis}</ul>'
        
        html = re.sub(r'(^[\s]*[-\*\+] .*$(?:\n[\s]*[-\*\+] .*)*)', ul_replacer, html, flags=re.MULTILINE)
        
        # 有序列表
        def ol_replacer(match):
            items = match.group(0).strip().split('\n')
            lis_items = []
            for item in items:
                if item.strip():
                    cleaned = re.sub(r'^\d+\.\s*', '', item)
                    lis_items.append(f'<li style="margin:4px 0;">{cleaned}</li>')
            lis = ''.join(lis_items)
            return f'<ol style="margin:10px 0;padding-left:20px;">{lis}</ol>'
        
        html = re.sub(r'(^[\s]*\d+\. .*$(?:\n[\s]*\d+\. .*)*)', ol_replacer, html, flags=re.MULTILINE)
        
        # 链接
        html = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2" style="color:#2196F3;text-decoration:none;">\1</a>', html)
        
        # 图片
        html = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', r'<img src="\2" alt="\1" style="max-width:100%;">', html)
        
        # 分隔线
        html = re.sub(r'^---+$', '<hr style="border:none;border-top:1px solid #ddd;margin:16px 0;">', html, flags=re.MULTILINE)
        html = re.sub(r'^\*\*\*+$', '<hr style="border:none;border-top:1px solid #ddd;margin:16px 0;">', html, flags=re.MULTILINE)
        
        # 表格
        def table_replacer(match):
            lines = match.group(0).strip().split('\n')
            if len(lines) < 2:
                return match.group(0)
            
            # 解析表头
            headers = [cell.strip() for cell in lines[0].split('|') if cell.strip()]
            
            # 跳过分隔行
            rows = []
            for line in lines[2:]:
                cells = [cell.strip() for cell in line.split('|') if cell.strip()]
                if cells:
                    rows.append(cells)
            
            # 构建 HTML 表格
            thead = ''.join(f'<th style="border:1px solid #ddd;padding:8px;background:#f5f5f5;">{h}</th>' for h in headers)
            tbody = ''
            for row in rows:
                tds = ''.join(f'<td style="border:1px solid #ddd;padding:8px;">{cell}</td>' for cell in row)
                tbody += f'<tr>{tds}</tr>'
            
            return f'<table style="border-collapse:collapse;margin:10px 0;width:100%;"><thead><tr>{thead}</tr></thead><tbody>{tbody}</tbody></table>'
        
        html = re.sub(r'(^\|.*\|$\n^\|[-:\s|]+\|$\n(?:^\|.*\|$\n?)*)', table_replacer, html, flags=re.MULTILINE)
        
        # 段落和换行
        paragraphs = html.split('\n\n')
        new_paragraphs = []
        for p in paragraphs:
            p = p.strip()
            if p and not p.startswith('<') and not p.startswith('<'):
                p = f'<p style="margin:10px 0;line-height:1.6;">{p}</p>'
            new_paragraphs.append(p)
        html = '\n\n'.join(new_paragraphs)
        
        # 简单的换行处理
        html = html.replace('\n', '<br>')
        
        # 包装样式
        html = f'''
        <style>
            body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; 
                   font-size: 14px; line-height: 1.6; color: #333; padding: 10px; }}
            a:hover {{ text-decoration: underline; }}
            pre {{ background: #f8f8f8; padding: 12px; border-radius: 4px; overflow-x: auto; }}
            code {{ font-family: Consolas, Monaco, "Courier New", monospace; font-size: 13px; }}
            blockquote {{ margin: 10px 0; padding: 10px 15px; background: #f9f9f9; border-left: 4px solid #ddd; }}
            table {{ border-collapse: collapse; width: 100%; margin: 10px 0; }}
            th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
            th {{ background: #f5f5f5; }}
            img {{ max-width: 100%; height: auto; }}
        </style>
        <body>{html}</body>
        '''
        
        return html
    
    def _insert_bold(self):
        self._insert_wrap("**", "**")
    
    def _insert_italic(self):
        self._insert_wrap("*", "*")
    
    def _insert_heading(self, level: int):
        prefix = "#" * level + " "
        cursor = self._edit.textCursor()
        cursor.movePosition(cursor.MoveOperation.StartOfLine)
        cursor.insertText(prefix)
    
    def _insert_unordered_list(self):
        cursor = self._edit.textCursor()
        cursor.insertText("- ")
    
    def _insert_ordered_list(self):
        cursor = self._edit.textCursor()
        cursor.insertText("1. ")
    
    def _insert_code_block(self):
        self._insert_wrap("```\n", "\n```")
    
    def _insert_quote(self):
        cursor = self._edit.textCursor()
        cursor.insertText("> ")
    
    def _insert_link(self):
        self._insert_wrap("[", "](url)")
    
    def _insert_table(self):
        table_md = """| 列1 | 列2 | 列3 |
|-----|-----|-----|
| 内容1 | 内容2 | 内容3 |
| 内容4 | 内容5 | 内容6 |"""
        cursor = self._edit.textCursor()
        cursor.insertText(table_md)
    
    def _insert_horizontal_rule(self):
        cursor = self._edit.textCursor()
        cursor.insertText("\n---\n")
    
    def _insert_wrap(self, prefix: str, suffix: str):
        cursor = self._edit.textCursor()
        if cursor.hasSelection():
            selected = cursor.selectedText()
            cursor.insertText(f"{prefix}{selected}{suffix}")
        else:
            cursor.insertText(f"{prefix}{suffix}")
            # 将光标移回中间
            for _ in range(len(suffix)):
                cursor.movePosition(cursor.MoveOperation.Left)
            self._edit.setTextCursor(cursor)
    
    def get_content(self) -> str:
        return self._edit.toPlainText()
    
    def set_content(self, content: str):
        self._edit.setPlainText(content)
        self._content = content
        self._update_preview()
    
    def clear(self):
        self._edit.clear()
        self._content = ""
