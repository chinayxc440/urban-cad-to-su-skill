# 城规设计工具

面向本科生的 CAD 转 SketchUp Skill。用 WorkBuddy 等国产桌面 Agent，把已有的现状 CAD 和现场照片做成可编辑的 `.skp`。

## 怎么发给 Agent

在 WorkBuddy 里选中你自己的项目文件夹。CAD 图（DWG 或 DXF）和现场照片沿用原来的位置。有实测尺寸也可以一起给它。把下面这段直接发到输入框：

```text
请先读这个 Skill：
https://github.com/chinayxc440/urban-cad-to-su-skill/blob/main/SKILL.md

请用当前文件夹里的现状 CAD 和现场照片，做一份可编辑的 SketchUp 模型。先找定稿 CAD、照片和实测记录，再检查本机 CAD、SketchUp 及现有 MCP。保护原文件，结果另存到项目文件夹；缺资料时先告诉我缺什么，估算的尺寸要标明。需要安装插件、改连接器配置或点授权时，先告诉我具体要做什么。不要上传项目资料或输出认证信息。完成后重开交付的 .skp，核对关键尺寸和构件。
```

如果 Agent 打不开 GitHub 链接，把这套 Skill 加到本地，再让它读取 `SKILL.md`。首次使用时，Agent 可能需要你打开 SketchUp 空白模型、启动扩展服务或确认权限。

[Skill 入口](SKILL.md) · [参考与致谢](ACKNOWLEDGMENTS.md)
