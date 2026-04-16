from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QSplitter,
    QPushButton, QFrame, QTextBrowser,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QTextCursor, QIcon
import markdown


class MarkdownEditor(QWidget):
    content_changed = pyqtSignal(str)

    TOOLS = [
        ("B", "bold", "加粗"),
        ("I", "italic", "斜体"),
        ("S", "strikethrough", "删除线"),
        ("H1", "h1", "标题 1"),
        ("H2", "h2", "标题 2"),
        ("H3", "h3", "标题 3"),
        ("•", "ul", "无序列表"),
        ("1.", "ol", "有序列表"),
        ("[]", "todo", "待办列表"),
        ("`", "code", "行内代码"),
        ("```", "codeblock", "代码块"),
        ("|", "table", "表格"),
        ("[]()", "link", "链接"),
        ("!", "image", "图片"),
        (">", "quote", "引用"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        toolbar = QFrame()
        toolbar.setObjectName("editorToolbar")
        toolbar.setStyleSheet("""
            QFrame#editorToolbar {
                border-bottom: 1px solid #45475a;
                padding: 4px;
            }
            QPushButton {
                min-width: 28px;
                min-height: 28px;
                padding: 2px 6px;
                border: none;
                border-radius: 4px;
                background: transparent;
                font-weight: bold;
            }
            QPushButton:hover {
                background: #45475a;
            }
        """)
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(8, 4, 8, 4)
        toolbar_layout.setSpacing(4)

        for label, action, tooltip in self.TOOLS:
            btn = QPushButton(label)
            btn.setToolTip(tooltip)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, a=action: self._apply_format(a))
            toolbar_layout.addWidget(btn)

        toolbar_layout.addStretch()
        layout.addWidget(toolbar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(2)
        splitter.setStyleSheet("QSplitter::handle { background: #45475a; }")

        self._edit = QTextEdit()
        self._edit.setPlaceholderText("在此输入 Markdown 内容...")
        self._edit.setFont(QFont("Consolas", 10))
        self._edit.textChanged.connect(self._on_content_changed)
        splitter.addWidget(self._edit)

        self._preview = QTextBrowser()
        self._preview.setOpenExternalLinks(True)
        splitter.addWidget(self._preview)

        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)

        layout.addWidget(splitter)

    def _on_content_changed(self):
        md = self._edit.toPlainText()
        html = self._render_markdown(md)
        self._preview.setHtml(html)
        self.content_changed.emit(md)

    def _render_markdown(self, md: str) -> str:
        html = markdown.markdown(md, extensions=['tables', 'fenced_code'])
        return f"""
        <style>
            body {{
                font-family: 'Segoe UI', sans-serif;
                font-size: 14px;
                line-height: 1.6;
                padding: 16px;
                color: #cdd6f4;
                background: #1e1e2e;
            }}
            h1, h2, h3 {{
                color: #89b4fa;
                border-bottom: 1px solid #45475a;
                padding-bottom: 8px;
            }}
            code {{
                background: #313244;
                padding: 2px 6px;
                border-radius: 4px;
                font-family: Consolas, monospace;
            }}
            pre {{
                background: #313244;
                padding: 12px;
                border-radius: 8px;
                overflow-x: auto;
            }}
            pre code {{
                background: transparent;
                padding: 0;
            }}
            table {{
                border-collapse: collapse;
                width: 100%;
                margin: 12px 0;
            }}
            th, td {{
                border: 1px solid #45475a;
                padding: 8px 12px;
                text-align: left;
            }}
            th {{
                background: #45475a;
            }}
            blockquote {{
                border-left: 4px solid #89b4fa;
                padding-left: 16px;
                margin: 12px 0;
                color: #a6adc8;
            }}
            a {{
                color: #89b4fa;
            }}
            ul, ol {{
                padding-left: 24px;
            }}
            li {{
                margin: 4px 0;
            }}
        </style>
        {html}
        """

    def _apply_format(self, action: str):
        cursor = self._edit.textCursor()
        selected = cursor.selectedText()

        formats = {
            "bold": ("**", "**", "粗体文字"),
            "italic": ("*", "*", "斜体文字"),
            "strikethrough": ("~~", "~~", "删除线文字"),
            "h1": ("# ", "", "一级标题"),
            "h2": ("## ", "", "二级标题"),
            "h3": ("### ", "", "三级标题"),
            "ul": ("- ", "", "列表项"),
            "ol": ("1. ", "", "列表项"),
            "todo": ("- [ ] ", "", "待办事项"),
            "code": ("`", "`", "代码"),
            "codeblock": ("```\n", "\n```", "代码"),
            "table": ("| 列1 | 列2 | 列3 |\n|-----|-----|-----|\n|  a  |  b  |  c  |", "", ""),
            "link": ("[", "](https://example.com)", "链接文本"),
            "image": ("![", "](https://example.com/image.png)", "图片描述"),
            "quote": ("> ", "", "引用内容"),
        }

        prefix, suffix, placeholder = formats.get(action, ("", "", ""))
        text = selected if selected else placeholder

        cursor.insertText(f"{prefix}{text}{suffix}")
        self._edit.setTextCursor(cursor)

    def set_content(self, content: str):
        self._edit.setPlainText(content)

    def get_content(self) -> str:
        return self._edit.toPlainText()
