# 提交说明：学术 PPT 模板与格式适配（09-ppt-template-fit）

## 好任务

给定母版/版式模板时，"把内容套进模板"看起来只是复制粘贴，实际失败点非常集中：内容写进了错误的占位符或直接在占位符外新建文本框；为了塞下内容把字号缩小到投影看不清；覆盖了母版的标题样式、主题字体与页脚，导致全册视觉被破坏；图片为了填满版面被拉伸变形；页码跳号或封面与正片规则不一致；字体在导出时静默替换，换台电脑打开版式直接崩。

本作品针对的正是"模板套用 + 批量一致 + 导出渲染一致"这条链路。

## 好作品

- **核心方法**：把"版式与占位符"从隐含的排版动作变成可校验的声明，再用脚本做一致性检查。
  - **版式必须来自模板**：每页 `layout` 必须在 `meta.template.layouts` 中，自定义版式冒充模板版式直接判 error；
  - **占位符声明**：每页写 `placeholders`（哪个占位符放什么），未声明告警——没有声明就无法核对内容是否写入正确位置；
  - **母版保护**：`master_inherited: false` 逐页告警并要求写明原因与补救方式；
  - **样式四要素**：西文字体、中文字体、标题字号、正文字号缺失即告警，保证批量一致性可核对；
  - **图表等比**：`aspect_locked: false` 告警，直接对应拉伸变形风险；
  - **页脚与页码**：页脚不统一告警；页码改为"连续性校验 + 部分页未编号需在 `style.page_number_rule` 说明"，避免误报也避免跳号；
  - **通用项**：每页唯一主张、来源可回溯、图表引用可解析、数值未改写、备注不复述页面、讲述时长与设定匹配。
- **规则成文**：`references/template-fit-rules.md` 给出"先读模板再写内容"的记录表、内容→版式映射表、占位符声明写法、样式一致性清单、图表等比与导出渲染一致性核对项，以及常见错误对照表（覆盖母版/缩字号/拉伸图片/跳页码/静默换字体）。
- **构建与导出**：python-pptx 可用时按模板生成含备注的 `presentation.pptx`；不可用时降级 `presentation.md` + `presentation.html` 并如实标记，`status` 只能为 `partial`。导出用 soffice，缺失时如实记录可复现命令。

## 好效果

- 自测（示意模板结构 `examples/minimal_template_ir.json`）：`deckkit.py all --profile template` 通过，`errors=0`、`warnings=0`，7 页全部映射到模板版式，页码 2–7 连续，估算讲述时长 6.28 分钟落在 10 分钟预算区间内。
- 制作过程中校验器真实拦下并已修复四类问题：① 模板未声明 `path`/`provided_by_case`；② 页码集合判定过粗导致"封面免页码"被误报——因此把校验改成连续性检查 + 规则声明；③ 备注总字数不足导致估算时长低于设定 0.6 倍；④ 图片未锁定宽高比的告警路径已生效。这说明检查在起作用而不是空跑。
- 相对基础 Agent 的预期增益点（正式对照由平台在固定案例上执行，本文档不编造分数）：
  - "写错占位符""缩字号塞内容""覆盖母版""图片拉伸""页码跳号""字体静默替换"六类高频失败被前置拦截或可复盘；
  - 每页的版式、占位符、继承关系、页脚页码都能逐条核对；
  - 环境缺 python-pptx / soffice 时不伪造产物，给出降级交付与可复现命令。
- 未覆盖：脚本只做结构与一致性校验，配色搭配与留白节奏等视觉质量需渲染预览人工确认；多母版、自定义动画、SmartArt 不在校验范围内，需在 `uncertainty` 说明。

## v2 增补（导出兜底与源保留式编辑）
- 导出链扩展为 cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器，PNG 与 PDF 同时产出；PPT 侧为 soffice 转 PDF + pdftoppm/PyMuPDF 逐页 PNG 预览。
- 新增 `edit` 子命令：在既有 SVG / pptx 上做局部改写，未触及的图层、版式、母版与格式逐字节保留，并输出 before/after 的 `edit_report.json`。
- PPT 构建改为真正按模板版式与占位符写入（`build_report.json` 逐页记录版式与占位符），python-pptx 缺失时降级为可编辑的 `presentation.fodp`。

## P0 增补（增益证据 / 工具兜底 / 可复用资产）
- `result.json` 新增 `gain_evidence`：用可核对数字说明本 Skill 拦下了哪些错误、修了哪些溢出/错配、来源覆盖率是多少。
- 脚本导出不可用时，必须改用 `office-renderer` / `browser-automation` / `pdf-render-tool` 生成真实 PNG/PDF/逐页预览并落盘，禁止直接写 `unavailable` 收工。
- 新增 `assets/`：色板与图元库（绘图题）或主题与版式映射（PPT 题），脚本在 IR 未指定样式时自动读取，跨题可整套复用。
- **输出契约对齐**：`result.json` 根字段按平台 `output_contract` 输出（`case_id, status, editable_source, export_artifact, content_map, compliance_checks, exceptions`），并附 `gain_evidence`、`change_log`；导出后必须做像素自检并记录。
