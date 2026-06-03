"""
SessionVault-CLI - 知识萃取模块
从会话中提取代码片段、命令行、解决方案、学习笔记等。
"""

import re
from typing import Any, Dict, List, Optional
from .utils import (
    extract_code_blocks, extract_commands, extract_urls,
    format_datetime
)
from .capture import Session


# ============== 知识项 ==============

class KnowledgeItem:
    """知识项"""

    def __init__(self, item_type: str, content: str, source: str = "",
                 metadata: Optional[Dict[str, Any]] = None):
        self.type = item_type  # "code", "command", "solution", "note", "url"
        self.content = content
        self.source = source
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type,
            "content": self.content,
            "source": self.source,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KnowledgeItem":
        return cls(
            item_type=data.get("type", "note"),
            content=data.get("content", ""),
            source=data.get("source", ""),
            metadata=data.get("metadata", {}),
        )


# ============== 知识萃取器 ==============

class KnowledgeExtractor:
    """知识萃取器"""

    def __init__(self):
        self.min_code_lines = 2

    def extract_from_session(self, session: Session) -> Dict[str, List[KnowledgeItem]]:
        """从会话中提取所有知识"""
        results: Dict[str, List[KnowledgeItem]] = {
            "code": [],
            "commands": [],
            "urls": [],
            "solutions": [],
            "notes": [],
        }

        full_text = session.full_text

        # 提取代码块
        code_blocks = extract_code_blocks(full_text)
        for block in code_blocks:
            lines = block["code"].split("\n")
            if len(lines) >= self.min_code_lines:
                item = KnowledgeItem(
                    item_type="code",
                    content=block["code"],
                    source=session.id,
                    metadata={"language": block.get("language", "")}
                )
                results["code"].append(item)

        # 提取命令行
        commands = extract_commands(full_text)
        for cmd in commands:
            item = KnowledgeItem(
                item_type="command",
                content=cmd,
                source=session.id
            )
            results["commands"].append(item)

        # 提取URL
        urls = extract_urls(full_text)
        for url in urls:
            item = KnowledgeItem(
                item_type="url",
                content=url,
                source=session.id
            )
            results["urls"].append(item)

        # 提取解决方案
        solutions = self._extract_solutions(full_text)
        for sol in solutions:
            item = KnowledgeItem(
                item_type="solution",
                content=sol,
                source=session.id
            )
            results["solutions"].append(item)

        # 提取学习笔记
        notes = self._extract_notes(full_text)
        for note in notes:
            item = KnowledgeItem(
                item_type="note",
                content=note,
                source=session.id
            )
            results["notes"].append(item)

        return results

    def _extract_solutions(self, text: str) -> List[str]:
        """提取解决方案（基于模式匹配）"""
        solutions = []

        # 匹配 "解决方案"、"fix"、"解决" 等标记后的内容
        patterns = [
            r"(?:solution|fix|workaround|resolution)[:\s]+(.+?)(?=\n\n|\n(?:solution|fix|workaround|resolution)|\Z)",
            r"(?:解决|方案|修复)[:\s]*(.+?)(?=\n\n|\n(?:解决|方案|修复)|\Z)",
            r"(?:here's|here is|try this)[:\s]*(.+?)(?=\n\n|\Z)",
        ]

        for pattern in patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE | re.DOTALL):
                content = match.group(1).strip()
                if len(content) > 20:
                    solutions.append(content)

        return solutions

    def _extract_notes(self, text: str) -> List[str]:
        """提取学习笔记（基于模式匹配）"""
        notes = []

        # 匹配 "Note:"、"注意"、"Important" 等标记
        patterns = [
            r"(?:note|tip|hint|important|warning|caution)[:\s]+(.+?)(?=\n\n|\n(?:note|tip|hint|important|warning|caution)|\Z)",
            r"(?:注意|提示|重要|警告)[:\s]*(.+?)(?=\n\n|\n(?:注意|提示|重要|警告)|\Z)",
            r"(?:best practice|recommendation)[:\s]+(.+?)(?=\n\n|\Z)",
        ]

        for pattern in patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE | re.DOTALL):
                content = match.group(1).strip()
                if len(content) > 10:
                    notes.append(content)

        return notes

    def generate_summary(self, session: Session) -> str:
        """生成会话摘要"""
        if not session.messages:
            return "Empty session"

        parts = []

        # 概述
        parts.append(f"Session: {session.title}")
        parts.append(f"Messages: {len(session.messages)}")
        if session.agent:
            parts.append(f"Agent: {session.agent}")

        # 提取关键消息
        key_messages = []
        for i, msg in enumerate(session.messages[:10]):  # 限制前10条
            prefix = "User" if msg.role == "user" else "AI" if msg.role == "assistant" else "System"
            content = msg.content[:200] + "..." if len(msg.content) > 200 else msg.content
            key_messages.append(f"{i+1}. [{prefix}] {content}")

        parts.append("\nKey Messages:")
        parts.extend(key_messages)

        # 提取的知识
        knowledge = self.extract_from_session(session)
        if knowledge["code"]:
            parts.append(f"\nCode snippets: {len(knowledge['code'])}")
        if knowledge["commands"]:
            parts.append(f"Commands: {len(knowledge['commands'])}")
        if knowledge["urls"]:
            parts.append(f"References: {len(knowledge['urls'])}")

        return "\n".join(parts)

    def extract_decisions(self, session: Session) -> List[str]:
        """提取关键决策点"""
        decisions = []
        text = session.full_text

        # 匹配决策模式
        patterns = [
            r"(?:decided|decision|choose|chose|opted|selected)[:\s]+(.+?)(?=\n\n|\Z)",
            r"(?:决定|选择|采用|使用)[:\s]*(.+?)(?=\n\n|\Z)",
            r"(?:we should|let's|I recommend|suggest)[:\s]+(.+?)(?=\n\n|\Z)",
            r"(?:最终|最后)[:\s]*(.+?)(?=\n\n|\Z)",
        ]

        for pattern in patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE | re.DOTALL):
                content = match.group(1).strip()
                if len(content) > 10:
                    decisions.append(content)

        return decisions

    def extract_best_practices(self, session: Session) -> List[str]:
        """提取最佳实践"""
        practices = []
        text = session.full_text

        patterns = [
            r"(?:best practice|recommended|good practice|should)[:\s]+(.+?)(?=\n\n|\Z)",
            r"(?:最佳实践|建议|推荐)[:\s]*(.+?)(?=\n\n|\Z)",
            r"(?:it's better to|prefer|avoid)[:\s]+(.+?)(?=\n\n|\Z)",
        ]

        for pattern in patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE | re.DOTALL):
                content = match.group(1).strip()
                if len(content) > 10:
                    practices.append(content)

        return practices

    def generate_knowledge_base_entry(self, session: Session) -> Dict[str, Any]:
        """生成知识库条目"""
        knowledge = self.extract_from_session(session)

        return {
            "session_id": session.id,
            "title": session.title,
            "agent": session.agent,
            "tags": session.tags,
            "summary": session.summary or self.generate_summary(session)[:500],
            "decisions": self.extract_decisions(session),
            "best_practices": self.extract_best_practices(session),
            "code_snippets": [item.to_dict() for item in knowledge["code"]],
            "commands": [item.to_dict() for item in knowledge["commands"]],
            "references": [item.to_dict() for item in knowledge["urls"]],
            "solutions": [item.to_dict() for item in knowledge["solutions"]],
            "notes": [item.to_dict() for item in knowledge["notes"]],
        }


# ============== 便捷函数 ==============

def create_extractor() -> KnowledgeExtractor:
    """创建知识萃取器"""
    return KnowledgeExtractor()


def extract_knowledge(session: Session) -> Dict[str, List[KnowledgeItem]]:
    """从会话提取知识"""
    extractor = KnowledgeExtractor()
    return extractor.extract_from_session(session)


def generate_session_summary(session: Session) -> str:
    """生成会话摘要"""
    extractor = KnowledgeExtractor()
    return extractor.generate_summary(session)
