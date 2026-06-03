"""
SessionVault-CLI - 会话捕获模块
负责监听终端、导入日志、识别会话边界。
"""

import os
import re
import json
import time
from typing import Any, Dict, List, Optional, Tuple
from .utils import (
    generate_id, now_iso, now_timestamp, safe_filename,
    ensure_dir, load_json, save_json
)
from .config import get_config


# ============== 会话消息 ==============

class Message:
    """单条消息"""

    def __init__(self, role: str, content: str, timestamp: Optional[float] = None,
                 metadata: Optional[Dict[str, Any]] = None):
        self.id = generate_id()
        self.role = role  # "user", "assistant", "system"
        self.content = content
        self.timestamp = timestamp or now_timestamp()
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Message":
        msg = cls(
            role=data.get("role", "user"),
            content=data.get("content", ""),
            timestamp=data.get("timestamp"),
            metadata=data.get("metadata", {}),
        )
        msg.id = data.get("id", msg.id)
        return msg


# ============== 会话 ==============

class Session:
    """一个完整的会话"""

    def __init__(self, title: str = "", agent: str = "", project: str = ""):
        self.id = generate_id()
        self.title = title
        self.agent = agent
        self.project = project
        self.messages: List[Message] = []
        self.tags: List[str] = []
        self.summary: str = ""
        self.created_at = now_timestamp()
        self.updated_at = self.created_at
        self.metadata: Dict[str, Any] = {}

    def add_message(self, role: str, content: str, metadata: Optional[Dict[str, Any]] = None):
        """添加消息"""
        msg = Message(role, content, metadata=metadata)
        self.messages.append(msg)
        self.updated_at = now_timestamp()
        if not self.title and content:
            self.title = self._generate_title(content)
        return msg

    def _generate_title(self, content: str, max_len: int = 50) -> str:
        """从内容生成标题"""
        lines = content.strip().split("\n")
        first = lines[0].strip()
        if len(first) > max_len:
            first = first[:max_len] + "..."
        return first or "Untitled Session"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "agent": self.agent,
            "project": self.project,
            "messages": [m.to_dict() for m in self.messages],
            "tags": self.tags,
            "summary": self.summary,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Session":
        session = cls()
        session.id = data.get("id", session.id)
        session.title = data.get("title", "")
        session.agent = data.get("agent", "")
        session.project = data.get("project", "")
        session.messages = [Message.from_dict(m) for m in data.get("messages", [])]
        session.tags = data.get("tags", [])
        session.summary = data.get("summary", "")
        session.created_at = data.get("created_at", session.created_at)
        session.updated_at = data.get("updated_at", session.updated_at)
        session.metadata = data.get("metadata", {})
        return session

    @property
    def message_count(self) -> int:
        return len(self.messages)

    @property
    def duration(self) -> float:
        """会话持续时间（秒）"""
        if len(self.messages) < 2:
            return 0.0
        return self.messages[-1].timestamp - self.messages[0].timestamp

    @property
    def full_text(self) -> str:
        """获取完整文本内容"""
        parts = []
        for msg in self.messages:
            prefix = f"[{msg.role}] "
            parts.append(prefix + msg.content)
        return "\n\n".join(parts)


# ============== 会话捕获器 ==============

class SessionCapture:
    """会话捕获管理器"""

    def __init__(self):
        self.config = get_config()
        self.current_session: Optional[Session] = None
        self.last_activity = 0.0
        self._agent_patterns = self._compile_agent_patterns()

    def _compile_agent_patterns(self) -> List[Tuple[re.Pattern, str]]:
        """编译AI Agent识别模式"""
        agents = self.config.get("capture.agents", [])
        patterns = []
        for agent in agents:
            # 匹配常见的提示符模式
            pattern = re.compile(
                rf"(^|\n)(\[?{agent}\]?[>\:\$#]\s*|{agent}\s*[>\:\$#]\s*)",
                re.IGNORECASE
            )
            patterns.append((pattern, agent))
        return patterns

    def detect_agent(self, text: str) -> Tuple[bool, str]:
        """检测文本是否来自AI Agent会话"""
        for pattern, agent in self._agent_patterns:
            if pattern.search(text):
                return True, agent
        return False, ""

    def start_session(self, agent: str = "", project: str = "", title: str = "") -> Session:
        """开始新会话"""
        self.current_session = Session(title=title, agent=agent, project=project)
        self.last_activity = now_timestamp()
        return self.current_session

    def add_input(self, content: str, metadata: Optional[Dict[str, Any]] = None) -> Optional[Message]:
        """添加用户输入"""
        if not self.current_session:
            self.start_session()

        # 检查会话超时
        timeout = self.config.get("capture.session_timeout", 300)
        if now_timestamp() - self.last_activity > timeout:
            self.save_current_session()
            self.start_session()

        self.last_activity = now_timestamp()
        return self.current_session.add_message("user", content, metadata)

    def add_output(self, content: str, metadata: Optional[Dict[str, Any]] = None) -> Optional[Message]:
        """添加AI输出"""
        if not self.current_session:
            self.start_session()
        self.last_activity = now_timestamp()
        return self.current_session.add_message("assistant", content, metadata)

    def add_system(self, content: str, metadata: Optional[Dict[str, Any]] = None) -> Optional[Message]:
        """添加系统消息"""
        if not self.current_session:
            self.start_session()
        return self.current_session.add_message("system", content, metadata)

    def save_current_session(self) -> Optional[str]:
        """保存当前会话到文件"""
        if not self.current_session or not self.current_session.messages:
            return None

        session_dir = self.config.get_sessions_dir()
        filename = f"{safe_filename(self.current_session.id)}.json"
        filepath = os.path.join(session_dir, filename)

        save_json(filepath, self.current_session.to_dict())
        return filepath

    def import_file(self, filepath: str, fmt: Optional[str] = None) -> Optional[Session]:
        """导入会话文件"""
        if not os.path.exists(filepath):
            return None

        if fmt is None:
            fmt = self._detect_format(filepath)

        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()

        return self.import_content(content, fmt)

    def import_content(self, content: str, fmt: str = "text") -> Optional[Session]:
        """导入会话内容"""
        if fmt == "json":
            return self._import_json(content)
        elif fmt == "markdown":
            return self._import_markdown(content)
        elif fmt == "text":
            return self._import_text(content)
        return None

    def _detect_format(self, filepath: str) -> str:
        """检测文件格式"""
        ext = os.path.splitext(filepath)[1].lower()
        if ext in (".json", ".jsonl"):
            return "json"
        if ext in (".md", ".markdown"):
            return "markdown"
        return "text"

    def _import_json(self, content: str) -> Optional[Session]:
        """导入JSON格式"""
        try:
            data = json.loads(content)
            if isinstance(data, list):
                # 假设是消息列表
                session = Session()
                for item in data:
                    role = item.get("role", "user")
                    content_text = item.get("content", "")
                    session.add_message(role, content_text)
                return session
            elif isinstance(data, dict):
                if "messages" in data:
                    return Session.from_dict(data)
                # 单条消息
                session = Session()
                session.add_message("user", json.dumps(data, ensure_ascii=False))
                return session
        except json.JSONDecodeError:
            pass
        return None

    def _import_markdown(self, content: str) -> Optional[Session]:
        """导入Markdown格式"""
        session = Session()
        lines = content.split("\n")
        current_role = "user"
        current_content = []

        for line in lines:
            stripped = line.strip()
            # 检测角色标记
            if stripped.startswith("# User") or stripped.startswith("## User"):
                if current_content:
                    session.add_message(current_role, "\n".join(current_content))
                    current_content = []
                current_role = "user"
            elif stripped.startswith("# Assistant") or stripped.startswith("## Assistant"):
                if current_content:
                    session.add_message(current_role, "\n".join(current_content))
                    current_content = []
                current_role = "assistant"
            elif stripped.startswith("# System") or stripped.startswith("## System"):
                if current_content:
                    session.add_message(current_role, "\n".join(current_content))
                    current_content = []
                current_role = "system"
            else:
                current_content.append(line)

        if current_content:
            session.add_message(current_role, "\n".join(current_content))

        return session if session.messages else None

    def _import_text(self, content: str) -> Optional[Session]:
        """导入纯文本格式"""
        session = Session()
        # 尝试按常见分隔符分割
        parts = re.split(r"\n(?:[\-=]{3,}|\n)\n", content)
        if len(parts) > 1:
            for i, part in enumerate(parts):
                role = "assistant" if i % 2 == 1 else "user"
                session.add_message(role, part.strip())
        else:
            session.add_message("user", content)
        return session

    def auto_capture(self, text: str) -> Tuple[bool, str]:
        """
        自动捕获终端输出
        返回: (是否捕获, 状态信息)
        """
        if not self.config.get("capture.enabled", True):
            return False, "capture disabled"

        is_agent, agent_name = self.detect_agent(text)
        if not is_agent:
            return False, "no agent detected"

        if not self.current_session:
            self.start_session(agent=agent_name)
        elif self.current_session.agent != agent_name:
            self.save_current_session()
            self.start_session(agent=agent_name)

        # 判断是输入还是输出
        # 简化逻辑：包含提示符的是输入，否则是输出
        if any(p[0].search(text) for p in self._agent_patterns):
            self.add_output(text)
        else:
            self.add_input(text)

        return True, f"captured for {agent_name}"


# ============== 便捷函数 ==============

def create_capture() -> SessionCapture:
    """创建会话捕获器"""
    return SessionCapture()


def import_session(filepath: str, fmt: Optional[str] = None) -> Optional[Session]:
    """导入会话文件"""
    capture = SessionCapture()
    return capture.import_file(filepath, fmt)
