"""
SessionVault-CLI - 核心功能单元测试
"""

import os
import sys
import json
import tempfile
import shutil
import unittest
from unittest.mock import patch, MagicMock

# 确保可以导入项目模块
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from sessionvault.utils import (
    strip_ansi, truncate_text, wrap_text,
    extract_code_blocks, extract_commands, extract_urls,
    highlight_keywords, fuzzy_match, compute_similarity,
    parse_simple_yaml, to_yaml, safe_filename
)
from sessionvault.capture import Session, Message, SessionCapture
from sessionvault.tagger import SmartTagger, TopicExtractor, TagRule
from sessionvault.extractor import KnowledgeExtractor
from sessionvault.exporter import SessionExporter, escape_html


# ============== 工具函数测试 ==============

class TestUtils(unittest.TestCase):
    """测试工具函数"""

    def test_strip_ansi(self):
        """测试去除 ANSI 转义码"""
        text = "\033[31mred\033[0m text"
        self.assertEqual(strip_ansi(text), "red text")

        text2 = "\033[1mbold\033[0m \033[32mgreen\033[0m"
        self.assertEqual(strip_ansi(text2), "bold green")

    def test_truncate_text(self):
        """测试文本截断"""
        text = "This is a very long text that needs truncation"
        result = truncate_text(text, 20)
        self.assertTrue(len(strip_ansi(result)) <= 23)  # 包括后缀
        self.assertTrue(result.endswith("..."))

    def test_wrap_text(self):
        """测试文本换行"""
        text = "This is a long text that should be wrapped into multiple lines"
        lines = wrap_text(text, 20)
        self.assertTrue(len(lines) > 1)
        for line in lines:
            self.assertTrue(len(strip_ansi(line)) <= 20)

    def test_extract_code_blocks(self):
        """测试提取代码块"""
        text = """
Here's some code:
```python
def hello():
    print("world")
```
And more:
```bash
echo "hello"
```
"""
        blocks = extract_code_blocks(text)
        self.assertEqual(len(blocks), 2)
        self.assertEqual(blocks[0]["language"], "python")
        self.assertIn("def hello()", blocks[0]["code"])
        self.assertEqual(blocks[1]["language"], "bash")

    def test_extract_commands(self):
        """测试提取命令行"""
        text = """
$ ls -la
# apt-get update
> echo hello
Some regular text
$ git status
"""
        commands = extract_commands(text)
        self.assertIn("ls -la", commands)
        self.assertIn("apt-get update", commands)
        self.assertIn("echo hello", commands)
        self.assertIn("git status", commands)

    def test_extract_urls(self):
        """测试提取 URL"""
        text = "Check https://example.com and http://test.org/path"
        urls = extract_urls(text)
        self.assertEqual(len(urls), 2)
        self.assertIn("https://example.com", urls)
        self.assertIn("http://test.org/path", urls)

    def test_highlight_keywords(self):
        """测试关键词高亮"""
        text = "This is a test sentence"
        result = highlight_keywords(text, ["test"])
        self.assertIn("test", result)

    def test_fuzzy_match(self):
        """测试模糊匹配"""
        score = fuzzy_match("hello", "hello world")
        self.assertEqual(score, 1.0)

        score2 = fuzzy_match("hlo", "hello")
        self.assertGreater(score2, 0.0)

    def test_compute_similarity(self):
        """测试相似度计算"""
        sim = compute_similarity("hello", "hello")
        self.assertEqual(sim, 1.0)

        sim2 = compute_similarity("abc", "xyz")
        self.assertEqual(sim2, 0.0)

    def test_safe_filename(self):
        """测试安全文件名"""
        self.assertEqual(safe_filename("hello/world"), "hello_world")
        self.assertEqual(safe_filename("test<file>.txt"), "test_file_.txt")

    def test_yaml_parse_and_serialize(self):
        """测试 YAML 解析和序列化"""
        yaml_text = """
name: test
version: 1.0
enabled: true
count: 42
ratio: 3.14
tags:
  - a
  - b
config:
  key: value
"""
        data = parse_simple_yaml(yaml_text)
        self.assertEqual(data["name"], "test")
        self.assertEqual(data["version"], 1.0)
        self.assertEqual(data["enabled"], True)
        self.assertEqual(data["count"], 42)
        self.assertEqual(data["ratio"], 3.14)
        self.assertEqual(data["tags"], ["a", "b"])
        self.assertEqual(data["config"]["key"], "value")

        # 测试序列化
        serialized = to_yaml(data)
        self.assertIn("name:", serialized)


# ============== 会话捕获测试 ==============

class TestSessionCapture(unittest.TestCase):
    """测试会话捕获"""

    def setUp(self):
        """测试前置"""
        self.capture = SessionCapture()

    def test_session_creation(self):
        """测试会话创建"""
        session = self.capture.start_session(agent="claude", project="test")
        self.assertIsNotNone(session)
        self.assertEqual(session.agent, "claude")
        self.assertEqual(session.project, "test")

    def test_add_messages(self):
        """测试添加消息"""
        session = self.capture.start_session()
        msg = session.add_message("user", "Hello")
        self.assertEqual(msg.role, "user")
        self.assertEqual(msg.content, "Hello")
        self.assertEqual(session.message_count, 1)

        msg2 = session.add_message("assistant", "Hi there")
        self.assertEqual(session.message_count, 2)

    def test_session_to_dict(self):
        """测试会话序列化"""
        session = self.capture.start_session(agent="test")
        session.add_message("user", "Hello")
        data = session.to_dict()
        self.assertIn("id", data)
        self.assertIn("messages", data)
        self.assertEqual(data["agent"], "test")
        self.assertEqual(len(data["messages"]), 1)

    def test_import_markdown(self):
        """测试导入 Markdown"""
        md_content = """# User
Hello AI

# Assistant
Hello! How can I help?

# User
What's the weather?
"""
        session = self.capture._import_markdown(md_content)
        self.assertIsNotNone(session)
        self.assertEqual(session.message_count, 3)
        self.assertEqual(session.messages[0].role, "user")
        self.assertEqual(session.messages[1].role, "assistant")

    def test_import_json(self):
        """测试导入 JSON"""
        data = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi!"},
        ]
        session = self.capture._import_json(json.dumps(data))
        self.assertIsNotNone(session)
        self.assertEqual(session.message_count, 2)

    def test_detect_agent(self):
        """测试 Agent 检测"""
        text = "claude> Hello, how can I help you?"
        is_agent, agent_name = self.capture.detect_agent(text)
        self.assertTrue(is_agent)
        self.assertEqual(agent_name, "claude")


# ============== 标签测试 ==============

class TestTagger(unittest.TestCase):
    """测试标签功能"""

    def setUp(self):
        self.tagger = SmartTagger()

    def test_tag_rule_match(self):
        """测试标签规则匹配"""
        rule = TagRule(
            name="Test",
            tags=["test"],
            keywords=["testing", "test"],
            patterns=[r"test_\w+"]
        )
        self.assertTrue(rule.match("This is a testing session"))
        self.assertTrue(rule.match("test_function"))
        self.assertFalse(rule.match("Nothing relevant"))

    def test_tag_session(self):
        """测试会话标签"""
        from sessionvault.capture import Session
        session = Session()
        session.add_message("user", "I need to fix a bug in the code")
        session.add_message("assistant", "Let me help you debug this error")

        tags = self.tagger.tag_session(session)
        self.assertIsInstance(tags, list)
        # 应该包含 bugfix 或 debug 标签
        self.assertTrue(any(t in tags for t in ["bugfix", "debug"]))

    def test_content_features(self):
        """测试内容特征检测"""
        text = """
```python
def hello():
    print("world")
```
$ git status
https://github.com/example/repo
"""
        features = self.tagger._detect_content_features(text)
        self.assertIn("code", features)
        self.assertIn("command", features)
        self.assertIn("reference", features)
        self.assertIn("git", features)
        self.assertIn("github", features)

    def test_topic_extractor(self):
        """测试主题提取"""
        extractor = TopicExtractor()
        keywords = extractor.extract_keywords("Python programming is great for data science and machine learning", 5)
        self.assertIsInstance(keywords, list)
        self.assertTrue(len(keywords) > 0)

        summary = extractor.generate_summary("This is a long text. It has multiple sentences. We want a summary.")
        self.assertIsInstance(summary, str)
        self.assertTrue(len(summary) > 0)


# ============== 知识萃取测试 ==============

class TestExtractor(unittest.TestCase):
    """测试知识萃取"""

    def setUp(self):
        self.extractor = KnowledgeExtractor()
        from sessionvault.capture import Session
        self.session = Session()
        self.session.add_message("user", """
How do I fix this bug?
```python
def broken():
    return None
```
""")
        self.session.add_message("assistant", """
Here's the solution:
```python
def fixed():
    return True
```
Note: Always test your code before deploying.
Best practice: Use pytest for testing.
$ pip install pytest
Check https://docs.pytest.org for more info.
""")

    def test_extract_code(self):
        """测试提取代码"""
        knowledge = self.extractor.extract_from_session(self.session)
        self.assertIn("code", knowledge)
        self.assertTrue(len(knowledge["code"]) > 0)

    def test_extract_commands(self):
        """测试提取命令"""
        knowledge = self.extractor.extract_from_session(self.session)
        self.assertIn("commands", knowledge)
        commands = [c.content for c in knowledge["commands"]]
        self.assertIn("pip install pytest", commands)

    def test_extract_urls(self):
        """测试提取 URL"""
        knowledge = self.extractor.extract_from_session(self.session)
        self.assertIn("urls", knowledge)
        urls = [u.content for u in knowledge["urls"]]
        self.assertIn("https://docs.pytest.org", urls)

    def test_extract_notes(self):
        """测试提取笔记"""
        knowledge = self.extractor.extract_from_session(self.session)
        self.assertIn("notes", knowledge)

    def test_generate_summary(self):
        """测试生成摘要"""
        summary = self.extractor.generate_summary(self.session)
        self.assertIsInstance(summary, str)
        self.assertTrue(len(summary) > 0)

    def test_extract_decisions(self):
        """测试提取决策"""
        session = Session()
        session.add_message("assistant", "We decided to use PostgreSQL for the database.")
        decisions = self.extractor.extract_decisions(session)
        self.assertTrue(len(decisions) > 0)

    def test_extract_best_practices(self):
        """测试提取最佳实践"""
        session = Session()
        session.add_message("assistant", "Best practice: Always validate user input.")
        practices = self.extractor.extract_best_practices(session)
        self.assertTrue(len(practices) > 0)


# ============== 导出测试 ==============

class TestExporter(unittest.TestCase):
    """测试导出功能"""

    def setUp(self):
        self.exporter = SessionExporter()
        from sessionvault.capture import Session
        self.session = Session(title="Test Session", agent="claude")
        self.session.add_message("user", "Hello")
        self.session.add_message("assistant", "Hi!")
        self.session.tags = ["test", "greeting"]

    def test_export_json(self):
        """测试 JSON 导出"""
        content = self.exporter.to_json(self.session)
        data = json.loads(content)
        self.assertEqual(data["title"], "Test Session")
        self.assertEqual(len(data["messages"]), 2)

    def test_export_markdown(self):
        """测试 Markdown 导出"""
        content = self.exporter.to_markdown(self.session)
        self.assertIn("Test Session", content)
        self.assertIn("claude", content)
        # Markdown 导出只有在有代码块时才包含 ```
        # 当前测试会话没有代码块，所以检查 Messages 标题
        self.assertIn("## Messages", content)

    def test_export_html(self):
        """测试 HTML 导出"""
        content = self.exporter.to_html(self.session)
        self.assertIn("<html", content)
        self.assertIn("Test Session", content)
        self.assertIn("</html>", content)

    def test_escape_html(self):
        """测试 HTML 转义"""
        self.assertEqual(escape_html("<script>"), "&lt;script&gt;")
        self.assertEqual(escape_html('"test"'), "&quot;test&quot;")


# ============== 搜索测试 ==============

class TestSearch(unittest.TestCase):
    """测试搜索功能"""

    def setUp(self):
        from sessionvault.search import SearchEngine
        self.engine = SearchEngine()

    def test_tokenize(self):
        """测试分词"""
        tokens = self.engine._tokenize("hello world test")
        self.assertEqual(tokens, ["hello", "world", "test"])

    def test_parse_query(self):
        """测试查询解析"""
        query, filters = self.engine._parse_query("hello tag:bugfix agent:claude")
        self.assertEqual(query.strip(), "hello")
        self.assertIn("tags", filters)
        self.assertIn("bugfix", filters["tags"])
        self.assertEqual(filters["agent"], "claude")


# ============== 归档测试 ==============

class TestArchive(unittest.TestCase):
    """测试归档功能"""

    def setUp(self):
        """创建临时目录"""
        self.temp_dir = tempfile.mkdtemp(prefix="sessionvault_test_")
        self._orig_env = os.environ.get("XDG_DATA_HOME")
        os.environ["XDG_DATA_HOME"] = self.temp_dir

        # 重置单例
        from sessionvault.config import Config
        Config._instance = None

    def tearDown(self):
        """清理临时目录"""
        if self._orig_env:
            os.environ["XDG_DATA_HOME"] = self._orig_env
        else:
            os.environ.pop("XDG_DATA_HOME", None)
        shutil.rmtree(self.temp_dir, ignore_errors=True)

        # 重置单例
        from sessionvault.config import Config
        Config._instance = None

    def test_archive_save_and_load(self):
        """测试保存和加载会话"""
        from sessionvault.archive import ArchiveManager
        from sessionvault.capture import Session

        archive = ArchiveManager()
        session = Session(title="Test Archive")
        session.add_message("user", "Hello")
        session.add_message("assistant", "World")

        session_id = archive.save_session(session)
        self.assertIsNotNone(session_id)

        loaded = archive.load_session(session_id)
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.title, "Test Archive")
        self.assertEqual(loaded.message_count, 2)

    def test_archive_delete(self):
        """测试删除会话"""
        from sessionvault.archive import ArchiveManager
        from sessionvault.capture import Session

        archive = ArchiveManager()
        session = Session(title="To Delete")
        session.add_message("user", "test")

        session_id = archive.save_session(session)
        self.assertTrue(archive.delete_session(session_id))
        self.assertIsNone(archive.load_session(session_id))

    def test_archive_list(self):
        """测试列会话"""
        from sessionvault.archive import ArchiveManager
        from sessionvault.capture import Session

        archive = ArchiveManager()
        session = Session(title="List Test", agent="claude")
        session.add_message("user", "test")
        archive.save_session(session)

        sessions = archive.list_sessions()
        self.assertTrue(len(sessions) > 0)

        by_agent = archive.list_sessions(agent="claude")
        self.assertTrue(len(by_agent) > 0)

    def test_archive_stats(self):
        """测试统计信息"""
        from sessionvault.archive import ArchiveManager
        from sessionvault.capture import Session

        archive = ArchiveManager()
        session = Session(title="Stats Test", agent="test")
        session.add_message("user", "test")
        archive.save_session(session)

        stats = archive.get_stats()
        self.assertIn("total_sessions", stats)
        self.assertIn("total_messages", stats)
        self.assertIn("agents", stats)


# ============== 配置测试 ==============

class TestConfig(unittest.TestCase):
    """测试配置管理"""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="sessionvault_config_test_")
        self._orig_env = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = self.temp_dir

        from sessionvault.config import Config
        Config._instance = None

    def tearDown(self):
        if self._orig_env:
            os.environ["XDG_CONFIG_HOME"] = self._orig_env
        else:
            os.environ.pop("XDG_CONFIG_HOME", None)
        shutil.rmtree(self.temp_dir, ignore_errors=True)

        from sessionvault.config import Config
        Config._instance = None

    def test_config_load(self):
        """测试配置加载"""
        from sessionvault.config import get_config
        config = get_config()
        self.assertIsNotNone(config.get("version"))
        self.assertIsNotNone(config.get_data_dir())

    def test_config_get_set(self):
        """测试配置读写"""
        from sessionvault.config import get_config
        config = get_config()
        config.set("test.key", "value")
        self.assertEqual(config.get("test.key"), "value")

    def test_tag_rules(self):
        """测试标签规则"""
        from sessionvault.config import get_config
        config = get_config()
        rules = config.get_tag_rules()
        self.assertIsInstance(rules, list)
        self.assertTrue(len(rules) > 0)


# ============== 主程序入口 ==============

if __name__ == "__main__":
    # 运行所有测试
    unittest.main(verbosity=2)
