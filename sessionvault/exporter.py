"""
SessionVault-CLI - 导出模块
支持导出为 Markdown、JSON、HTML 格式，生成知识库索引页面。
"""

import os
import re
import json
from typing import Any, Dict, List, Optional
from .utils import ensure_dir, format_datetime, strip_ansi, to_yaml
from .capture import Session
from .extractor import KnowledgeExtractor


# ============== 导出器 ==============

class SessionExporter:
    """会话导出器"""

    def __init__(self):
        self.extractor = KnowledgeExtractor()

    def to_json(self, session: Session, pretty: bool = True) -> str:
        """导出为 JSON 格式"""
        data = session.to_dict()
        indent = 2 if pretty else None
        return json.dumps(data, ensure_ascii=False, indent=indent, default=str)

    def to_markdown(self, session: Session, include_metadata: bool = True) -> str:
        """导出为 Markdown 格式"""
        lines = []

        # 元数据
        if include_metadata:
            lines.append("---")
            lines.append(f"title: {session.title}")
            lines.append(f"id: {session.id}")
            if session.agent:
                lines.append(f"agent: {session.agent}")
            if session.project:
                lines.append(f"project: {session.project}")
            if session.tags:
                lines.append(f"tags: {', '.join(session.tags)}")
            lines.append(f"created: {format_datetime_from_timestamp(session.created_at)}")
            lines.append(f"updated: {format_datetime_from_timestamp(session.updated_at)}")
            lines.append(f"messages: {session.message_count}")
            lines.append("---")
            lines.append("")

        # 摘要
        if session.summary:
            lines.append("## Summary")
            lines.append(session.summary)
            lines.append("")

        # 消息
        lines.append("## Messages")
        lines.append("")

        for i, msg in enumerate(session.messages):
            role_label = msg.role.capitalize()
            lines.append(f"### {i+1}. {role_label}")
            lines.append("")
            lines.append(msg.content)
            lines.append("")

        # 知识萃取
        knowledge = self.extractor.extract_from_session(session)
        has_knowledge = any(knowledge[k] for k in knowledge)

        if has_knowledge:
            lines.append("## Extracted Knowledge")
            lines.append("")

            if knowledge["code"]:
                lines.append("### Code Snippets")
                lines.append("")
                for item in knowledge["code"]:
                    lang = item.metadata.get("language", "")
                    lines.append(f"```{lang}")
                    lines.append(item.content)
                    lines.append("```")
                    lines.append("")

            if knowledge["commands"]:
                lines.append("### Commands")
                lines.append("")
                for item in knowledge["commands"]:
                    lines.append(f"- `{item.content}`")
                lines.append("")

            if knowledge["urls"]:
                lines.append("### References")
                lines.append("")
                for item in knowledge["urls"]:
                    lines.append(f"- [{item.content}]({item.content})")
                lines.append("")

            if knowledge["solutions"]:
                lines.append("### Solutions")
                lines.append("")
                for item in knowledge["solutions"]:
                    lines.append(f"- {item.content}")
                lines.append("")

            if knowledge["notes"]:
                lines.append("### Notes")
                lines.append("")
                for item in knowledge["notes"]:
                    lines.append(f"- {item.content}")
                lines.append("")

        return "\n".join(lines)

    def to_html(self, session: Session, include_metadata: bool = True) -> str:
        """导出为 HTML 格式"""
        md_content = self.to_markdown(session, include_metadata)
        # 简化版 Markdown 转 HTML
        html_content = self._markdown_to_html(md_content)

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{escape_html(session.title)}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            max-width: 900px;
            margin: 0 auto;
            padding: 20px;
            line-height: 1.6;
            color: #333;
            background: #fafafa;
        }}
        h1, h2, h3 {{
            color: #2c3e50;
            margin-top: 1.5em;
        }}
        pre {{
            background: #f4f4f4;
            padding: 15px;
            border-radius: 5px;
            overflow-x: auto;
        }}
        code {{
            background: #f4f4f4;
            padding: 2px 6px;
            border-radius: 3px;
            font-family: 'Consolas', 'Monaco', monospace;
        }}
        pre code {{
            padding: 0;
            background: none;
        }}
        blockquote {{
            border-left: 4px solid #ddd;
            margin: 0;
            padding-left: 15px;
            color: #666;
        }}
        .metadata {{
            background: #e8f4f8;
            padding: 15px;
            border-radius: 5px;
            margin-bottom: 20px;
        }}
        .metadata p {{
            margin: 5px 0;
        }}
        .tag {{
            display: inline-block;
            background: #3498db;
            color: white;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 0.85em;
            margin-right: 5px;
        }}
        ul, ol {{
            padding-left: 20px;
        }}
        a {{
            color: #3498db;
            text-decoration: none;
        }}
        a:hover {{
            text-decoration: underline;
        }}
    </style>
</head>
<body>
{html_content}
</body>
</html>"""

    def _markdown_to_html(self, md: str) -> str:
        """简化版 Markdown 转 HTML"""
        lines = md.split("\n")
        html_lines = []
        in_code = False
        code_lines = []
        in_list = False
        list_type = None

        i = 0
        while i < len(lines):
            line = lines[i]

            # 代码块
            if line.startswith("```"):
                if in_code:
                    lang = code_lines[0] if code_lines else ""
                    code_content = "\n".join(code_lines[1:] if code_lines else [])
                    html_lines.append(f'<pre><code class="language-{lang}">{escape_html(code_content)}</code></pre>')
                    code_lines = []
                    in_code = False
                else:
                    in_code = True
                    code_lines = [line[3:].strip()]
                i += 1
                continue

            if in_code:
                code_lines.append(line)
                i += 1
                continue

            # 空行
            if not line.strip():
                if in_list:
                    html_lines.append(f"</{list_type}>")
                    in_list = False
                    list_type = None
                html_lines.append("")
                i += 1
                continue

            # 标题
            if line.startswith("### "):
                if in_list:
                    html_lines.append(f"</{list_type}>")
                    in_list = False
                html_lines.append(f"<h3>{escape_html(line[4:])}</h3>")
                i += 1
                continue
            if line.startswith("## "):
                if in_list:
                    html_lines.append(f"</{list_type}>")
                    in_list = False
                html_lines.append(f"<h2>{escape_html(line[3:])}</h2>")
                i += 1
                continue
            if line.startswith("# "):
                if in_list:
                    html_lines.append(f"</{list_type}>")
                    in_list = False
                html_lines.append(f"<h1>{escape_html(line[2:])}</h1>")
                i += 1
                continue

            # 元数据块
            if line == "---":
                if in_list:
                    html_lines.append(f"</{list_type}>")
                    in_list = False
                j = i + 1
                meta_lines = []
                while j < len(lines) and lines[j] != "---":
                    meta_lines.append(lines[j])
                    j += 1
                html_lines.append('<div class="metadata">')
                for meta in meta_lines:
                    if ": " in meta:
                        key, value = meta.split(": ", 1)
                        if key == "tags":
                            tags = value.split(", ")
                            tag_html = " ".join(f'<span class="tag">{escape_html(t)}</span>' for t in tags)
                            html_lines.append(f"<p><strong>Tags:</strong> {tag_html}</p>")
                        else:
                            html_lines.append(f"<p><strong>{escape_html(key.capitalize())}:</strong> {escape_html(value)}</p>")
                html_lines.append("</div>")
                i = j + 1
                continue

            # 列表
            if line.startswith("- "):
                if not in_list or list_type != "ul":
                    if in_list:
                        html_lines.append(f"</{list_type}>")
                    html_lines.append("<ul>")
                    in_list = True
                    list_type = "ul"
                content = line[2:]
                content = self._inline_format(content)
                html_lines.append(f"<li>{content}</li>")
                i += 1
                continue

            if re.match(r"^\d+\.\s", line):
                if not in_list or list_type != "ol":
                    if in_list:
                        html_lines.append(f"</{list_type}>")
                    html_lines.append("<ol>")
                    in_list = True
                    list_type = "ol"
                content = re.sub(r"^\d+\.\s", "", line)
                content = self._inline_format(content)
                html_lines.append(f"<li>{content}</li>")
                i += 1
                continue

            if in_list:
                html_lines.append(f"</{list_type}>")
                in_list = False
                list_type = None

            # 普通段落
            content = self._inline_format(line)
            html_lines.append(f"<p>{content}</p>")
            i += 1

        if in_list:
            html_lines.append(f"</{list_type}>")
        if in_code:
            code_content = "\n".join(code_lines[1:] if code_lines else [])
            html_lines.append(f'<pre><code>{escape_html(code_content)}</code></pre>')

        return "\n".join(html_lines)

    def _inline_format(self, text: str) -> str:
        """行内格式转换"""
        # 粗体
        text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
        # 斜体
        text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
        # 行内代码
        text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
        # 链接
        text = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', text)
        return text

    def export_batch(self, sessions: List[Session], output_dir: str,
                     fmt: str = "markdown", include_index: bool = True) -> List[str]:
        """批量导出会话"""
        ensure_dir(output_dir)
        exported = []

        for session in sessions:
            if fmt == "json":
                content = self.to_json(session)
                ext = "json"
            elif fmt == "html":
                content = self.to_html(session)
                ext = "html"
            else:
                content = self.to_markdown(session)
                ext = "md"

            filename = f"{session.id}.{ext}"
            filepath = os.path.join(output_dir, filename)

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            exported.append(filepath)

        if include_index:
            self._generate_index(sessions, output_dir, fmt)

        return exported

    def _generate_index(self, sessions: List[Session], output_dir: str, fmt: str):
        """生成知识库索引页面"""
        if fmt == "html":
            self._generate_html_index(sessions, output_dir)
        else:
            self._generate_markdown_index(sessions, output_dir)

    def _generate_markdown_index(self, sessions: List[Session], output_dir: str):
        """生成 Markdown 索引"""
        lines = []
        lines.append("# SessionVault Knowledge Base")
        lines.append("")
        lines.append(f"Total sessions: {len(sessions)}")
        lines.append(f"Generated: {format_datetime_from_timestamp()}")
        lines.append("")
        lines.append("## Sessions")
        lines.append("")

        for session in sessions:
            lines.append(f"### [{session.title}]({session.id}.md)")
            lines.append("")
            lines.append(f"- **Agent:** {session.agent or 'Unknown'}")
            lines.append(f"- **Tags:** {', '.join(session.tags) or 'None'}")
            lines.append(f"- **Messages:** {session.message_count}")
            lines.append(f"- **Updated:** {format_datetime_from_timestamp(session.updated_at)}")
            if session.summary:
                lines.append(f"- **Summary:** {session.summary[:200]}...")
            lines.append("")

        filepath = os.path.join(output_dir, "index.md")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    def _generate_html_index(self, sessions: List[Session], output_dir: str):
        """生成 HTML 索引"""
        session_items = []
        for session in sessions:
            tags_html = " ".join(
                f'<span class="tag">{escape_html(t)}</span>'
                for t in session.tags
            )
            session_items.append(f"""
            <div class="session-card">
                <h3><a href="{session.id}.html">{escape_html(session.title)}</a></h3>
                <p><strong>Agent:</strong> {escape_html(session.agent or 'Unknown')}</p>
                <p><strong>Tags:</strong> {tags_html}</p>
                <p><strong>Messages:</strong> {session.message_count}</p>
                <p><strong>Updated:</strong> {format_datetime_from_timestamp(session.updated_at)}</p>
                {f'<p><strong>Summary:</strong> {escape_html(session.summary[:200])}...</p>' if session.summary else ''}
            </div>
            """)

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>SessionVault Knowledge Base</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            max-width: 1000px;
            margin: 0 auto;
            padding: 20px;
            background: #f5f5f5;
        }}
        h1 {{
            color: #2c3e50;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
        }}
        .session-card {{
            background: white;
            border-radius: 8px;
            padding: 20px;
            margin-bottom: 15px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .session-card h3 {{
            margin-top: 0;
        }}
        .session-card h3 a {{
            color: #3498db;
            text-decoration: none;
        }}
        .session-card h3 a:hover {{
            text-decoration: underline;
        }}
        .tag {{
            display: inline-block;
            background: #3498db;
            color: white;
            padding: 2px 8px;
            border-radius: 12px;
            font-size: 0.85em;
            margin-right: 5px;
        }}
        .stats {{
            background: #e8f4f8;
            padding: 15px;
            border-radius: 5px;
            margin-bottom: 20px;
        }}
    </style>
</head>
<body>
    <h1>SessionVault Knowledge Base</h1>
    <div class="stats">
        <p><strong>Total sessions:</strong> {len(sessions)}</p>
        <p><strong>Generated:</strong> {format_datetime_from_timestamp()}</p>
    </div>
    {''.join(session_items)}
</body>
</html>"""

        filepath = os.path.join(output_dir, "index.html")
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(html)


# ============== 便捷函数 ==============

def escape_html(text: str) -> str:
    """转义 HTML 特殊字符"""
    return (text
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#x27;"))


def format_datetime_from_timestamp(ts: Optional[float] = None) -> str:
    """从时间戳格式化日期"""
    import datetime
    if ts is None:
        ts = datetime.datetime.now().timestamp()
    try:
        dt = datetime.datetime.fromtimestamp(ts)
        return dt.strftime("%Y-%m-%d %H:%M")
    except (ValueError, OSError):
        return "Unknown"


def create_exporter() -> SessionExporter:
    """创建导出器"""
    return SessionExporter()
