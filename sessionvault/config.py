"""
SessionVault-CLI - 配置管理模块
管理应用配置、标签规则、用户设置等。
"""

import os
from typing import Any, Dict, List, Optional
from .utils import (
    get_config_dir, get_data_dir, load_json, save_json,
    load_yaml, to_yaml, ensure_dir
)


# ============== 默认配置 ==============

DEFAULT_CONFIG = {
    "version": "1.0.0",
    "storage": {
        "data_dir": None,  # None 表示使用默认
        "index_file": "index.json",
        "sessions_dir": "sessions",
        "auto_save": True,
        "max_backup": 10,
    },
    "capture": {
        "enabled": True,
        "auto_detect_agents": True,
        "agents": ["claude", "aider", "codex", "gpt", "copilot", "cursor"],
        "session_timeout": 300,  # 5分钟无活动视为新会话
        "max_message_size": 1024 * 1024,  # 1MB
    },
    "tagging": {
        "enabled": True,
        "auto_tag": True,
        "default_tags": ["session"],
        "rules": [
            {
                "name": "Bug Fix",
                "tags": ["bugfix", "debug"],
                "keywords": ["bug", "fix", "error", "exception", "crash", "broken", "not working"],
                "patterns": [r"fix(ed|ing)?\s*[:\-]?", r"bug\s*[:\-]?", r"error\s*[:\-]?"],
            },
            {
                "name": "Refactor",
                "tags": ["refactor", "cleanup"],
                "keywords": ["refactor", "rewrite", "clean up", "simplify", "optimize", "restructure"],
                "patterns": [r"refactor(ing|ed)?\s*[:\-]?"],
            },
            {
                "name": "Feature",
                "tags": ["feature", "implement"],
                "keywords": ["feature", "implement", "add", "create", "build", "develop"],
                "patterns": [r"implement(ing|ed)?\s*[:\-]?", r"feature\s*[:\-]?"],
            },
            {
                "name": "Learning",
                "tags": ["learning", "tutorial"],
                "keywords": ["learn", "tutorial", "how to", "explain", "understand", "guide"],
                "patterns": [r"how\s+(do|can|to)", r"explain\s+(me|this)?"],
            },
            {
                "name": "Database",
                "tags": ["database", "sql", "db"],
                "keywords": ["database", "sql", "query", "table", "schema", "migration", "postgres", "mysql", "sqlite"],
                "patterns": [r"(select|insert|update|delete|create|drop|alter)\s+"],
            },
            {
                "name": "API",
                "tags": ["api", "http", "rest"],
                "keywords": ["api", "endpoint", "request", "response", "json", "http", "rest", "graphql"],
                "patterns": [r"(get|post|put|delete|patch)\s+/"],
            },
            {
                "name": "Testing",
                "tags": ["testing", "test"],
                "keywords": ["test", "testing", "pytest", "unittest", "mock", "assert", "coverage"],
                "patterns": [r"test_", r"_test\.py$"],
            },
            {
                "name": "Deployment",
                "tags": ["deploy", "devops", "ci/cd"],
                "keywords": ["deploy", "docker", "kubernetes", "k8s", "pipeline", "ci/cd", "github actions", "aws"],
                "patterns": [r"docker", r"k8s", r"kubernetes"],
            },
            {
                "name": "Security",
                "tags": ["security", "auth"],
                "keywords": ["security", "auth", "authentication", "authorization", "jwt", "oauth", "password", "encrypt"],
                "patterns": [r"auth(entication|orization)?"],
            },
            {
                "name": "Performance",
                "tags": ["performance", "optimization"],
                "keywords": ["performance", "optimize", "speed", "slow", "fast", "cache", "memory", "cpu"],
                "patterns": [r"optimiz(e|ation)"],
            },
        ],
    },
    "extraction": {
        "enabled": True,
        "extract_code": True,
        "extract_commands": True,
        "extract_urls": True,
        "min_code_lines": 2,
        "max_summary_length": 500,
    },
    "search": {
        "default_limit": 20,
        "fuzzy_threshold": 0.6,
        "highlight_matches": True,
    },
    "export": {
        "default_format": "markdown",
        "include_metadata": True,
        "include_tags": True,
        "include_summary": True,
    },
    "tui": {
        "theme": "dark",
        "show_preview": True,
        "preview_lines": 10,
        "key_bindings": {
            "quit": ["q", "Q", "ESC"],
            "up": ["UP", "k"],
            "down": ["DOWN", "j"],
            "left": ["LEFT", "h"],
            "right": ["RIGHT", "l"],
            "select": ["ENTER", " "],
            "search": ["/"],
            "filter": ["f"],
            "export": ["e"],
            "delete": ["d"],
            "tag": ["t"],
            "help": ["?"],
        },
    },
}


# ============== 配置管理类 ==============

class Config:
    """配置管理器"""

    _instance: Optional["Config"] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._config: Dict[str, Any] = {}
        self._config_file = os.path.join(get_config_dir(), "config.yaml")
        self.load()

    def load(self):
        """加载配置"""
        # 先加载默认配置
        self._config = self._deep_copy(DEFAULT_CONFIG)

        # 尝试加载用户配置
        if os.path.exists(self._config_file):
            user_config = load_yaml(self._config_file)
            if user_config:
                self._merge_config(self._config, user_config)

        # 设置数据目录
        if not self._config["storage"]["data_dir"]:
            self._config["storage"]["data_dir"] = get_data_dir()

    def save(self):
        """保存配置"""
        ensure_dir(os.path.dirname(self._config_file))
        with open(self._config_file, "w", encoding="utf-8") as f:
            f.write(to_yaml(self._config))

    def get(self, key: str, default: Any = None) -> Any:
        """获取配置项（支持点号路径）"""
        keys = key.split(".")
        value = self._config
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    def set(self, key: str, value: Any):
        """设置配置项（支持点号路径）"""
        keys = key.split(".")
        config = self._config
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        config[keys[-1]] = value

    def get_data_dir(self) -> str:
        """获取数据目录"""
        return self._config["storage"]["data_dir"]

    def get_sessions_dir(self) -> str:
        """获取会话存储目录"""
        path = os.path.join(
            self.get_data_dir(),
            self._config["storage"]["sessions_dir"]
        )
        ensure_dir(path)
        return path

    def get_index_file(self) -> str:
        """获取索引文件路径"""
        return os.path.join(
            self.get_data_dir(),
            self._config["storage"]["index_file"]
        )

    def get_tag_rules(self) -> List[Dict[str, Any]]:
        """获取标签规则"""
        return self._config["tagging"]["rules"]

    def add_tag_rule(self, name: str, tags: List[str], keywords: List[str], patterns: List[str] = None):
        """添加标签规则"""
        rule = {
            "name": name,
            "tags": tags,
            "keywords": keywords,
            "patterns": patterns or [],
        }
        self._config["tagging"]["rules"].append(rule)

    def remove_tag_rule(self, name: str) -> bool:
        """删除标签规则"""
        rules = self._config["tagging"]["rules"]
        for i, rule in enumerate(rules):
            if rule["name"] == name:
                rules.pop(i)
                return True
        return False

    def reset(self):
        """重置为默认配置"""
        self._config = self._deep_copy(DEFAULT_CONFIG)
        self._config["storage"]["data_dir"] = get_data_dir()

    def to_dict(self) -> Dict[str, Any]:
        """导出配置字典"""
        return self._deep_copy(self._config)

    @staticmethod
    def _deep_copy(obj: Any) -> Any:
        """深拷贝"""
        if isinstance(obj, dict):
            return {k: Config._deep_copy(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [Config._deep_copy(item) for item in obj]
        return obj

    @staticmethod
    def _merge_config(base: Dict[str, Any], override: Dict[str, Any]):
        """合并配置"""
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                Config._merge_config(base[key], value)
            else:
                base[key] = value


# ============== 便捷函数 ==============

def get_config() -> Config:
    """获取配置实例"""
    return Config()


def init_config():
    """初始化配置文件"""
    config = Config()
    config.save()
    return config._config_file
