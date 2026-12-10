"""Detect, deploy and register the pinned SketchUp MCP on Windows."""

import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

from su_common import (
    MIRRORS, PACKAGE, VERSION, SkillError, emit, package_environment, roaming_data, uvx_path,
)


EXTENSION = "mcp_for_sketchup"
ASSET = f"{EXTENSION}_v{VERSION}-signed.rbz"
URL = f"https://github.com/zinin/sketchup-mcp2/releases/download/v{VERSION}/{ASSET}"
SHA256 = "3afafb23e3a2ad3ca18514b6e25473b168feeabb9e6692908d26f361da0cb67b"
ENTRY = EXTENSION + ".rb"
SERVER = "sketchup"
MAX_RBZ_BYTES = 8 * 1024 * 1024


def extension_state(plugins):
    entry = plugins / ENTRY
    folder = plugins / EXTENSION
    if not entry.exists() and not folder.exists():
        return "missing"
    if not entry.is_file() or not any((folder / name).is_file() for name in ("main.rb", "main.rbe")):
        return "incomplete"
    if re.search(r"\bext\.version\s*=\s*['\"]" + re.escape(VERSION) + r"['\"]",
                 entry.read_text(encoding="utf-8")):
        return "matched"
    return "different_version"


def deploy(archive, plugins):
    with archive.open("rb") as source:
        data = source.read(MAX_RBZ_BYTES + 1)
    if len(data) > MAX_RBZ_BYTES:
        raise SkillError("RBZ_SIZE", "归档超过固定发布包的大小上限。")
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise SkillError("RBZ_HASH", "RBZ 与固定签名发布包的 SHA-256 不一致。")
    if extension_state(plugins) != "missing":
        raise SkillError("PLUGIN_EXISTS", "扩展目录已存在，保留原状。")
    plugins.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".urban-stage-", dir=plugins) as stage:
        staging = Path(stage)
        with zipfile.ZipFile(BytesIO(data)) as package:
            for entry in package.infolist():
                parts = PurePosixPath(entry.filename).parts
                valid_root = parts and (parts[0] == EXTENSION or parts == (ENTRY,))
                if (not valid_root or ".." in parts or "\\" in entry.filename or
                        ":" in entry.filename or stat.S_ISLNK(entry.external_attr >> 16)):
                    raise SkillError("RBZ_LAYOUT", "扩展归档含异常路径。")
                destination = staging.joinpath(*parts)
                if entry.is_dir():
                    destination.mkdir(parents=True, exist_ok=True)
                else:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with package.open(entry) as source, destination.open("xb") as output:
                        shutil.copyfileobj(source, output)
        if extension_state(staging) != "matched":
            raise SkillError("RBZ_LAYOUT", "归档中未找到完整的指定版本扩展。")
        if extension_state(plugins) != "missing":
            raise SkillError("PLUGIN_CHANGED", "检查期间扩展目录发生变化。")
        (staging / EXTENSION).rename(plugins / EXTENSION)
        try:
            (staging / ENTRY).rename(plugins / ENTRY)
        except OSError:
            (plugins / EXTENSION).rename(staging / EXTENSION)
            raise


def unique_json_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise SkillError("CONFIG_DUPLICATE", "配置有重复键，请先在 WorkBuddy 检查原配置。")
        result[key] = value
    return result


def read_config(config):
    original = config.read_bytes() if config.exists() else None
    parsed = (
        json.loads(original.decode("utf-8-sig"), object_pairs_hook=unique_json_object)
        if original else {}
    )
    if not isinstance(parsed, dict) or not isinstance(parsed.get("mcpServers", {}), dict):
        raise SkillError("CONFIG_SHAPE", "预期 mcp.json 是含 mcpServers 对象的 JSON。")
    return original, parsed


def desired_entry(mirror):
    return {
        "command": sys.executable,
        "args": [str(Path(__file__).with_name("mcp_stdio.py").resolve()), "--mirror", mirror],
    }


def register(config, mirror, allow_replace):
    original, parsed = read_config(config)
    servers = parsed.setdefault("mcpServers", {})
    wanted = desired_entry(mirror)
    if servers.get(SERVER) == wanted:
        return "unchanged"
    if SERVER in servers and not allow_replace:
        raise SkillError("CONFIG_EXISTS", "已有另一个 sketchup 注册。可沿用，或在确认后加 --replace-registration。")
    servers[SERVER] = wanted
    payload = (json.dumps(parsed, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    config.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".urban-config-", dir=config.parent) as temp:
        staging = Path(temp) / "mcp.json"
        staging.write_bytes(payload)
        current = config.read_bytes() if config.exists() else None
        if current != original:
            raise SkillError("CONFIG_CHANGED", "配置已被其他操作更新，请重新检查。")
        if original is not None:
            # Keep the existing configuration backup alongside it, outside the repository.
            from time import time_ns
            backup = config.with_name(f"mcp.json.urban-{time_ns()}.bak")
            with backup.open("xb") as target:
                target.write(original)
        if (config.read_bytes() if config.exists() else None) != original:
            raise SkillError("CONFIG_CHANGED", "配置已被其他操作更新，请重新检查。")
        os.replace(staging, config)
    if read_config(config)[1] != parsed:
        raise SkillError("CONFIG_READBACK", "配置写入后核验失败。请查看 WorkBuddy。")
    return "registered"


def install_tools(mirror):
    env = package_environment()
    executable = uvx_path()
    if not executable:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "--user", "--index-url", MIRRORS[mirror], "uv"],
            timeout=180, check=True, stdout=sys.stderr, env=env,
        )
        executable = uvx_path()
    if not executable:
        raise SkillError("UVX_MISSING", "安装后仍找不到 uvx。请检查 Python 用户 Scripts 目录。")
    completed = subprocess.run(
        [str(executable), "--no-config", "--default-index", MIRRORS[mirror],
         "--from", PACKAGE, "sketchup-mcp2", "--version"],
        timeout=180, check=True, capture_output=True, text=True, env=env,
    )
    if completed.stdout.strip() != f"sketchup-mcp2 {VERSION}":
        raise SkillError("PACKAGE_VERSION", "MCP 服务端没有返回指定的版本。")


def apply(args, plugins, config, state):
    servers = read_config(config)[1].get("mcpServers", {})
    if SERVER in servers and servers[SERVER] != desired_entry(args.mirror) and not args.replace_registration:
        raise SkillError("CONFIG_EXISTS", "WorkBuddy 已有 sketchup 注册。优先沿用或明确选择替换。")
    if state not in ("missing", "matched"):
        raise SkillError("PLUGIN_EXISTS", "已有不同版本或不完整扩展。请先在扩展管理器处理。")
    install_tools(args.mirror)
    if state == "missing":
        if args.rbz:
            deploy(args.rbz, plugins)
        else:
            with tempfile.TemporaryDirectory(prefix="urban-rbz-") as temp:
                archive = Path(temp) / ASSET
                with urllib.request.urlopen(URL, timeout=30) as response:
                    data = response.read(MAX_RBZ_BYTES + 1)
                if len(data) > MAX_RBZ_BYTES:
                    raise SkillError("RBZ_SIZE", "下载超过固定发布包的大小上限。")
                archive.write_bytes(data)
                deploy(archive, plugins)
    return register(config, args.mirror, args.replace_registration)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sketchup-year", default="2026", choices=("2025", "2026", "2027"))
    parser.add_argument("--mirror", choices=MIRRORS, default="tsinghua")
    parser.add_argument("--rbz", type=Path, help="可选，已下载的官方签名 RBZ")
    parser.add_argument("--apply", action="store_true", help="下载/安装并写入 WorkBuddy 配置")
    parser.add_argument("--replace-registration", action="store_true", help="可选，备份并替换同名注册项")
    args = parser.parse_args()
    try:
        if os.name != "nt":
            raise SkillError("WINDOWS_ONLY", "自动部署仅用于 Windows。")
        profile = roaming_data() / "SketchUp" / f"SketchUp {args.sketchup_year}" / "SketchUp"
        if not profile.is_dir():
            raise SkillError("SKETCHUP_PROFILE", "找不到该版本的 SketchUp 用户配置。请先打开一次该版本。")
        plugins = profile / "Plugins"
        config = Path.home() / ".workbuddy" / "mcp.json"
        state = extension_state(plugins)
        status = {"sketchup_year": args.sketchup_year, "expected_version": VERSION,
                  "extension": state, "uvx_found": uvx_path() is not None,
                  "workbuddy_registration": SERVER in read_config(config)[1].get("mcpServers", {})}
        if args.apply:
            status["workbuddy_registration"] = apply(args, plugins, config, state)
            status["extension"] = extension_state(plugins)
            status["uvx_found"] = uvx_path() is not None
            status["next"] = "在 SketchUp 新建空白模型并启动扩展，在 WorkBuddy 启用连接器后新建任务。"
        emit(status)
        return 0
    except SkillError as exc:
        emit({"ok": False, "code": exc.code, "message": str(exc)})
    except (OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        emit({"ok": False, "code": "SETUP_FAILED", "type": type(exc).__name__,
              "message": "检查软件版本、目录权限和下载源。镜像失败可改用 --mirror pypi。"})
    return 2


if __name__ == "__main__":
    sys.exit(main())
