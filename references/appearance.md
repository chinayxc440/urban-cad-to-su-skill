# 材质、日照与六场景

## 牌匾与材质

用记录过的实际字样和材质参照。对石材、铺装、钢木和绿化，先定照片中可证实的分界，按实测宽度设置纹理尺度。外部纹理须有使用权限。牌匾把文字画进独立 PNG，再贴到尺寸和朝向正确的正立面。

```powershell
uv run --no-project --with Pillow python scripts/plate_texture.py ../项目工作区/outputs/textures/sign.png --text "社区活动区" --width 1800 --height 360
```

Windows 自动择本机字体，也可用 `--font` 指定许可合适且覆盖文字的本地字体，出图前打开 PNG 看有无缺字。对于浅色字，需要时调整 `--color` 和 `--background`；背景可设为 `transparent`。在原生 Ruby 中把 PNG 指派给独立材质的 `texture`，用对应的实体米制宽高定义 UV，对实墙的牌面按实际构造留小的离面厚度，避免 Z-fighting。连折弧墙用独立平牌匾或适当的分段贴图。避免用 `add_3d_text` 将字压进墙面。

## 样式和太阳

[model_helpers.rb](../scripts/model_helpers.rb) 的 `display_settings` 按当前 SketchUp 所支持的属性设置细边、纹理、地平和低强度 AO。关闭深度线宽与粗轮廓，贴近真实地材。用户能用新版图形引擎时启用 AO，若版本或显示引擎导致选项不可用，在验收中写明。晴天空色配合原生阴影即可；只有有权使用的环境图时才增加 HDRI。AO 和天空背景与太阳投影分别设置。

- 现场地理位置、真北和拍摄或演示日期有依据时，记录本地时间、时区与模型朝向。将现场带时区的 Ruby `Time` 传给 `display_settings` 的 `civil_time`，同时给出 `utc_offset_hours` 和适用时的 `north_angle_degrees`、`daylight_savings`。该方法按本机 SketchUp 2026 实测约定送入当地时钟字段。API 返回的时钟可能带宿主时区偏移，核对阴影面板显示和实际太阳方向。
- 时刻找不到时可以选定展示日期和上午/下午时段，并在场景说明标为演示。不要把所画阴影当实测日照。
- 使用不同阴影/样式的场景时，实际激活场景并检查画面；阴影日期、标签、相机和场景样式都应存进场景。导出前关闭场景过渡。

## 六个标准场景

| 场景 | 相机 | 验收对象 |
|---|---|---|
| 01 总体轴测 | 平行投影，全部范围 | 建筑关系、路网和主体边界 |
| 02 实景高空对照 | 参照照片的方位、俯角、视距 | 屋面、退距、入口与场地 |
| 03 晴天人视 | 代表性公共空间视线，约人眼高 | 在场感、长廊或主要设施 |
| 04 节点特写 | 局部透视 | 关键构件的形状、连接和使用 |
| 05 入口人视 | 路线上的第一视点 | 入口、路径、标识、遮挡 |
| 06 顶视阴影 | 正投影，严格朝下，以图面北作为 up 方向 | 弧线、开口和日照投影 |

每张 PNG 为 **1920×1080**。保存可重开的原生场景，报告场景名、对应照片或用途。做现状/方案对比时，保持机位、时刻、样式和构图范围都一致。

[SketchUp RenderingOptions](https://ruby.sketchup.com/Sketchup/RenderingOptions.html) · [SketchUp View 写图 API](https://ruby.sketchup.com/Sketchup/View.html#write_image-instance_method)。
