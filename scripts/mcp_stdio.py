"""WorkBuddy STDIO launcher. Its stdout is reserved for MCP frames."""

import argparse
import subprocess
import sys

from su_common import (
    HOST, MIRRORS, PACKAGE, PORT, TIMEOUT, SkillError, local_credential,
    package_environment, uvx_path,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mirror", choices=MIRRORS, default="tsinghua")
    args = parser.parse_args()
    try:
        executable = uvx_path()
        if not executable:
            raise SkillError("UVX_MISSING", "未找到 uvx。请先运行安装脚本。")
        credential = local_credential()
        env = {
            **package_environment(),
            "SKETCHUP_MCP_HOST": HOST,
            "SKETCHUP_MCP_PORT": str(PORT),
            "SKETCHUP_MCP_TIMEOUT": str(TIMEOUT),
            "SKETCHUP_MCP_LOG_LEVEL": "WARNING",
            "SKETCHUP_MCP_TOKEN": credential,
        }
        command = [
            str(executable), "--no-config", "--default-index", MIRRORS[args.mirror],
            "--from", PACKAGE, "sketchup-mcp2",
        ]
        return subprocess.call(command, env=env)
    except (SkillError, OSError) as exc:
        reason = str(exc) if isinstance(exc, SkillError) else "无法启动本地 MCP 进程。"
        print(reason, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
