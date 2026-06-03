"""
SessionVault-CLI - 智能标签模块
基于规则和关键词自动为会话打标签。
"""

import re
from typing import Any, Dict, List, Optional, Set
from .utils import extract_code_blocks, extract_commands, extract_urls
from .config import get_config
from .capture import Session


# ============== 标签规则 ==============

class TagRule:
    """标签规则"""

    def __init__(self, name: str, tags: List[str],
                 keywords: List[str] = None, patterns: List[str] = None):
        self.name = name
        self.tags = tags or []
        self.keywords = [k.lower() for k in (keywords or [])]
        self.patterns = [re.compile(p, re.IGNORECASE) for p in (patterns or [])]

    def match(self, text: str) -> bool:
        """检查文本是否匹配规则"""
        text_lower = text.lower()

        # 关键词匹配
        for keyword in self.keywords:
            if keyword in text_lower:
                return True

        # 正则匹配
        for pattern in self.patterns:
            if pattern.search(text):
                return True

        return False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "tags": self.tags,
            "keywords": self.keywords,
            "patterns": [p.pattern for p in self.patterns],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TagRule":
        return cls(
            name=data.get("name", ""),
            tags=data.get("tags", []),
            keywords=data.get("keywords", []),
            patterns=data.get("patterns", []),
        )


# ============== 智能标签器 ==============

class SmartTagger:
    """智能标签生成器"""

    def __init__(self):
        self.config = get_config()
        self.rules: List[TagRule] = []
        self._load_rules()

    def _load_rules(self):
        """加载标签规则"""
        rule_data = self.config.get_tag_rules()
        for data in rule_data:
            try:
                rule = TagRule.from_dict(data)
                self.rules.append(rule)
            except Exception:
                continue

    def tag_session(self, session: Session) -> List[str]:
        """为会话生成标签"""
        if not self.config.get("tagging.enabled", True):
            return []

        tags: Set[str] = set()

        # 添加默认标签
        default_tags = self.config.get("tagging.default_tags", [])
        tags.update(default_tags)

        # 根据Agent添加标签
        if session.agent:
            tags.add(session.agent.lower())

        # 获取会话全文
        full_text = session.full_text

        # 应用规则
        for rule in self.rules:
            if rule.match(full_text):
                tags.update(rule.tags)

        # 根据内容特征添加标签
        tags.update(self._detect_content_features(full_text))

        return sorted(list(tags))

    def _detect_content_features(self, text: str) -> Set[str]:
        """检测内容特征并返回标签"""
        features: Set[str] = set()

        # 检测代码块
        code_blocks = extract_code_blocks(text)
        if code_blocks:
            features.add("code")
            # 检测编程语言
            for block in code_blocks:
                lang = block.get("language", "").lower()
                if lang:
                    features.add(f"lang:{lang}")

            # 根据代码内容添加标签
            all_code = "\n".join(b.get("code", "") for b in code_blocks)
            if any(kw in all_code for kw in ["def ", "class ", "function", "=>"]):
                features.add("function")
            if any(kw in all_code for kw in ["import ", "from ", "require(", "include"]):
                features.add("import")
            if any(kw in all_code for kw in ["test", "assert", "expect"]):
                features.add("test")

        # 检测命令行
        commands = extract_commands(text)
        if commands:
            features.add("command")
            # 检测命令类型
            for cmd in commands:
                cmd_lower = cmd.lower()
                if any(kw in cmd_lower for kw in ["git ", "git\n"]):
                    features.add("git")
                if any(kw in cmd_lower for kw in ["docker", "kubectl"]):
                    features.add("container")
                if any(kw in cmd_lower for kw in ["pip ", "npm ", "yarn ", "pipenv", "poetry"]):
                    features.add("package")
                if any(kw in cmd_lower for kw in ["pytest", "unittest", "jest", "mocha"]):
                    features.add("testing")
                if any(kw in cmd_lower for kw in ["ssh", "scp", "rsync"]):
                    features.add("remote")

        # 检测URL
        urls = extract_urls(text)
        if urls:
            features.add("reference")
            for url in urls:
                if "github.com" in url or "gitlab.com" in url:
                    features.add("github")
                if "stackoverflow.com" in url:
                    features.add("stackoverflow")
                if "docs." in url or "documentation" in url:
                    features.add("docs")

        # 检测问题/错误
        if any(p.search(text) for p in [
            re.compile(r"error[:\s]", re.I),
            re.compile(r"exception[:\s]", re.I),
            re.compile(r"traceback", re.I),
            re.compile(r"failed", re.I),
        ]):
            features.add("error")

        # 检测问题
        if "?" in text or any(p.search(text) for p in [
            re.compile(r"how (to|do|can)", re.I),
            re.compile(r"what (is|are|does)", re.I),
            re.compile(r"why (is|does)", re.I),
        ]):
            features.add("question")

        return features

    def suggest_tags(self, text: str, existing_tags: List[str] = None) -> List[str]:
        """根据文本建议标签"""
        suggestions: Set[str] = set()
        existing = set(t.lower() for t in (existing_tags or []))

        for rule in self.rules:
            if rule.match(text):
                for tag in rule.tags:
                    if tag.lower() not in existing:
                        suggestions.add(tag)

        suggestions.update(self._detect_content_features(text))

        return sorted(list(suggestions - existing))

    def add_rule(self, name: str, tags: List[str],
                 keywords: List[str] = None, patterns: List[str] = None):
        """添加标签规则"""
        rule = TagRule(name, tags, keywords, patterns)
        self.rules.append(rule)
        self.config.add_tag_rule(name, tags, keywords or [], patterns or [])
        self.config.save()

    def remove_rule(self, name: str) -> bool:
        """删除标签规则"""
        for i, rule in enumerate(self.rules):
            if rule.name == name:
                self.rules.pop(i)
                self.config.remove_tag_rule(name)
                self.config.save()
                return True
        return False

    def list_rules(self) -> List[Dict[str, Any]]:
        """列出所有规则"""
        return [rule.to_dict() for rule in self.rules]


# ============== 主题提取 ==============

class TopicExtractor:
    """主题提取器"""

    # 停用词
    STOP_WORDS = {
        "the", "a", "an", "is", "are", "was", "were", "be", "been",
        "being", "have", "has", "had", "do", "does", "did", "will",
        "would", "could", "should", "may", "might", "must", "shall",
        "can", "need", "dare", "ought", "used", "to", "of", "in",
        "for", "on", "with", "at", "by", "from", "as", "into",
        "through", "during", "before", "after", "above", "below",
        "between", "under", "again", "further", "then", "once",
        "here", "there", "when", "where", "why", "how", "all",
        "each", "few", "more", "most", "other", "some", "such",
        "no", "nor", "not", "only", "own", "same", "so", "than",
        "too", "very", "just", "and", "but", "if", "or", "because",
        "until", "while", "this", "that", "these", "those", "i",
        "me", "my", "myself", "we", "our", "you", "your", "he",
        "him", "his", "she", "her", "it", "its", "they", "them",
        "their", "what", "which", "who", "whom", "am", "it", "s",
        "i", "you", "he", "she", "we", "they", "it", "this", "that",
    }

    def extract_keywords(self, text: str, top_n: int = 10) -> List[str]:
        """提取关键词"""
        # 清洗文本
        text = re.sub(r"[^\w\s]", " ", text.lower())
        words = text.split()

        # 统计词频
        word_freq: Dict[str, int] = {}
        for word in words:
            if len(word) < 3 or word in self.STOP_WORDS:
                continue
            word_freq[word] = word_freq.get(word, 0) + 1

        # 返回高频词
        sorted_words = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)
        return [w[0] for w in sorted_words[:top_n]]

    def generate_summary(self, text: str, max_length: int = 200) -> str:
        """生成文本摘要（简化版）"""
        # 提取第一句或前N个字符
        sentences = re.split(r"[.!?。！？]\s+", text)
        if sentences:
            first = sentences[0].strip()
            if len(first) <= max_length:
                return first
            return first[:max_length] + "..."
        if len(text) <= max_length:
            return text
        return text[:max_length] + "..."

    def extract_topic(self, session: Session) -> str:
        """提取会话主题"""
        # 优先使用用户的第一条消息
        for msg in session.messages:
            if msg.role == "user":
                return self.generate_summary(msg.content, 100)
        # 否则使用会话标题
        return session.title


# ============== 便捷函数 ==============

def create_tagger() -> SmartTagger:
    """创建标签器"""
    return SmartTagger()


def auto_tag_session(session: Session) -> List[str]:
    """自动为会话打标签"""
    tagger = SmartTagger()
    return tagger.tag_session(session)


def extract_session_topic(session: Session) -> str:
    """提取会话主题"""
    extractor = TopicExtractor()
    return extractor.extract_topic(session)
