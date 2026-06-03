"""
SessionVault-CLI - 主程序入口
允许直接使用 `python -m sessionvault` 运行
"""

import sys
from .cli import main

if __name__ == "__main__":
    sys.exit(main())
