# 提交说明：实验装置与技术路线图（04-apparatus-tech-route）

## 好任务

装置图与流程图的错误是"错一个连接方向、漏一个关键单元，读者对整套方案的理解就偏了"。现有 Agent 的典型问题是：部件名称与材料对不上、管路被凭空补齐、材料流向箭头反向、步骤编号与正文错位、只给一张栅格截图且字体未嵌入导致中文变方框。

本作品把这类错误变成可被机器拦下的检查项。

## 好作品

- **核心方法**：把材料解析成"部件—接口—连接—步骤—流向—阶段"的结构化中间表示 `apparatus_ir.json`，再用脚本校验：
  1. **连接合法性**：端点存在、不自环、端口已在部件 `ports` 中声明、流向类型在词表内；
  2. **方向与回流**：反向流动必须显式声明；回流步骤目标必须早于自身；
  3. **编号可对照**：按 `text_order` 排序后编号必须递增，直接拦下"步骤编号与正文错位"；
  4. **技术路线必须是 DAG**：阶段依赖成环即判 error，避免把"推进顺序"画成并列或循环；
  5. **图例与流向一致**：图例必须覆盖实际流向类型且不多不少；
  6. **来源可追溯**：每个部件、连接、步骤都必须有 `source.locator`。
- **布局**：阶段带纵向排列表达推进顺序，阶段内部件按连接拓扑秩横向排列表达上下游，步骤用编号圆点标在对应部件上。
- **可编辑性**：分层 SVG（图层 `background/phases/connections/units/steps/legend`，id 为 `unit-*`/`conn-*`/`step-*`/`phase-*`），文字保持 `<text>`。
- **输入输出**：输入 `case.json`/`task.md` 与材料；输出 `result.json`（含 `case_id` 与 `output_contract` 全部字段）、`apparatus.svg`、`apparatus_ir.json`、导出件与四份检查报告。

## 好效果

- 自测（示意材料 `examples/minimal_apparatus_ir.json`）：`apparatuskit.py all` 通过，`errors=0`、无 overflow/overlaps、SVG 文字可编辑；校验器给出的唯一 warning 是"GC-MS 部件未给参数"，属于材料本身缺项，符合预期。
- 相对基础 Agent 的预期增益点（正式对照由平台在固定案例上执行，本文档不编造分数）：
  - 凭空补齐的管路、编号错位、阶段循环依赖在出图前被拦下；
  - 流向类型与图例一一对应，可机器核对；
  - 改一个部件名或编号只需改 IR 一处并重渲染；
  - 参数缺失、接口冲突、导出失败都有明确的如实记录位置。
- 未覆盖：单阶段部件数 > 10 时需手工指定 `rank`；PNG 导出依赖环境转换器。

## v2 增补（导出兜底与源保留式编辑）
- 导出链扩展为 cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器，PNG 与 PDF 同时产出；PPT 侧为 soffice 转 PDF + pdftoppm/PyMuPDF 逐页 PNG 预览。
- 新增 `edit` 子命令：在既有 SVG / pptx 上做局部改写，未触及的图层、版式、母版与格式逐字节保留，并输出 before/after 的 `edit_report.json`。
- PPT 构建改为真正按模板版式与占位符写入（`build_report.json` 逐页记录版式与占位符），python-pptx 缺失时降级为可编辑的 `deck.fodp`。

## P0 增补（增益证据 / 工具兜底 / 可复用资产）
- `result.json` 新增 `gain_evidence`：用可核对数字说明本 Skill 拦下了哪些错误、修了哪些溢出/错配、来源覆盖率是多少。
- 脚本导出不可用时，必须改用 `office-renderer` / `browser-automation` / `pdf-render-tool` 生成真实 PNG/PDF/逐页预览并落盘，禁止直接写 `unavailable` 收工。
- 新增 `assets/`：色板与图元库（绘图题）或主题与版式映射（PPT 题），脚本在 IR 未指定样式时自动读取，跨题可整套复用。
- **输出契约对齐**：`result.json` 根字段按平台 `output_contract` 输出（`case_id, status, editable_source, export_artifact, content_map, compliance_checks, exceptions`），并附 `gain_evidence`、`change_log`；导出后必须做像素自检并记录。
