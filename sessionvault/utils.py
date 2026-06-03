"""
SessionVault-CLI - 工具函数模块
提供跨平台工具函数、ANSI转义码处理、文件操作等基础功能。
"""

import os
import sys
import re
import json
import hashlib
import datetime
import platform
from typing import Any, Dict, List, Optional, Tuple


# ============== ANSI 转义码 ==============

class Colors:
    """ANSI 颜色代码"""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    ITALIC = "\033[3m"
    UNDERLINE = "\033[4m"
    BLINK = "\033[5m"
    REVERSE = "\033[7m"
    STRIKETHROUGH = "\033[9m"

    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    BRIGHT_BLACK = "\033[90m"
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_WHITE = "\033[97m"

    BG_BLACK = "\033[40m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"
    BG_BLUE = "\033[44m"
    BG_MAGENTA = "\033[45m"
    BG_CYAN = "\033[46m"
    BG_WHITE = "\033[47m"

    BG_BRIGHT_BLACK = "\033[100m"
    BG_BRIGHT_RED = "\033[101m"
    BG_BRIGHT_GREEN = "\033[102m"
    BG_BRIGHT_YELLOW = "\033[103m"
    BG_BRIGHT_BLUE = "\033[104m"
    BG_BRIGHT_MAGENTA = "\033[105m"
    BG_BRIGHT_CYAN = "\033[106m"
    BG_BRIGHT_WHITE = "\033[107m"


def supports_color() -> bool:
    """检测终端是否支持颜色输出"""
    if platform.system() == "Windows":
        # Windows 10+ 支持 ANSI
        if hasattr(sys.stdout, "isatty") and sys.stdout.isatty():
            return True
        return False
    if hasattr(sys.stdout, "isatty") and sys.stdout.isatty():
        return True
    if os.environ.get("FORCE_COLOR", "0") == "1":
        return True
    return False


def strip_ansi(text: str) -> str:
    """去除字符串中的 ANSI 转义码"""
    ansi_pattern = re.compile(r"\x1b\[[0-9;]*m")
    return ansi_pattern.sub("", text)


def colored(text: str, color: str) -> str:
    """为文本添加颜色（如果终端支持）"""
    if supports_color():
        return f"{color}{text}{Colors.RESET}"
    return text


def clear_screen():
    """清屏"""
    if platform.system() == "Windows":
        os.system("cls")
    else:
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()


def move_cursor(x: int, y: int):
    """移动光标到指定位置 (1-based)"""
    sys.stdout.write(f"\033[{y};{x}H")
    sys.stdout.flush()


def hide_cursor():
    """隐藏光标"""
    sys.stdout.write("\033[?25l")
    sys.stdout.flush()


def show_cursor():
    """显示光标"""
    sys.stdout.write("\033[?25h")
    sys.stdout.flush()


def get_terminal_size() -> Tuple[int, int]:
    """获取终端大小 (columns, rows)"""
    try:
        size = os.get_terminal_size()
        return size.columns, size.lines
    except OSError:
        return 80, 24


def truncate_text(text: str, max_width: int, suffix: str = "...") -> str:
    """截断文本到指定宽度（考虑ANSI颜色码）"""
    plain = strip_ansi(text)
    if len(plain) <= max_width:
        return text
    # 保留颜色码的情况下截断
    visible_len = 0
    result = []
    in_escape = False
    for char in text:
        if char == "\033":
            in_escape = True
        if in_escape:
            result.append(char)
            if char == "m":
                in_escape = False
            continue
        if visible_len < max_width - len(suffix):
            result.append(char)
            visible_len += 1
    result.append(suffix)
    return "".join(result)


def wrap_text(text: str, width: int) -> List[str]:
    """将文本按指定宽度换行"""
    lines = []
    current_line = []
    current_len = 0
    for word in text.split(" "):
        word_len = len(strip_ansi(word))
        if current_len + word_len + (1 if current_line else 0) > width:
            lines.append(" ".join(current_line))
            current_line = [word]
            current_len = word_len
        else:
            if current_line:
                current_len += 1
            current_line.append(word)
            current_len += word_len
    if current_line:
        lines.append(" ".join(current_line))
    return lines


# ============== 文件与路径工具 ==============

def get_data_dir() -> str:
    """获取数据存储目录"""
    if platform.system() == "Windows":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    elif platform.system() == "Darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
    data_dir = os.path.join(base, "sessionvault")
    os.makedirs(data_dir, exist_ok=True)
    return data_dir


def get_config_dir() -> str:
    """获取配置目录"""
    if platform.system() == "Windows":
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    elif platform.system() == "Darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    config_dir = os.path.join(base, "sessionvault")
    os.makedirs(config_dir, exist_ok=True)
    return config_dir


def ensure_dir(path: str):
    """确保目录存在"""
    os.makedirs(path, exist_ok=True)


def safe_filename(name: str) -> str:
    """将字符串转换为安全的文件名"""
    return re.sub(r'[^\w\-_.]', '_', name)


# ============== 时间与ID工具 ==============

def now_iso() -> str:
    """获取当前ISO格式时间字符串"""
    return datetime.datetime.now().isoformat()


def now_timestamp() -> float:
    """获取当前时间戳"""
    return datetime.datetime.now().timestamp()


def format_datetime(dt: Optional[datetime.datetime] = None, fmt: str = "%Y-%m-%d %H:%M") -> str:
    """格式化日期时间"""
    if dt is None:
        dt = datetime.datetime.now()
    return dt.strftime(fmt)


def parse_iso_datetime(iso_str: str) -> datetime.datetime:
    """解析ISO格式时间字符串"""
    # 处理带Z的UTC时间
    iso_str = iso_str.replace("Z", "+00:00")
    try:
        return datetime.datetime.fromisoformat(iso_str)
    except ValueError:
        # 兼容没有时信息的格式
        return datetime.datetime.strptime(iso_str, "%Y-%m-%dT%H:%M:%S")


def generate_id(text: str = "") -> str:
    """生成唯一ID"""
    data = text + now_iso() + str(os.urandom(8))
    return hashlib.sha256(data.encode()).hexdigest()[:16]


# ============== JSON/YAML 工具 ==============

def load_json(path: str) -> Any:
    """安全加载JSON文件"""
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data: Any, indent: int = 2):
    """保存JSON文件"""
    ensure_dir(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=indent, default=str)


def load_yaml(path: str) -> Any:
    """简单YAML加载器（仅支持基本格式，零依赖）"""
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()
    return parse_simple_yaml(content)


def parse_simple_yaml(content: str) -> Any:
    """
    解析简单YAML格式（支持基本类型、列表、嵌套字典）
    注意：这是简化版解析器，不支持所有YAML特性。
    """
    lines = content.split("\n")
    return _parse_yaml_lines(lines, 0, 0)[0]


def _parse_yaml_lines(lines: List[str], start: int, base_indent: int) -> Tuple[Any, int]:
    """递归解析YAML行"""
    result: Dict[str, Any] = {}
    current_list: List[Any] = []
    in_list = False
    i = start

    while i < len(lines):
        line = lines[i]
        stripped = line.lstrip()

        # 跳过空行和注释
        if not stripped or stripped.startswith("#"):
            i += 1
            continue

        indent = len(line) - len(stripped)

        if indent < base_indent:
            break

        if indent > base_indent and (in_list or result or current_list):
            # 嵌套结构
            nested, i = _parse_yaml_lines(lines, i, indent)
            if in_list and current_list:
                if isinstance(current_list[-1], dict) and not current_list[-1]:
                    current_list[-1] = nested
                else:
                    current_list.append(nested)
            elif result:
                last_key = list(result.keys())[-1]
                result[last_key] = nested
            continue

        if stripped.startswith("- "):
            in_list = True
            value = stripped[2:].strip()
            # 检查是否是 key: value 形式
            if ": " in value or value.endswith(":"):
                key, val = _split_yaml_kv(value)
                if i + 1 < len(lines) and (len(lines[i + 1]) - len(lines[i + 1].lstrip())) > indent:
                    current_list.append({key: None})
                else:
                    current_list.append({key: _parse_yaml_value(val)})
            else:
                current_list.append(_parse_yaml_value(value))
            i += 1
        elif ": " in stripped or stripped.endswith(":"):
            in_list = False
            key, value = _split_yaml_kv(stripped)
            if not value and i + 1 < len(lines):
                next_indent = len(lines[i + 1]) - len(lines[i + 1].lstrip())
                if next_indent > indent:
                    nested, i = _parse_yaml_lines(lines, i + 1, next_indent)
                    result[key] = nested
                    continue
            result[key] = _parse_yaml_value(value)
            i += 1
        else:
            i += 1

    if in_list:
        return current_list, i
    return result, i


def _split_yaml_kv(text: str) -> Tuple[str, str]:
    """分离YAML的键值对"""
    if ": " in text:
        idx = text.index(": ")
        return text[:idx].strip(), text[idx + 2:].strip()
    elif text.endswith(":"):
        return text[:-1].strip(), ""
    return text, ""


def _parse_yaml_value(value: str) -> Any:
    """解析YAML值"""
    value = value.strip()
    if not value:
        return None
    if value.lower() in ("true", "yes", "on"):
        return True
    if value.lower() in ("false", "no", "off"):
        return False
    if value.lower() in ("null", "~", "none"):
        return None
    try:
        if "." in value:
            return float(value)
        return int(value)
    except ValueError:
        pass
    if (value.startswith('"') and value.endswith('"')) or (value.startswith("'") and value.endswith("'")):
        return value[1:-1]
    return value


def to_yaml(data: Any, indent: int = 0) -> str:
    """简单YAML序列化"""
    lines = []
    prefix = "  " * indent
    if isinstance(data, dict):
        for k, v in data.items():
            if isinstance(v, (dict, list)) and v:
                lines.append(f"{prefix}{k}:")
                lines.append(to_yaml(v, indent + 1))
            else:
                lines.append(f"{prefix}{k}: {_yaml_scalar(v)}")
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, (dict, list)) and item:
                lines.append(f"{prefix}- ")
                lines.append(to_yaml(item, indent + 1))
            else:
                lines.append(f"{prefix}- {_yaml_scalar(item)}")
    else:
        lines.append(f"{prefix}{_yaml_scalar(data)}")
    return "\n".join(lines)


def _yaml_scalar(value: Any) -> str:
    """YAML标量序列化"""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        if any(c in value for c in ":#{}[]|>&*!?,'\"\n"):
            escaped = value.replace("\\", "\\\\").replace('"', '\\"')
            return f'"{escaped}"'
        return value
    return str(value)


# ============== 文本处理工具 ==============

def extract_code_blocks(text: str) -> List[Dict[str, str]]:
    """从文本中提取代码块"""
    pattern = re.compile(r"```(\w*)\n(.*?)```", re.DOTALL)
    blocks = []
    for match in pattern.finditer(text):
        lang = match.group(1).strip()
        code = match.group(2).strip()
        blocks.append({"language": lang, "code": code})
    return blocks


def extract_commands(text: str) -> List[str]:
    """从文本中提取命令行（以 $ 或 # 开头的行）"""
    commands = []
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith(("$ ", "# ", "> ")):
            commands.append(stripped[2:])
        elif stripped.startswith(("$", "#", ">")) and len(stripped) > 1 and stripped[1] in (" ", ""):
            cmd = stripped[1:].strip()
            if cmd:
                commands.append(cmd)
    return commands


def extract_urls(text: str) -> List[str]:
    """提取文本中的URL"""
    url_pattern = re.compile(r"https?://[^\s<>\"{}|\\^`\[\]]+")
    return url_pattern.findall(text)


def highlight_keywords(text: str, keywords: List[str], color: str = Colors.YELLOW) -> str:
    """高亮文本中的关键词"""
    if not keywords:
        return text
    pattern = re.compile("(" + "|".join(re.escape(k) for k in keywords) + ")", re.IGNORECASE)
    return pattern.sub(lambda m: colored(m.group(1), color), text)


def compute_similarity(a: str, b: str) -> float:
    """计算两个字符串的相似度（简化版）"""
    a = a.lower()
    b = b.lower()
    if a == b:
        return 1.0
    if not a or not b:
        return 0.0
    # 使用简单的字符集合Jaccard相似度
    set_a = set(a)
    set_b = set(b)
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return intersection / union if union > 0 else 0.0


def fuzzy_match(query: str, text: str) -> float:
    """模糊匹配分数"""
    query = query.lower()
    text = text.lower()
    if query in text:
        return 1.0
    # 计算每个查询字符的匹配情况
    score = 0
    for char in query:
        if char in text:
            score += 1
    return score / len(query) if query else 0.0


# ============== 输入处理 ==============

def read_key() -> str:
    """读取单个按键（跨平台）"""
    if platform.system() == "Windows":
        import msvcrt
        key = msvcrt.getch()
        if key == b"\x00" or key == b"\xe0":
            key = msvcrt.getch()
            key_map = {
                b"H": "UP", b"P": "DOWN", b"K": "LEFT", b"M": "RIGHT",
                b"G": "HOME", b"O": "END", b"I": "PGUP", b"Q": "PGDN",
                b"R": "INSERT", b"S": "DELETE", b";": "F1", b"<": "F2",
                b"=": "F3", b">": "F4", b"?": "F5", b"@": "F6",
                b"A": "F7", b"B": "F8", b"C": "F9", b"D": "F10",
            }
            return key_map.get(key, f"UNKNOWN-{key}")
        if key == b"\r":
            return "ENTER"
        if key == b"\t":
            return "TAB"
        if key == b"\x1b":
            return "ESC"
        if key == b"\x08" or key == b"\x7f":
            return "BACKSPACE"
        if key == b"\x03":
            return "CTRL_C"
        try:
            return key.decode("utf-8")
        except UnicodeDecodeError:
            return key.decode("gbk", errors="ignore")
    else:
        import termios
        import tty
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            ch = sys.stdin.read(1)
            if ch == "\x1b":
                seq = sys.stdin.read(2)
                if seq == "[A":
                    return "UP"
                elif seq == "[B":
                    return "DOWN"
                elif seq == "[C":
                    return "RIGHT"
                elif seq == "[D":
                    return "LEFT"
                elif seq == "[H":
                    return "HOME"
                elif seq == "[F":
                    return "END"
                elif seq == "[3~":
                    return "DELETE"
                elif seq == "[5~":
                    return "PGUP"
                elif seq == "[6~":
                    return "PGDN"
                elif seq == "[2~":
                    return "INSERT"
                elif seq.startswith("["):
                    extra = ""
                    while seq[-1] not in "ABCDEFGHIOQRSTUVWXYZ~$":
                        extra += sys.stdin.read(1)
                        seq += extra[-1]
                    return f"ESC-{seq}{extra}"
                return f"ESC-{seq}"
            if ch == "\r" or ch == "\n":
                return "ENTER"
            if ch == "\t":
                return "TAB"
            if ch == "\x7f":
                return "BACKSPACE"
            if ch == "\x03":
                return "CTRL_C"
            if ch == "\x04":
                return "CTRL_D"
            if ch == "\x15":
                return "CTRL_U"
            if ch == "\x0e":
                return "CTRL_N"
            if ch == "\x10":
                return "CTRL_P"
            return ch
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)


def getch() -> str:
    """读取单个字符（兼容函数）"""
    return read_key()
