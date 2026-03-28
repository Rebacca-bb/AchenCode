#!/usr/bin/env python
"""运行所有测试

用法:
    python tests/run_all_tests.py           # 运行所有测试
    python tests/run_all_tests.py -v        # 详细输出
    python tests/run_all_tests.py -k "bash" # 只运行包含 'bash' 的测试
"""

import sys
import subprocess
from pathlib import Path


def main():
    """运行测试套件"""
    # 项目根目录
    root_dir = Path(__file__).parent.parent

    # pytest 参数
    pytest_args = [
        "pytest",
        "tests/",
        "-v",  # 详细输出
        "--tb=short",  # 简短的 traceback
        "--color=yes",  # 彩色输出
    ]

    # 添加命令行参数
    pytest_args.extend(sys.argv[1:])

    # 运行测试
    result = subprocess.run(pytest_args, cwd=root_dir)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
