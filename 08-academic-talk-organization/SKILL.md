---
name: academic-talk-organization
description: 按听众、时长与场合组织学术汇报内容。围绕“报告目标—听众画像—时长与页数预算—叙事顺序—每页唯一主张与证据强度—问答准备与备用页”给出可执行的汇报组织方案，并用脚本校验页数与讲述时长是否匹配、每页是否有主张与证据强度标注、问答是否可回答且备用页真实存在。适用于组会、开题/答辩、学术会议、项目评审等需要把材料组织成一场可讲汇报的场景。
---

# 学术汇报内容组织 Skill

## 1. 用途与适用条件

**用途**：把材料组织成"一场讲得完、听得懂、问不倒"的汇报：先定目标与听众，再排叙事顺序，然后分配页数与时长，最后准备问答。

**适用**：学术汇报内容组织、报告大纲与讲稿结构、时长与页数规划、听众适配、问答与备用页准备。

**不适用**：论文写作与润色；PPT 视觉设计与模板美化；科研绘图算法；无汇报场景的材料整理。

**判断做对的标准**：交付一份汇报组织方案与可编辑演示稿骨架——报告目标明确、听众画像具体、页数与时长预算自洽、叙事顺序服务主线、每页只有一个主张且标注证据强度、问答预判覆盖机制/数据/对照/局限四类并有备用页支撑。

## 2. 运行环境与输入

- 输入 `/input/case.json` 与同目录 `task.md`，**读实际文件**。
- 工作目录 `/app/work`，交付目录 `/app/output`。
- 自带 `scripts/deckkit.py`（仅标准库；本赛题用 `--profile talk`）：`validate / build / export / check / diff / all`。
- python-pptx 可用时按**模板版式与占位符**生成可编辑 `deck.pptx`：每页按 `layout` 名 → 角色提示 → 占位符配对挑选版式，标题/正文写入真实占位符，图片优先插入图片占位符，备注写入备注页；`build_report.json` 的 `per_slide` 记录每页实际版式与命中的占位符。python-pptx 缺失时生成 LibreOffice 可直接编辑的 `deck.fodp` 并尝试用 soffice 转 `deck.pptx`，同时给出 `deck.md` + `deck.html` 预览，全部如实标记。
- 预算约 64 次模型请求 / 900 秒 / 单次 16384 token：先落盘再优化。

## 3. 输出契约

`/app/output/result.json` 必须含 `case_id` 与 `case.json` 中 `output_contract` 的全部字段。缺省字段集：

```json
{
  "case_id": "...",
  "status": "complete | partial | failed",
  "talk_plan": {
    "goal": "让评审确认方法可行并接受结论强度",
    "audience": {"profile": "项目评审专家", "prior_knowledge": "熟悉领域但不熟悉本体系", "attention_span_min": 10},
    "duration_min": 12, "slide_limit": 12, "planned_slides": 9, "qa_min": 3,
    "narrative_order": ["问题", "方法", "结果", "局限", "结论"]
  },
  "slide_ledger": [{"id":"S4","role":"result","claim":"...","evidence_strength":"strong",
                    "bullets":[...],"notes":"...","source":{...}}],
  "qa": [{"question":"...","answer_points":["..."],"backup_slide":"B1"}],
  "editable_deck": {"path": "deck.pptx", "slides": 9, "notes": true},
  "exports": [{"path": "deck.pdf", "format": "PDF"}],
  "checks": {"validation":"pass","build":"pptx|fallback","export":"pass|unavailable"},
  "uncertainty": ["..."],
  "change_log": ["v1: 规划 9 页 + 2 页备用，按 12 分钟预算"]
}
```

同时交付：`talk_plan.json`、`deck_ir.json`、`deck.pptx`（python-pptx 缺失时为可编辑的 `deck.fodp`）、`deck.pdf` 与逐页 PNG 预览（可导出时）、`validation_report.json`、`build_report.json`、`export_report.json`、`check_report.json`。

## 4. 工作流程

### 步骤 1：定目标与听众
1. **报告目标**：写成一句可判断成败的话（"让评审接受结论强度"而不是"介绍我的研究"）。
2. **听众画像**：谁、已知什么、不知道什么、注意力能撑多久、他们最关心什么。
3. **取舍**：听众已知的内容压缩为一句话；未知但必要的内容给背景页。

### 步骤 2：时长与页数预算
- 页数上限：`min(task 上限, 时长 × 每页平均分钟)`；学术汇报建议每页 1–1.5 分钟。
- 预留问答：正式汇报按 `qa_min` 预留时间，不把正片排满。
- 校验会按备注字数估算讲述时长：超过设定 1.15 倍或低于 0.6 倍都会告警，据此增删页或改备注。

### 步骤 3：排叙事顺序
- 用"问题 → 方法 → 结果 → 局限 → 结论"为主干，按听众调整：
  - 评审/答辩：结论前置（先给结论，再给证据）；
  - 组会：按进展顺序，允许插入待讨论问题；
  - 会议报告：背景压缩，突出新意与结果；
  - 教学：加定义与示意，弱化方法细节。
- 叙事顺序写入 `talk_plan.narrative_order`，与页序一致。

### 步骤 4：每页一个主张 + 证据强度
- `claim`：一句话结论式标题（≤40 字），不是"结果分析"这类空标题。
- `evidence_strength`：标注该页主张的证据水平，并让措辞与之匹配。

| 取值 | 含义 | 措辞要求 |
| --- | --- | --- |
| `strong` | 多组独立证据、统计支持 | 可用"表明""证实" |
| `moderate` | 单组证据或缺少统计 | 用"提示""倾向于" |
| `weak` | 初步观察、样本有限 | 用"观察到""待验证" |
| `background` | 背景/共识，无需本工作证据 | 引用文献 |
| `none` | 过渡页、封面、致谢 | 不下结论 |

### 步骤 5：准备问答与备用页
至少覆盖四类追问，每条给 `answer_points` 或 `backup_slide`：

| 类别 | 典型问题 | 应对 |
| --- | --- | --- |
| 机制 | 为什么这样设计？ | 讲机制与替代方案对比 |
| 数据 | 样本量、重复次数、显著性？ | 给口径；材料没有就承认并写进局限 |
| 对照 | 与前人/基线比如何？ | 给对比表或引用原文献 |
| 局限 | 什么条件下不成立？ | 主动讲边界与下一步 |

`backup_slide` 必须指向真实存在的备用页 id（脚本会校验），备用页放在正片之后。

### 步骤 6：校验、构建、导出
```bash
python scripts/deckkit.py validate --ir /app/work/deck_ir.json --outdir /app/output --profile talk
python scripts/deckkit.py build    --ir /app/work/deck_ir.json --outdir /app/output
python scripts/deckkit.py export   --ir /app/work/deck_ir.json --outdir /app/output
python scripts/deckkit.py check    --ir /app/work/deck_ir.json --outdir /app/output
```
`--profile talk` 的额外检查：`meta.audience` 必填；必须有 `qa` 且每条有 `question` 与 `answer_points`/`backup_slide`；`backup_slide` 必须存在；缺 `question/method/result/conclusion` 角色告警；未标 `evidence_strength` 告警；讲述时长与设定不匹配告警。

`errors` 清零后再构建；导出失败按第 6 节处理。

### 步骤 7：结果与自查
按第 3 节写 `result.json`，逐条走 `references/self-check.md`。

## 5. 硬性规则

1. **一页一个主张**：不把两个结论塞进一页；页数不够时合并支撑页而不是合并结论。
2. **结论强度与证据匹配**：`evidence_strength` 与措辞、样本情况一致，不夸大。
3. **时长可讲完**：按备注估算的讲述时长落在设定时长的 0.6–1.15 倍内。
4. **问答可回答**：每条追问要么有可讲的要点，要么有备用页；材料没有的答案必须承认。
5. **所有页面可回溯**：每页与每条要点都有 `source.locator`；数值不得改写。
6. **诚实状态**：缺图、缺模板、导出失败、样本量未知分别说明。

## 6. 异常处理

| 情况 | 处理 |
| --- | --- |
| 时长不够 | 砍背景与细节，把支撑内容移入备用页与备注 |
| 时长富余 | 加背景铺垫或方法步骤，不加无证据的结论 |
| 材料未给样本量/统计 | 标注 `evidence_strength: moderate/weak`，并在局限页与 qa 中说明 |
| 备用页过多 | 按被问概率排序，只保留高概率问题对应页 |
| 缺图 | 用编号+图注占位，在 `figure.substitute` 写明替代方案，并写进 `uncertainty` |
| 导出失败 | 记录 soffice 报错与可复现命令，交付 pptx + 说明 |

## 7. 最小调用示例（示例，非正式案例结果）

```bash
python scripts/deckkit.py all --ir examples/minimal_talk_ir.json --outdir /tmp/example_out --profile talk
```
示意输出（**示例**）：`validation_report.json` 中 `errors: []`、`counts.qa: 4`、`estimated_speaking_min` 落在设定时长区间内。字段示例见 `examples/expected_result_example.json`。

## 8. 限制与维护

- 讲述时长按备注字数估算（默认 130 字/分钟，可用 `limits.words_per_minute` 调整），真实语速因人而异。
- 听众注意力与背景判断依赖 `task.md` 给出的信息，材料不足时按"跨学科听众"保守处理并写进 `uncertainty`。
- 改动脚本后必须重跑示例自测，确认 `errors=0` 且时长估算仍在区间内。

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
