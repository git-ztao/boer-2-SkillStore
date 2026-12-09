# 提交说明：科研数据图表生成与编辑（02-scientific-data-chart）

## 好任务

数据图表的失败形态不是"画不出来"，而是"画得像但不准"：数值与源数据对不上、图例与系列错配、轴单位或量级写错、中文标注乱码、导出后文字被转曲改不了。更麻烦的是这类错误不可见——图很漂亮，却没人能说清每根柱子的数字来自哪一列哪一行。

本作品把"每根柱子都能回到源数据的某一格"做成强制检查，而不是靠人眼复核。

## 好作品

- **核心方法**：以 `chart_ir.json` 描述"系列 → 数据列 + 行映射 + 误差线 + 显著性 + 样式"，用脚本做三件基础 Agent 很难稳定做到的事：
  1. **数值 round-trip 校验**：IR 中声明的每个绘制值都与源数据对应单元格比对，不一致直接判 error；
  2. **图元↔数据双向台账**（`glyph_ledger.json`）：每个图元记录 series / 行号 / 列名 / 源值 / 绘制值 / 是否一致，支持从图回溯到数据、从数据定位到图元；
  3. **标注一致性校验**：图例数与系列数、轴标签与单位、误差线含义、显著性引用对象、样本量，逐项检查。
- **关键流程**：`validate → ledger → render → check`。渲染优先 matplotlib（SVG/PDF/PNG），缺失时退回内置 SVG 渲染器并在 `render_report.json` 写明 `renderer` 与原因，不伪装。
- **输入输出**：输入 `case.json`/`task.md` 与源数据；输出 `result.json`（含 `case_id` 与 `output_contract` 全部字段）、`chart_ir.json`、`chart.svg`/PDF/PNG、`glyph_ledger.json` 与三份检查报告。
- **适用条件**：bar/line/scatter/box/heatmap 的生成与编辑；不负责统计方法选择与显著性计算本身。

## 好效果

- 自测：`examples/minimal_chart_ir.json` + `source_data_example.csv`（示意数据）跑 `chartkit.py all`，`errors=0`、`checked_cells=6`、`glyph mismatch=0`；在首次自测中校验器正确拦下了因行映射缺失导致的 3 处数值不一致，说明 round-trip 检查是真实起作用的。
- 相对基础 Agent 的预期增益点（正式对照由平台在固定案例上执行，本文档不编造分数）：
  - 数值错误在出图前被拦下，而不是画完才发现；
  - 图例/系列、误差线含义、样本量、显著性引用都有强制检查；
  - 改数据后重跑即可同步更新图与台账，避免"图改了台账没改"；
  - 渲染器、字体、导出失败均有如实记录字段。
- 未覆盖：内置 SVG 渲染器不支持 box/heatmap（需 matplotlib）；多面板组合图需要按面板分别生成后拼接。

## v2 增补（导出兜底与源保留式编辑）
- 渲染结束后自动用 cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器补齐缺失的 `chart.png` / `chart.pdf`，并在 `render_report.json` 的 `export` 字段记录实际转换器。
- 新增 `edit` 子命令：在既有 `chart.svg` 上做局部改写（`set_text` / `set_attr` / `delete` / `replace_text` / `append`），未触及的图元与样式逐字节保留，并输出 before/after 的 `edit_report.json`；数值改动必须回到 IR 重跑 `validate` + `ledger`。

## P0 增补（增益证据 / 工具兜底 / 可复用资产）
- `result.json` 新增 `gain_evidence`：用可核对数字说明本 Skill 拦下了哪些错误、修了哪些溢出/错配、来源覆盖率是多少。
- 脚本导出不可用时，必须改用 `office-renderer` / `browser-automation` / `pdf-render-tool` 生成真实 PNG/PDF/逐页预览并落盘，禁止直接写 `unavailable` 收工。
- 新增 `assets/`：色板与图元库（绘图题）或主题与版式映射（PPT 题），脚本在 IR 未指定样式时自动读取，跨题可整套复用。
- **输出契约对齐**：`result.json` 根字段按平台 `output_contract` 输出（`case_id, status, editable_source, export_artifact, content_map, compliance_checks, exceptions`），并附 `gain_evidence`、`change_log`；导出后必须做像素自检并记录。
