# 提交说明：学术汇报内容组织（08-academic-talk-organization）

## 好任务

"把材料讲成一场汇报"和"把材料排成幻灯片"是两件事。现有 Agent 在这一环的典型失败是：目标写成"介绍我的研究"这类无法判断成败的话；听众画像缺失导致背景铺垫比例全凭感觉；页数与时长不匹配（12 分钟排 20 页，或者 3 页讲 15 分钟）；叙事按论文目录顺序而非讲述顺序；每页堆两个结论且措辞强度远超证据（没有样本量却写"显著提升"）；问答环节完全没有准备，被追问样本量或机制时只能现场编。

本作品针对的正是"目标—听众—时长—叙事—主张与证据强度—问答准备"这条组织链路。

## 好作品

- **核心方法**：把汇报组织显式化为 `talk_plan` + 页级 `evidence_strength` + `qa` 三张表，并用脚本做可核验检查：
  - **时长自洽**：按备注字数估算讲述时长，超过设定 1.15 倍或低于 0.6 倍即告警——这一条直接对应"讲不完"与"讲太薄"两类失败；
  - **听众必填**：未声明 `meta.audience` 直接判 error，防止背景比例靠猜；
  - **问答可回答**：`qa` 必须存在，每条要有 `question` 且给 `answer_points` 或 `backup_slide`；`backup_slide` 必须是真实存在的页 id，指向不存在的备用页判 error；
  - **主张与证据匹配**：未标 `evidence_strength` 告警，配合规则表约束措辞（无样本量不得用"显著/证实"）；
  - **主线完整**：缺问题/方法/结果/结论角色告警；
  - **通用项**：每页唯一主张、来源可回溯、图表引用可解析、数值未改写、备注不复述页面。
- **组织规则成文**：`references/talk-organization-rules.md` 给出目标写法、听众画像四要素、页数预算公式（每页 1–1.5 分钟 + 预留问答）、按场合调整叙事顺序、证据强度与措辞对照表、四类追问（机制/数据/对照/局限）的准备方式。
- **构建与导出**：python-pptx 可用时生成含备注的 `presentation.pptx`；不可用时降级 `presentation.md` + `presentation.html` 并如实标记，`status` 只能为 `partial`。导出用 soffice，缺失时如实记录可复现命令。

## 好效果

- 自测（示意论文 `examples/minimal_talk_ir.json`）：`deckkit.py all --profile talk` 通过，`errors=0`、`warnings=0`，`counts.qa=4`，估算讲述时长 8.03 分钟落在 12 分钟预算的合理区间内。
- 制作过程中校验器真实拦下两类问题并已修复：① 问答索引页要点中出现未在原文出现的数字（数字-原文一致性检查）；② 备注总字数不足导致估算时长低于设定 0.6 倍（时长自洽检查）——说明检查确实在起作用，而不是空跑。
- 相对基础 Agent 的预期增益点（正式对照由平台在固定案例上执行，本文档不编造分数）：
  - "讲不完/讲太薄""背景比例靠猜""结论强度超过证据""被追问只能编"四类高频失败被前置拦截；
  - 目标、听众、时长、页数、叙事顺序、证据强度、问答准备逐项可审查；
  - 环境缺 python-pptx / soffice 时不伪造产物，给出降级交付与可复现命令。
- 未覆盖：讲述时长按 130 字/分钟估算，真实语速因人而异；听众画像依赖 `task.md` 给出的信息，材料不足时按保守假设处理并写入 `uncertainty`。

## v2 增补（导出兜底与源保留式编辑）
- 导出链扩展为 cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器，PNG 与 PDF 同时产出；PPT 侧为 soffice 转 PDF + pdftoppm/PyMuPDF 逐页 PNG 预览。
- 新增 `edit` 子命令：在既有 SVG / pptx 上做局部改写，未触及的图层、版式、母版与格式逐字节保留，并输出 before/after 的 `edit_report.json`。
- PPT 构建改为真正按模板版式与占位符写入（`build_report.json` 逐页记录版式与占位符），python-pptx 缺失时降级为可编辑的 `presentation.fodp`。

## P0 增补（增益证据 / 工具兜底 / 可复用资产）
- `result.json` 新增 `gain_evidence`：用可核对数字说明本 Skill 拦下了哪些错误、修了哪些溢出/错配、来源覆盖率是多少。
- 脚本导出不可用时，必须改用 `office-renderer` / `browser-automation` / `pdf-render-tool` 生成真实 PNG/PDF/逐页预览并落盘，禁止直接写 `unavailable` 收工。
- 新增 `assets/`：色板与图元库（绘图题）或主题与版式映射（PPT 题），脚本在 IR 未指定样式时自动读取，跨题可整套复用。
- **输出契约对齐**：`result.json` 根字段按平台 `output_contract` 输出（`case_id, status, editable_source, export_artifact, content_map, compliance_checks, exceptions`），并附 `gain_evidence`、`change_log`；导出后必须做像素自检并记录。
