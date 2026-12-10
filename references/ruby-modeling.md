# 几何、单位与可编辑验收

## CAD 锁定与双控

1. 在 AutoCAD 或兼容读图环境确认模型空间的原点、单位、两处独立尺度和至少一个实体圆弧。若 CAD 单位未标明，用实测控制线确认。
2. 在 SketchUp 工作副本使用原生导入。`model.import(cad_path, preserve_origin: true, orient_faces: true, merge_coplanar_faces: false, import_materials: false, show_summary: false)`。优先保留绘图原点。若大地坐标太远导致显示失真，记下局部原点偏移和方位，两个控制点同时维护。
3. 记下导入前的顶层实体集合。导入后将新增实体装入独立群组 `00_CAD_底图`，设默认 Tag、`locked = true`，再用单独底图标签管理显示。尺寸核对时显示，出图时可隐藏。模型内显示单位改成米并不等于换算导入几何。用导入后的实际顶点算两条控制线，回读米值。`model_helpers.rb` 的 `quality_report` 可对两个或更多跨给出偏差。
4. 两处尺度同时异常时查 CAD 单位与导入设置。尺寸正常、落位偏移时查原点和变换。CAD 只检查得到该 CAD 版本的几何，实测精度以项目记录为准。

## 圆弧是几何检查项

- CAD 的 ARC 保存圆心、半径、起止角与方向。DWG/DXF 的 LWPOLYLINE 段保存各段起点的 bulge。保留在实体和证据表中，闭合折线也要处理末顶点回首段。
- 原生导入保住的弧优先复用。如果需重建，在对应的群组内使用 `Sketchup::Entities#add_arc`。通用二维示例 [model_helpers.rb](../scripts/model_helpers.rb) 提供 `UrbanCadToSu.add_bulge_arc(entities, start_xy, end_xy, bulge, elevation_m, tolerance_m)`。局部米制 XY，bulge 可正可负，`tolerance_m` 为允许的弓高误差，例如项目要求允许时用 0.005 m。
- SketchUp 显示弧有离散分段，关键是保留原生 `Sketchup::ArcCurve` 及其半径。验收至少读回一处北弧或道路转角的类型、端点、圆心或半径。不用三点折角或矩形裁切代替实际圆角；一般曲线也须保留原曲线依据。
- 首批先从实测地坪加一个重要构件。照片明确可见的坡顶、窗洞、阳台、檐口、台阶和退距纳入构造，形体未知时用带说明的估算组。对照照片时比较同方向的角度、相同构件和相对尺度。

## 组内推拉与尺寸

- 沿用 `01_道路地坪`、`02_建筑`、`03_设施`、`04_绿化` 一类中文 Tag。细节在组内分面，散边面归默认标签。建模脚本以稳定的标签和组名组织，避免靠枚举索引找对象。
- Ruby 长度明确用 `1.0.m` 或 `100.mm`，接口只按工具文档传单位。水平顶面向上推拉前运行 `face.reverse! if face.normal.z < 0`。再执行正的 `face.pushpull(height_m.m)`，读生成物边界框及底顶标高。垂直面则用预期墙外法向校验。
- 只在单个确定的组内建干净闭合面；检查零边、没有闭合的段、自交、孔洞法向和极小边。用 `start_operation`、`commit_operation`，异常时 `abort_operation`，脚本最终返回 JSON。批次前后可保存工作副本并记录实体 ID。编辑旧项目中的共享组件定义前，检查所有实例是否都应受影响。
- 复核两个尺寸、位置锚点和主要标高后再进入细节材质，避免把导入误差带到每个构件。

## 现状副本与方案

1. 复制并打开方案 SKP，确认它是当前活动文档。按自然语言先确定要修改的群组、边界及需保留实体。一个模糊物件有多处匹配时，用位置或截图定位。
2. 锁定或记录现状场景的 eye、target、up、透视/平行、FOV 或高度比例、太阳时刻与标签可见性。复用到方案，保持视口输出尺寸。
3. 仅修改目标构件并回读尺寸。使用相机同名场景分别导出，按对应编号比较并指出修改位置、动线或遮挡变化。保存为独立方案 SKP。
4. 用原生 SketchUp 重开传达给用户的 SKP，核关键群组、标签、弧和六个场景，并检查所有生成的 PNG。

[官方 CAD 导入选项](https://ruby.sketchup.com/file.importer_options.html#3d-autocad-dwg-dxf) · [SketchUp ArcCurve](https://ruby.sketchup.com/Sketchup/ArcCurve.html)。
