---
name: bio-mechanism-pathway
description: 从机制材料生成或编辑生物机制图与通路图。先把材料抽成“实体—命名—区室—相互作用—数据编码”的结构化中间表示，再用脚本校验命名规范（基因/蛋白区分、别名、物种）、区室与跨膜位置、箭头语义、反馈环与图例编码一致性，按区室带布局生成分层可编辑 SVG 与导出件。适用于需要每个箭头、每个定位都可被逐条质疑的机制图场景。
---

# 生物机制图与通路图 Skill

## 1. 用途与适用条件

**用途**：把机制材料（论文段落、实验记录、已有草图）变成一张"可被逐条质疑"的机制图：有哪些实体、什么相互作用、方向如何、颜色线宽编码了什么数据，全部可回溯。

**适用**：信号通路图、调控网络图、机制示意图的**生成**与**编辑**（改命名、改箭头类型、调整区室位置、改编码与图例）。

**不适用**：数值统计与统计分析结论；实验方案设计与实验逻辑；论文写作与版式美化。越界需求只做机制图部分，并在 `limits` 说明。

**判断做对的三件事**（题面原话）：每个实体与每条边可回溯到输入材料或权威命名；图例、颜色映射与图形自洽；他人能打开源文件改掉一个标签并重新导出。

## 2. 运行环境与输入

- 输入 `/input/case.json` 与同目录 `task.md`，**读实际文件**。
- 工作目录 `/app/work`，交付目录 `/app/output`。
- 自带 `scripts/pathwaykit.py`（仅标准库）：`validate / render / export / check / all`。
- 环境工具以 `environment/resources.yaml` 为准（先读再假设）。
- 预算约 64 次模型请求 / 900 秒 / 单次 16384 token：先落盘再优化。
- 运行时还须读取：`/input/artifacts/figure-workorder.json`（若存在）、材料与数据文件。**workorder 中的尺寸、dpi、格式、必含元素与编辑要求优先级高于本 Skill 默认值**；workorder 与材料冲突时按 workorder 执行并在 `exceptions` 说明。

## 3. 输出契约

`/app/output/result.json` 必须含 `case_id` 与 `case.json` 中 `output_contract` 的全部字段。缺省字段集：

```json
{
  "case_id": "<来自 case.json>",
  "status": "complete | partial | failed",
  "editable_source": {"path": "pathway.svg", "format": "SVG", "editable_text": true,
                      "layers": ["background", "groups", "relations", "entities", "legend", "annotations"]},
  "export_artifact": [
    {"path": "pathway.png", "format": "PNG", "dpi": 600, "size_px": [4252, 2835], "size_mm": [180, 120]},
    {"path": "pathway.pdf", "format": "PDF", "vector": true, "fonts_embedded": true}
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
- 可编辑源：`pathway.svg`（分层、文字保持 `<text>`、语义 id）+ `pathway_ir.json`（可复跑）。
- 导出件：`pathway.png`（按 workorder 的 dpi/尺寸）+ `pathway.pdf`（矢量）；缺一即 `compliance_checks.export = partial`。
- 源保留式编辑：案例要求编辑时必须用 `edit` 子命令并产出 `edit_report.json`（改前/改后），不得整图重画。
- 四份检查报告 + `result.json` 全部落在 `/app/output`。

### 3.2 像素自检（必做）
导出后必须**实际查看**渲染结果（用 `pdf-render-tool` / `office-renderer` / `browser-automation` 生成 PNG 后读图）：确认无缺字或字体回退、无空白与裁切、无元素重叠、无文字溢出、图例与图面一致。发现问题 → 改 IR/版式 → 重渲染 → 复看；把发现与修复写进 `compliance_checks.pixel_inspection` 与 `change_log`。**不得**只看报告不看图。


同时交付：`pathway.svg`、`pathway_ir.json`、导出件 `pathway.png`/`pathway.pdf`、`validation_report.json`、`layout_report.json`、`export_report.json`、`check_report.json`。

## 4. 工作流程

### 步骤 1：读材料，建实体与关系台账
1. 读 `task.md`：确认通路类型、是否要求编码数据、目标尺寸与导出格式。
2. 抽取实体：符号、类别（基因/蛋白/复合物/受体/配体/代谢物/细胞类型/过程/表型）、物种、区室、别名、**原文出处**。
3. 抽取关系：`from → to`、类型（激活/抑制/结合/磷酸化/泛素化/乙酰化/切割/降解/募集/转运/转录/翻译/调控/未知）、证据强度、是否反馈环。
4. 材料未写方向的一律 `unknown`；不要用常识补齐上下游。

### 步骤 2：命名与区室归一
按 `references/naming-and-compartments.md` 处理：
- **基因 vs 蛋白**：同一符号不能既是基因又是蛋白（校验判 error），必须区分命名或明确标注。
- **物种前缀**：跨物种同名符号必须写 `species`。
- **同义名/旧名**：写进 `aliases` 并给出来源，图上用规范名。
- **区室**：受体/跨膜实体必须位于膜区室；胞外→膜→胞质→核的顺序按 `COMPARTMENT_ORDER` 排布。

### 步骤 3：写 IR 并校验
```bash
python scripts/pathwaykit.py validate --ir /app/work/pathway_ir.json --outdir /app/output
```
校验会拦下这些高频错误（实测可见）：
- 受体被放在非膜区室；
- 同一符号被当作基因和蛋白；
- 未标注 `feedback` 的环路（方向颠倒的典型表现）；
- 关系类型不在词表、端点不存在、缺来源定位；
- 声明了 `encoding` 但实体缺 `data_value`、或数值超出分箱范围；
- 图例与实际关系类型不一致（warning）。

`errors` 必须清零；`warnings` 逐条处理或写进 `uncertainty`。

### 步骤 4：渲染
```bash
python scripts/pathwaykit.py render --ir /app/work/pathway_ir.json --outdir /app/output
```
产出分层 SVG：图层 `background / compartments / relations / entities / legend`；节点 `ent-<id>`（带 `data-kind`、`data-compartment`），关系 `rel-<id>`（带 `data-type`）；膜区室画双线，区室带按胞外→膜→胞质→核纵向排列。
- `layout_report.json` 报 `overflow`（标签超框）或 `overlaps`（节点重叠）时：调 `style.width_mm/height_mm`、减少同区室节点、或用 `rank` 手工排序后重渲染；**不要**靠压字号硬塞。
- 反馈环在图上用点线区分，并写 `feedback_note` 说明反馈条件。

### 步骤 5：导出与检查
```bash
python scripts/pathwaykit.py export --ir /app/work/pathway_ir.json --outdir /app/output --dpi 600
python scripts/pathwaykit.py check  --ir /app/work/pathway_ir.json --outdir /app/output
```
- 导出同时产出 **PNG 与 PDF**：按 cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器（Chrome/Chromium/Edge）逐级尝试；PNG 按 `--dpi` 缩放，无头浏览器按 SVG 实际尺寸截图，PDF 用矢量方式导出。全部不可用时 `export_report.json` 写 `unavailable`（只出一种写 `partial`），此时**不要伪造 PNG/PDF**，在 `result.json` 里如实说明并给出可复现的导出命令。
- `check_report.json` 中 `svg.editable_text` 必须为 true。

### 步骤 6：编辑任务
1. 解析现有源文件或在其 IR 上做最小增量修改。
2. 保留旧版本（`pathway_v1.svg`），每次修改记 `change_log`。
3. 改完重跑 `validate` + `render`。

### 步骤 7：结果与自查
按第 3 节写 `result.json`，逐条走 `references/self-check.md`。

## 5. 硬性规则

1. **命名不混用**：基因/蛋白、复合物与家族成员、细胞类型与区室不得互相替代。
2. **箭头语义唯一**：激活=实线箭头，抑制=T 形端，结合=虚线圆端，修饰=菱形端，未知=虚线+`?`。
3. **方向与区室不猜**：严格照材料；材料没写就用 `unknown`，跨膜受体必须在膜上。
4. **编码必须可核对**：颜色/线宽/大小编码了什么数据、来自哪张表，必须在图例里写清，且取值落在分箱范围内。
5. **可编辑优先**：分层 SVG、文字可编辑、id 语义化。
6. **诚实状态**：材料缺失、名称歧义、导出失败分别说明。

## 6. 异常处理

| 情况 | 处理 |
| --- | --- |
| 输入缺方向信息 | 用 `unknown` 边 + `?` 端点，写进 `uncertainty` |
| 名称歧义（同名基因/蛋白） | 拆成两个实体并注明 `kind` 与 `species`，或在图注说明指向 |
| 输入数据与图示矛盾 | 以材料原文为准，把矛盾写进 `uncertainty` 提示人工确认 |
| 图元/字体缺失 | 换可用字体或通用 sans-serif，如实记录 |
| 导出失败 | 记录失败转换器与 stderr，交付 SVG + 可复现命令 |
| 元素过多不可读 | 拆主图 + 细节放大面板，或按区室拆成多面板；记录取舍 |

## 7. 最小调用示例（示例，非正式案例结果）

```bash
python scripts/pathwaykit.py all --ir examples/minimal_pathway_ir.json --outdir /tmp/example_out --dpi 600
```
示意输出（**示例**）：`validation_report.json` 中 `errors: []`；`pathway.svg` 含 4 个区室带、6 个 `ent-*`、5 个 `rel-*`；`layout_report.json` 中 `overflow: []`、`overlaps: []`；`export_report.json` 记录实际转换器。字段示例见 `examples/expected_result_example.json`。

## 8. 限制与维护

- 自动布局在单区室实体数 > 12 或总实体数 > 40 时需要手工指定 `rank` 或拆面板。
- 关系词表覆盖常见调控语义；新增语义需同步 `references/relation-semantics.md` 与脚本内 `RELATION_TYPES`。
- 改动脚本后必须重跑 `examples/minimal_pathway_ir.json` 自测，确认 `errors=0` 且 SVG 仍含 `<text>`。

## 9. 导出兜底与源保留式编辑（v2 增补）

### 9.1 导出兜底
`export` 现在同时产出 PNG 与 PDF，转换器链为：cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器（Chrome/Chromium/Edge，含常见安装路径探测）。
- `export_report.json` 会分别记录 `png_converter` / `pdf_converter` 与每一次尝试的失败原因，`status` 取 `ok | partial | unavailable`。
- `check_report.json` 新增 `pdf.exists` / `pdf.is_pdf`，与 `png` 一并核对。
- 即使环境没有任何 SVG 转换器，`pathway.svg` 仍是可编辑交付件；缺的只是预览，必须如实写进 `uncertainty`。

### 9.2 源保留式编辑（`edit` 子命令）
当任务是"在已有 SVG 上改"而不是重新生成时，用 `edit` 做局部改写，**未触及的图层、样式与坐标逐字节保留**：

```bash
python scripts/pathwaykit.py edit --svg /app/work/pathway_v1.svg --ops /app/work/ops.json \
       --out /app/output/pathway.svg --outdir /app/output
```

`ops.json` 支持的 op：

| op | 必填字段 | 作用 |
| --- | --- | --- |
| `set_text` | `id`、`text`（可选 `text_index`） | 只改写该元素内第 n 个 `<text>` 的文字，矩形/连线等图形保持不变 |
| `set_attr` | `id`、`attr`、`value` | 增改元素属性（如 `fill`、`stroke-width`、`data-role`） |
| `delete` | `id` | 删除整个元素（分组 / 关系线 / 图例项） |
| `replace_text` | `find`、`text` | 全局文本替换（统一改名、术语校正） |
| `append` | `xml`（可选 `parent_id`） | 追加一段 SVG 片段（新增注释、补充图元） |

- 每次编辑**另存新文件**（`pathway_v1.svg` → `pathway.svg`），`edit_report.json` 记录每条 op 的 before/after 与未命中原因，便于回退与复核。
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
1. `office-renderer`：把 `pathway.svg` 渲染为 PNG 与 PDF；
2. `browser-automation`：打开 SVG/HTML 截图作为 PNG 预览；
3. `pdf-render-tool`：若已有 PDF，渲染为 PNG 预览。

产物必须**真实落盘**到 `/app/output`，并把实际路径写进 `result.json` 的 `export_artifact`；只有这些工具也失败时，才如实写 `unavailable`，并记录尝试过的工具与报错。

### 10.3 可复用资产
- `assets/palette.json`：色盲安全分类色板 + 语义色 + 线宽/字号/字体/画布预设。IR 未显式给 `style.palette` / `line_width_pt` / `font_size_pt` / `font_family` / `width_mm` / `height_mm` 时，脚本自动读取该资产作为默认值。
- `assets/glyph-library.md`：图元、箭头端点、线型与显著性标记语义库；改图或扩图时查用，保证同类图元全册一致。
- 复用方式：换任务只改 IR 与 `assets/` 预设，不改脚本；跨题可直接整套拷贝 `assets/`。

