"""测试辅助工具"""
from typing import Dict


def create_temp_project(structure: Dict[str, str] = None):
    """
    创建临时测试项目

    Args:
        structure: 项目结构字典，{"文件路径": "文件内容"}

    Usage:
        with create_temp_project({"README.md": "Hello"}) as project:
            print(project.root)
    """
    import tempfile
    import shutil
    from pathlib import Path
    from contextlib import contextmanager

    @contextmanager
    def _create_project():
        temp_dir = Path(tempfile.mkdtemp())

        try:
            # 创建项目结构
            if structure:
                for file_path, content in structure.items():
                    file_full_path = temp_dir / file_path
                    file_full_path.parent.mkdir(parents=True, exist_ok=True)
                    file_full_path.write_text(content, encoding="utf-8")

            from tests.conftest import TempProject
            yield TempProject(temp_dir)
        finally:
            # 清理
            shutil.rmtree(temp_dir, ignore_errors=True)

    return _create_project()
