# 人文地理与城乡规划本科工具 · CAD → SketchUp Skill

把带尺寸的 DWG/DXF 和现状照片变为可编辑的 SketchUp 模型。适合小范围公共空间现状建模，以及在副本上修改方案并导出同机位对比。

面向**人文地理与城乡规划专业本科生**，用于场地测绘、住区更新和城市设计课的现状建模练习。

- [本科教学入门指南](docs/本科教学入门指南.md)
- [脱敏练习数据](examples/README.md)
- [参考与致谢](ACKNOWLEDGMENTS.md)

## 第一次使用

准备 Windows、Python 3.10+、能导入 DWG/DXF 的 SketchUp 桌面版，以及能调用本机工具的 AI Agent。本流程的版本基线为 SketchUp 2026 和 **sketchup-mcp2 0.5.0**。

1. 解压仓库。把 CAD、照片和实测表放在单独的建模工作区。将本文件夹交给 WorkBuddy 作为本地技能使用，或在新任务中明确要求读取本文件夹的 `SKILL.md`。其他宿主采用相同的读取方式。
2. 在仓库根目录打开 PowerShell，运行下面两行。第一行只检查。第二行在需要时用清华 PyPI 镜像安装 `uv/uvx`、核验并部署官方签名 RBZ、合并 WorkBuddy 配置并备份原配置。已装同版本扩展会被复用。

   ```powershell
   python scripts/setup_workbuddy.py
   python scripts/setup_workbuddy.py --apply
   ```

   清华镜像不可用可加 `--mirror pypi`。脚本下载 RBZ 使用 GitHub 发布页；若 GitHub 下载不便，可将官方 0.5.0 签名包下载到本机后传入 `--rbz 文件路径`，两种方式都校验同一 SHA-256。保留现有同名连接器时，可跳过注册步骤直接验证它。

3. **人工只负责这些界面操作。** 初装扩展后重开 SketchUp，欢迎页选「简单－米」新建空白模型。进「扩展程序 → MCP Server → Start Server」启动回环服务。在 WorkBuddy「连接器」信任并启用 `sketchup`，**新建一条任务**。如扩展已关闭 Ruby 执行，由用户在扩展设置中确认是否开启。本机端口约定为 `127.0.0.1:9876`。
4. 把 [任务填空模板](references/task-template.md) 填好发给 Agent。验收时用 SketchUp 打开新 `.skp`，切到顶视，试选一个独立群组，核对两处控制尺寸。

## 一分钟定位故障

```powershell
python scripts/test_su_port.py --tcp-only
uv run --no-project --with sketchup-mcp2==0.5.0 python scripts/test_su_port.py
uv run --no-project --with sketchup-mcp2==0.5.0 python scripts/test_su_port.py --smoke ../项目工作区/outputs/checks
```

第一行检查端口，第二行做版本认证及真实模型读取，第三行在空白文档做 1 m³ 推拉、截图和回滚。第三行用你的工作区路径。若刚安装的 `uv` 还未被终端找到，重开终端，或在通过 pip 安装时用 `python -m uv run`。可在 `uv run` 后加 `--default-index https://pypi.tuna.tsinghua.edu.cn/simple`。

WorkBuddy 任务里优先调用原生 MCP。当前任务查不到工具，且第二行已读通的情况下，Agent 可用本仓库直连执行，结果里会标记实际通路。协议与排障见 [连接步骤](references/connection.md)。

## 产物

工作区内的现状/方案 SKP、六张 1920×1080 PNG、尺寸和场景回读记录。项目资料与个人配置单独保存。仓库代码采用 [MIT 许可](LICENSE)，上游扩展独立下载。

参考 [SketchUp CAD 导入](https://help.sketchup.com/en/sketchup/importing-and-exporting-cad-files) · [SketchUp MCP v0.5.0](https://github.com/zinin/sketchup-mcp2/releases/tag/v0.5.0) · [WorkBuddy 连接器](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Connector)。
