---
name: scientific-schematic
description: 从固定科研材料生成或编辑可编辑的科研示意图（关系图、结构图、流程图）。先把材料抽成“实体—关系—分组—图例”的结构化中间表示（IR），再用脚本做来源可追溯校验、分层 SVG 渲染与导出合规检查，交付可继续编辑的源文件与导出件。适用于需要把文字描述、清单或草图变成可投稿示意图的场景。
---

# 科研示意图生成与编辑 Skill

## 1. 用途与适用条件

**用途**：把来源材料（论文段落、方法描述、装置清单、数据表、已有草图）变成一张科学上成立、可继续编辑、可核验的示意图，并同时给出导出件与来源记录。

**适用**：关系示意图、机制链条图、结构/层级图、流程图、概念示意图的**生成**与**编辑**（改标签、改关系、加减节点、改图例）。

**不适用**（越界即扣分）：统计图表的数值计算与统计方法选择；海报封面等版式设计；艺术插画与图像美化；论文正文写作与文献综述。遇到这类需求，只做示意图部分，并在 `result.json` 的 `limits` 里说明未覆盖范围。

**判断做对的三条标准**（题面原话）：每个实体、关系、数值与单位可追溯到来源；图例、颜色映射与坐标与数据逐项一致，改数据后能重绘；交付物同时含可编辑源文件与合规导出件。

## 2. 运行环境与输入

- 入口输入：`/input/case.json` 与同目录 `task.md`。**必须读实际文件**，不得根据文件名或标签猜测内容。
- 工作目录：`/app/work`（中间产物）。交付目录：`/app/output`（最终结果与可编辑件）。
- 本 Skill 自带 `scripts/schemakit.py`（纯 Python 标准库，无第三方依赖）。
- 可用外部工具以 `environment/resources.yaml` 为准（常见：scientific-python、pdf-text-tool、pdf-render-tool、ocr-tool、latex-compiler、office-renderer、browser-automation、font-discovery）。**先读该文件确认**，不要假设某个库存在。
- 预算：约 64 次模型请求、900 秒、单次响应 16384 token。**先落盘再优化**：每完成一个阶段就把产物写进 `/app/output`，不要把全部工作压在最后一轮。
- 运行时还须读取：`/input/artifacts/figure-workorder.json`（若存在）、材料与数据文件。**workorder 中的尺寸、dpi、格式、必含元素与编辑要求优先级高于本 Skill 默认值**；workorder 与材料冲突时按 workorder 执行并在 `exceptions` 说明。

## 3. 输出契约

`/app/output/result.json` 必须包含 `case_id` 以及 `case.json` 中 `output_contract` 声明的**全部字段**（字段名以实际文件为准，缺失即视为未完成）。若 `case.json` 没有 `output_contract`，至少写出下列字段：

```json
{
  "case_id": "<来自 case.json>",
  "status": "complete | partial | failed",
  "editable_source": {"path": "figure.svg", "format": "SVG", "editable_text": true,
                      "layers": ["background", "groups", "relations", "entities", "legend", "annotations"]},
  "export_artifact": [
    {"path": "figure.png", "format": "PNG", "dpi": 600, "size_px": [4252, 2835], "size_mm": [180, 120]},
    {"path": "figure.pdf", "format": "PDF", "vector": true, "fonts_embedded": true}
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
- 可编辑源：`figure.svg`（分层、文字保持 `<text>`、语义 id）+ `figure_ir.json`（可复跑）。
- 导出件：`figure.png`（按 workorder 的 dpi/尺寸）+ `figure.pdf`（矢量）；缺一即 `compliance_checks.export = partial`。
- 源保留式编辑：案例要求编辑时必须用 `edit` 子命令并产出 `edit_report.json`（改前/改后），不得整图重画。
- 四份检查报告 + `result.json` 全部落在 `/app/output`。

### 3.2 像素自检（必做）
导出后必须**实际查看**渲染结果（用 `pdf-render-tool` / `office-renderer` / `browser-automation` 生成 PNG 后读图）：确认无缺字或字体回退、无空白与裁切、无元素重叠、无文字溢出、图例与图面一致。发现问题 → 改 IR/版式 → 重渲染 → 复看；把发现与修复写进 `compliance_checks.pixel_inspection` 与 `change_log`。**不得**只看报告不看图。


同时交付：
- `figure.svg`（分层、文字保持 `<text>`、图层与节点带语义 id）
- `figure_ir.json`（结构化中间表示，可复跑）
- 导出件 `figure.png` / `figure.pdf`（脚本不可用时改用 `office-renderer` / `browser-automation` / `pdf-render-tool`；全部失败才如实写 `unavailable`）
- `validation_report.json`、`layout_report.json`、`export_report.json`、`check_report.json`

## 4. 工作流程

### 步骤 1：读材料、建来源台账
1. 读 `task.md` 与 `case.json`，确认任务类型（生成 / 编辑）、图型、目标尺寸与导出要求。
2. 用可用工具把 PDF/图片/表格转成可读文本（pdf-text-tool / ocr-tool），逐段记录 `file + locator + quote`。
3. 抽取实体清单：名称、类别、所属分组、**原文出处**、证据等级（`stated` 原文直述 / `inferred` 推断 / `gold` 金标准）。
4. 抽取关系清单：`from → to`、关系类型、证据强度。**方向以材料为准**，材料没写方向就用 `unknown`，不要凭常识补齐。
5. 材料里没有的基因名、浓度、时间点、单位**一律不写**。发现材料自相矛盾（同一对实体既激活又抑制），不要私自选一个：写入 `uncertainty`，并在图上用 `unknown` 或拆分条件标注。

### 步骤 2：写 IR（`figure_ir.json`）
字段与示例见 `examples/minimal_ir.json`，语义词表见 `references/relation-semantics.md`。
- 关系类型只能取词表内的值；词表里没有的语义，先在 `references/` 里找最接近的映射，并在 `change_log` 里说明映射理由。
- 每个实体、每条关系都必须有 `source.locator`；`quote` 尽量给原文片段，便于复核。
- 图例项的 `maps_to` 必须与实际用到的关系类型一一对应（多余或缺失都会被校验标出）。

### 步骤 3：校验
```bash
python scripts/schemakit.py validate --ir /app/work/figure_ir.json --outdir /app/output
```
- `errors` 必须清零才能渲染。典型 error：缺来源、关系端点不存在、类型不在词表、同一对实体同时激活与抑制。
- `warnings` 要逐条处理：要么补来源、要么在 `uncertainty` 里解释，不要忽略。

### 步骤 4：渲染可编辑源文件
```bash
python scripts/schemakit.py render --ir /app/work/figure_ir.json --outdir /app/output
```
产出 `figure.svg` 与 `layout_report.json`。图层结构固定为 `background / groups / relations / entities / legend / annotations`，节点 id 为 `ent-<实体id>`，关系 id 为 `rel-<关系id>`，方便后续按 id 定位修改。
- 若 `layout_report.json` 报 `overflow`（文字超出框）或 `overlaps`（节点重叠）：优先改 `canvas` 尺寸、减少同层节点、或把长标签拆成两行（`label` 内用 `\n`），再重渲染。**不要**靠把字号压到看不清来硬塞。
- 若出现 `cycles`（反馈环）：这是合法结构，但要确认环的方向在材料里成立，并在 `change_log` 记录。

### 步骤 5：导出与合规检查
```bash
python scripts/schemakit.py export --ir /app/work/figure_ir.json --outdir /app/output --dpi 600
python scripts/schemakit.py check  --ir /app/work/figure_ir.json --outdir /app/output
```
- 导出同时产出 **PNG 与 PDF**：按 cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器（Chrome/Chromium/Edge）逐级尝试；PNG 按 `--dpi` 缩放，无头浏览器按 SVG 实际尺寸截图，PDF 用矢量方式导出。全部不可用时 `export_report.json` 写 `unavailable`（只出一种写 `partial`），此时**不要伪造 PNG/PDF**，在 `result.json` 里如实说明并给出可复现的导出命令。
- `check_report.json` 里 `svg.editable_text` 必须为 true（文字没有被转成路径）；PNG 尺寸要与 `canvas` 和 dpi 对得上。
- 期刊/模板要求见 `references/export-presets.md`（线宽、字号、色彩空间、字体嵌入）。

### 步骤 6：编辑任务（当任务是"修改已有图"）
1. 先把现有源文件（SVG/draw.io/草图）解析回 IR，或在其基础上做最小增量修改。
2. 每次修改写一条 `change_log`：改了什么、依据哪段材料、为什么。
3. 保留修改前的版本（`figure_v1.svg`），便于回退与逐版比对。

### 步骤 7：写结果与自查
按第 3 节写 `result.json`，然后逐条走 `references/self-check.md`。材料缺失、无法判断、运行失败要**分别**说明，不能混成一句"部分完成"。

## 5. 硬性规则

1. **不编造**：图中出现的每个实体、关系、数值、单位都必须能在来源材料里定位；定位不到就不上图。
2. **方向不猜**：激活/抑制、上下游、包含/并列，严格照材料；材料没写就用 `unknown` 并标注。
3. **可编辑优先**：源文件必须是分层、命名清晰、文字可编辑的 SVG；位图截图不算源文件。
4. **图例自洽**：图例项与实际图元类型一一对应，颜色/线型/端点含义唯一。
5. **诚实状态**：转换器缺失、字体缺失、材料缺项，都要写进 `uncertainty` 或 `status=partial`，不要假装完成。

## 6. 异常处理

| 情况 | 处理 |
| --- | --- |
| 材料缺少某实体/关系 | 不上图；写进 `uncertainty`，说明"材料未提供" |
| 描述自相矛盾 | 保留矛盾，标 `unknown`，在 `uncertainty` 写清两处出处 |
| 名称歧义（同名基因/蛋白） | 用 `label_normalized_from` 记录原名，标注物种前缀或 ID 来源 |
| 字体缺失 | 先用 font-discovery 找可用字体；找不到就用通用 sans-serif 并在 `uncertainty` 说明导出可能替换 |
| 导出失败 | 记录失败转换器与 stderr；交付 SVG + 可复现导出命令；不要手绘假图 |
| 画布溢出 | 调 `canvas` 尺寸或拆分子图（`panels`），不要压字号 |
| 图元过多不可读 | 拆成多面板或分层（主图 + 细节放大），在 `change_log` 说明取舍 |

## 7. 最小调用示例（示例，非正式案例结果）

输入：`examples/minimal_ir.json`（示意材料，6 实体 5 关系）。
```bash
python scripts/schemakit.py all --ir examples/minimal_ir.json --outdir /tmp/example_out --dpi 600
```
示意输出（节选，**示例**）：`validation_report.json` 中 `errors: []`；`figure.svg` 含 6 个 `ent-*` 组、5 个 `rel-*` 组；`layout_report.json` 中 `overflow: []`、`overlaps: []`；`export_report.json` 记录实际使用的转换器。完整字段见 `examples/expected_result_example.json`。

## 8. 限制与维护

- 自动布局是"够用"级别：≤30 实体、≤40 关系效果稳定；更复杂的图建议手工指定 `rank`/分组后再渲染。
- 关系词表覆盖常见语义，遇到新语义需在 `references/relation-semantics.md` 增补并同步 `schemakit.py` 的 `RELATION_TYPES`。
- 脚本只依赖标准库；如需更精美版式，可在保持 IR 与图层命名不变的前提下替换渲染器。
- 维护信息：改动脚本后必须重跑 `examples/minimal_ir.json` 自测，确认 `errors` 为 0 且 SVG 仍含 `<text>`。

## 9. 导出兜底与源保留式编辑（v2 增补）

### 9.1 导出兜底
`export` 现在同时产出 PNG 与 PDF，转换器链为：cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器（Chrome/Chromium/Edge，含常见安装路径探测）。
- `export_report.json` 会分别记录 `png_converter` / `pdf_converter` 与每一次尝试的失败原因，`status` 取 `ok | partial | unavailable`。
- `check_report.json` 新增 `pdf.exists` / `pdf.is_pdf`，与 `png` 一并核对。
- 即使环境没有任何 SVG 转换器，`figure.svg` 仍是可编辑交付件；缺的只是预览，必须如实写进 `uncertainty`。

### 9.2 源保留式编辑（`edit` 子命令）
当任务是"在已有 SVG 上改"而不是重新生成时，用 `edit` 做局部改写，**未触及的图层、样式与坐标逐字节保留**：

```bash
python scripts/schemakit.py edit --svg /app/work/figure_v1.svg --ops /app/work/ops.json \
       --out /app/output/figure.svg --outdir /app/output
```

`ops.json` 支持的 op：

| op | 必填字段 | 作用 |
| --- | --- | --- |
| `set_text` | `id`、`text`（可选 `text_index`） | 只改写该元素内第 n 个 `<text>` 的文字，矩形/连线等图形保持不变 |
| `set_attr` | `id`、`attr`、`value` | 增改元素属性（如 `fill`、`stroke-width`、`data-role`） |
| `delete` | `id` | 删除整个元素（分组 / 关系线 / 图例项） |
| `replace_text` | `find`、`text` | 全局文本替换（统一改名、术语校正） |
| `append` | `xml`（可选 `parent_id`） | 追加一段 SVG 片段（新增注释、补充图元） |

- 每次编辑**另存新文件**（`figure_v1.svg` → `figure.svg`），`edit_report.json` 记录每条 op 的 before/after 与未命中原因，便于回退与复核。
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
1. `office-renderer`：把 `figure.svg` 渲染为 PNG 与 PDF；
2. `browser-automation`：打开 SVG/HTML 截图作为 PNG 预览；
3. `pdf-render-tool`：若已有 PDF，渲染为 PNG 预览。

产物必须**真实落盘**到 `/app/output`，并把实际路径写进 `result.json` 的 `export_artifact`；只有这些工具也失败时，才如实写 `unavailable`，并记录尝试过的工具与报错。

### 10.3 可复用资产
- `assets/palette.json`：色盲安全分类色板 + 语义色 + 线宽/字号/字体/画布预设。IR 未显式给 `style.palette` / `line_width_pt` / `font_size_pt` / `font_family` / `width_mm` / `height_mm` 时，脚本自动读取该资产作为默认值。
- `assets/glyph-library.md`：图元、箭头端点、线型与显著性标记语义库；改图或扩图时查用，保证同类图元全册一致。
- 复用方式：换任务只改 IR 与 `assets/` 预设，不改脚本；跨题可直接整套拷贝 `assets/`。

