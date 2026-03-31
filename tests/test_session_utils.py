"""cli/session_utils.py 测试"""

import os
from pathlib import Path
from cli.session_utils import cleanup_old_sessions, generate_session_id


def test_cleanup_removes_old_sessions(tmp_path):
    # 创建几个 session 目录
    old = tmp_path / "20260101_120000_123456"
    recent = tmp_path / "20260330_120000_123456"
    old.mkdir()
    old_file = old / "messages.jsonl"
    old_file.write_text('{"role":"user","content":"test"}\n')
    recent.mkdir()
    recent_file = recent / "messages.jsonl"
    recent_file.write_text('{"role":"user","content":"test"}\n')

    removed = cleanup_old_sessions(tmp_path, max_age_days=30)

    assert removed == 1
    assert not old.exists()
    assert recent.exists()


def test_cleanup_no_error_if_dir_missing(tmp_path):
    removed = cleanup_old_sessions(tmp_path / "nonexistent")
    assert removed == 0


def test_cleanup_skips_malformed_names(tmp_path):
    bad = tmp_path / "not_a_date"
    bad.mkdir()
    removed = cleanup_old_sessions(tmp_path, max_age_days=0)
    assert removed == 0
    assert bad.exists()


def test_generate_session_id_format():
    sid = generate_session_id()
    # 格式: YYYYMMDD_HHMMSS_hash，下划线分隔
    parts = sid.split("_")
    assert len(parts) == 3
    assert len(parts[0]) == 8   # YYYYMMDD
    assert len(parts[1]) == 6   # HHMMSS
    assert len(parts[2]) == 6   # hash
