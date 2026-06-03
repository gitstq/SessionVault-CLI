"""
SessionVault-CLI - 命令行入口模块
提供命令行接口和子命令处理。
"""

import os
import sys
import argparse
from typing import List, Optional

from . import __version__
from .config import get_config, init_config
from .capture import SessionCapture, import_session
from .archive import ArchiveManager
from .tagger import SmartTagger, TopicExtractor
from .extractor import KnowledgeExtractor
from .search import SearchEngine
from .exporter import SessionExporter
from .tui import run_tui
from .utils import format_datetime, colored, Colors


def print_header():
    """打印应用标题"""
    print(colored("=" * 60, Colors.CYAN))
    print(colored("  SessionVault-CLI v" + __version__, Colors.BRIGHT_CYAN))
    print(colored("  AI Agent Terminal Session Archive & Knowledge Engine", Colors.CYAN))
    print(colored("=" * 60, Colors.CYAN))
    print()


def cmd_init(args):
    """初始化配置"""
    config_file = init_config()
    print(f"Configuration initialized at: {config_file}")
    print(f"Data directory: {get_config().get_data_dir()}")
    return 0


def cmd_import(args):
    """导入会话文件"""
    archive = ArchiveManager()
    filepath = args.file
    fmt = args.format

    if not os.path.exists(filepath):
        print(f"Error: File not found: {filepath}")
        return 1

    session_id = archive.import_session(filepath, fmt)
    if session_id:
        session = archive.load_session(session_id)
        print(f"Successfully imported session: {session.title}")
        print(f"Session ID: {session_id}")
        print(f"Messages: {session.message_count}")
        if session.tags:
            print(f"Tags: {', '.join(session.tags)}")
        return 0
    else:
        print("Error: Failed to import session")
        return 1


def cmd_list(args):
    """列出会话"""
    archive = ArchiveManager()
    sessions = archive.list_sessions(
        tag=args.tag,
        agent=args.agent,
        project=args.project
    )

    if not sessions:
        print("No sessions found.")
        return 0

    print(f"Found {len(sessions)} session(s):\n")
    print(f"{'ID':<18} {'Title':<30} {'Agent':<12} {'Tags':<20}")
    print("-" * 80)

    for meta in sessions:
        sid = meta.get("id", "")[:16]
        title = meta.get("title", "Untitled")[:28]
        agent = meta.get("agent", "")[:10]
        tags = ", ".join(meta.get("tags", []))[:18]
        print(f"{sid:<18} {title:<30} {agent:<12} {tags:<20}")

    return 0


def cmd_show(args):
    """显示会话详情"""
    archive = ArchiveManager()
    session = archive.load_session(args.id)

    if not session:
        print(f"Error: Session not found: {args.id}")
        return 1

    print(f"Title: {session.title}")
    print(f"ID: {session.id}")
    print(f"Agent: {session.agent or 'Unknown'}")
    print(f"Project: {session.project or 'None'}")
    print(f"Tags: {', '.join(session.tags) or 'None'}")
    print(f"Messages: {session.message_count}")
    print(f"Created: {format_datetime_from_timestamp(session.created_at)}")
    print(f"Updated: {format_datetime_from_timestamp(session.updated_at)}")

    if session.summary:
        print(f"\nSummary:\n{session.summary}")

    if args.full:
        print("\n--- Messages ---")
        for i, msg in enumerate(session.messages):
            role = msg.role.upper()
            print(f"\n[{i+1}] {role}:")
            print(msg.content)

    return 0


def cmd_search(args):
    """搜索会话"""
    engine = SearchEngine()

    if args.advanced:
        results = engine.advanced_search(args.query, limit=args.limit)
    elif args.fuzzy:
        results = engine.fuzzy_search(args.query, limit=args.limit)
    elif args.content:
        results = engine.search_by_content(args.query, limit=args.limit)
    else:
        results = engine.search(
            args.query,
            limit=args.limit,
            tags=args.tag,
            agent=args.agent,
            project=args.project
        )

    if not results:
        print("No results found.")
        return 0

    print(f"Found {len(results)} result(s):\n")
    for r in results:
        score_str = f"[{r.score:.2f}]" if r.score > 0 else ""
        print(f"{colored(score_str, Colors.YELLOW)} {r.title}")
        print(f"  ID: {r.session_id}")
        meta = r.metadata
        if meta.get("agent"):
            print(f"  Agent: {meta['agent']}")
        if meta.get("tags"):
            print(f"  Tags: {', '.join(meta['tags'])}")
        print()

    return 0


def cmd_tag(args):
    """标签管理"""
    tagger = SmartTagger()

    if args.list_rules:
        rules = tagger.list_rules()
        print(f"Tag Rules ({len(rules)}):\n")
        for rule in rules:
            print(f"Name: {rule['name']}")
            print(f"  Tags: {', '.join(rule['tags'])}")
            print(f"  Keywords: {', '.join(rule['keywords'])}")
            if rule['patterns']:
                print(f"  Patterns: {', '.join(rule['patterns'])}")
            print()
        return 0

    if args.add_rule:
        tagger.add_rule(
            name=args.name,
            tags=args.tags,
            keywords=args.keywords or [],
            patterns=args.patterns or []
        )
        print(f"Added tag rule: {args.name}")
        return 0

    if args.remove_rule:
        if tagger.remove_rule(args.name):
            print(f"Removed tag rule: {args.name}")
            return 0
        else:
            print(f"Rule not found: {args.name}")
            return 1

    if args.auto_tag:
        archive = ArchiveManager()
        session = archive.load_session(args.id)
        if not session:
            print(f"Session not found: {args.id}")
            return 1

        tags = tagger.tag_session(session)
        session.tags = tags
        archive.update_session(session)
        print(f"Auto-tagged session: {session.title}")
        print(f"Tags: {', '.join(tags)}")
        return 0

    if args.suggest:
        archive = ArchiveManager()
        session = archive.load_session(args.id)
        if not session:
            print(f"Session not found: {args.id}")
            return 1

        suggestions = tagger.suggest_tags(session.full_text, session.tags)
        print(f"Suggested tags: {', '.join(suggestions)}")
        return 0

    print("Use --help for tag subcommand options")
    return 0


def cmd_extract(args):
    """知识萃取"""
    archive = ArchiveManager()
    extractor = KnowledgeExtractor()

    session = archive.load_session(args.id)
    if not session:
        print(f"Error: Session not found: {args.id}")
        return 1

    if args.summary:
        summary = extractor.generate_summary(session)
        print(summary)
        return 0

    if args.decisions:
        decisions = extractor.extract_decisions(session)
        if decisions:
            print("Key Decisions:")
            for i, d in enumerate(decisions, 1):
                print(f"{i}. {d}")
        else:
            print("No decisions found.")
        return 0

    if args.practices:
        practices = extractor.extract_best_practices(session)
        if practices:
            print("Best Practices:")
            for i, p in enumerate(practices, 1):
                print(f"{i}. {p}")
        else:
            print("No best practices found.")
        return 0

    # 默认提取所有知识
    knowledge = extractor.extract_from_session(session)
    print(f"Knowledge extracted from: {session.title}\n")

    for category, items in knowledge.items():
        if items:
            print(f"{category.upper()} ({len(items)}):")
            for item in items[:5]:  # 只显示前5个
                content = item.content[:100] + "..." if len(item.content) > 100 else item.content
                print(f"  - {content}")
            print()

    return 0


def cmd_export(args):
    """导出会话"""
    archive = ArchiveManager()
    exporter = SessionExporter()

    output_dir = args.output or os.getcwd()
    fmt = args.format

    if args.all:
        # 导出所有会话
        sessions_meta = archive.list_sessions()
        sessions = []
        for meta in sessions_meta:
            s = archive.load_session(meta["id"])
            if s:
                sessions.append(s)

        exported = exporter.export_batch(sessions, output_dir, fmt, include_index=True)
        print(f"Exported {len(exported)} sessions to: {output_dir}")
        return 0

    if args.id:
        session = archive.load_session(args.id)
        if not session:
            print(f"Error: Session not found: {args.id}")
            return 1

        filepath = archive.export_session(args.id, output_dir, fmt)
        if filepath:
            print(f"Exported to: {filepath}")
            return 0
        else:
            print("Export failed")
            return 1

    print("Use --help for export options")
    return 0


def cmd_stats(args):
    """显示统计信息"""
    archive = ArchiveManager()
    stats = archive.get_stats()

    print("SessionVault Statistics\n")
    print(f"Total Sessions: {stats['total_sessions']}")
    print(f"Total Messages: {stats['total_messages']}")

    if stats['agents']:
        print(f"\nBy Agent:")
        for agent, count in sorted(stats['agents'].items(), key=lambda x: x[1], reverse=True):
            print(f"  {agent or 'Unknown'}: {count}")

    if stats['projects']:
        print(f"\nBy Project:")
        for project, count in sorted(stats['projects'].items(), key=lambda x: x[1], reverse=True):
            print(f"  {project or 'None'}: {count}")

    if stats['tags']:
        print(f"\nBy Tag:")
        for tag, count in sorted(stats['tags'].items(), key=lambda x: x[1], reverse=True)[:20]:
            print(f"  {tag}: {count}")

    return 0


def cmd_delete(args):
    """删除会话"""
    archive = ArchiveManager()

    if args.id:
        session = archive.load_session(args.id)
        if not session:
            print(f"Error: Session not found: {args.id}")
            return 1

        if not args.force:
            confirm = input(f"Delete session '{session.title}'? [y/N]: ")
            if confirm.lower() != "y":
                print("Cancelled")
                return 0

        if archive.delete_session(args.id):
            print("Session deleted")
            return 0
        else:
            print("Delete failed")
            return 1

    print("Use --help for delete options")
    return 0


def cmd_tui(args):
    """启动 TUI"""
    run_tui()
    return 0


def cmd_capture(args):
    """捕获会话（简化版，从stdin读取）"""
    capture = SessionCapture()

    print("Session capture mode. Paste your session content below.")
    print("Press Ctrl+D (Unix) or Ctrl+Z (Windows) to finish.\n")

    content = sys.stdin.read()

    if not content.strip():
        print("No content captured")
        return 1

    # 检测Agent
    is_agent, agent_name = capture.detect_agent(content)
    if is_agent:
        print(f"Detected agent: {agent_name}")

    # 创建会话
    session = capture.import_content(content, args.format or "text")
    if not session:
        session = capture.start_session(agent=agent_name or "unknown")
        session.add_message("user", content)

    # 自动标签
    tagger = SmartTagger()
    session.tags = tagger.tag_session(session)

    # 知识萃取
    extractor = KnowledgeExtractor()
    session.summary = extractor.generate_summary(session)[:500]

    # 保存
    archive = ArchiveManager()
    session_id = archive.save_session(session)

    print(f"\nSession captured and saved!")
    print(f"ID: {session_id}")
    print(f"Title: {session.title}")
    print(f"Tags: {', '.join(session.tags)}")

    return 0


def format_datetime_from_timestamp(ts: float) -> str:
    """格式化时间戳"""
    import datetime
    try:
        dt = datetime.datetime.fromtimestamp(ts)
        return dt.strftime("%Y-%m-%d %H:%M")
    except (ValueError, OSError):
        return "Unknown"


def main(argv: Optional[List[str]] = None) -> int:
    """主入口函数"""
    parser = argparse.ArgumentParser(
        prog="sessionvault",
        description="SessionVault-CLI - AI Agent Terminal Session Archive & Knowledge Engine",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  sessionvault init                    Initialize configuration
  sessionvault tui                     Launch interactive TUI
  sessionvault import session.md       Import a session file
  sessionvault list                    List all sessions
  sessionvault show <id>               Show session details
  sessionvault search "bug fix"        Search sessions
  sessionvault tag --auto-tag <id>     Auto-tag a session
  sessionvault extract <id>            Extract knowledge
  sessionvault export --all            Export all sessions
  sessionvault stats                   Show statistics
        """
    )

    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # init
    init_parser = subparsers.add_parser("init", help="Initialize configuration")
    init_parser.set_defaults(func=cmd_init)

    # tui
    tui_parser = subparsers.add_parser("tui", help="Launch interactive TUI")
    tui_parser.set_defaults(func=cmd_tui)

    # import
    import_parser = subparsers.add_parser("import", help="Import session file")
    import_parser.add_argument("file", help="File to import")
    import_parser.add_argument("-f", "--format", choices=["json", "markdown", "text"],
                               help="File format")
    import_parser.set_defaults(func=cmd_import)

    # list
    list_parser = subparsers.add_parser("list", help="List sessions")
    list_parser.add_argument("-t", "--tag", help="Filter by tag")
    list_parser.add_argument("-a", "--agent", help="Filter by agent")
    list_parser.add_argument("-p", "--project", help="Filter by project")
    list_parser.set_defaults(func=cmd_list)

    # show
    show_parser = subparsers.add_parser("show", help="Show session details")
    show_parser.add_argument("id", help="Session ID")
    show_parser.add_argument("--full", action="store_true", help="Show full content")
    show_parser.set_defaults(func=cmd_show)

    # search
    search_parser = subparsers.add_parser("search", help="Search sessions")
    search_parser.add_argument("query", nargs="?", default="", help="Search query")
    search_parser.add_argument("-l", "--limit", type=int, default=20, help="Result limit")
    search_parser.add_argument("-t", "--tag", action="append", help="Filter by tag")
    search_parser.add_argument("-a", "--agent", help="Filter by agent")
    search_parser.add_argument("-p", "--project", help="Filter by project")
    search_parser.add_argument("--fuzzy", action="store_true", help="Fuzzy search")
    search_parser.add_argument("--content", action="store_true", help="Search in content")
    search_parser.add_argument("--advanced", action="store_true", help="Advanced search")
    search_parser.set_defaults(func=cmd_search)

    # tag
    tag_parser = subparsers.add_parser("tag", help="Tag management")
    tag_parser.add_argument("id", nargs="?", help="Session ID")
    tag_parser.add_argument("--list-rules", action="store_true", help="List tag rules")
    tag_parser.add_argument("--auto-tag", action="store_true", help="Auto-tag session")
    tag_parser.add_argument("--suggest", action="store_true", help="Suggest tags")
    tag_parser.add_argument("--add-rule", action="store_true", help="Add tag rule")
    tag_parser.add_argument("--remove-rule", action="store_true", help="Remove tag rule")
    tag_parser.add_argument("--name", help="Rule name")
    tag_parser.add_argument("--tags", nargs="+", help="Tags for rule")
    tag_parser.add_argument("--keywords", nargs="+", help="Keywords for rule")
    tag_parser.add_argument("--patterns", nargs="+", help="Patterns for rule")
    tag_parser.set_defaults(func=cmd_tag)

    # extract
    extract_parser = subparsers.add_parser("extract", help="Extract knowledge")
    extract_parser.add_argument("id", help="Session ID")
    extract_parser.add_argument("--summary", action="store_true", help="Generate summary")
    extract_parser.add_argument("--decisions", action="store_true", help="Extract decisions")
    extract_parser.add_argument("--practices", action="store_true", help="Extract best practices")
    extract_parser.set_defaults(func=cmd_extract)

    # export
    export_parser = subparsers.add_parser("export", help="Export sessions")
    export_parser.add_argument("id", nargs="?", help="Session ID")
    export_parser.add_argument("-o", "--output", help="Output directory")
    export_parser.add_argument("-f", "--format", choices=["json", "markdown", "html"],
                               default="markdown", help="Export format")
    export_parser.add_argument("--all", action="store_true", help="Export all sessions")
    export_parser.set_defaults(func=cmd_export)

    # stats
    stats_parser = subparsers.add_parser("stats", help="Show statistics")
    stats_parser.set_defaults(func=cmd_stats)

    # delete
    delete_parser = subparsers.add_parser("delete", help="Delete session")
    delete_parser.add_argument("id", help="Session ID")
    delete_parser.add_argument("--force", action="store_true", help="Force delete")
    delete_parser.set_defaults(func=cmd_delete)

    # capture
    capture_parser = subparsers.add_parser("capture", help="Capture session from stdin")
    capture_parser.add_argument("--format", choices=["json", "markdown", "text"],
                                help="Input format")
    capture_parser.set_defaults(func=cmd_capture)

    args = parser.parse_args(argv)

    if not args.command:
        print_header()
        parser.print_help()
        return 0

    try:
        return args.func(args)
    except Exception as e:
        print(f"Error: {e}")
        if os.environ.get("DEBUG"):
            import traceback
            traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
