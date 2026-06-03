#!/usr/bin/env python3
"""
SessionVault-CLI 安装配置
"""

import os
from setuptools import setup, find_packages

# 读取 README
readme_path = os.path.join(os.path.dirname(__file__), "README.md")
long_description = ""
if os.path.exists(readme_path):
    with open(readme_path, "r", encoding="utf-8") as f:
        long_description = f.read()

# 读取版本
version = "1.0.0"
init_path = os.path.join(os.path.dirname(__file__), "sessionvault", "__init__.py")
if os.path.exists(init_path):
    with open(init_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("__version__"):
                version = line.split("=")[1].strip().strip('"').strip("'")
                break

setup(
    name="sessionvault-cli",
    version=version,
    author="SessionVault Team",
    author_email="sessionvault@example.com",
    description="AI Agent Terminal Session Archive & Knowledge Engine",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/sessionvault/sessionvault-cli",
    project_urls={
        "Bug Reports": "https://github.com/sessionvault/sessionvault-cli/issues",
        "Source": "https://github.com/sessionvault/sessionvault-cli",
        "Documentation": "https://github.com/sessionvault/sessionvault-cli#readme",
    },
    packages=find_packages(exclude=["tests", "tests.*"]),
    package_data={
        "sessionvault": ["../config/default_config.yaml"],
    },
    include_package_data=True,
    python_requires=">=3.8",
    entry_points={
        "console_scripts": [
            "sessionvault=sessionvault.cli:main",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Environment :: Console",
        "Intended Audience :: Developers",
        "Intended Audience :: End Users/Desktop",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "Topic :: Text Processing :: General",
        "Topic :: Utilities",
    ],
    keywords=[
        "cli",
        "terminal",
        "session",
        "archive",
        "knowledge",
        "ai",
        "agent",
        "claude",
        "aider",
        "codex",
        "assistant",
    ],
    license="MIT",
    zip_safe=False,
)
