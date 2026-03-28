"""Bash 工具"""
import subprocess
import shlex
from pathlib import Path
from typing import Dict, Any, List, Set
from tools.base import Tool, ToolResult, ToolParameter


class BashTool(Tool):
    name = "bash"
    description = "执行 shell 命令（带安全检查）"
    parameters = [ToolParameter(name="command", type="string", description="要执行的命令", required=True)]

    # 交互式命令黑名单（直接拒绝）
    INTERACTIVE_COMMANDS: Set[str] = {
        "vim", "vi", "nano", "less", "more", "top", "htop",
        "watch", "tmux", "screen", "ssh", "scp", "sftp", "ftp",
    }

    # 破坏性系统命令黑名单
    DESTRUCTIVE_COMMANDS: Set[str] = {
        "mkfs", "fdisk", "dd", "shutdown", "reboot", "poweroff", "halt",
    }

    # 权限提升命令黑名单
    PRIVILEGE_COMMANDS: Set[str] = {
        "sudo", "su", "doas",
    }

    def __init__(self, project_root: Path):
        super().__init__(
            name=self.name,
            description=self.description,
            project_root=project_root,
        )

    def get_parameters(self) -> List[ToolParameter]:
        return self.parameters

    def _extract_command_name(self, command: str) -> str:
        """提取命令名称（第一个词）"""
        try:
            # 使用 shlex 分割命令，处理引号
            parts = shlex.split(command.strip())
            if parts:
                # 获取命令名称（去除路径前缀，如 /usr/bin/ls -> ls）
                cmd_name = parts[0].split('/')[-1]
                return cmd_name
        except Exception:
            pass
        # 如果解析失败，尝试简单分割
        return command.strip().split()[0].split('/')[-1] if command.strip() else ""

    def _check_command_security(self, command: str) -> tuple[bool, str]:
        """检查命令安全性"""
        cmd_name = self._extract_command_name(command)

        # 检查交互式命令
        if cmd_name in self.INTERACTIVE_COMMANDS:
            return False, f"交互式命令 '{cmd_name}' 被禁止执行"

        # 检查破坏性命令
        if cmd_name in self.DESTRUCTIVE_COMMANDS:
            return False, f"破坏性命令 '{cmd_name}' 被禁止执行"

        # 检查权限提升命令
        if cmd_name in self.PRIVILEGE_COMMANDS:
            return False, f"权限提升命令 '{cmd_name}' 被禁止执行"

        return True, ""

    def run(self, params: Dict[str, Any]) -> ToolResult:
        command = params.get("command")
        if not command:
            return ToolResult(status="error", error="命令不能为空")

        # 安全检查
        is_safe, error_msg = self._check_command_security(command)
        if not is_safe:
            return ToolResult(status="error", error=f"安全检查失败: {error_msg}")

        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=self._working_dir,
                capture_output=True,
                text=True,
                timeout=120
            )
            output = result.stdout + ("\n" + result.stderr if result.stderr else "")
            return ToolResult(status="success", text=output.strip())
        except subprocess.TimeoutExpired:
            return ToolResult(status="error", error="命令执行超时（120秒）")
        except Exception as e:
            return ToolResult(status="error", error=f"执行失败: {str(e)}")
