"""Use the pinned, authenticated SketchUp plugin socket on the local machine."""

import argparse
import asyncio
import base64
from importlib.metadata import PackageNotFoundError, version
import json
import math
from pathlib import Path
import socket
import sys
from uuid import uuid4

from su_common import HOST, PORT, TIMEOUT, VERSION, SkillError, emit, local_credential


SCRIPT_DIR = Path(__file__).resolve().parent
MAX_SCRIPT_BYTES = 1024 * 1024


def tcp_probe():
    try:
        with socket.create_connection((HOST, PORT), timeout=3):
            return
    except OSError as exc:
        raise SkillError("TCP_UNREACHABLE",
                         "9876 不可达。检查 SketchUp 是否已打开空白模型，并在扩展菜单启动服务。") from exc


def connection_class():
    try:
        installed = version("sketchup-mcp2")
    except PackageNotFoundError as exc:
        raise SkillError("DEPENDENCY_MISSING",
                         "请用 uv run --no-project --with sketchup-mcp2==0.5.0 python 运行本脚本。") from exc
    if installed != VERSION:
        raise SkillError("DEPENDENCY_VERSION", f"直连需要 sketchup-mcp2=={VERSION}。")
    from sketchup_mcp.connection import SketchUpConnection
    return SketchUpConnection


def tool_value(reply):
    chunks = [part["text"] for part in reply.get("content", []) if part.get("type") == "text"]
    if reply.get("isError"):
        raise SkillError("PLUGIN_TOOL_FAILED", "插件返回工具错误。请查 SketchUp 本地日志。")
    if chunks:
        value = "\n".join(chunks)
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return reply.get("structuredContent", reply)


async def call_json(conn, tool, arguments=None):
    answer = tool_value(await conn.send_command(tool, arguments or {}))
    if not isinstance(answer, dict):
        raise SkillError("INVALID_REPLY", f"{tool} 应返回 JSON 对象。请让 Ruby 最终表达式返回 Hash#to_json。")
    return answer


def ruby_string(value):
    encoded = base64.b64encode(str(value).encode("utf-8")).decode("ascii")
    return f"Base64.strict_decode64('{encoded}').force_encoding(Encoding::UTF_8)"


def within(workspace, value, suffix):
    item = (workspace / value).resolve(strict=True)
    if not item.is_relative_to(workspace) or item.suffix.lower() != suffix or not item.is_file():
        raise SkillError("WORKSPACE_PATH", "目标须是工作区内的指定格式文件。")
    return item


def guarded_ruby(workspace, filename, model):
    script = within(workspace, filename, ".rb")
    with script.open("rb") as file:
        data = file.read(MAX_SCRIPT_BYTES + 1)
    if len(data) > MAX_SCRIPT_BYTES:
        raise SkillError("SCRIPT_SIZE", "请把 Ruby 拆成不超过 1 MiB 的可核验批次。")
    source = data.decode("utf-8-sig")
    if model is None:
        check = "m.path.empty? && !m.modified? && m.entities.length <= 1"
    else:
        target = within(workspace, model, ".skp")
        check = f"!m.path.empty? && File.identical?(m.path, {ruby_string(target.as_posix())})"
    return (
        "require 'base64'\n"
        "m = Sketchup.active_model\n"
        f"raise 'WORKSPACE_TARGET_MISMATCH' unless m && m.active_path.nil? && ({check})\n"
        f"eval({ruby_string(source)}, TOPLEVEL_BINDING, {ruby_string(script.as_posix())})\n"
    )


def smoke_ruby(image):
    return "require 'base64'\n" + f"smoke_image_path = {ruby_string(image.as_posix())}\n" + (
        (SCRIPT_DIR / "smoke_1m.rb").read_text(encoding="utf-8")
    )


def reject_credential(value, credential):
    """Check semantic strings before JSON escaping or persistence."""
    if not credential:
        return
    if isinstance(value, str):
        if credential in value:
            raise SkillError("PRIVATE_OUTPUT", "阻止输出本机认证信息。")
    elif isinstance(value, dict):
        for key, child in value.items():
            reject_credential(key, credential)
            reject_credential(child, credential)
    elif isinstance(value, (list, tuple)):
        for child in value:
            reject_credential(child, credential)


def check_smoke(result, image):
    dimensions = result.get("dimensions_m")
    close = lambda value: type(value) in (int, float) and math.isclose(value, 1.0, abs_tol=1e-6)
    if not (isinstance(dimensions, list) and len(dimensions) == 3 and all(map(close, dimensions))
            and close(result.get("volume_m3")) and result.get("cleanup") is True
            and result.get("modified_unchanged") is True and image.is_file()):
        raise SkillError("SMOKE_FAILED", "立方体回读、视口文件、回滚或文档状态未全部通过。")
    with image.open("rb") as file:
        if file.read(8) != b"\x89PNG\r\n\x1a\n":
            raise SkillError("SMOKE_IMAGE", "视口输出未通过 PNG 文件签名检查。")


async def dispatch(args, credential):
    conn = connection_class()(HOST, PORT, timeout=args.timeout, token=credential)
    try:
        await conn.ensure_connected()
        identity = await call_json(conn, "get_version")
        if identity.get("ruby_version") != VERSION:
            raise SkillError("PLUGIN_VERSION", f"发现其他版本的插件，当前流程要求 {VERSION}。")
        channel = {"ok": True, "route": "plugin_tcp_direct", "endpoint": f"{HOST}:{PORT}",
                   "plugin_version": identity["ruby_version"]}
        if args.action == "status":
            info = await call_json(conn, "get_model_info")
            return {**channel, "empty_path": not bool(info.get("path")), "units": info.get("units"),
                    "entity_count": info.get("entity_count"), "inside_edit": bool(info.get("editing"))}
        if args.action == "smoke":
            directory = args.report_dir.resolve()
            directory.mkdir(parents=True, exist_ok=True)
            stem = "smoke-" + uuid4().hex[:12]
            image = directory / f"{stem}.png"
            outcome = await call_json(conn, "eval_ruby", {"code": smoke_ruby(image)})
            reject_credential(outcome, credential)
            check_smoke(outcome, image)
            fields = ("sketchup_version", "dimensions_m", "volume_m3", "cleanup", "modified_unchanged")
            metrics = {key: outcome[key] for key in fields if key in outcome}
            result = {**channel, **metrics, "image": image.name, "report": f"{stem}.json"}
            report = json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False)
            with (directory / result["report"]).open("x", encoding="utf-8") as file:
                file.write(report + "\n")
            return result
        workspace = args.workspace.resolve(strict=True)
        code = guarded_ruby(workspace, args.script, args.model)
        return {**channel, "result": await call_json(conn, "eval_ruby", {"code": code})}
    finally:
        await conn.aclose()


def error_payload(exc):
    if isinstance(exc, SkillError):
        return {"ok": False, "code": exc.code, "message": str(exc)}
    code = getattr(exc, "code", None)
    name = type(exc).__name__
    detail = getattr(exc, "message", "")
    extra = {"ok": False, "type": name, "plugin_code": code if type(code) is int else None}
    if not isinstance(detail, str):
        detail = ""
    if code == -32010:
        return {**extra, "code": "RUBY_DISABLED", "message": "扩展的 Ruby 执行开关关闭，请核对扩展设置。"}
    if name == "AuthenticationError":
        return {**extra, "code": "AUTH_FAILED", "message": "本机认证未通过。核对扩展版本及 Windows 用户。"}
    if "WORKSPACE_TARGET_MISMATCH" in detail:
        return {**extra, "code": "WRONG_MODEL", "message": "活动文档不符或仍在组编辑中。请定位工作副本。"}
    if "SMOKE_REQUIRES_BLANK" in detail:
        return {**extra, "code": "SMOKE_REQUIRES_BLANK", "message": "冒烟测试需要独立且未编辑的空白文档。"}
    return {**extra, "code": "CALL_FAILED",
            "message": "检查扩展日志与目标文档。若写入可能已提交，读回状态后再决定是否重试。"}


def timeout_value(value):
    seconds = float(value)
    if not math.isfinite(seconds) or not 3 <= seconds <= 300:
        raise argparse.ArgumentTypeError("超时须在 3 至 300 秒之间")
    return seconds


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=timeout_value, default=TIMEOUT)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("status", help="认证握手并读取当前模型摘要")
    smoke = actions.add_parser("smoke", help="空白文档一米立方体推拉，回读后回滚")
    smoke.add_argument("--report-dir", type=Path, required=True)
    ruby = actions.add_parser("ruby-file", help="对已确认的工作副本执行 Ruby 批次")
    ruby.add_argument("--workspace", type=Path, required=True)
    ruby.add_argument("script", type=Path)
    target = ruby.add_mutually_exclusive_group(required=True)
    target.add_argument("--model", type=Path, help="工作区内目标 SKP")
    target.add_argument("--blank", action="store_true", help="只允许空白模板，用于首次建模")
    args = parser.parse_args(argv)
    credential = ""
    try:
        tcp_probe()
        credential = local_credential()
        result = asyncio.run(dispatch(args, credential))
        reject_credential(result, credential)
        emit(result)
        return 0
    except Exception as exc:
        emit(error_payload(exc))
        return 2


if __name__ == "__main__":
    sys.exit(main())
