# 提交说明：科研示意图生成与编辑（01-scientific-schematic）

## 好任务

科研示意图（机制图、结构图、流程图）出问题的地方几乎不在"画得漂不漂亮"，而在"画得对不对"：抑制画成激活、上下游颠倒、包含画成并列、图里出现材料里没有的基因名或单位、只给一张位图导致改一个标签就要整张重画。这些错误在评审时是硬伤，且往往看不出来。

本作品针对的正是这条链路：把"材料 → 实体/关系 → 图稿 → 合规导出"做成可核验、可复跑的过程。题面要求的三条判据（元素可追溯、图例与数据一致、源文件与导出件齐备）在本 Skill 里都有对应的强制检查。

## 好作品

- **核心方法**：先抽结构化中间表示 `figure_ir.json`（实体 / 关系 / 分组 / 图例 / 面板，每项带 `source.locator + quote + evidence`），再用脚本做校验、分层渲染与导出检查。图不是"生成"出来的，而是从可核对的台账渲染出来的。
- **关键流程**：
  1. 读 `case.json` / `task.md` 与材料，建实体与关系台账（方向严格照材料，材料未写方向用 `unknown`）；
  2. 写 IR → `schemakit.py validate`（缺来源、端点不存在、激活/抑制冲突判 error，图例与实际类型不一致判 warning）；
  3. `render` 生成分层 SVG（图层 `background/groups/relations/entities/legend/annotations`，节点 `ent-*`、关系 `rel-*`，文字保持 `<text>`）与 `layout_report.json`（文字溢出、节点重叠、反馈环）；
  4. `export` + `check` 出 PNG/PDF 并检查可编辑性与尺寸；转换器缺失时如实标记 `unavailable`。
- **输入输出**：输入为 `case.json`/`task.md` 与材料；输出为 `result.json`（含 `case_id` 与 `output_contract` 全部字段）、`figure.svg`、`figure_ir.json`、导出件与四份检查报告。
- **适用条件**：关系/结构/流程类示意图的生成与编辑；不负责统计图表的数值计算、版式设计与论文写作。

## 好效果

- 自测：`examples/minimal_ir.json`（示意材料）跑 `schemakit.py all` 通过，errors=0；校验器正确识别出"标签未在原文 quote 中原样出现"这类需要人工确认的情况，说明检查确实在起作用而不是空跑。
- 相对基础 Agent 的预期增益点（正式对照由平台在固定案例上执行，本文档不编造分数）：
  - 实体/关系带来源定位，可核验性直接可查；
  - 激活/抑制/包含等语义由词表约束，方向与端点错误在渲染前被拦下；
  - 源文件为分层 SVG 且文字可编辑，改标签不需要重画；
  - 导出失败、字体缺失、画布溢出都有明确的处置路径与如实记录字段。
- 未覆盖：自动布局在实体数 > 30 时需要人工指定 `rank`；PNG/PDF 导出依赖运行环境中的转换器。

## v2 增补（导出兜底与源保留式编辑）
- 导出链扩展为 cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器，PNG 与 PDF 同时产出；PPT 侧为 soffice 转 PDF + pdftoppm/PyMuPDF 逐页 PNG 预览。
- 新增 `edit` 子命令：在既有 SVG / pptx 上做局部改写，未触及的图层、版式、母版与格式逐字节保留，并输出 before/after 的 `edit_report.json`。
- PPT 构建改为真正按模板版式与占位符写入（`build_report.json` 逐页记录版式与占位符），python-pptx 缺失时降级为可编辑的 `deck.fodp`。

## P0 增补（增益证据 / 工具兜底 / 可复用资产）
- `result.json` 新增 `gain_evidence`：用可核对数字说明本 Skill 拦下了哪些错误、修了哪些溢出/错配、来源覆盖率是多少。
- 脚本导出不可用时，必须改用 `office-renderer` / `browser-automation` / `pdf-render-tool` 生成真实 PNG/PDF/逐页预览并落盘，禁止直接写 `unavailable` 收工。
- 新增 `assets/`：色板与图元库（绘图题）或主题与版式映射（PPT 题），脚本在 IR 未指定样式时自动读取，跨题可整套复用。
- **输出契约对齐**：`result.json` 根字段按平台 `output_contract` 输出（`case_id, status, editable_source, export_artifact, content_map, compliance_checks, exceptions`），并附 `gain_evidence`、`change_log`；导出后必须做像素自检并记录。
