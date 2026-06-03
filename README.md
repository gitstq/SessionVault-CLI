# SessionVault-CLI

AI Agent Terminal Session Archive & Knowledge Engine

AI Agent 终端会话智能归档与知识萃取引擎

---

## 项目简介

**SessionVault-CLI** 是一个零外部依赖的 Python CLI 工具，专为 AI Agent（如 Claude Code、Aider、Codex 等）终端会话设计。它能够自动捕获、归档、标签分类、知识萃取、搜索检索和导出分享你的 AI 会话历史。

## 核心特性

- **零外部依赖**：仅使用 Python 标准库，支持 Python 3.8+
- **会话捕获与归档**：监听终端输入输出，自动捕获完整会话
- **智能标签与分类**：基于关键词规则自动为会话打标签
- **知识萃取**：从会话中提取代码片段、命令行、解决方案
- **全文搜索**：支持模糊搜索、标签筛选、时间范围筛选
- **多格式导出**：导出为 Markdown、JSON、HTML 格式
- **TUI 交互界面**：纯 ANSI 转义码实现的终端用户界面
- **跨平台支持**：Windows、macOS、Linux

## 安装

### 从源码安装

```bash
git clone https://github.com/sessionvault/sessionvault-cli.git
cd sessionvault-cli
pip install -e .
```

### 直接使用

```bash
python -m sessionvault --help
```

## 快速开始

### 1. 初始化配置

```bash
sessionvault init
```

### 2. 导入会话文件

```bash
# 导入 Markdown 格式的会话
sessionvault import session.md --format markdown

# 导入 JSON 格式的会话
sessionvault import session.json --format json
```

### 3. 启动 TUI 界面

```bash
sessionvault tui
```

### 4. 列出所有会话

```bash
sessionvault list
```

### 5. 搜索会话

```bash
# 普通搜索
sessionvault search "bug fix"

# 模糊搜索
sessionvault search "debug" --fuzzy

# 内容搜索
sessionvault search "import os" --content

# 高级搜索（支持语法）
sessionvault search "tag:bugfix agent:claude"
```

### 6. 查看会话详情

```bash
sessionvault show <session_id>
```

### 7. 自动标签

```bash
sessionvault tag <session_id> --auto-tag
```

### 8. 知识萃取

```bash
# 生成摘要
sessionvault extract <session_id> --summary

# 提取决策点
sessionvault extract <session_id> --decisions

# 提取最佳实践
sessionvault extract <session_id> --practices
```

### 9. 导出会话

```bash
# 导出单个会话
sessionvault export <session_id> --format markdown --output ./exports

# 导出所有会话
sessionvault export --all --format html --output ./knowledge-base
```

### 10. 查看统计

```bash
sessionvault stats
```

## TUI 快捷键

| 按键 | 功能 |
|------|------|
| `j` / `↓` | 向下移动 |
| `k` / `↑` | 向上移动 |
| `h` / `←` | 返回列表 |
| `l` / `→` / `Enter` | 查看详情 |
| `g` / `Home` | 跳到顶部 |
| `G` / `End` | 跳到底部 |
| `Ctrl+U` / `PgUp` | 上翻页 |
| `Ctrl+D` / `PgDn` | 下翻页 |
| `/` | 搜索 |
| `f` | 按标签筛选 |
| `e` | 导出会话 |
| `d` | 删除会话 |
| `t` | 编辑标签 |
| `?` | 帮助 |
| `q` / `Esc` | 退出/返回 |

## 项目结构

```
sessionvault-cli/
├── sessionvault/
│   ├── __init__.py          # 包初始化
│   ├── __main__.py          # 允许 python -m sessionvault 运行
│   ├── cli.py               # 命令行入口和子命令
│   ├── capture.py           # 会话捕获与导入
│   ├── archive.py           # 归档管理与索引
│   ├── tagger.py            # 智能标签与分类
│   ├── extractor.py         # 知识萃取
│   ├── search.py            # 搜索检索
│   ├── exporter.py          # 导出功能
│   ├── tui.py               # 终端用户界面
│   ├── config.py            # 配置管理
│   └── utils.py             # 工具函数
├── tests/
│   └── test_core.py         # 单元测试
├── config/
│   └── default_config.yaml  # 默认配置
├── README.md
├── LICENSE
└── setup.py
```

## 配置说明

配置文件位于：
- **Linux**: `~/.config/sessionvault/config.yaml`
- **macOS**: `~/Library/Application Support/sessionvault/config.yaml`
- **Windows**: `%APPDATA%\sessionvault\config.yaml`

### 标签规则配置

```yaml
tagging:
  rules:
    - name: "Bug Fix"
      tags: ["bugfix", "debug"]
      keywords: ["bug", "fix", "error", "exception"]
      patterns: ["fix(ed|ing)?\\s*[:\\-]?"]
```

### 支持的标签规则

内置标签规则涵盖：
- Bug Fix（错误修复）
- Refactor（重构）
- Feature（功能开发）
- Learning（学习教程）
- Database（数据库）
- API（接口开发）
- Testing（测试）
- Deployment（部署运维）
- Security（安全认证）
- Performance（性能优化）

## 搜索语法

支持高级搜索语法：

```bash
# 按标签搜索
sessionvault search "tag:bugfix"

# 按 Agent 搜索
sessionvault search "agent:claude"

# 按项目搜索
sessionvault search "project:myapp"

# 按日期范围搜索
sessionvault search "after:2024-01-01 before:2024-12-31"

# 组合条件
sessionvault search "bug tag:bugfix agent:claude"
```

## 导出格式

### Markdown

包含元数据、消息记录、提取的知识（代码片段、命令、URL 等）。

### JSON

完整的会话数据结构，便于程序化处理。

### HTML

带样式的网页格式，包含知识库索引页面。

## 开发

### 运行测试

```bash
python -m unittest tests.test_core -v
```

### 项目要求

- Python 3.8+
- 零外部依赖（仅标准库）

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request！

---

Made with love for AI Agent users.
