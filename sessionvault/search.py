"""
SessionVault-CLI - 搜索检索模块
提供全文搜索、标签筛选、模糊匹配、关键词高亮等功能。
"""

import re
from typing import Any, Dict, List, Optional, Tuple
from .utils import (
    fuzzy_match, compute_similarity, highlight_keywords,
    strip_ansi, format_datetime
)
from .config import get_config
from .archive import SessionIndex


# ============== 搜索结果 ==============

class SearchResult:
    """搜索结果项"""

    def __init__(self, session_id: str, title: str, score: float = 0.0,
                 highlights: Optional[Dict[str, List[str]]] = None,
                 metadata: Optional[Dict[str, Any]] = None):
        self.session_id = session_id
        self.title = title
        self.score = score
        self.highlights = highlights or {}
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "title": self.title,
            "score": self.score,
            "highlights": self.highlights,
            "metadata": self.metadata,
        }


# ============== 搜索引擎 ==============

class SearchEngine:
    """搜索引擎"""

    def __init__(self):
        self.config = get_config()
        self.index = SessionIndex()
        self.fuzzy_threshold = self.config.get("search.fuzzy_threshold", 0.6)
        self.highlight_enabled = self.config.get("search.highlight_matches", True)

    def search(self, query: str, limit: int = 20,
               tags: Optional[List[str]] = None,
               agent: Optional[str] = None,
               project: Optional[str] = None,
               date_from: Optional[str] = None,
               date_to: Optional[str] = None) -> List[SearchResult]:
        """
        全文搜索会话

        Args:
            query: 搜索关键词
            limit: 返回结果数量限制
            tags: 标签筛选
            agent: Agent筛选
            project: 项目筛选
            date_from: 起始日期 (YYYY-MM-DD)
            date_to: 结束日期 (YYYY-MM-DD)
        """
        if not query and not tags and not agent and not project:
            # 无查询条件，返回所有（按时间倒序）
            return self._list_all(limit)

        results: List[SearchResult] = []
        keywords = self._tokenize(query)

        for meta in self.index.list_all():
            # 应用筛选条件
            if tags and not any(t in meta.get("tags", []) for t in tags):
                continue
            if agent and meta.get("agent", "").lower() != agent.lower():
                continue
            if project and meta.get("project", "").lower() != project.lower():
                continue
            if date_from or date_to:
                if not self._date_in_range(meta, date_from, date_to):
                    continue

            # 计算匹配分数
            score, highlights = self._compute_score(meta, keywords, query)

            if score > 0 or (not query):
                results.append(SearchResult(
                    session_id=meta["id"],
                    title=meta.get("title", "Untitled"),
                    score=score,
                    highlights=highlights,
                    metadata=meta
                ))

        # 按分数排序
        results.sort(key=lambda x: x.score, reverse=True)
        return results[:limit]

    def fuzzy_search(self, query: str, limit: int = 20) -> List[SearchResult]:
        """模糊搜索"""
        if not query:
            return self._list_all(limit)

        results = []
        query_lower = query.lower()

        for meta in self.index.list_all():
            score = 0.0
            highlights = {}

            # 标题匹配
            title = meta.get("title", "")
            title_score = fuzzy_match(query_lower, title.lower())
            if title_score > 0:
                score += title_score * 2.0
                highlights["title"] = [query]

            # 摘要匹配
            summary = meta.get("summary", "")
            summary_score = fuzzy_match(query_lower, summary.lower())
            if summary_score > 0:
                score += summary_score * 1.5
                highlights["summary"] = [query]

            # 标签匹配
            tags = meta.get("tags", [])
            for tag in tags:
                tag_score = fuzzy_match(query_lower, tag.lower())
                if tag_score > 0:
                    score += tag_score * 1.8
                    highlights.setdefault("tags", []).append(query)

            # Agent匹配
            agent = meta.get("agent", "")
            agent_score = fuzzy_match(query_lower, agent.lower())
            if agent_score > 0:
                score += agent_score * 1.2
                highlights["agent"] = [query]

            if score >= self.fuzzy_threshold:
                results.append(SearchResult(
                    session_id=meta["id"],
                    title=title,
                    score=score,
                    highlights=highlights,
                    metadata=meta
                ))

        results.sort(key=lambda x: x.score, reverse=True)
        return results[:limit]

    def search_by_content(self, query: str, limit: int = 20) -> List[SearchResult]:
        """搜索会话内容（加载完整会话）"""
        if not query:
            return self._list_all(limit)

        results = []
        keywords = self._tokenize(query)

        for meta in self.index.list_all():
            session = self.index.get(meta["id"])
            if not session:
                continue

            full_text = session.full_text.lower()
            score = 0.0
            highlights = {}

            for keyword in keywords:
                if keyword in full_text:
                    # 计算关键词出现次数
                    count = full_text.count(keyword)
                    score += min(count * 0.5, 3.0)
                    highlights.setdefault("content", []).append(keyword)

            # 标题加权
            title = meta.get("title", "").lower()
            for keyword in keywords:
                if keyword in title:
                    score += 2.0
                    highlights.setdefault("title", []).append(keyword)

            if score > 0:
                results.append(SearchResult(
                    session_id=meta["id"],
                    title=meta.get("title", "Untitled"),
                    score=score,
                    highlights=highlights,
                    metadata=meta
                ))

        results.sort(key=lambda x: x.score, reverse=True)
        return results[:limit]

    def advanced_search(self, query: str, **filters) -> List[SearchResult]:
        """
        高级搜索（支持语法）

        支持:
        - tag:bugfix 按标签搜索
        - agent:claude 按Agent搜索
        - project:myproject 按项目搜索
        - before:2024-01-01 日期筛选
        - after:2024-01-01 日期筛选
        """
        # 解析查询中的过滤器
        parsed_query, parsed_filters = self._parse_query(query)

        # 合并过滤器
        parsed_filters.update(filters)

        return self.search(
            query=parsed_query,
            limit=parsed_filters.get("limit", 20),
            tags=parsed_filters.get("tags"),
            agent=parsed_filters.get("agent"),
            project=parsed_filters.get("project"),
            date_from=parsed_filters.get("date_from"),
            date_to=parsed_filters.get("date_to"),
        )

    def _parse_query(self, query: str) -> Tuple[str, Dict[str, Any]]:
        """解析高级查询语法"""
        filters: Dict[str, Any] = {}
        remaining = []

        # 匹配过滤器模式
        filter_pattern = re.compile(
            r"(tag|agent|project|before|after|from|to):([^\s]+)",
            re.IGNORECASE
        )

        for match in filter_pattern.finditer(query):
            key = match.group(1).lower()
            value = match.group(2)

            if key == "tag":
                filters.setdefault("tags", []).append(value)
            elif key == "agent":
                filters["agent"] = value
            elif key == "project":
                filters["project"] = value
            elif key in ("before", "to"):
                filters["date_to"] = value
            elif key in ("after", "from"):
                filters["date_from"] = value

        # 移除过滤器部分，保留纯查询
        clean_query = filter_pattern.sub("", query).strip()
        return clean_query, filters

    def _tokenize(self, query: str) -> List[str]:
        """分词"""
        if not query:
            return []
        # 简单分词：按空格和标点分割
        tokens = re.split(r"[\s\W]+", query.lower())
        return [t for t in tokens if len(t) > 1]

    def _compute_score(self, meta: Dict[str, Any], keywords: List[str],
                       raw_query: str) -> Tuple[float, Dict[str, List[str]]]:
        """计算匹配分数和高亮"""
        score = 0.0
        highlights: Dict[str, List[str]] = {}

        if not keywords:
            return 0.0, highlights

        # 标题匹配（权重最高）
        title = meta.get("title", "").lower()
        for kw in keywords:
            if kw in title:
                score += 3.0
                highlights.setdefault("title", []).append(kw)

        # 摘要匹配
        summary = meta.get("summary", "").lower()
        for kw in keywords:
            if kw in summary:
                score += 2.0
                highlights.setdefault("summary", []).append(kw)

        # 标签匹配
        tags = [t.lower() for t in meta.get("tags", [])]
        for kw in keywords:
            if any(kw in t for t in tags):
                score += 2.5
                highlights.setdefault("tags", []).append(kw)

        # Agent匹配
        agent = meta.get("agent", "").lower()
        for kw in keywords:
            if kw in agent:
                score += 1.5
                highlights.setdefault("agent", []).append(kw)

        # 精确短语匹配加分
        if raw_query.lower() in title:
            score += 5.0
        if raw_query.lower() in summary:
            score += 3.0

        return score, highlights

    def _date_in_range(self, meta: Dict[str, Any],
                       date_from: Optional[str],
                       date_to: Optional[str]) -> bool:
        """检查日期是否在范围内"""
        import datetime
        updated = meta.get("updated_at", 0)
        if not updated:
            return True

        try:
            dt = datetime.datetime.fromtimestamp(updated)
            date_str = dt.strftime("%Y-%m-%d")

            if date_from and date_str < date_from:
                return False
            if date_to and date_str > date_to:
                return False
            return True
        except (ValueError, OSError):
            return True

    def _list_all(self, limit: int) -> List[SearchResult]:
        """列出所有会话"""
        results = []
        for meta in self.index.list_all()[:limit]:
            results.append(SearchResult(
                session_id=meta["id"],
                title=meta.get("title", "Untitled"),
                score=0.0,
                metadata=meta
            ))
        return results

    def get_suggestions(self, partial: str, limit: int = 10) -> List[str]:
        """获取搜索建议"""
        if not partial or len(partial) < 2:
            return []

        suggestions: set = set()
        partial_lower = partial.lower()

        for meta in self.index.list_all():
            # 标题建议
            title = meta.get("title", "")
            if partial_lower in title.lower():
                suggestions.add(title)

            # 标签建议
            for tag in meta.get("tags", []):
                if partial_lower in tag.lower():
                    suggestions.add(f"tag:{tag}")

            # Agent建议
            agent = meta.get("agent", "")
            if partial_lower in agent.lower():
                suggestions.add(f"agent:{agent}")

        return sorted(list(suggestions))[:limit]


# ============== 便捷函数 ==============

def create_search_engine() -> SearchEngine:
    """创建搜索引擎"""
    return SearchEngine()


def quick_search(query: str, **kwargs) -> List[SearchResult]:
    """快速搜索"""
    engine = SearchEngine()
    return engine.search(query, **kwargs)


def search_by_tag(tag: str, limit: int = 20) -> List[SearchResult]:
    """按标签搜索"""
    engine = SearchEngine()
    return engine.search("", tags=[tag], limit=limit)
