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
- python-pptx 可用时按**模板版式与占位符**生成可编辑 `deck.pptx`：每页按 `layout` 名 → 角色提示 → 占位符配对挑选版式，标题/正文写入真实占位符，图片优先插入图片占位符，备注写入备注页；`build_report.json` 的 `per_slide` 记录每页实际版式与命中的占位符。python-pptx 缺失时生成 LibreOffice 可直接编辑的 `deck.fodp` 并尝试用 soffice 转 `deck.pptx`，同时给出 `deck.md` + `deck.html` 预览，全部如实标记。
- 预算约 64 次模型请求 / 900 秒 / 单次 16384 token：先落盘再优化。

## 3. 输出契约

`/app/output/result.json` 必须含 `case_id` 与 `case.json` 中 `output_contract` 的全部字段。缺省字段集：

```json
{
  "case_id": "...",
  "status": "complete | partial | failed",
  "template": {
    "path": "/input/template.pptx", "provided_by_case": true,
    "layouts": [{"name": "title", "placeholders": ["title", "subtitle"]}],
    "masters": 1, "inherited": true
  },
  "style": {"font_latin": "Arial", "font_cjk": "Microsoft YaHei",
            "title_size_pt": 28, "body_size_pt": 18, "palette": ["#1F3864", "#2E75B6", "#7F7F7F"]},
  "slide_ledger": [{"id":"S3","layout":"figure","placeholders":{"title":"...","body":["..."],"picture":"Fig. 2"},
                    "master_inherited": true, "footer":"组会汇报", "page_number": 3, "source":{...}}],
  "consistency": {"fonts": "uniform", "footers": "uniform", "page_numbers": "uniform", "aspect_locked": true},
  "editable_deck": {"path": "deck.pptx", "slides": 8, "notes": true},
  "exports": [{"path": "deck.pdf", "format": "PDF"}, {"path": "preview/S3.png", "format": "PNG"}],
  "checks": {"validation":"pass","build":"pptx|fallback","export":"pass|unavailable"},
  "uncertainty": ["..."],
  "change_log": ["v1: 套用模板 5 个版式，8 页"]
}
```

同时交付：`deck_ir.json`、`deck.pptx`（python-pptx 缺失时为可编辑的 `deck.fodp`）、`deck.pdf` 与逐页 PNG 预览（可导出时）、`validation_report.json`、`build_report.json`、`export_report.json`、`check_report.json`。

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
- python-pptx 缺失时改为产出 `deck.fodp`（LibreOffice 可直接编辑）并尝试转 `deck.pptx`，不再只给不可编辑的 md/html。

### 9.2 导出兜底
`export` = soffice 转 PDF + 逐页 PNG 预览（pdftoppm → PyMuPDF → soffice）。`check_report.json` 新增 `previews.count` 与 `layout_usage`，可核对每页版式、占位符数量与预览页数是否与源文件一致。

### 9.3 源保留式编辑（`edit` 子命令）
在**既有 pptx** 上做局部改写，未触及的版式、母版、主题与格式原样保留：

```bash
python scripts/deckkit.py edit --src /app/work/deck_v1.pptx --ops /app/work/ops.json \
       --out /app/output/deck.pptx --outdir /app/output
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
