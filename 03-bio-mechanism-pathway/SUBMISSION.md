# 提交说明：生物机制图与通路图（03-bio-mechanism-pathway）

## 好任务

机制图不是装饰性插图，而是一份可以被逐条质疑的机制陈述。现有 Agent 的典型失败是"画得像却不对"：把名词平铺成一圈节点随意连线、不区分激活与抑制、通路上下游颠倒、跨膜受体画在膜内、细胞区室错位、图例缺失或与实际配色线宽不一致、只给一张位图。

本作品针对的正是这些"结构性错误"，因为它们在评审时是硬伤，而且靠看图很难发现。

## 好作品

- **核心方法**：以 `pathway_ir.json` 表达"实体（符号/类别/物种/别名/区室/数据值）+ 关系（类型/方向/证据强度/是否反馈）+ 区室 + 编码 + 图例"，再用脚本把生物学的隐含约束变成硬检查：
  1. **命名约束**：同一符号不得同时作为基因与蛋白；别名必须带来源；跨物种必须写 `species`；
  2. **位置约束**：`kind=receptor` 或 `transmembrane=true` 的实体必须位于膜区室；
  3. **方向约束**：未标注 `feedback` 的环路直接判 error（方向写反最常见的信号）；
  4. **语义约束**：激活/抑制/结合/修饰/转运/转录等映射到唯一线型与端点，图例与实际类型必须一一对应；
  5. **编码约束**：声明了 `encoding` 就必须有 `data_value` 且落在分箱范围内，通道含义与来源必须写清。
- **布局**：按区室带（胞外→膜→胞质→核）纵向排布，膜画双线，区室内按通路秩排 x，天然表达"上下游"与"跨膜"。
- **可编辑性**：分层 SVG（图层 `background/compartments/relations/entities/legend`），节点 `ent-*` 带 `data-kind`/`data-compartment`，关系 `rel-*` 带 `data-type`，文字保持 `<text>`。
- **输入输出**：输入 `case.json`/`task.md` 与机制材料；输出 `result.json`（含 `case_id` 与 `output_contract` 全部字段）、`pathway.svg`、`pathway_ir.json`、导出件与四份检查报告。

## 好效果

- 自测（示意材料 `examples/minimal_pathway_ir.json`）：`pathwaykit.py all` 通过，`errors=0`、无 overflow/overlaps、SVG 文字可编辑。
- 负例自测：构造"受体放在胞质 + 同一符号既是基因又是蛋白 + 未标注的反馈环"的输入，校验器准确报出 3 条 error（受体位置、符号混用、环路），说明检查是真实起作用的，而不是空跑通过。
- 相对基础 Agent 的预期增益点（正式对照由平台在固定案例上执行，本文档不编造分数）：
  - 命名与区室错误在渲染前被拦下；
  - 方向错误通过环路检测显性化；
  - 图例与编码一致性可被机器核对；
  - 改一个标签只需改 IR 一处并重渲染，不需要整张重画。
- 未覆盖：单区室实体数 > 12 时需手工指定 `rank`；PNG/PDF 导出依赖环境中的转换器。

## v2 增补（导出兜底与源保留式编辑）
- 导出链扩展为 cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器，PNG 与 PDF 同时产出；PPT 侧为 soffice 转 PDF + pdftoppm/PyMuPDF 逐页 PNG 预览。
- 新增 `edit` 子命令：在既有 SVG / pptx 上做局部改写，未触及的图层、版式、母版与格式逐字节保留，并输出 before/after 的 `edit_report.json`。
- PPT 构建改为真正按模板版式与占位符写入（`build_report.json` 逐页记录版式与占位符），python-pptx 缺失时降级为可编辑的 `deck.fodp`。

## P0 增补（增益证据 / 工具兜底 / 可复用资产）
- `result.json` 新增 `gain_evidence`：用可核对数字说明本 Skill 拦下了哪些错误、修了哪些溢出/错配、来源覆盖率是多少。
- 脚本导出不可用时，必须改用 `office-renderer` / `browser-automation` / `pdf-render-tool` 生成真实 PNG/PDF/逐页预览并落盘，禁止直接写 `unavailable` 收工。
- 新增 `assets/`：色板与图元库（绘图题）或主题与版式映射（PPT 题），脚本在 IR 未指定样式时自动读取，跨题可整套复用。
- **输出契约对齐**：`result.json` 根字段按平台 `output_contract` 输出（`case_id, status, editable_source, export_artifact, content_map, compliance_checks, exceptions`），并附 `gain_evidence`、`change_log`；导出后必须做像素自检并记录。
