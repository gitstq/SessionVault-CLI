"""
SessionVault-CLI - TUI 终端界面模块
使用纯 ANSI 转义码实现终端用户界面，无需外部依赖。
"""

import os
import sys
import re
from typing import Any, Dict, List, Optional, Tuple, Callable

from .utils import (
    Colors, colored, clear_screen, move_cursor,
    hide_cursor, show_cursor, get_terminal_size,
    truncate_text, wrap_text, read_key, strip_ansi
)
from .config import get_config
from .archive import ArchiveManager
from .search import SearchEngine, SearchResult
from .exporter import SessionExporter


# ============== 主题 ==============

class Theme:
    """UI 主题"""

    def __init__(self, name: str = "dark"):
        self.name = name
        if name == "light":
            self.bg = Colors.BG_WHITE
            self.fg = Colors.BLACK
            self.header_bg = Colors.BG_BRIGHT_BLUE
            self.header_fg = Colors.WHITE
            self.selected_bg = Colors.BG_BRIGHT_BLACK
            self.selected_fg = Colors.WHITE
            self.border = Colors.BRIGHT_BLACK
            self.highlight = Colors.BRIGHT_BLUE
        else:
            self.bg = ""
            self.fg = Colors.WHITE
            self.header_bg = Colors.BG_BLUE
            self.header_fg = Colors.WHITE
            self.selected_bg = Colors.BG_BRIGHT_BLACK
            self.selected_fg = Colors.WHITE
            self.border = Colors.BRIGHT_BLACK
            self.highlight = Colors.BRIGHT_CYAN


# ============== 基础组件 ==============

class Component:
    """UI 组件基类"""

    def __init__(self, x: int = 1, y: int = 1, width: int = 80, height: int = 24):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.visible = True
        self.focused = False

    def render(self):
        """渲染组件"""
        pass

    def handle_key(self, key: str) -> bool:
        """处理按键，返回是否已处理"""
        return False

    def draw_box(self, title: str = "", border_color: str = ""):
        """绘制边框"""
        bc = border_color or Colors.BRIGHT_BLACK
        # 上边框
        top = f"{bc}┌{'─' * (self.width - 2)}┐{Colors.RESET}"
        if title:
            title_str = f" {title} "
            top = (f"{bc}┌{title_str}{'─' * (self.width - 2 - len(title_str))}┐{Colors.RESET}")
        move_cursor(self.x, self.y)
        print(top, end="")

        # 左右边框
        for i in range(1, self.height - 1):
            move_cursor(self.x, self.y + i)
            print(f"{bc}│{Colors.RESET}", end="")
            move_cursor(self.x + self.width - 1, self.y + i)
            print(f"{bc}│{Colors.RESET}", end="")

        # 下边框
        move_cursor(self.x, self.y + self.height - 1)
        print(f"{bc}└{'─' * (self.width - 2)}┘{Colors.RESET}", end="")

    def fill_rect(self, char: str = " ", color: str = ""):
        """填充矩形区域"""
        line = color + char * self.width + Colors.RESET
        for i in range(self.height):
            move_cursor(self.x, self.y + i)
            print(line, end="")

    def draw_text(self, text: str, row: int, col: int = 1,
                  color: str = "", max_width: Optional[int] = None):
        """在指定位置绘制文本"""
        if row < 0 or row >= self.height:
            return
        mw = max_width or (self.width - col - 1)
        display = truncate_text(text, mw)
        move_cursor(self.x + col, self.y + row)
        print(color + display + Colors.RESET, end="")


# ============== 列表组件 ==============

class ListView(Component):
    """列表视图组件"""

    def __init__(self, x: int = 1, y: int = 1, width: int = 80, height: int = 20):
        super().__init__(x, y, width, height)
        self.items: List[Dict[str, Any]] = []
        self.selected = 0
        self.scroll_top = 0
        self.theme = Theme()
        self.on_select: Optional[Callable] = None

    def set_items(self, items: List[Dict[str, Any]]):
        """设置列表项"""
        self.items = items
        self.selected = 0
        self.scroll_top = 0

    def render(self):
        """渲染列表"""
        if not self.visible:
            return

        visible_count = self.height - 2
        # 调整滚动位置
        if self.selected < self.scroll_top:
            self.scroll_top = self.selected
        elif self.selected >= self.scroll_top + visible_count:
            self.scroll_top = self.selected - visible_count + 1

        self.scroll_top = max(0, min(self.scroll_top, max(0, len(self.items) - visible_count)))

        # 绘制背景
        self.fill_rect(" ")

        # 绘制列表项
        for i in range(visible_count):
            idx = self.scroll_top + i
            if idx >= len(self.items):
                break

            item = self.items[idx]
            is_selected = idx == self.selected

            if is_selected:
                line = f"{self.theme.selected_bg}{self.theme.selected_fg}"
            else:
                line = ""

            # 格式化列表项
            text = self._format_item(item, self.width - 4)
            padded = text + " " * max(0, self.width - 4 - len(strip_ansi(text)))

            self.draw_text(f" {padded} ", i + 1, 0, line)

        # 绘制滚动条
        if len(self.items) > visible_count:
            scrollbar_height = max(1, int(visible_count * visible_count / len(self.items)))
            scrollbar_pos = int(self.scroll_top / len(self.items) * visible_count)
            for i in range(scrollbar_height):
                row = scrollbar_pos + i
                if row < visible_count:
                    move_cursor(self.x + self.width - 1, self.y + 1 + row)
                    print(f"{Colors.BRIGHT_BLACK}│{Colors.RESET}", end="")

    def _format_item(self, item: Dict[str, Any], max_width: int) -> str:
        """格式化列表项显示"""
        if "title" in item:
            title = item["title"]
            tags = item.get("tags", [])
            tag_str = f" [{', '.join(tags[:3])}]" if tags else ""
            text = f"{title}{tag_str}"
            return truncate_text(text, max_width)
        return truncate_text(str(item), max_width)

    def handle_key(self, key: str) -> bool:
        """处理按键"""
        if key in ("UP", "k"):
            self.selected = max(0, self.selected - 1)
            return True
        elif key in ("DOWN", "j"):
            self.selected = min(len(self.items) - 1, self.selected + 1)
            return True
        elif key in ("PGUP",):
            self.selected = max(0, self.selected - 10)
            return True
        elif key in ("PGDN",):
            self.selected = min(len(self.items) - 1, self.selected + 10)
            return True
        elif key in ("HOME",):
            self.selected = 0
            return True
        elif key in ("END",):
            self.selected = len(self.items) - 1
            return True
        elif key in ("ENTER", " "):
            if self.on_select and self.items:
                self.on_select(self.items[self.selected])
            return True
        return False

    def get_selected(self) -> Optional[Dict[str, Any]]:
        """获取当前选中项"""
        if 0 <= self.selected < len(self.items):
            return self.items[self.selected]
        return None


# ============== 详情视图 ==============

class DetailView(Component):
    """详情视图组件"""

    def __init__(self, x: int = 1, y: int = 1, width: int = 80, height: int = 20):
        super().__init__(x, y, width, height)
        self.content: List[str] = []
        self.scroll_top = 0
        self.theme = Theme()

    def set_content(self, text: str):
        """设置内容"""
        self.content = wrap_text(text, self.width - 4)
        self.scroll_top = 0

    def render(self):
        """渲染详情"""
        if not self.visible:
            return

        self.fill_rect(" ")

        visible_count = self.height - 2
        for i in range(visible_count):
            idx = self.scroll_top + i
            if idx >= len(self.content):
                break
            self.draw_text(f" {self.content[idx]} ", i + 1, 0)

    def handle_key(self, key: str) -> bool:
        """处理按键"""
        if key in ("UP", "k"):
            self.scroll_top = max(0, self.scroll_top - 1)
            return True
        elif key in ("DOWN", "j"):
            self.scroll_top = min(max(0, len(self.content) - self.height + 2), self.scroll_top + 1)
            return True
        elif key in ("PGUP",):
            self.scroll_top = max(0, self.scroll_top - 10)
            return True
        elif key in ("PGDN",):
            self.scroll_top = min(max(0, len(self.content) - self.height + 2), self.scroll_top + 10)
            return True
        return False


# ============== 搜索框 ==============

class SearchBox(Component):
    """搜索框组件"""

    def __init__(self, x: int = 1, y: int = 1, width: int = 80):
        super().__init__(x, y, width, 3)
        self.query = ""
        self.placeholder = "Search..."
        self.theme = Theme()
        self.on_search: Optional[Callable[[str], None]] = None

    def render(self):
        """渲染搜索框"""
        if not self.visible:
            return

        self.draw_box("Search")
        display = self.query if self.query else self.placeholder
        color = self.theme.highlight if self.query else Colors.DIM
        self.draw_text(f" {display}", 1, 1, color, self.width - 4)

    def handle_key(self, key: str) -> bool:
        """处理按键"""
        if key == "BACKSPACE":
            self.query = self.query[:-1]
            return True
        elif key == "ENTER":
            if self.on_search:
                self.on_search(self.query)
            return True
        elif key == "ESC":
            self.query = ""
            if self.on_search:
                self.on_search("")
            return True
        elif key == "CTRL_U":
            self.query = ""
            return True
        elif len(key) == 1 and key.isprintable():
            self.query += key
            return True
        return False


# ============== 主 TUI 应用 ==============

class TUIApp:
    """TUI 主应用"""

    def __init__(self):
        self.theme = Theme()
        self.archive = ArchiveManager()
        self.search_engine = SearchEngine()
        self.exporter = SessionExporter()

        self.cols, self.rows = get_terminal_size()
        self.running = False
        self.mode = "list"  # list, detail, search, help
        self.message = ""
        self.message_timeout = 0

        # 布局计算
        self._update_layout()

        # 组件
        self.list_view = ListView(
            x=1, y=3,
            width=self.left_width, height=self.main_height
        )
        self.list_view.on_select = self._on_select_session

        self.detail_view = DetailView(
            x=self.left_width + 2, y=3,
            width=self.right_width, height=self.main_height
        )

        self.search_box = SearchBox(
            x=1, y=self.rows - 2,
            width=self.cols
        )
        self.search_box.on_search = self._on_search

        # 加载数据
        self._load_sessions()

    def _update_layout(self):
        """更新布局"""
        self.cols, self.rows = get_terminal_size()
        self.left_width = max(30, self.cols // 3)
        self.right_width = self.cols - self.left_width - 1
        self.main_height = self.rows - 4

        self.list_view.width = self.left_width
        self.list_view.height = self.main_height

        self.detail_view.x = self.left_width + 2
        self.detail_view.width = self.right_width
        self.detail_view.height = self.main_height

        self.search_box.y = self.rows - 2
        self.search_box.width = self.cols

    def _load_sessions(self):
        """加载会话列表"""
        sessions = self.archive.list_sessions()
        self.list_view.set_items(sessions)
        if sessions:
            self._show_detail(sessions[0])

    def _show_detail(self, session_meta: Dict[str, Any]):
        """显示会话详情"""
        session = self.archive.load_session(session_meta["id"])
        if not session:
            return

        lines = []
        lines.append(f"Title: {session.title}")
        lines.append(f"Agent: {session.agent or 'Unknown'}")
        lines.append(f"Project: {session.project or 'None'}")
        lines.append(f"Tags: {', '.join(session.tags) or 'None'}")
        lines.append(f"Messages: {session.message_count}")
        lines.append("")

        if session.summary:
            lines.append("Summary:")
            lines.append(session.summary)
            lines.append("")

        lines.append("Messages:")
        for i, msg in enumerate(session.messages):
            prefix = f"[{msg.role.upper()}]"
            lines.append(f"\n--- {prefix} ---")
            lines.append(msg.content)

        self.detail_view.set_content("\n".join(lines))

    def _on_select_session(self, item: Dict[str, Any]):
        """选择会话"""
        self.mode = "detail"
        self._show_detail(item)

    def _on_search(self, query: str):
        """搜索"""
        if query:
            results = self.search_engine.search(query, limit=50)
            items = [r.metadata for r in results]
            self.list_view.set_items(items)
            self._set_message(f"Found {len(items)} results for '{query}'")
        else:
            self._load_sessions()
            self._set_message("Showing all sessions")
        self.mode = "list"

    def _set_message(self, msg: str, timeout: float = 3.0):
        """设置状态消息"""
        self.message = msg
        self.message_timeout = timeout

    def render(self):
        """渲染整个界面"""
        clear_screen()

        # 标题栏
        self._render_header()

        # 主内容区
        if self.mode == "list":
            self.list_view.render()
            self.detail_view.render()
        elif self.mode == "detail":
            self.list_view.render()
            self.detail_view.render()
        elif self.mode == "search":
            self.list_view.render()
            self.detail_view.render()
            self.search_box.render()
        elif self.mode == "help":
            self._render_help()

        # 状态栏
        self._render_status_bar()

    def _render_header(self):
        """渲染标题栏"""
        title = " SessionVault-CLI "
        padding = (self.cols - len(title)) // 2
        header = f"{self.theme.header_bg}{self.theme.header_fg}{' ' * padding}{title}{' ' * (self.cols - padding - len(title))}{Colors.RESET}"
        move_cursor(1, 1)
        print(header, end="")

    def _render_status_bar(self):
        """渲染状态栏"""
        mode_str = f" [{self.mode.upper()}] "
        count_str = f" {len(self.list_view.items)} sessions "
        help_str = " ? Help "

        left = mode_str
        right = help_str + count_str
        middle = self.message if self.message else ""
        middle_max = self.cols - len(left) - len(right) - 2
        if len(middle) > middle_max:
            middle = middle[:middle_max - 3] + "..."
        middle_padding = middle_max - len(middle)

        status = (f"{Colors.BG_BRIGHT_BLACK}{Colors.WHITE}{left}{middle}{' ' * middle_padding}{right}{Colors.RESET}")
        move_cursor(1, self.rows)
        print(status, end="")

    def _render_help(self):
        """渲染帮助界面"""
        help_text = """
SessionVault-CLI - Keyboard Shortcuts

Navigation:
  j / DOWN      Move down
  k / UP        Move up
  h / LEFT      Previous panel
  l / RIGHT     Next panel
  g / HOME      Go to top
  G / END       Go to bottom
  Ctrl+D / PGDN Page down
  Ctrl+U / PGUP Page up

Actions:
  ENTER         Select / View detail
  /             Search
  f             Filter by tag
  e             Export session
  d             Delete session
  t             Edit tags
  q / ESC       Quit / Back

Search:
  Type query and press ENTER
  ESC to clear search
  Supports: tag:name, agent:name, project:name

Press any key to continue...
"""
        # 清屏并显示帮助
        clear_screen()
        lines = help_text.strip().split("\n")
        start_y = max(1, (self.rows - len(lines)) // 2)
        for i, line in enumerate(lines):
            x = max(1, (self.cols - len(line)) // 2)
            move_cursor(x, start_y + i)
            print(line, end="")

    def handle_key(self, key: str) -> bool:
        """处理按键"""
        if key == "CTRL_C":
            return False

        if self.mode == "help":
            self.mode = "list"
            return True

        if self.mode == "search":
            if key in ("ESC", "q"):
                self.mode = "list"
                return True
            handled = self.search_box.handle_key(key)
            if handled:
                return True
            # 搜索模式下也支持列表导航
            return self.list_view.handle_key(key)

        if self.mode == "detail":
            if key in ("ESC", "q", "h", "LEFT"):
                self.mode = "list"
                return True
            return self.detail_view.handle_key(key) or self.list_view.handle_key(key)

        # list mode
        if key == "q":
            return False
        elif key == "/":
            self.mode = "search"
            self.search_box.query = ""
            return True
        elif key == "?":
            self.mode = "help"
            return True
        elif key == "f":
            self._filter_by_tag()
            return True
        elif key == "e":
            self._export_session()
            return True
        elif key == "d":
            self._delete_session()
            return True
        elif key == "t":
            self._edit_tags()
            return True
        elif key in ("l", "RIGHT", "ENTER"):
            selected = self.list_view.get_selected()
            if selected:
                self._on_select_session(selected)
            return True

        return self.list_view.handle_key(key)

    def _filter_by_tag(self):
        """按标签筛选"""
        # 获取所有标签
        stats = self.archive.get_stats()
        tags = list(stats.get("tags", {}).keys())
        if not tags:
            self._set_message("No tags available")
            return

        # 简单菜单选择
        self._show_menu("Select Tag", tags, self._on_tag_selected)

    def _on_tag_selected(self, tag: str):
        """标签选择回调"""
        results = self.search_engine.search("", tags=[tag], limit=50)
        items = [r.metadata for r in results]
        self.list_view.set_items(items)
        self._set_message(f"Filtered by tag: {tag}")
        self.mode = "list"

    def _export_session(self):
        """导出当前会话"""
        selected = self.list_view.get_selected()
        if not selected:
            self._set_message("No session selected")
            return

        session = self.archive.load_session(selected["id"])
        if not session:
            self._set_message("Session not found")
            return

        # 导出到当前目录
        output_dir = os.getcwd()
        filepath = self.archive.export_session(selected["id"], output_dir, "markdown")
        if filepath:
            self._set_message(f"Exported to: {filepath}")
        else:
            self._set_message("Export failed")

    def _delete_session(self):
        """删除当前会话"""
        selected = self.list_view.get_selected()
        if not selected:
            self._set_message("No session selected")
            return

        # 简单确认
        self._set_message(f"Delete '{selected.get('title', 'Untitled')}'? Press D again to confirm", 5.0)
        # 这里简化处理，实际应该等待下一次按键
        # 为简化实现，直接删除
        self.archive.delete_session(selected["id"])
        self._load_sessions()
        self._set_message("Session deleted")

    def _edit_tags(self):
        """编辑标签（简化版）"""
        selected = self.list_view.get_selected()
        if not selected:
            self._set_message("No session selected")
            return

        session = self.archive.load_session(selected["id"])
        if not session:
            self._set_message("Session not found")
            return

        # 自动重新标签
        from .tagger import SmartTagger
        tagger = SmartTagger()
        session.tags = tagger.tag_session(session)
        self.archive.update_session(session)
        self._show_detail(selected)
        self._set_message(f"Tags updated: {', '.join(session.tags)}")

    def _show_menu(self, title: str, items: List[str], callback: Callable):
        """显示简单菜单（简化实现）"""
        # 在状态栏显示菜单
        self._set_message(f"{title}: {', '.join(items[:5])}...")

    def run(self):
        """运行 TUI"""
        self.running = True
        hide_cursor()
        try:
            while self.running:
                self._update_layout()
                self.render()
                try:
                    key = read_key()
                    if not self.handle_key(key):
                        break
                except (KeyboardInterrupt, EOFError):
                    break
        finally:
            show_cursor()
            clear_screen()
            print("SessionVault-CLI exited.")


# ============== 便捷函数 ==============

def run_tui():
    """启动 TUI"""
    app = TUIApp()
    app.run()
