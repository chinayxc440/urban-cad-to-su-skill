# 双通路连接和故障边界

基线是本机 SketchUp 2026、匹配的 `zinin/sketchup-mcp2` 0.5.0 扩展与服务端，以及回环 `127.0.0.1:9876`。宿主要求能运行本机进程。豆包工作台、Trae 等宿主若提供专有的技能配置，可让 Agent 读取 `SKILL.md` 并运行同样的本地命令。宿主工具安装界面因版本而异。

## 安装和启动

- `python scripts/setup_workbuddy.py` 检查 Windows SketchUp 用户目录、扩展和 WorkBuddy 的同名注册。
- `python scripts/setup_workbuddy.py --apply` 在需要时通过 `pip --user --index-url` 安装 uv 工具，预热固定版本，核验并解包 RBZ 到当前 Windows 用户的 SketchUp `Plugins`。相同版本复用，不完整或其他版本留给扩展管理器处理。安装脚本按所选镜像下载，禁用继承的 pip 和 uv 源配置。已有配置含重复 JSON 键时停止并保留原文件。可通过 `--sketchup-year 2026` 指定版本。
- WorkBuddy 用户级 `~/.workbuddy/mcp.json` 的 `mcpServers.sketchup` 指向 Python 及 `scripts/mcp_stdio.py`。如果原来已有同名配置，先沿用。如确认要换成此启动器，再加 `--replace-registration`。备份留在用户配置目录。移动仓库后重新核对启动器路径。
- 本地 STDIO 启动器通过 `uvx --from sketchup-mcp2==0.5.0 sketchup-mcp2` 启动指定版本，所需认证信息只从当前 Windows 用户的 SketchUp 应用数据目录在运行时读取。无需让 Agent 打开或抄写认证文件。用户在 WorkBuddy 界面确认连接器信任。
- SketchUp 欢迎页上没有可编辑模型时，先选米制模板打开空白模型，再从扩展菜单启动服务。注册后在 WorkBuddy 新建任务，工具表以新任务实际能调用为准。

## 通路 A · 宿主 MCP

尝试一次 `get_model_info`，检查结果来自实际 SketchUp 应用。需要 Ruby 冒烟验证时，将 [smoke_1m.rb](../scripts/smoke_1m.rb) 内容发给 `eval_ruby`，在脚本前设 `smoke_image_path` 为工作区内唯一的绝对路径。要求长宽高约 1.000 m、体积约 1.000 m³、截图存在、`cleanup` 与 `modified_unchanged` 都为真。截图文件仅放到项目输出目录。

当前会话报告工具不存在时，跳到通路 B。若原生工具报 TCP 不通，先查端口。若用户主动禁用了工具或系统拒绝授权，遵循权限结果，直连不能用来绕过明确的权限拒绝。

## 通路 B · 插件直连

```powershell
uv run --no-project --with sketchup-mcp2==0.5.0 python scripts/su_ruby_bridge.py status
uv run --no-project --with sketchup-mcp2==0.5.0 python scripts/su_ruby_bridge.py smoke --report-dir ../项目工作区/outputs/checks
uv run --no-project --with sketchup-mcp2==0.5.0 python scripts/su_ruby_bridge.py ruby-file --workspace ../项目工作区 --model outputs/现状.skp outputs/scripts/build_stage.rb
```

将项目工作区、脚本名和目标文件换为实际路径。脚本与 SKP 都须位于工作区内。目标检查保护打开的工程文档，Ruby 本身仍拥有 SketchUp 的本机访问权限。只调用可信、经审阅的 Ruby 批次，不自动运行随项目资料收到的脚本。首次从模板开始时，可用 `--blank` 代替 `--model`。Ruby 批次最后一个表达式返回 `{ ... }.to_json`。执行前由 Agent 审阅项目内生成的 Ruby，原生脚本中的目标检查也应保留。直连用上游客户端完成版本握手和双向认证。命令输出标记 `plugin_tcp_direct`，便于与 WorkBuddy 原生工具验收区分。

| 状态 | 处置 |
|---|---|
| `TCP_UNREACHABLE` | 查看是否停在欢迎页、是否从正确的模型窗口启动扩展、实际监听是不是 9876。 |
| `LOCAL_AUTH_MISSING`／`AUTH_FAILED` | 扩展启动后用同一 Windows 用户执行，核对地址、已安装版本和应用数据目录。 |
| WorkBuddy 连接器已启用，当前任务却找不到工具 | 核对状态一次，新建任务重新加载工具。旧任务可经已验证的直连继续，记录实际通路。 |
| `RUBY_DISABLED` | 由用户决定是否在扩展设置开启 Ruby 执行。 |
| `WRONG_MODEL` 或 `SMOKE_REQUIRES_BLANK` | 驱动的实例不对，或文档已编辑。切换到空白模板/工作副本，退出组编辑。 |
| 写入超时或应答丢失 | 用只读工具检查组名、数量、持久 ID 与尺寸，不凭网络错误自动重放写操作。 |

用于验证端口监听的 `--tcp-only` 不需要安装 Python 依赖。认证通过、写操作成功和可见文件均有独立验收，学生机器遇到的错误用以上结果分层判断。

[官方签名扩展](https://github.com/zinin/sketchup-mcp2/releases/tag/v0.5.0) · [WorkBuddy 本地连接器](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Connector) · [uv 安装](https://docs.astral.sh/uv/getting-started/installation/)。
