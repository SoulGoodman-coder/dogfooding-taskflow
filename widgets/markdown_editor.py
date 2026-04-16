import re
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter, QTextEdit,
    QPushButton, QToolBar, QLabel, QFileDialog, QMessageBox,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QTextCursor, QAction, QKeySequence, QShortcut
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEngineSettings


class MarkdownEditor(QWidget):
    content_changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._preview_html = ""
        self._build_ui()
        self._connect_signals()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        toolbar_widget = QWidget()
        toolbar_layout = QHBoxLayout(toolbar_widget)
        toolbar_layout.setContentsMargins(4, 4, 4, 4)
        toolbar_layout.setSpacing(4)

        actions_data = [
            ("B", "加粗 (Ctrl+B)", self._insert_bold),
            ("I", "斜体 (Ctrl+I)", self._insert_italic),
            ("U", "下划线", self._insert_underline),
            ("—", "分割线", self._insert_hr),
            ("H1", "一级标题", lambda: self._insert_heading(1)),
            ("H2", "二级标题", lambda: self._insert_heading(2)),
            ("H3", "三级标题", lambda: self._insert_heading(3)),
            ("•", "无序列表", self._insert_bullet_list),
            ("1.", "有序列表", self._insert_numbered_list),
            ("</>", "代码块", self._insert_code_block),
            ("链接", "插入链接", self._insert_link),
            ("图片", "插入图片", self._insert_image),
            ("表格", "插入表格", self._insert_table),
        ]

        for text, tooltip, callback in actions_data:
            btn = QPushButton(text)
            btn.setToolTip(tooltip)
            btn.setMinimumSize(36, 28)
            btn.setMaximumSize(60, 28)
            btn.clicked.connect(callback)
            toolbar_layout.addWidget(btn)

        toolbar_layout.addStretch()

        layout.addWidget(toolbar_widget)

        splitter = QSplitter(Qt.Orientation.Horizontal)

        self._editor = QTextEdit()
        self._editor.setAcceptRichText(False)
        self._editor.setFont(QFont("Consolas", 11))
        self._editor.setPlaceholderText("在此输入 Markdown 内容...")
        splitter.addWidget(self._editor)

        self._preview = QWebEngineView()
        self._preview.setMinimumWidth(200)
        settings = self._preview.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        splitter.addWidget(self._preview)

        splitter.setSizes([500, 500])

        layout.addWidget(splitter)

    def _connect_signals(self):
        self._editor.textChanged.connect(self._on_text_changed)
        self._editor.textChanged.connect(self.content_changed)

        shortcut_bold = QShortcut(QKeySequence("Ctrl+B"), self)
        shortcut_bold.activated.connect(self._insert_bold)
        shortcut_italic = QShortcut(QKeySequence("Ctrl+I"), self)
        shortcut_italic.activated.connect(self._insert_italic)

    def _on_text_changed(self):
        md_text = self._editor.toPlainText()
        html = self._markdown_to_html(md_text)
        self._preview.setHtml(html)

    def _markdown_to_html(self, md_text: str) -> str:
        html = md_text

        html = re.sub(r'^### (.+)$', r'<h3>\1</h3>', html, flags=re.MULTILINE)
        html = re.sub(r'^## (.+)$', r'<h2>\1</h2>', html, flags=re.MULTILINE)
        html = re.sub(r'^# (.+)$', r'<h1>\1</h1>', html, flags=re.MULTILINE)

        html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
        html = re.sub(r'\*(.+?)\*', r'<em>\1</em>', html)
        html = re.sub(r'__(.+?)__', r'<strong>\1</strong>', html)
        html = re.sub(r'_(.+?)_', r'<em>\1</em>', html)

        html = re.sub(r'^\- (.+)$', r'<li>\1</li>', html, flags=re.MULTILINE)
        html = re.sub(r'(<li>.*</li>\n?)+', r'<ul>\g<0></ul>', html)

        html = re.sub(r'^\d+\. (.+)$', r'<li>\1</li>', html, flags=re.MULTILINE)

        html = re.sub(r'^---$', r'<hr>', html, flags=re.MULTILINE)

        html = re.sub(r'`([^`]+)`', r'<code>\1</code>', html)

        html = re.sub(r'```(\w*)\n(.*?)```', r'<pre><code class="\1">\2</code></pre>', html, flags=re.DOTALL)

        html = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', html)

        html = re.sub(r'!\[([^\]]*)\]\(([^)]+)\)', r'<img src="\2" alt="\1">', html)

        lines = html.split('\n')
        result = []
        in_paragraph = False
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith('<'):
                if not in_paragraph:
                    result.append('<p>')
                    in_paragraph = True
                result.append(stripped)
            else:
                if in_paragraph:
                    result.append('</p>')
                    in_paragraph = False
                result.append(line)
        if in_paragraph:
            result.append('</p>')
        html = '\n'.join(result)

        return self._wrap_html(html)

    def _wrap_html(self, body: str) -> str:
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <style>
                body {{
                    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                    font-size: 14px;
                    line-height: 1.6;
                    padding: 16px;
                    color: #cdd6f4;
                    background-color: #1e1e2e;
                }}
                h1, h2, h3 {{
                    color: #89b4fa;
                    margin-top: 24px;
                    margin-bottom: 16px;
                }}
                h1 {{ font-size: 28px; border-bottom: 2px solid #45475a; padding-bottom: 8px; }}
                h2 {{ font-size: 22px; }}
                h3 {{ font-size: 18px; }}
                code {{
                    background-color: #313244;
                    padding: 2px 6px;
                    border-radius: 4px;
                    font-family: 'Consolas', monospace;
                    color: #f38ba8;
                }}
                pre {{
                    background-color: #313244;
                    padding: 12px;
                    border-radius: 8px;
                    overflow-x: auto;
                }}
                pre code {{
                    background: none;
                    padding: 0;
                }}
                blockquote {{
                    border-left: 4px solid #89b4fa;
                    margin-left: 0;
                    padding-left: 16px;
                    color: #a6adc8;
                }}
                a {{
                    color: #89b4fa;
                    text-decoration: none;
                }}
                a:hover {{
                    text-decoration: underline;
                }}
                ul, ol {{
                    padding-left: 24px;
                }}
                li {{
                    margin-bottom: 4px;
                }}
                hr {{
                    border: none;
                    border-top: 1px solid #45475a;
                    margin: 24px 0;
                }}
                table {{
                    border-collapse: collapse;
                    width: 100%;
                    margin: 16px 0;
                }}
                th, td {{
                    border: 1px solid #45475a;
                    padding: 8px 12px;
                    text-align: left;
                }}
                th {{
                    background-color: #313244;
                    font-weight: bold;
                }}
                img {{
                    max-width: 100%;
                    height: auto;
                }}
            </style>
        </head>
        <body>
            {body}
        </body>
        </html>
        """

    def _insert_at_cursor(self, before: str, after: str = ""):
        cursor = self._editor.textCursor()
        selected = cursor.selectedText()
        cursor.insertText(f"{before}{selected}{after}")

    def _insert_bold(self):
        self._insert_at_cursor("**", "**")

    def _insert_italic(self):
        self._insert_at_cursor("*", "*")

    def _insert_underline(self):
        self._insert_at_cursor("<u>", "</u>")

    def _insert_heading(self, level: int):
        prefix = "#" * level + " "
        cursor = self._editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.StartOfLine)
        cursor.insertText(prefix)

    def _insert_bullet_list(self):
        cursor = self._editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.StartOfLine)
        cursor.insertText("- ")

    def _insert_numbered_list(self):
        cursor = self._editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.StartOfLine)
        cursor.insertText("1. ")

    def _insert_code_block(self):
        self._insert_at_cursor("```\n", "\n```")

    def _insert_link(self):
        self._insert_at_cursor("[", "](url)")

    def _insert_image(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择图片", "", "图片文件 (*.png *.jpg *.jpeg *.gif *.bmp)"
        )
        if file_path:
            cursor = self._editor.textCursor()
            cursor.insertText(f"![image]({file_path})")

    def _insert_hr(self):
        cursor = self._editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.EndOfLine)
        cursor.insertText("\n\n---\n\n")

    def _insert_table(self):
        table_md = """
| 列1 | 列2 | 列3 |
|-----|-----|-----|
| 内容 | 内容 | 内容 |
| 内容 | 内容 | 内容 |
"""
        cursor = self._editor.textCursor()
        cursor.insertText(table_md.strip())

    def get_content(self) -> str:
        return self._editor.toPlainText()

    def set_content(self, content: str):
        self._editor.setPlainText(content)

    def clear(self):
        self._editor.clear()
