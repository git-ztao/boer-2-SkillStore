---
name: academic-ppt-template-fit
description: 把学术内容适配到指定 PPT 模板与版式，并保证批量一致与导出渲染一致。以页级中间表示声明每页使用的版式与占位符、是否继承母版、字体字号与配色、图表等比缩放与页脚页码规则，用脚本校验版式是否存在于模板、占位符是否声明、样式是否统一、页脚页码是否一致，再生成可编辑 pptx 与导出件。适用于提供母版/版式模板或起始 deck，需要把内容套进既有视觉规范并批量保持一致的场景。
---

# 学术 PPT 模板与格式适配 Skill

## 1. 用途与适用条件

**用途**：在**给定模板**（母版/版式模板/起始 deck）的前提下，把内容正确写入对应版式与占位符，保持整册字体、字号、配色、页脚、页码一致，图表等比缩放不变形，并让导出 PDF/PNG 与源文件渲染一致。

**适用**：模板套用与版式适配、占位符填充、母版继承、批量格式统一、图表等比缩放、导出与渲染一致性检查。

**不适用**：从零设计视觉规范（无模板时按默认 16:9 走 07 的生成流程）；内容组织与叙事（用 08）；论文转稿（用 06）；绘图算法本身。

**判断做对的标准**：交付一版套用模板的可编辑演示稿——每页版式取自模板、占位符写入位置正确、母版标题样式/配色/页脚未被覆盖、整册字体字号统一、图表未拉伸、页脚与页码一致、导出件与源文件版面一致。

## 2. 运行环境与输入

- 输入 `/input/case.json` 与同目录 `task.md`，**读实际文件**；模板文件路径来自任务给定（`meta.template.path`）。
- 工作目录 `/app/work`，交付目录 `/app/output`。
- 自带 `scripts/deckkit.py`（仅标准库；本赛题用 `--profile template`）：`validate / build / export / check / diff / all`。
- python-pptx 可用时按**模板版式与占位符**生成可编辑 `presentation.pptx`：每页按 `layout` 名 → 角色提示 → 占位符配对挑选版式，标题/正文写入真实占位符，图片优先插入图片占位符，备注写入备注页；`build_report.json` 的 `per_slide` 记录每页实际版式与命中的占位符。python-pptx 缺失时生成 LibreOffice 可直接编辑的 `presentation.fodp` 并尝试用 soffice 转 `presentation.pptx`，同时给出 `presentation.md` + `presentation.html` 预览，全部如实标记。
- 预算约 64 次模型请求 / 900 秒 / 单次 16384 token：先落盘再优化。
- 运行时还须读取：`/input/material.json`、`/input/artifacts/slide-workorder.json`、`/input/target-template.pptx`（模板继承）、`/input/starting-deck.pptx`（编辑/适配起点）。**workorder 中的模式（create / edit / adapt）、总页数、时长、受众、源保留与模板继承要求优先级高于默认值**；与材料冲突时按 workorder 执行并在 `exceptions` 说明。

## 3. 输出契约

`/app/output/result.json` 必须含 `case_id` 与 `case.json` 中 `output_contract` 的全部字段。缺省字段集：

```json
{
  "case_id": "<来自 case.json>",
  "status": "complete | partial | failed",
  "editable_source": {"path": "presentation.pptx", "format": "PPTX", "slides": 12,
                      "template_inherited": true, "notes_present": true},
  "export_artifact": [
    {"path": "presentation.pdf", "format": "PDF"},
    {"path": "previews/slide-01.png", "format": "PNG", "page": 1},
    {"path": "previews/slide-02.png", "format": "PNG", "page": 2}
  ],
  "content_map": {
    "slide_ledger": [{"id": "S1", "role": "title", "claim": "...", "source": {"file": "...", "locator": "...", "quote": "..."}}],
    "figure_inventory": [{"ref": "Fig. 2", "locator": "论文第5页图2", "used_on": ["S3"]}],
    "plan_record": "plan_record.json",
    "claim_source_record": "claim_source_record.json"
  },
  "compliance_checks": {
    "validation": "pass | fail",
    "build": "pptx | fodp | fallback",
    "export": "pass | partial | unavailable",
    "slide_count_ok": true,
    "time_fit": {"target_min": 10, "estimated_min": 9.5},
    "pixel_inspection": "pass | fail",
    "reports": ["validation_report.json", "build_report.json", "export_report.json", "check_report.json"]
  },
  "exceptions": ["论文未给出每组样本量 n，已在 S3 备注与本字段说明"],
  "gain_evidence": {"caught_errors": [], "consistency_fixes": [],
                    "traceability": {"slides_with_source": "5/5", "bullets_with_source": "12/12"}},
  "change_log": ["v1: 生成 12 页骨架", "v2: S2 要点由 4 条压缩为 2 条（面向评审）"]
}
```

**字段对齐规则（必须执行）**
- `case.json` 的 `output_contract` 若列出字段，**以它为准**：逐字段原样输出，字段名不得改写、不得用近义名替代、不得缺失。
- 平台公开接口示例（`interface-example`）给出的字段集为：`case_id, status, editable_source, export_artifact, content_map, compliance_checks, exceptions`。本表与之一一对应，并额外补充 `gain_evidence`、`change_log`。
- 原先的 `exports` / `previews` / `checks` / `uncertainty` 不再作为根字段：导出件与逐页预览写进 `export_artifact`，检查结果写进 `compliance_checks`，不确定性与失败原因写进 `exceptions`；台账与记录文件收进 `content_map`。

### 3.1 必需产物与命名（平台契约）
- `/app/output/presentation.pptx`：**真实可编辑**演示稿（含备注）；python-pptx 缺失时交付 `presentation.fodp` 并把 `status` 记为 `partial`。
- `/app/output/presentation.pdf`：实际 PDF 导出。
- `/app/output/previews/slide-XX.png`：逐页 PNG 预览（`pdf-render-tool` / `office-renderer` / `pdftoppm` 任选）。
- 四份记录必须存在：`plan_record.json`（页序与角色）、`claim_source_record.json`（每条主张的来源）、`time_record.json`（讲述时长）、`change_record.json`（编辑前后差异）。一键生成：
  ```bash
  python scripts/deckkit.py records --ir /app/work/deck_ir.json --outdir /app/output --profile <paper|edit|talk|template>
  ```
- 模板与起始稿：案例提供 `target-template.pptx` → 用 `--base` 继承母版与版式（模板继承）；提供 `starting-deck.pptx` → 用 `edit` 做源保留式修改，**禁止整册重做**。

### 3.2 像素自检（必做）
导出后必须**实际查看** `presentation.pdf` 与逐页 PNG：确认无缺字/字体回退、无空白页、无文字溢出或遮挡、页数与要求一致、模板样式未被覆盖。发现问题 → 改 IR/版式 → 重新构建导出 → 复看；把发现与修复写进 `compliance_checks.pixel_inspection` 与 `change_log`。**不得**只看报告不看图。


同时交付：`deck_ir.json`、`presentation.pptx`（python-pptx 缺失时为可编辑的 `presentation.fodp`）、`presentation.pdf` 与逐页 PNG 预览（可导出时）、`validation_report.json`、`build_report.json`、`export_report.json`、`check_report.json`。

## 4. 工作流程

### 步骤 1：读模板
1. 打开模板文件，列出母版与版式（`layouts`），记录每个版式的占位符名称与位置。
2. 记录模板的字体、字号、配色、页脚与页码规则（`style`）。
3. 模板缺失或无法解析时：如实标记 `provided_by_case: false`，改用 16:9 默认版式并在 `uncertainty` 说明。

### 步骤 2：内容到版式的映射
| 内容类型 | 优先版式 | 占位符 |
| --- | --- | --- |
| 封面 | `title` | title / subtitle |
| 章节过渡 | `section` | title |
| 纯文字要点 | `single` / `two-column` | title / body |
| 单图 + 结论 | `figure` | title / body / picture |
| 图文对照 | `two-column` | title / body_left / body_right |
| 表格 | `table` | title / table |

规则：
- **一页一版式**，版式名必须来自模板（脚本校验）；
- 内容放不下时**换版式或拆页**，不要改模板占位符位置与大小；
- 需要偏离模板时在该页写 `master_inherited: false` 并说明原因与补救方式。

### 步骤 3：占位符与样式声明
- 每页写 `placeholders`（哪个占位符放什么），便于核对写入位置。
- 全册统一 `style`：字体（西文/中文）、标题与正文字号、配色；不在个别页临时换字体。
- 页脚与页码全册一致（`footer`、`page_number`），封面按模板惯例可免页码但需一致说明。
- 图表统一等比缩放：`figure.aspect_locked: true`，不单独拉伸宽或高。

### 步骤 4：校验
```bash
python scripts/deckkit.py validate --ir /app/work/deck_ir.json --outdir /app/output --profile template
```
本 profile 额外检查：
- `meta.template` 必须声明，且有 `path` 或 `provided_by_case`；
- 每页 `layout` 必须在模板版式列表中；
- 未声明 `placeholders` 告警（无法核对写入位置）；
- `master_inherited: false` 告警（需说明原因）；
- `style` 四项（西文字体、中文字体、标题字号、正文字号）缺失告警；
- 图片 `aspect_locked: false` 告警（拉伸变形风险）；
- 页脚、页码不统一告警；讲述时长与设定不匹配告警。

`errors` 清零后再构建。

### 步骤 5：构建、导出与渲染一致性
```bash
python scripts/deckkit.py build  --ir /app/work/deck_ir.json --outdir /app/output
python scripts/deckkit.py export --ir /app/work/deck_ir.json --outdir /app/output
python scripts/deckkit.py check  --ir /app/work/deck_ir.json --outdir /app/output
```
导出后核对渲染一致性：页数一致、字体未被替换（用 font-discovery 确认字体可用）、图片比例未变、页脚页码位置一致。导出件必须由源文件生成，不要手工改导出件。

### 步骤 6：结果与自查
按第 3 节写 `result.json`，逐条走 `references/self-check.md`。

## 5. 硬性规则

1. **不动母版**：不覆盖模板的标题样式、主题字体、配色与页脚；确需偏离时逐页声明并说明。
2. **版式来自模板**：不新建自定义版式冒充模板版式；模板没有合适版式时如实说明并选最接近者。
3. **内容适配版式**：放不下就换版式或拆页，不改占位符几何。
4. **全册统一**：字体、字号、配色、页脚、页码、图注样式全册一致。
5. **图表等比**：一律等比缩放；不裁切关键信息；图注保留原编号。
6. **导出同源**：导出件由源文件生成，渲染差异要说明。

## 6. 异常处理

| 情况 | 处理 |
| --- | --- |
| 模板文件缺失/打不开 | `provided_by_case: false`，用 16:9 默认版式并写入 `uncertainty` |
| 模板版式不足 | 选最接近版式并说明；必要时拆页 |
| 字体缺失 | 换可用字体并记录（font-discovery）；不静默替换 |
| 文字溢出占位符 | 减要点或换更大占位符版式，不缩到看不清 |
| 图片比例与占位符不符 | 等比缩放 + 留白，不拉伸不裁切 |
| 导出失败/字体被替换 | 记录 soffice 报错与可复现命令；交付 pptx + 说明 |

## 7. 最小调用示例（示例，非正式案例结果）

```bash
python scripts/deckkit.py all --ir examples/minimal_template_ir.json --outdir /tmp/example_out --profile template
```
示意输出（**示例**）：`validation_report.json` 中 `errors: []`；`consistency` 中 fonts / footers / page_numbers 均为 uniform。字段示例见 `examples/expected_result_example.json`。

## 8. 限制与维护

- 脚本只做结构与一致性校验，视觉美观（配色搭配、留白节奏）需人工或渲染预览确认。
- 复杂母版（多母版、自定义动画、SmartArt）不在校验范围内，需在 `uncertainty` 说明。
- 改动脚本后必须重跑示例自测，确认 `errors=0` 且版式/占位符校验仍生效。

## 9. 构建 / 导出 / 编辑的 v2 增强

### 9.1 真正基于版式与占位符构建
`build` 不再固定使用空白版式：按 `layout` 名精确匹配 → 角色提示（如 `title` → Title Slide、`result` → Title and Content）→ 标题+正文占位符配对 → 空白版式兜底的顺序挑版式，并把内容写进占位符；图片优先插入图片占位符（保持占位框内的原始比例），备注写入备注页。
- `build_report.json` 的 `per_slide` 逐页记录 `layout` / `matched_by` / `placeholders_used`，可直接核对"内容是否写进了正确占位符"。
- `--base <已有 pptx>`：以既有演示文稿为起始 deck 继续构建（题面要求 actual starting deck 时使用）。
- python-pptx 缺失时改为产出 `presentation.fodp`（LibreOffice 可直接编辑）并尝试转 `presentation.pptx`，不再只给不可编辑的 md/html。

### 9.2 导出兜底
`export` = soffice 转 PDF + 逐页 PNG 预览（pdftoppm → PyMuPDF → soffice）。`check_report.json` 新增 `previews.count` 与 `layout_usage`，可核对每页版式、占位符数量与预览页数是否与源文件一致。

### 9.3 源保留式编辑（`edit` 子命令）
在**既有 pptx** 上做局部改写，未触及的版式、母版、主题与格式原样保留：

```bash
python scripts/deckkit.py edit --src /app/work/deck_v1.pptx --ops /app/work/ops.json \
       --out /app/output/presentation.pptx --outdir /app/output
```

| op | 必填字段 | 作用 |
| --- | --- | --- |
| `set_text` | `slide`、`text` +（`placeholder` / `shape` / `find` 之一） | 替换形状文本，保留首个 run 的字体/字号/颜色 |
| `replace_text` | `slide`、`find`、`text` | 页内查找替换（术语统一、数字校正） |
| `set_notes` | `slide`、`text` | 改写演讲备注 |
| `add_slide` | `role` 或 `layout`、`claim`（可选 `bullets`/`notes`） | 按模板版式新增一页 |
| `delete_slide` | `slide` | 删除指定页 |
| `move_slide` | `slide`、`to` | 调整页序 |
| `replace_picture` | `slide`、`path` +（`placeholder` / `shape` / `find`） | 按原宽度换图，保持新图宽高比 |

- 每次编辑另存新文件，`edit_report.json` 记录每条 op 的 before/after 与未命中原因（`ops_skipped`），便于回退与复核。
- 编辑后重跑 `export` + `check`，确认页数、预览与备注覆盖仍然正确。

## 10. 增益证据、环境工具兜底与可复用资产（P0）

### 10.1 必须写 `gain_evidence`
`result.json` 必须包含 `gain_evidence`，用**可核对的数字**说明本 Skill 相比"直接让基础 Agent 做 PPT"多做了什么：

```json
"gain_evidence": {
  "caught_errors": [{"what": "页 S4 引用的 Fig.3 不在 figures 台账", "how": "validate 报错", "fixed_to": "补台账或改引用"}],
  "consistency_fixes": [{"what": "3 页备注与页面文字重复度 0.9", "how": "validate 相似度检查", "fixed_to": "改写为过渡与补充"}],
  "traceability": {"slides_with_source": "5/5", "bullets_with_source": "12/12"},
  "layout_evidence": "build_report.per_slide 记录每页版式与占位符",
  "edits_preserved": "用 edit 子命令改写 2 处，版式与母版原样保留",
  "baseline_risk": "不校验时最易出现的 3 类错误见 references/baseline-vs-skill.md"
}
```
没有可核对数字就不要编；确实没拦住问题就写 `"caught_errors": []` 并在 `uncertainty` 里说明。

### 10.2 环境工具兜底（脚本不可用时必须执行）
若 `export_report.json` 的 `status != ok`（或 `pdf` / `previews` 缺失），**不要直接写 unavailable 收工**，按顺序改用环境提供的工具：
1. `office-renderer`：把 `presentation.pptx` / `presentation.fodp` 渲染为 PDF 与 PNG；
2. `pdf-render-tool`：把 `presentation.pdf` 渲染为**逐页 PNG 预览**；
3. `browser-automation`：必要时打开 `presentation.html` 截图作为预览。

产物必须**真实落盘**到 `/app/output`，并把实际路径写进 `result.json` 的 `export_artifact`；只有这些工具也失败时，才如实写 `unavailable`，并记录尝试过的工具与报错。

### 10.3 起始 deck 与模板必须接上
若 `/input`（或 `case.json`）提供了模板或起始演示文稿（`.pptx` / `.potx`），**必须**用 `--base <该文件>` 构建，或把它写进 `meta.template.path`；否则"套模板/基于起始 deck 编辑"这一条无法体现。

### 10.4 可复用资产
- `assets/theme.json`：字体、字号、配色、页脚与页码规则；IR 未给 `style` 时按此默认（`build` 读取）。
- `assets/layout-map.json`：角色 → 版式 → 占位符映射；`build` 挑版式时优先读取并覆盖内置提示（`role_layout_hints`）。
- 复用方式：换模板只改 `assets/layout-map.json` 与 `assets/theme.json`，不改脚本；跨题可整套拷贝 `assets/`。

