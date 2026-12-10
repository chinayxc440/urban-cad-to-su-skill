"""Local installation and connection settings shared by the CLI tools."""

from pathlib import Path
import json
import os
import shutil
import sysconfig

HOST = "127.0.0.1"
PORT = 9876
VERSION = "0.5.0"
PACKAGE = f"sketchup-mcp2=={VERSION}"
TIMEOUT = 45
MIRRORS = {
    "tsinghua": "https://pypi.tuna.tsinghua.edu.cn/simple",
    "pypi": "https://pypi.org/simple",
}


class SkillError(Exception):
    """An actionable failure that is safe to print."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def roaming_data():
    raw = os.environ.get("APPDATA")
    if not raw:
        raise SkillError("WINDOWS_PROFILE", "找不到 Windows APPDATA。请在运行 SketchUp 的 Windows 用户下执行。")
    return Path(raw)


def local_credential():
    location = roaming_data() / "MCPforSketchUp" / "auth_token"
    try:
        value = location.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError):
        value = ""
    if not value:
        raise SkillError("LOCAL_AUTH_MISSING", "本机认证文件未就绪。请在 SketchUp 创建空白文档并启动扩展。")
    return value


def uvx_path():
    direct = shutil.which("uvx")
    if direct:
        return Path(direct)
    candidates = [
        Path.home() / ".local" / "bin" / "uvx.exe",
        Path(sysconfig.get_path("scripts", scheme="nt_user")) / "uvx.exe" if os.name == "nt"
        else Path.home() / ".local" / "bin" / "uvx",
    ]
    return next((candidate for candidate in candidates if candidate.is_file()), None)


def package_environment():
    """Keep connection credentials and inherited package sources out of setup."""
    env = {
        key: value for key, value in os.environ.items()
        if not key.upper().startswith(("PIP_", "UV_", "SKETCHUP_MCP_"))
        or key.upper() == "UV_CACHE_DIR"
    }
    env["PIP_CONFIG_FILE"] = os.devnull
    return env


def emit(data):
    print(json.dumps(data, ensure_ascii=True, allow_nan=False))
