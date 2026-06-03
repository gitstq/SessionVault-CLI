"""
SessionVault-CLI - 归档管理模块
管理会话索引、存储、加载、删除等操作。
"""

import os
import glob
from typing import Any, Dict, List, Optional
from .utils import load_json, save_json, ensure_dir, now_timestamp
from .config import get_config
from .capture import Session


# ============== 会话索引 ==============

class SessionIndex:
    """会话索引管理器"""

    def __init__(self):
        self.config = get_config()
        self.index_file = self.config.get_index_file()
        self.sessions_dir = self.config.get_sessions_dir()
        self._index: Dict[str, Dict[str, Any]] = {}
        self._load()

    def _load(self):
        """加载索引"""
        data = load_json(self.index_file)
        if data and isinstance(data, dict):
            self._index = data
        else:
            self._index = {}
            self._rebuild()

    def _save(self):
        """保存索引"""
        save_json(self.index_file, self._index)

    def _rebuild(self):
        """重建索引"""
        self._index = {}
        pattern = os.path.join(self.sessions_dir, "*.json")
        for filepath in glob.glob(pattern):
            try:
                data = load_json(filepath)
                if data and "id" in data:
                    self._index[data["id"]] = self._extract_meta(data, filepath)
            except Exception:
                continue
        self._save()

    def _extract_meta(self, data: Dict[str, Any], filepath: str) -> Dict[str, Any]:
        """从会话数据提取索引元数据"""
        return {
            "id": data.get("id", ""),
            "title": data.get("title", "Untitled"),
            "agent": data.get("agent", ""),
            "project": data.get("project", ""),
            "tags": data.get("tags", []),
            "summary": data.get("summary", ""),
            "created_at": data.get("created_at", 0),
            "updated_at": data.get("updated_at", 0),
            "message_count": len(data.get("messages", [])),
            "filepath": filepath,
        }

    def add(self, session: Session) -> str:
        """添加会话到索引"""
        session_id = session.id
        filename = f"{session_id}.json"
        filepath = os.path.join(self.sessions_dir, filename)

        # 保存会话文件
        save_json(filepath, session.to_dict())

        # 更新索引
        self._index[session_id] = self._extract_meta(session.to_dict(), filepath)
        self._save()

        return session_id

    def get(self, session_id: str) -> Optional[Session]:
        """获取会话"""
        meta = self._index.get(session_id)
        if not meta:
            return None

        filepath = meta.get("filepath")
        if not filepath or not os.path.exists(filepath):
            return None

        data = load_json(filepath)
        if data:
            return Session.from_dict(data)
        return None

    def update(self, session: Session) -> bool:
        """更新会话"""
        session_id = session.id
        if session_id not in self._index:
            return False

        meta = self._index[session_id]
        filepath = meta.get("filepath")
        if not filepath:
            return False

        save_json(filepath, session.to_dict())
        self._index[session_id] = self._extract_meta(session.to_dict(), filepath)
        self._save()
        return True

    def delete(self, session_id: str) -> bool:
        """删除会话"""
        meta = self._index.get(session_id)
        if not meta:
            return False

        filepath = meta.get("filepath")
        if filepath and os.path.exists(filepath):
            os.remove(filepath)

        del self._index[session_id]
        self._save()
        return True

    def list_all(self) -> List[Dict[str, Any]]:
        """列出所有会话元数据"""
        return sorted(
            self._index.values(),
            key=lambda x: x.get("updated_at", 0),
            reverse=True
        )

    def list_by_tag(self, tag: str) -> List[Dict[str, Any]]:
        """按标签列出会话"""
        return [
            meta for meta in self._index.values()
            if tag in meta.get("tags", [])
        ]

    def list_by_agent(self, agent: str) -> List[Dict[str, Any]]:
        """按Agent列出会话"""
        return [
            meta for meta in self._index.values()
            if meta.get("agent", "").lower() == agent.lower()
        ]

    def list_by_project(self, project: str) -> List[Dict[str, Any]]:
        """按项目列出会话"""
        return [
            meta for meta in self._index.values()
            if meta.get("project", "").lower() == project.lower()
        ]

    def search_ids(self, query: str) -> List[str]:
        """搜索会话ID"""
        results = []
        q = query.lower()
        for session_id, meta in self._index.items():
            if q in meta.get("title", "").lower():
                results.append(session_id)
            elif q in meta.get("summary", "").lower():
                results.append(session_id)
            elif any(q in t.lower() for t in meta.get("tags", [])):
                results.append(session_id)
        return results

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        total = len(self._index)
        agents = {}
        projects = {}
        tags = {}
        total_messages = 0

        for meta in self._index.values():
            agent = meta.get("agent", "unknown")
            agents[agent] = agents.get(agent, 0) + 1

            project = meta.get("project", "unknown")
            projects[project] = projects.get(project, 0) + 1

            for tag in meta.get("tags", []):
                tags[tag] = tags.get(tag, 0) + 1

            total_messages += meta.get("message_count", 0)

        return {
            "total_sessions": total,
            "total_messages": total_messages,
            "agents": agents,
            "projects": projects,
            "tags": tags,
        }

    def cleanup_orphaned(self) -> int:
        """清理孤立的索引条目"""
        to_remove = []
        for session_id, meta in self._index.items():
            filepath = meta.get("filepath")
            if not filepath or not os.path.exists(filepath):
                to_remove.append(session_id)

        for session_id in to_remove:
            del self._index[session_id]

        if to_remove:
            self._save()

        return len(to_remove)


# ============== 归档管理器 ==============

class ArchiveManager:
    """归档管理器（高级接口）"""

    def __init__(self):
        self.index = SessionIndex()
        self.config = get_config()

    def save_session(self, session: Session) -> str:
        """保存会话"""
        return self.index.add(session)

    def load_session(self, session_id: str) -> Optional[Session]:
        """加载会话"""
        return self.index.get(session_id)

    def delete_session(self, session_id: str) -> bool:
        """删除会话"""
        return self.index.delete(session_id)

    def update_session(self, session: Session) -> bool:
        """更新会话"""
        return self.index.update(session)

    def list_sessions(self, tag: Optional[str] = None,
                      agent: Optional[str] = None,
                      project: Optional[str] = None) -> List[Dict[str, Any]]:
        """列出会话（支持筛选）"""
        if tag:
            return self.index.list_by_tag(tag)
        if agent:
            return self.index.list_by_agent(agent)
        if project:
            return self.index.list_by_project(project)
        return self.index.list_all()

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return self.index.get_stats()

    def import_session(self, filepath: str, fmt: Optional[str] = None) -> Optional[str]:
        """导入会话文件"""
        from .capture import import_session
        session = import_session(filepath, fmt)
        if session:
            return self.save_session(session)
        return None

    def export_session(self, session_id: str, output_dir: str,
                       fmt: str = "json") -> Optional[str]:
        """导出单个会话"""
        session = self.load_session(session_id)
        if not session:
            return None

        ensure_dir(output_dir)
        from .exporter import SessionExporter
        exporter = SessionExporter()

        if fmt == "json":
            content = exporter.to_json(session)
            ext = "json"
        elif fmt == "markdown":
            content = exporter.to_markdown(session)
            ext = "md"
        elif fmt == "html":
            content = exporter.to_html(session)
            ext = "html"
        else:
            return None

        filename = f"{session_id}.{ext}"
        filepath = os.path.join(output_dir, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)

        return filepath


# ============== 便捷函数 ==============

def get_archive() -> ArchiveManager:
    """获取归档管理器"""
    return ArchiveManager()
