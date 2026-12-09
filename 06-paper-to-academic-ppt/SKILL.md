---
name: paper-to-academic-ppt
description: 把一篇论文转成主线成立、页序可讲、证据可追溯的可编辑学术 PPT。先抽取论文主线（问题/方法/结果/结论/局限），再设计页级主张与图表引用，用脚本校验图表编号是否可解析、备注是否与页面文字重复、数值是否与原文一致、页数与讲述时长是否匹配，最后生成可编辑 pptx 与导出件。适用于论文转组会、开题、答辩汇报稿的场景。
---

# 论文转学术 PPT Skill

## 1. 用途与适用条件

**用途**：把论文这种连续叙述转成页级离散表达——一页一个主张，主张背后挂着论文里的某张图、某张表或某段结论，并能在给定模板里排得下、讲得通、打开就能放映。

**适用**：单篇论文 → 组会汇报、开题/中期、答辩、基金申请汇报稿的**生成**与**编辑**。

**不适用**：论文精读结论的生成；科研绘图本身的图形设计与美化；学术写作润色；PPT 软件本身的开发。

**判断做对的三件事**（题面原话）：主线与论文自身贡献一致，而不是按段落顺序搬运；每页内容可回溯到论文中的图、表、章节或数据；成品能在指定模板与软件版本中正常打开、播放、编辑，并可由他人按记录复跑。

## 2. 运行环境与输入

- 输入 `/input/case.json` 与同目录 `task.md`，**读实际文件**（PDF 用 pdf-text-tool / pdf-render-tool 解析，不要凭文件名臆测）。
- 工作目录 `/app/work`，交付目录 `/app/output`。
- 自带 `scripts/deckkit.py`（仅标准库；`--profile paper`）：`validate / build / export / check / diff / all`。
- python-pptx 存在时生成可编辑 `deck.pptx`；缺失时降级为 `deck.md` + `deck.html` 并**如实标记未生成 pptx**。
- 预算约 64 次模型请求 / 900 秒 / 单次 16384 token：先落盘再优化。

## 3. 输出契约

`/app/output/result.json` 必须含 `case_id` 与 `case.json` 中 `output_contract` 的全部字段。缺省字段集：

```json
{
  "case_id": "...",
  "status": "complete | partial | failed",
  "editable_deck": {"path": "deck.pptx", "slides": 12, "template": "case_template.pptx", "notes": true},
  "exports": [{"path": "deck.pdf", "format": "PDF"}],
  "slide_ledger": [{"id":"S4","role":"result","claim":"...","bullets":[...],
                    "evidence":[{"type":"figure","ref":"Fig. 2","locator":"论文第5页图2"}],
                    "notes":"...","source":{"file":"paper.pdf","locator":"第4页第1段","quote":"..."}}],
  "figure_inventory": [{"ref":"Fig. 2","caption":"...","locator":"...","used_on":["S4"]}],
  "narrative": {"question":"...","method":"...","result":"...","conclusion":"...","limitation":"..."},
  "checks": {"validation":"pass","build":"pptx|fallback","export":"pass|unavailable"},
  "uncertainty": ["论文未给出每组样本量 n，汇报时需说明"],
  "change_log": ["v1: 依据论文生成 12 页，图表引用 4 处"]
}
```

同时交付：`deck.pptx`（或降级的 `deck.md`/`deck.html`）、`deck_ir.json`、`deck.pdf`（可导出时）、`validation_report.json`、`build_report.json`、`export_report.json`、`check_report.json`。

## 4. 工作流程

### 步骤 1：读论文，建图表台账与主线
1. 解析论文全文，记录每个图/表的**编号、图注、页码位置、是否可提取为图片**（`figures` 台账）。
2. 抽取主线：研究问题、核心做法、关键证据、结论、**局限**（论文自己承认的边界）。
3. 区分主结论与支撑性细节：细节不进页，必要时进备注。

### 步骤 2：设计页结构
1. 页角色（`role`）按 `title / question / method / result / conclusion / limitation / summary / qa / ack / backup` 组织。
2. 每页写唯一主张（`claim`）与 ≤5 条要点；每条要点挂 `source.locator + quote`。
3. 图表引用写 `evidence: [{type, ref, locator}]`，`ref` 必须能在 `figures` 台账里找到。
4. 讲稿备注写**过渡、强调点、被追问时的补充证据**，不要复述页面文字。

### 步骤 3：写 IR 并校验
```bash
python scripts/deckkit.py validate --ir /app/work/deck_ir.json --outdir /app/output --profile paper
```
校验会拦下这些高频错误：
- 页缺主张、缺来源定位；
- **引用了台账里不存在的图/表**（防止"讲到第三页引用的其实是不存在的图"）；
- 要点中的数值未在原文 `quote` 中出现且未标 `derived`（防止搬运中改写数值）；
- **备注与页面文字高度重复**（相似度 > 0.85 判 error）；
- 页数超过任务上限；图表缺图注；重绘未给数据来源；
- 主线缺页（缺 question/method/result/conclusion 给 warning）；
- 按备注估算的讲述时长与设定时长明显不匹配（warning）。

`errors` 必须清零；`warnings` 逐条处理或写进 `uncertainty`。

### 步骤 4：生成可编辑演示文件
```bash
python scripts/deckkit.py build --ir /app/work/deck_ir.json --outdir /app/output
```
- python-pptx 可用：生成 `deck.pptx`（含备注与图片），模板路径取 `meta.template.path`。
- 不可用：生成 `deck.md` + `deck.html`，`build_report.json` 写明 `fallback_reason`；此时 `result.json` 的 `status` 只能是 `partial`，并写清如何补生成 pptx。

### 步骤 5：导出与检查
```bash
python scripts/deckkit.py export --ir /app/work/deck_ir.json --outdir /app/output
python scripts/deckkit.py check  --ir /app/work/deck_ir.json --outdir /app/output
```
- 导出用 soffice（LibreOffice）转 PDF；不可用时写 `unavailable` 并给出可复现命令。
- `check_report.json` 关注：页数、每页是否有备注、文字溢出风险、模板版式与母版是否存在。

### 步骤 6：迭代与版本
改页时只改 IR，重跑校验与构建；用 `diff` 比较两个版本：
```bash
python scripts/deckkit.py diff --ir v1.json --ir-b v2.json --outdir /app/output
```
保留 `deck_v1.pptx` 等历史版本，`change_log` 记录每轮改了什么、为什么改。

## 5. 硬性规则

1. **不按段落搬运**：页序服务于主线，不是论文目录顺序。
2. **每页一个主张**，要点 ≤5 条，长句改写成可讲述的短语。
3. **图表引用必须可解析**：`ref` 必须在台账中，且编号与正文引用一致。
4. **数值不改写**：数字、单位、方法名、结论表述与论文一致；取整或换算必须标 `derived`。
5. **备注不复述页面**：讲过渡、强调、补充证据与被问时的口径。
6. **区分示意图与实验数据**：示意图不能当实验结果展示。
7. **诚实状态**：无法提取的图、缺失的模板、失败的导出都要写清。

## 6. 异常处理

| 情况 | 处理 |
| --- | --- |
| 图表无法提取 | 用原图编号+图注占位，并在 IR 的 `figure.substitute` 写明替代方案；或按数据重绘（须给 `redraw_source`）；不要凭空生成曲线 |
| 公式为图片 | 用文字描述公式含义并注明"原文公式为图片"；不要伪造排版 |
| PDF 加密/无法解析 | 记录失败工具与报错；只基于可读部分出稿并标记 `partial` |
| 模板占位符不足 | 减少要点或改用两栏版式，并在 `change_log` 说明 |
| 字体缺失 | 换可用字体并记录，避免导出后版式崩坏 |
| 页数超限 | 合并支撑性页面，把细节移入备注或备用页 |

## 7. 最小调用示例（示例，非正式案例结果）

```bash
python scripts/deckkit.py all --ir examples/minimal_deck_ir.json --outdir /tmp/example_out --profile paper
```
示意输出（**示例**）：`validation_report.json` 中 `errors: []`；产物为 `deck.pptx`（环境无 python-pptx 时为 `deck.md` + `deck.html`）；`check_report.json` 记录页数与备注覆盖。字段示例见 `examples/expected_result_example.json`。

## 8. 限制与维护

- 页数 > 30 或论文含大量补充材料时，建议先做"主线 10 页 + 备用页"的分层结构。
- 时长估算按 `limits.words_per_minute`（默认 130）粗算，中文可按 180–220 调整。
- 改动脚本后必须重跑示例自测，确认 `errors=0`。
