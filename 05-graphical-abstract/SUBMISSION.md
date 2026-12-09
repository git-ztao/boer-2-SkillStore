# 提交说明：Graphical Abstract（图形摘要）（05-graphical-abstract）

## 好任务

图形摘要是论文、基金申请与成果汇报里最容易被快速浏览、也最容易被误读的一页。现有 Agent 的失败不是"画不出来"，而是画出来的东西进不了真实科研流程：实体张冠李戴、通路方向与因果相反、图例颜色与数据编码不对应、同一份材料两次运行得到两套版式、只留下 PNG 截图说不清某个箭头和某个数值从何而来。

本作品把"单页讲清主线 + 每个元素可回溯 + 版式可复现"做成强制检查。

## 好作品

- **核心方法**：以 `ga_ir.json` 表达"面板（角色/主张/要点/实体/编码）+ 阅读顺序 + 关键数值 + 只能进图注的内容 + 图例 + 结论"，再用脚本校验：
  1. **四要素齐全且顺序正确**：问题→方法→结果→结论必须覆盖，`reading_order` 必须是全部面板的排列且按此顺序；
  2. **数值不改写**：关键数值必须带单位，且数值必须在原文 `quote` 中出现；换算值必须标 `derived` 并说明换算方式；
  3. **上图/图注分离**：写入 `caption_only` 的内容不得上图；
  4. **版面密度**：标题/要点字数、每面板要点数与实体数、关键数值个数均有阈值，超出给 warning；
  5. **编码可核对**：使用的编码通道必须在图例中声明，且不得声明未使用的通道；
  6. **来源可追溯**：每个面板、要点、实体、数值都必须有 `source.locator`。
- **渲染**：面板按阅读顺序排布并画顺序箭头，文字按面板宽度自动折行，溢出记录在 `layout_report.json`（处理方式是缩短措辞或移入图注，而不是压字号）。
- **可编辑性**：分层 SVG（图层 `background/panels/reading-order/key-numbers/legend`，面板 `panel-<id>` 带 `data-role`，关键数值 `kn-<值>`），文字保持 `<text>`。
- **输入输出**：输入 `case.json`/`task.md` 与材料；输出 `result.json`（含 `case_id` 与 `output_contract` 全部字段）、`graphical_abstract.svg`、`ga_ir.json`、导出件与四份检查报告。

## 好效果

- 自测（示意材料 `examples/minimal_ga_ir.json`）：`gakit.py all` 通过，`errors=0`、`warnings=0`、`overflow=0`、SVG 文字可编辑。首次自测时渲染器报出 6 处文字溢出，说明版面检查是真实起作用的；改为自动折行并按面板高度核算后归零。
- 相对基础 Agent 的预期增益点（正式对照由平台在固定案例上执行，本文档不编造分数）：
  - 缺"结论"或阅读顺序错乱在出图前被拦下；
  - 数值与单位与原文不一致、换算未标注会被判 error；
  - 图注内容误上图被拦下；
  - 同一份 IR 可复跑出结构一致的图稿，便于返修与版本比对。
- 未覆盖：面板数 > 6 时建议拆图；PNG/PDF 导出依赖环境转换器。

## v2 增补（导出兜底与源保留式编辑）
- 导出链扩展为 cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器，PNG 与 PDF 同时产出；PPT 侧为 soffice 转 PDF + pdftoppm/PyMuPDF 逐页 PNG 预览。
- 新增 `edit` 子命令：在既有 SVG / pptx 上做局部改写，未触及的图层、版式、母版与格式逐字节保留，并输出 before/after 的 `edit_report.json`。
- PPT 构建改为真正按模板版式与占位符写入（`build_report.json` 逐页记录版式与占位符），python-pptx 缺失时降级为可编辑的 `deck.fodp`。

## P0 增补（增益证据 / 工具兜底 / 可复用资产）
- `result.json` 新增 `gain_evidence`：用可核对数字说明本 Skill 拦下了哪些错误、修了哪些溢出/错配、来源覆盖率是多少。
- 脚本导出不可用时，必须改用 `office-renderer` / `browser-automation` / `pdf-render-tool` 生成真实 PNG/PDF/逐页预览并落盘，禁止直接写 `unavailable` 收工。
- 新增 `assets/`：色板与图元库（绘图题）或主题与版式映射（PPT 题），脚本在 IR 未指定样式时自动读取，跨题可整套复用。
- **输出契约对齐**：`result.json` 根字段按平台 `output_contract` 输出（`case_id, status, editable_source, export_artifact, content_map, compliance_checks, exceptions`），并附 `gain_evidence`、`change_log`；导出后必须做像素自检并记录。
