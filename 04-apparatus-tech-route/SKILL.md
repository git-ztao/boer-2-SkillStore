---
name: apparatus-tech-route
description: 从装置清单、工艺描述或方法段落生成实验装置图、步骤流程图与技术路线图。先把材料解析成“部件—接口—连接—步骤—流向—阶段”的结构化中间表示，再用脚本校验连接方向、步骤编号与正文顺序、并行支路与回流、阶段依赖（必须为 DAG）与图例覆盖，输出分层可编辑 SVG 与导出件。适用于需要每个部件、每条管路、每个编号都能回到材料的方法类图稿。
---

# 实验装置与技术路线图 Skill

## 1. 用途与适用条件

**用途**：把"装置怎么搭、步骤怎么走、物料从哪来到哪去、技术路线分几个阶段"画成一张别人能看懂、且能逐项核对的图。

**适用**：实验装置图、工艺流程图、带编号的步骤流程图、技术路线图（阶段—里程碑—依赖）的**生成**与**编辑**。

**不适用**：数据分析与数值拟合；判断实验方案本身的科学合理性；论文排版与期刊投稿格式适配。

**判断做对的三件事**（题面原话）：每个实体可追溯到输入材料；连接与先后顺序成立；交付物可被他人打开、修改并复跑出同一张图。

## 2. 运行环境与输入

- 输入 `/input/case.json` 与同目录 `task.md`，**读实际文件**。
- 工作目录 `/app/work`，交付目录 `/app/output`。
- 自带 `scripts/apparatuskit.py`（仅标准库）：`validate / render / export / check / all`。
- 环境工具以 `environment/resources.yaml` 为准。
- 预算约 64 次模型请求 / 900 秒 / 单次 16384 token：先落盘再优化。
- 运行时还须读取：`/input/artifacts/figure-workorder.json`（若存在）、材料与数据文件。**workorder 中的尺寸、dpi、格式、必含元素与编辑要求优先级高于本 Skill 默认值**；workorder 与材料冲突时按 workorder 执行并在 `exceptions` 说明。

## 3. 输出契约

`/app/output/result.json` 必须含 `case_id` 与 `case.json` 中 `output_contract` 的全部字段。缺省字段集：

```json
{
  "case_id": "<来自 case.json>",
  "status": "complete | partial | failed",
  "editable_source": {"path": "apparatus.svg", "format": "SVG", "editable_text": true,
                      "layers": ["background", "groups", "relations", "entities", "legend", "annotations"]},
  "export_artifact": [
    {"path": "apparatus.png", "format": "PNG", "dpi": 600, "size_px": [4252, 2835], "size_mm": [180, 120]},
    {"path": "apparatus.pdf", "format": "PDF", "vector": true, "fonts_embedded": true}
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
- 可编辑源：`apparatus.svg`（分层、文字保持 `<text>`、语义 id）+ `apparatus_ir.json`（可复跑）。
- 导出件：`apparatus.png`（按 workorder 的 dpi/尺寸）+ `apparatus.pdf`（矢量）；缺一即 `compliance_checks.export = partial`。
- 源保留式编辑：案例要求编辑时必须用 `edit` 子命令并产出 `edit_report.json`（改前/改后），不得整图重画。
- 四份检查报告 + `result.json` 全部落在 `/app/output`。

### 3.2 像素自检（必做）
导出后必须**实际查看**渲染结果（用 `pdf-render-tool` / `office-renderer` / `browser-automation` 生成 PNG 后读图）：确认无缺字或字体回退、无空白与裁切、无元素重叠、无文字溢出、图例与图面一致。发现问题 → 改 IR/版式 → 重渲染 → 复看；把发现与修复写进 `compliance_checks.pixel_inspection` 与 `change_log`。**不得**只看报告不看图。


同时交付：`apparatus.svg`、`apparatus_ir.json`、导出件、`validation_report.json`、`layout_report.json`、`export_report.json`、`check_report.json`。

## 4. 工作流程

### 步骤 1：读材料，拆出四张清单
1. **部件清单**：名称、类别、参数（温度/流量/型号等，材料有就写，没有不补）、所属阶段、接口（ports）。
2. **连接清单**：`from → to`、接口名、流向类型（物料/能量/信息/废料/控制）、是否双向。
3. **步骤清单**：编号、文本、关联部件或阶段、正文顺序（`text_order`）、是否并行、是否回流、是否终止。
4. **阶段清单**（技术路线）：阶段名、目标、方法、输入、产出、依赖阶段。

材料没写的连接**不要补**；材料没写的步骤**不要加**。部件参数缺失写进 `uncertainty`。

### 步骤 2：写 IR 并校验
```bash
python scripts/apparatuskit.py validate --ir /app/work/apparatus_ir.json --outdir /app/output
```
校验会拦下这些高频错误：
- 连接端点不存在、自环、接口未在部件 `ports` 中声明；
- 流向外未在词表内、缺来源定位；
- 步骤编号重复、编号与正文顺序（`text_order`）不一致——**这是"步骤编号与正文错位"的直接检查**；
- 回流目标不早于自身、同时声明终止与回流；
- 技术路线阶段依赖成环（阶段必须是 DAG，否则"推进顺序"不成立）；
- 图例未覆盖实际流向类型（warning）；孤立部件（warning）。

`errors` 必须清零；`warnings` 逐条处理或写入 `uncertainty`。

### 步骤 3：渲染
```bash
python scripts/apparatuskit.py render --ir /app/work/apparatus_ir.json --outdir /app/output
```
布局：阶段带纵向排列（表达推进顺序），阶段内部件按连接拓扑秩横向排列（表达上下游），连接用流向类型专属颜色与线型，步骤用编号圆点标在对应部件上（可与正文逐条对照）。
- 图层固定为 `background / phases / connections / units / steps / legend`；节点 `unit-*`、连接 `conn-*`、步骤 `step-<编号>`，便于按 id 定位修改。
- `layout_report.json` 报 `overflow` / `overlaps` 时：调画布、拆阶段、或用 `rank` 手工排序后重渲染；不要压字号。

### 步骤 4：导出与检查
```bash
python scripts/apparatuskit.py export --ir /app/work/apparatus_ir.json --outdir /app/output --dpi 600
python scripts/apparatuskit.py check  --ir /app/work/apparatus_ir.json --outdir /app/output
```
导出同时产出 **PNG 与 PDF**：按 cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器（Chrome/Chromium/Edge）逐级尝试；PNG 按 `--dpi` 缩放，无头浏览器按 SVG 实际尺寸截图，PDF 用矢量方式导出。全部不可用时 `export_report.json` 写 `unavailable`（只出一种写 `partial`），此时**不要伪造 PNG/PDF**，在 `result.json` 里如实说明并给出可复现的导出命令。

### 步骤 5：编辑任务
保留旧版本（`apparatus_v1.svg`），只改 IR 后重跑；每次修改写一条 `change_log`（改了什么、依据哪段材料）。

### 步骤 6：结果与自查
按第 3 节写 `result.json`，逐条走 `references/self-check.md`。

## 5. 硬性规则

1. **不凭空补连接**：材料没写的管路、接口、部件一律不上图。
2. **方向不反**：物料/能量/信息流向严格照材料；反向流动要显式声明 `reverse_of` 或 `bidirectional`。
3. **编号可对照**：步骤编号必须与正文顺序一致，可逐条核对。
4. **阶段是 DAG**：技术路线的阶段依赖不得成环；并列阶段用"无依赖"表达，不要用双向箭头。
5. **图例自洽**：流向类型与图例一一对应。
6. **可编辑优先**：分层 SVG、文字可编辑、id 语义化。

## 6. 异常处理

| 情况 | 处理 |
| --- | --- |
| 部件参数缺失 | 不补；写进 `uncertainty` |
| 工艺描述歧义 | 保留两种解读到 `uncertainty`，图上只画材料明确支持的部分 |
| 接口信息冲突 | 以材料原文为准，冲突写进 `uncertainty` 提示人工确认 |
| 字体缺失 | 换可用字体或通用 sans-serif，如实记录 |
| 导出失败 | 记录失败转换器与 stderr，交付 SVG + 可复现命令 |
| 画布溢出 | 调画布尺寸或拆阶段/拆面板；不压字号 |

## 7. 最小调用示例（示例，非正式案例结果）

```bash
python scripts/apparatuskit.py all --ir examples/minimal_apparatus_ir.json --outdir /tmp/example_out --dpi 600
```
示意输出（**示例**）：`validation_report.json` 中 `errors: []`；`apparatus.svg` 含 3 个阶段带、5 个 `unit-*`、5 个 `conn-*`、5 个 `step-*`；`layout_report.json` 中 `overflow: []`、`overlaps: []`。字段示例见 `examples/expected_result_example.json`。

## 8. 限制与维护

- 单阶段部件数 > 10 时需要手工指定 `rank` 或拆面板。
- 流向词表覆盖常见类型；新增类型需同步 `references/stream-and-step-rules.md` 与脚本内 `STREAM_TYPES`。
- 改动脚本后必须重跑示例自测，确认 `errors=0` 且 SVG 仍含 `<text>`。

## 9. 导出兜底与源保留式编辑（v2 增补）

### 9.1 导出兜底
`export` 现在同时产出 PNG 与 PDF，转换器链为：cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器（Chrome/Chromium/Edge，含常见安装路径探测）。
- `export_report.json` 会分别记录 `png_converter` / `pdf_converter` 与每一次尝试的失败原因，`status` 取 `ok | partial | unavailable`。
- `check_report.json` 新增 `pdf.exists` / `pdf.is_pdf`，与 `png` 一并核对。
- 即使环境没有任何 SVG 转换器，`apparatus.svg` 仍是可编辑交付件；缺的只是预览，必须如实写进 `uncertainty`。

### 9.2 源保留式编辑（`edit` 子命令）
当任务是"在已有 SVG 上改"而不是重新生成时，用 `edit` 做局部改写，**未触及的图层、样式与坐标逐字节保留**：

```bash
python scripts/apparatuskit.py edit --svg /app/work/apparatus_v1.svg --ops /app/work/ops.json \
       --out /app/output/apparatus.svg --outdir /app/output
```

`ops.json` 支持的 op：

| op | 必填字段 | 作用 |
| --- | --- | --- |
| `set_text` | `id`、`text`（可选 `text_index`） | 只改写该元素内第 n 个 `<text>` 的文字，矩形/连线等图形保持不变 |
| `set_attr` | `id`、`attr`、`value` | 增改元素属性（如 `fill`、`stroke-width`、`data-role`） |
| `delete` | `id` | 删除整个元素（分组 / 关系线 / 图例项） |
| `replace_text` | `find`、`text` | 全局文本替换（统一改名、术语校正） |
| `append` | `xml`（可选 `parent_id`） | 追加一段 SVG 片段（新增注释、补充图元） |

- 每次编辑**另存新文件**（`apparatus_v1.svg` → `apparatus.svg`），`edit_report.json` 记录每条 op 的 before/after 与未命中原因，便于回退与复核。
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
1. `office-renderer`：把 `apparatus.svg` 渲染为 PNG 与 PDF；
2. `browser-automation`：打开 SVG/HTML 截图作为 PNG 预览；
3. `pdf-render-tool`：若已有 PDF，渲染为 PNG 预览。

产物必须**真实落盘**到 `/app/output`，并把实际路径写进 `result.json` 的 `export_artifact`；只有这些工具也失败时，才如实写 `unavailable`，并记录尝试过的工具与报错。

### 10.3 可复用资产
- `assets/palette.json`：色盲安全分类色板 + 语义色 + 线宽/字号/字体/画布预设。IR 未显式给 `style.palette` / `line_width_pt` / `font_size_pt` / `font_family` / `width_mm` / `height_mm` 时，脚本自动读取该资产作为默认值。
- `assets/glyph-library.md`：图元、箭头端点、线型与显著性标记语义库；改图或扩图时查用，保证同类图元全册一致。
- 复用方式：换任务只改 IR 与 `assets/` 预设，不改脚本；跨题可直接整套拷贝 `assets/`。

