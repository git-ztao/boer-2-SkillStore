---
name: scientific-data-chart
description: 从源数据表生成或编辑科研数据图表（柱状/折线/散点/箱线/热图）。建立“图元↔源数据行列”的双向映射台账，校验数值、轴标签单位、图例与系列、误差线含义、显著性与样本量，输出可编辑矢量源文件与合规导出件。适用于需要让每根柱子、每个点都能回溯到数据表某一格的可投稿图表场景。
---

# 科研数据图表生成与编辑 Skill

## 1. 用途与适用条件

**用途**：把源数据（CSV/Excel/统计结果/实验记录）变成一张数值准确、标注完整、可继续编辑、可投稿的图，并保留图与源数据的对应关系。

**适用**：柱状图、折线图、散点图、箱线图、热图及多面板组合图的**生成**与**编辑**（改样式、改标注、换图型、改数据后重绘）。

**不适用**：统计方法本身的选择与显著性计算是否成立（由数据分析方向负责）；实验方案设计；论文写作与版式美化。遇到需要重算统计量的需求，只做"按给定统计结果出图"，并在 `limits` 里说明未做统计推断。

**判断做对的三件事**（题面原话）：图上每个图元能回到源数据字段；标注与图例与数据一致；交付物可编辑、可复核、可直接投稿。

## 2. 运行环境与输入

- 输入：`/input/case.json` 与同目录 `task.md`，**读实际文件**，不要按文件名或标签臆测内容。
- 工作目录 `/app/work`，交付目录 `/app/output`。
- 自带 `scripts/chartkit.py`（仅标准库）。有 matplotlib 时用于出版级输出；没有时自动退回内置 SVG 渲染器，并在 `render_report.json` 里如实记录。
- 环境工具以 `environment/resources.yaml` 为准（先读再假设）。
- 预算约 64 次模型请求 / 900 秒 / 单次 16384 token：先落盘，再优化。
- 运行时还须读取：`/input/artifacts/figure-workorder.json`（若存在）、材料与数据文件。**workorder 中的尺寸、dpi、格式、必含元素与编辑要求优先级高于本 Skill 默认值**；workorder 与材料冲突时按 workorder 执行并在 `exceptions` 说明。

## 3. 输出契约

`/app/output/result.json` 必须含 `case_id` 与 `case.json` 中 `output_contract` 的全部字段。缺省字段集：

```json
{
  "case_id": "<来自 case.json>",
  "status": "complete | partial | failed",
  "editable_source": {"path": "chart.svg", "format": "SVG", "editable_text": true,
                      "layers": ["background", "groups", "relations", "entities", "legend", "annotations"]},
  "export_artifact": [
    {"path": "chart.png", "format": "PNG", "dpi": 600, "size_px": [4252, 2835], "size_mm": [180, 120]},
    {"path": "chart.pdf", "format": "PDF", "vector": true, "fonts_embedded": true}
  ],
  "content_map": {
    "entity_ledger": [{"id": "e1", "label": "...", "source": {"file": "...", "locator": "...", "quote": "..."}, "evidence": "stated"}],
    "relation_ledger": [{"id": "r1", "from": "e2", "to": "e1", "type": "inhibits", "source": {"file": "...", "locator": "..."}, "evidence_strength": "high"}],
    "legend_mapping": [{"visual": "T形端", "meaning": "抑制", "maps_to": "relation.type=inhibits"}],
    "data_mapping": [{"visual": "颜色深浅", "maps_to": "expression_level", "source": "表1"}]
  },
  "compliance_checks": {
    "validation": "pass | fail",
    "layout": "pass | warn",
    "export": "pass | partial | unavailable",
    "editable_text": true,
    "pixel_inspection": "pass | fail",
    "reports": ["validation_report.json", "layout_report.json", "export_report.json", "check_report.json"]
  },
  "exceptions": ["材料未说明 X 的方向，按 unknown 处理并用虚线+? 标注",
                 "PDF 导出不可用：已尝试 cairosvg / inkscape / soffice / office-renderer，报错 ..."],
  "gain_evidence": {"caught_errors": [], "layout_fixes": [],
                    "traceability": {"entities_with_source": "6/6", "relations_with_source": "5/5"}},
  "change_log": ["v1: 依据材料生成 6 实体 5 关系", "v2: 修正 r5 方向为 inhibits（依据第3段）"]
}
```

**字段对齐规则（必须执行）**
- `case.json` 的 `output_contract` 若列出字段，**以它为准**：逐字段原样输出，字段名不得改写、不得用近义名替代、不得缺失。
- 平台公开接口示例（`interface-example`）给出的字段集为：`case_id, status, editable_source, export_artifact, content_map, compliance_checks, exceptions`。本表与之一一对应，并额外补充 `gain_evidence`、`change_log`。
- 原先的 `exports` / `previews` / `checks` / `uncertainty` 不再作为根字段：导出件写进 `export_artifact`，检查结果写进 `compliance_checks`，不确定性与失败原因写进 `exceptions`；台账类内容收进 `content_map`。

### 3.1 必需产物与命名
- 可编辑源：`chart.svg`（分层、文字保持 `<text>`、语义 id）+ `chart_ir.json`（可复跑）。
- 导出件：`chart.png`（按 workorder 的 dpi/尺寸）+ `chart.pdf`（矢量）；缺一即 `compliance_checks.export = partial`。
- 源保留式编辑：案例要求编辑时必须用 `edit` 子命令并产出 `edit_report.json`（改前/改后），不得整图重画。
- 四份检查报告 + `result.json` 全部落在 `/app/output`。

### 3.2 像素自检（必做）
导出后必须**实际查看**渲染结果（用 `pdf-render-tool` / `office-renderer` / `browser-automation` 生成 PNG 后读图）：确认无缺字或字体回退、无空白与裁切、无元素重叠、无文字溢出、图例与图面一致。发现问题 → 改 IR/版式 → 重渲染 → 复看；把发现与修复写进 `compliance_checks.pixel_inspection` 与 `change_log`。**不得**只看报告不看图。


同时交付：`chart.svg`（可编辑矢量源）、`chart.pdf`/`chart.png`（导出件）、`chart_ir.json`（可复跑的中间表示）、`glyph_ledger.json`（图元↔数据映射）、`validation_report.json`、`render_report.json`、`check_report.json`。

## 4. 工作流程

### 步骤 1：读任务与源数据
1. 读 `task.md`：确认图型、面板、目标尺寸、期刊/模板要求、是否要求改数据。
2. 读源数据文件（CSV/Excel）。**记录文件路径、行列数、列名、单位**；Excel 用可用工具转 CSV 后再处理，不要凭印象取数。
3. 明确每个系列对应哪一列、哪些行（`rows` 或 `filter`），以及误差线列、样本量列。

### 步骤 2：写 IR（`chart_ir.json`）
字段见 `examples/minimal_chart_ir.json`。要点：
- `series[].column` 必填；`values` 必须与源数据逐格一致（不要取整、不要改写）。
- 误差线用 `error_bars.meaning` 写明 SD/SEM/CI，并给出数据列。
- 显著性标记必须写 `between`、`symbol`，并尽量给 `p` 与 `test`。
- 轴标签必须带单位（`axes.y.label` 里含单位字符串）。

### 步骤 3：校验（含数值 round-trip）
```bash
python scripts/chartkit.py validate --ir /app/work/chart_ir.json --outdir /app/output
```
- `errors` 必须清零：列不存在、图例数≠系列数、轴标签缺失、数值与源数据不一致、显著性引用了不存在的组，都会被拦下。
- `warnings` 逐条处理：缺样本量、缺单位、缺检验方法等，要么补数据，要么写进 `uncertainty`。
- **数值不一致是最严重的问题**，不要用"四舍五入"解释过去；确需展示取整值时，在 IR 里保留原始值并在 `change_log` 说明。

### 步骤 4：生成图元↔数据台账
```bash
python scripts/chartkit.py ledger --ir /app/work/chart_ir.json --outdir /app/output
```
`glyph_ledger.json` 为每个图元记录 `series / 行号 / 列名 / 源值 / 绘制值 / 是否一致`。这是"从图回溯到数据、从数据定位到图元"的依据，评审与返修都靠它。

### 步骤 5：渲染与导出
```bash
python scripts/chartkit.py render --ir /app/work/chart_ir.json --outdir /app/output --dpi 600
python scripts/chartkit.py check  --ir /app/work/chart_ir.json --outdir /app/output
```
- 渲染器优先 matplotlib（SVG/PDF/PNG 全出），缺失时退回内置 SVG 渲染器（支持 bar/line/scatter），并在 `render_report.json` 写明 `renderer` 与 `fallback_reason`。**无论走哪条渲染路径**，`render` 结束时都会用 cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器（Chrome/Chromium/Edge）补齐缺失的 `chart.png` / `chart.pdf`，并在 `render_report.json` 的 `export` 字段记录实际转换器与每次尝试；全部不可用时如实写 `unavailable`，不伪造预览图。
- 中文标注：先确认可用字体（font-discovery），把字体名写进 `style.font_family`；字体缺失导致方框时，如实记录，不要假装正常。
- 样式规范见 `references/style-and-export.md`；期刊硬性参数以 `task.md` 为准。

### 步骤 6：编辑任务（改数据/改样式/改标注）
1. 只改 IR 的对应字段，不手改导出件。
2. 改数据后**必须重跑** `validate` 与 `ledger`，确认 `mismatch=0`。
3. 每次修改记一条 `change_log`（改了什么、依据哪条要求、是否影响其他图元）。

### 步骤 7：写结果与自查
按第 3 节写 `result.json`，逐条走 `references/self-check.md`。

## 5. 硬性规则

1. **数值不改写**：图中数值必须与源数据一致；单位、量级、符号照抄。
2. **图例与系列一一对应**：多一个、少一个都算错。
3. **误差线必须写明含义**：SD/SEM/CI 不能只画不说明。
4. **显著性必须可核对**：给 `between`、`symbol`，尽量给 `p` 与检验方法。
5. **可编辑优先**：矢量源文件文字不得转曲；位图不能当源文件。
6. **诚实状态**：渲染器缺失、字体缺失、数据缺列都写进 `uncertainty` 或 `status=partial`。

## 6. 异常处理

| 情况 | 处理 |
| --- | --- |
| 数据缺列 / 空值 | 不猜；补数据源或把该图元排除并写进 `uncertainty` |
| 量级异常（相差数个数量级） | 考虑对数轴或拆面板；必须显式声明 `scale`，不能默默压缩 |
| 标签过长遮挡 | 旋转刻度、缩写并在图注展开、或加大画布；不压字号到不可读 |
| 中文乱码 / 字体缺失 | 查可用字体后重渲染；找不到就如实记录 |
| 导出失败 | 记录失败原因与可复现命令；交付 SVG + 说明 |
| 源数据与图注矛盾 | 以源数据为准出图，把矛盾写进 `uncertainty` 并提示人工确认 |
| 显著性无法从材料获得 | 不画星号；写明"材料未提供检验结果" |

## 7. 最小调用示例（示例，非正式案例结果）

```bash
python scripts/chartkit.py all --ir examples/minimal_chart_ir.json --outdir /tmp/example_out --dpi 600
```
示意输出（**示例**）：`validation_report.json` 中 `errors: []`、`checked_cells: 6`；`glyph_ledger.json` 中 `mismatch: 0`；`render_report.json` 记录实际渲染器；产物含 `chart.svg`（及 PDF/PNG，视环境而定）。字段示例见 `examples/expected_result_example.json`。

## 8. 限制与维护

- 内置 SVG 渲染器只支持 bar/line/scatter；box/heatmap 需要 matplotlib。
- 单图系列数 > 6 或类别数 > 20 时建议拆面板，避免图例与标签不可读。
- 改动 `chartkit.py` 后必须用 `examples/minimal_chart_ir.json` 重跑自测，确认 `errors=0` 且 `mismatch=0`。

## 9. 导出兜底与源保留式编辑（v2 增补）

### 9.1 导出兜底
`render` 结束后自动补齐 PNG/PDF：cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器（含常见安装路径探测）。`render_report.json` 的 `export` 字段记录 `png_converter` / `pdf_converter` 与每次尝试，`check_report.json` 核对 `chart.svg` / `chart.png` / `chart.pdf` 三件是否齐备。

### 9.2 源保留式编辑（`edit` 子命令）
在既有 `chart.svg` 上做局部改写，未触及的图元、样式与坐标逐字节保留：

```bash
python scripts/chartkit.py edit --svg /app/work/chart_v1.svg --ops /app/work/ops.json \
       --out /app/output/chart.svg --outdir /app/output
```

| op | 必填字段 | 作用 |
| --- | --- | --- |
| `set_text` | `id`、`text`（可选 `text_index`） | 只改写元素内第 n 个 `<text>`，图形保持不变 |
| `set_attr` | `id`、`attr`、`value` | 增改属性（`fill`、`stroke-width` 等） |
| `delete` | `id` | 删除元素 |
| `replace_text` | `find`、`text` | 全局文本替换 |
| `append` | `xml`（可选 `parent_id`） | 追加 SVG 片段 |

- 每次编辑另存新文件，`edit_report.json` 记录每条 op 的 before/after 与未命中原因。
- 编辑只允许改**标注/样式**，不得改数值：改数据必须回到 IR 并重跑 `validate` + `ledger`（`mismatch` 必须为 0）。

## 10. 增益证据、环境工具兜底与可复用资产（P0）

### 10.1 必须写 `gain_evidence`
`result.json` 必须包含 `gain_evidence`，用**可核对的数字**说明本 Skill 相比"直接让基础 Agent 画"多做了什么：

```json
"gain_evidence": {
  "caught_errors": [{"what": "要点数值 62% 未在原文 quote 中出现", "how": "validate 报错", "fixed_to": "补 quote 或标 derived"}],
  "layout_fixes": [{"what": "3 处文字溢出", "how": "layout_report.overflow", "fixed_to": "调整画布/拆行"}],
  "traceability": {"entities_with_source": "6/6", "relations_with_source": "5/5"},
  "edits_preserved": "用 edit 子命令改写 2 处，其余图层逐字节保留",
  "baseline_risk": "不校验时最易出现的 3 类错误见 references/baseline-vs-skill.md"
}
```
没有可核对数字就不要编；确实没拦住问题就写 `"caught_errors": []` 并在 `uncertainty` 里说明。

### 10.2 环境工具兜底（脚本不可用时必须执行）
若 `export_report.json` 的 `status != ok`（或 `png` / `pdf` 缺一），**不要直接写 unavailable 收工**，按顺序改用环境提供的工具：
1. `office-renderer`：把 `chart.svg` 渲染为 PNG 与 PDF；
2. `browser-automation`：打开 SVG/HTML 截图作为 PNG 预览；
3. `pdf-render-tool`：若已有 PDF，渲染为 PNG 预览。

产物必须**真实落盘**到 `/app/output`，并把实际路径写进 `result.json` 的 `export_artifact`；只有这些工具也失败时，才如实写 `unavailable`，并记录尝试过的工具与报错。

### 10.3 可复用资产
- `assets/palette.json`：色盲安全分类色板 + 语义色 + 线宽/字号/字体/画布预设。IR 未显式给 `style.palette` / `line_width_pt` / `font_size_pt` / `font_family` / `width_mm` / `height_mm` 时，脚本自动读取该资产作为默认值。
- `assets/glyph-library.md`：图元、箭头端点、线型与显著性标记语义库；改图或扩图时查用，保证同类图元全册一致。
- 复用方式：换任务只改 IR 与 `assets/` 预设，不改脚本；跨题可直接整套拷贝 `assets/`。

