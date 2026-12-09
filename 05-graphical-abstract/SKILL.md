---
name: graphical-abstract
description: 从研究描述、实验记录或论文材料生成可编辑的 Graphical Abstract（图形摘要）。强制覆盖“研究问题→方法路线→核心结果→结论”四要素并校验阅读顺序，检查要点与关键数值的来源可追溯、数值与单位是否与原文一致、哪些内容只能进图注、版面密度与文字溢出，输出分层可编辑 SVG 与导出件。适用于需要单页讲清主线且每个箭头、每个数值都能回到材料的场景。
---

# Graphical Abstract（图形摘要）Skill

## 1. 用途与适用条件

**用途**：在单页之内把研究问题、方法路线、核心结果和结论压缩成一套自洽的视觉语言，并保证图上每个实体、关系、数值都能追到来源材料。

**适用**：论文图形摘要、基金申请摘要图、成果汇报单页图的**生成**与**编辑**（改要点、改数值、改版式、换编码通道）。

**不适用**：论文正文写作；统计分析与实验方案设计；多页 PPT 的组织。越界需求只做图形摘要部分，并在 `limits` 说明。

**判断做对的三件事**（题面原话）：每个实体、关系与数值可追到来源；同样输入能稳定复现结构一致的图稿；交付的是可继续编辑的源文件而不是位图。

## 2. 运行环境与输入

- 输入 `/input/case.json` 与同目录 `task.md`，**读实际文件**。
- 工作目录 `/app/work`，交付目录 `/app/output`。
- 自带 `scripts/gakit.py`（仅标准库）：`validate / render / export / check / all`。
- 环境工具以 `environment/resources.yaml` 为准。
- 预算约 64 次模型请求 / 900 秒 / 单次 16384 token：先落盘再优化。
- 运行时还须读取：`/input/artifacts/figure-workorder.json`（若存在）、材料与数据文件。**workorder 中的尺寸、dpi、格式、必含元素与编辑要求优先级高于本 Skill 默认值**；workorder 与材料冲突时按 workorder 执行并在 `exceptions` 说明。

## 3. 输出契约

`/app/output/result.json` 必须含 `case_id` 与 `case.json` 中 `output_contract` 的全部字段。缺省字段集：

```json
{
  "case_id": "<来自 case.json>",
  "status": "complete | partial | failed",
  "editable_source": {"path": "graphical_abstract.svg", "format": "SVG", "editable_text": true,
                      "layers": ["background", "groups", "relations", "entities", "legend", "annotations"]},
  "export_artifact": [
    {"path": "graphical_abstract.png", "format": "PNG", "dpi": 600, "size_px": [4252, 2835], "size_mm": [180, 120]},
    {"path": "graphical_abstract.pdf", "format": "PDF", "vector": true, "fonts_embedded": true}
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
- 可编辑源：`graphical_abstract.svg`（分层、文字保持 `<text>`、语义 id）+ `graphical_abstract_ir.json`（可复跑）。
- 导出件：`graphical_abstract.png`（按 workorder 的 dpi/尺寸）+ `graphical_abstract.pdf`（矢量）；缺一即 `compliance_checks.export = partial`。
- 源保留式编辑：案例要求编辑时必须用 `edit` 子命令并产出 `edit_report.json`（改前/改后），不得整图重画。
- 四份检查报告 + `result.json` 全部落在 `/app/output`。

### 3.2 像素自检（必做）
导出后必须**实际查看**渲染结果（用 `pdf-render-tool` / `office-renderer` / `browser-automation` 生成 PNG 后读图）：确认无缺字或字体回退、无空白与裁切、无元素重叠、无文字溢出、图例与图面一致。发现问题 → 改 IR/版式 → 重渲染 → 复看；把发现与修复写进 `compliance_checks.pixel_inspection` 与 `change_log`。**不得**只看报告不看图。


同时交付：`graphical_abstract.svg`、`ga_ir.json`、`graphical_abstract.png`/`pdf`、`validation_report.json`、`layout_report.json`、`export_report.json`、`check_report.json`。

## 4. 工作流程

### 步骤 1：读材料，做"面板—要点"映射
1. 读 `task.md`：确认目标场景（期刊/基金/汇报）、画布尺寸、是否需要数值编码。
2. 从材料中识别四要素：**研究问题**（为什么做）、**方法路线**（怎么做）、**核心结果**（得到了什么）、**结论**（意味着什么）。
3. 每个面板只承载**一个主张**（`headline`），支撑要点 ≤ 4 条；超出的细节移入 `caption_only`（只能进图注，不上图）。
4. 记录每个要点、每个实体、每个数值的出处（`file + locator + quote`）。

### 步骤 2：写 IR 并校验
```bash
python scripts/gakit.py validate --ir /app/work/ga_ir.json --outdir /app/output
```
校验会拦下这些高频错误：
- 四要素缺面板（问题/方法/结果/结论必须齐全）；
- `reading_order` 不是全部面板的一个排列，或未按"问题→方法→结果→结论"排列（防止读者迷路）；
- 要点/实体/数值缺来源定位；
- 关键数值缺单位，或**数值未在原文 quote 中出现**（换算值必须标 `derived=true` 并说明换算方式）；
- 被标记为 `caption_only` 的内容被误放上图；
- 标题/要点字数、每面板要点数、每面板实体数超过版面密度阈值（warning）；
- 图例通道与实际使用的编码通道不一致（warning）。

`errors` 必须清零；`warnings` 逐条处理（压缩措辞、移入图注、或写进 `uncertainty`）。

### 步骤 3：渲染
```bash
python scripts/gakit.py render --ir /app/work/ga_ir.json --outdir /app/output
```
- 面板按 `reading_order` 排布，面板之间画阅读顺序箭头；文字自动按面板宽度折行。
- 图层固定为 `background / panels / reading-order / key-numbers / legend`；面板 id `panel-<id>` 且带 `data-role`，关键数值 `kn-<值>`。
- `layout_report.json` 的 `overflow` 记录文字高度超出面板的区域：处理方式是**减少要点或缩短措辞**、把细节移进 `caption_only`、或加大画布；不要压字号。

### 步骤 4：导出与检查
```bash
python scripts/gakit.py export --ir /app/work/ga_ir.json --outdir /app/output --dpi 600
python scripts/gakit.py check  --ir /app/work/ga_ir.json --outdir /app/output
```
导出同时产出 **PNG 与 PDF**：按 cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器（Chrome/Chromium/Edge）逐级尝试；PNG 按 `--dpi` 缩放，无头浏览器按 SVG 实际尺寸截图，PDF 用矢量方式导出。全部不可用时 `export_report.json` 写 `unavailable`（只出一种写 `partial`），此时**不要伪造 PNG/PDF**，在 `result.json` 里如实说明并给出可复现的导出命令。

### 步骤 5：编辑任务
保留旧版本，每次修改写 `change_log`（改了什么、依据哪段材料、是否影响阅读顺序或数值）。

### 步骤 6：结果与自查
按第 3 节写 `result.json`，逐条走 `references/self-check.md`。

## 5. 硬性规则

1. **四要素必须齐全且顺序正确**：问题→方法→结果→结论。
2. **一页一个主张**：每个面板一个 `headline`，要点 ≤ 4 条。
3. **数值不改写**：数值与单位必须与原文一致；换算值必须标明 `derived` 与换算方式。
4. **上图与图注分离**：细节进 `caption_only`，不进图。
5. **编码可核对**：颜色/长度/面积/线宽编码了什么数据，必须在图例里写清。
6. **可编辑优先**：分层 SVG、文字可编辑、id 语义化。
7. **诚实状态**：材料缺关键数值、实体歧义、字体缺失、导出失败分别说明。

## 6. 异常处理

| 情况 | 处理 |
| --- | --- |
| 材料缺关键数值 | 不上图；写进 `uncertainty`，或用定性表述并注明"材料未给数值" |
| 实体歧义 | 用材料中的规范名，歧义写进 `uncertainty` |
| 文字溢出 | 缩短措辞、移入 `caption_only`、加大画布；不压字号 |
| 字体缺失 | 换可用字体或通用 sans-serif，如实记录 |
| 画布超限 | 改 `style.width_mm/height_mm` 或减少面板内实体数后重渲染 |
| 导出失败 | 记录失败转换器与 stderr，交付 SVG + 可复现命令 |

## 7. 最小调用示例（示例，非正式案例结果）

```bash
python scripts/gakit.py all --ir examples/minimal_ga_ir.json --outdir /tmp/example_out --dpi 600
```
示意输出（**示例**）：`validation_report.json` 中 `errors: []`；`graphical_abstract.svg` 含 4 个 `panel-*`、2 个 `kn-*`；`layout_report.json` 中 `overflow: []`。字段示例见 `examples/expected_result_example.json`。

## 8. 限制与维护

- 面板数 > 4 时自动改为 2 列网格；超过 6 个面板建议拆成两张图。
- 版面密度阈值可在 `style.limits` 中按目标期刊调整（默认标题 40 字、要点 60 字、每面板 4 条要点）。
- 改动脚本后必须重跑示例自测，确认 `errors=0`、`overflow` 为空且 SVG 仍含 `<text>`。

## 9. 导出兜底与源保留式编辑（v2 增补）

### 9.1 导出兜底
`export` 现在同时产出 PNG 与 PDF，转换器链为：cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器（Chrome/Chromium/Edge，含常见安装路径探测）。
- `export_report.json` 会分别记录 `png_converter` / `pdf_converter` 与每一次尝试的失败原因，`status` 取 `ok | partial | unavailable`。
- `check_report.json` 新增 `pdf.exists` / `pdf.is_pdf`，与 `png` 一并核对。
- 即使环境没有任何 SVG 转换器，`graphical_abstract.svg` 仍是可编辑交付件；缺的只是预览，必须如实写进 `uncertainty`。

### 9.2 源保留式编辑（`edit` 子命令）
当任务是"在已有 SVG 上改"而不是重新生成时，用 `edit` 做局部改写，**未触及的图层、样式与坐标逐字节保留**：

```bash
python scripts/gakit.py edit --svg /app/work/graphical_abstract_v1.svg --ops /app/work/ops.json \
       --out /app/output/graphical_abstract.svg --outdir /app/output
```

`ops.json` 支持的 op：

| op | 必填字段 | 作用 |
| --- | --- | --- |
| `set_text` | `id`、`text`（可选 `text_index`） | 只改写该元素内第 n 个 `<text>` 的文字，矩形/连线等图形保持不变 |
| `set_attr` | `id`、`attr`、`value` | 增改元素属性（如 `fill`、`stroke-width`、`data-role`） |
| `delete` | `id` | 删除整个元素（分组 / 关系线 / 图例项） |
| `replace_text` | `find`、`text` | 全局文本替换（统一改名、术语校正） |
| `append` | `xml`（可选 `parent_id`） | 追加一段 SVG 片段（新增注释、补充图元） |

- 每次编辑**另存新文件**（`graphical_abstract_v1.svg` → `graphical_abstract.svg`），`edit_report.json` 记录每条 op 的 before/after 与未命中原因，便于回退与复核。
- 编辑后必须重跑 `export` + `check`，确认 PNG/PDF 与 `editable_text` 仍正常。
- 元素没有 `id` 时，先在源 SVG 里补 `id` 再编辑，不要靠坐标猜位置。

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
1. `office-renderer`：把 `graphical_abstract.svg` 渲染为 PNG 与 PDF；
2. `browser-automation`：打开 SVG/HTML 截图作为 PNG 预览；
3. `pdf-render-tool`：若已有 PDF，渲染为 PNG 预览。

产物必须**真实落盘**到 `/app/output`，并把实际路径写进 `result.json` 的 `export_artifact`；只有这些工具也失败时，才如实写 `unavailable`，并记录尝试过的工具与报错。

### 10.3 可复用资产
- `assets/palette.json`：色盲安全分类色板 + 语义色 + 线宽/字号/字体/画布预设。IR 未显式给 `style.palette` / `line_width_pt` / `font_size_pt` / `font_family` / `width_mm` / `height_mm` 时，脚本自动读取该资产作为默认值。
- `assets/glyph-library.md`：图元、箭头端点、线型与显著性标记语义库；改图或扩图时查用，保证同类图元全册一致。
- 复用方式：换任务只改 IR 与 `assets/` 预设，不改脚本；跨题可直接整套拷贝 `assets/`。

