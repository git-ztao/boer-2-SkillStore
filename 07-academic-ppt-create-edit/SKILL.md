---
name: academic-ppt-create-edit
description: 生成并多轮编辑可编辑的学术演示稿。以页级中间表示驱动“生成—编辑—迭代”，用脚本校验页序与叙事角色、要点密度、图表引用与重绘依据、编辑操作留痕与版本可比对，再生成可编辑 pptx 与导出件。适用于需要按指令压缩/扩写/换受众/换语言改写页面，并能在多轮修改后回到上一版的场景。
---

# 学术 PPT 生成与编辑 Skill

## 1. 用途与适用条件

**用途**：把同一份研究材料"翻译"成幻灯片，并在多轮修改中保持内容准确、版式不塌、版本可回退。

**适用**：学术页面生成、内容编辑（压缩/扩写/换受众/换语言）、图表插入与重绘、演示稿迭代、模板约束下的成稿与导出。

**不适用**：论文精读与文献综述；科研绘图的数据可视化算法本身；学术写作的文字润色；PPT 软件本身的开发。

**判断做对的标准**：交付一版可打开的学术演示稿（页数、页序、每页叙事角色、演讲备注、导出件齐备）；页面数字、图表、图注、引用编号与原文一致；源文件、页级金标准、导出件、逐页 diff、运行日志与版本记录可支撑他人复核复跑。

## 2. 运行环境与输入

- 输入 `/input/case.json` 与同目录 `task.md`，**读实际文件**。
- 工作目录 `/app/work`，交付目录 `/app/output`。
- 自带 `scripts/deckkit.py`（仅标准库；本赛题用 `--profile edit`）：`validate / build / export / check / diff / all`。
- python-pptx 可用时生成 `deck.pptx`；不可用时降级为 `deck.md` + `deck.html` 并如实标记。
- 预算约 64 次模型请求 / 900 秒 / 单次 16384 token：先落盘再优化。

## 3. 输出契约

`/app/output/result.json` 必须含 `case_id` 与 `case.json` 中 `output_contract` 的全部字段。缺省字段集：

```json
{
  "case_id": "...",
  "status": "complete | partial | failed",
  "editable_deck": {"path": "deck.pptx", "slides": 10, "notes": true},
  "exports": [{"path": "deck.pdf", "format": "PDF"}],
  "slide_ledger": [{"id":"S3","role":"method","claim":"...","bullets":[...],
                    "edit_ops":["compress","audience:reviewer"],"edit_log":["v2: 面向评审压缩为 3 条要点"],
                    "source":{...}}],
  "versions": [{"version":"v2","changes":["S3 要点由 5 条压缩为 3 条"],"reason":"评审版时长从 15 分钟压到 10 分钟"}],
  "figure_policy": [{"ref":"Fig. 2","decision":"redraw","redraw_source":"论文表1数据","reason":"原图为位图无法取数"}],
  "checks": {"validation":"pass","build":"pptx|fallback","export":"pass|unavailable"},
  "uncertainty": ["..."],
  "change_log": ["v1 生成 10 页", "v2 压缩方法页并把细节移入备注"]
}
```

同时交付：`deck.pptx`（或降级文件）、`deck_ir.json`、`deck.pdf`（可导出时）、`version_diff.json`（多轮迭代时）、`validation_report.json`、`build_report.json`、`export_report.json`、`check_report.json`。

## 4. 工作流程

### 步骤 1：生成（从材料到骨架）
1. 读 `task.md`：确认受众、时长、页数上限、模板、导出要求。
2. 建图表台账（`figures`：编号、图注、位置、是否可提取、是否可取数）。
3. 规划页序与每页叙事角色，写唯一主张（`claim`）与 ≤5 条要点，每条挂来源。

### 步骤 2：校验
```bash
python scripts/deckkit.py validate --ir /app/work/deck_ir.json --outdir /app/output --profile edit
```
本 profile 额外检查：
- 有 `edit_ops` 的页必须有 `edit_log`（改了什么、为什么）；
- `versions` 中每个版本必须有 `changes` 与 `reason`（无版本记录给 warning）；
- 其余通用检查：缺主张/来源、引用台账外的图、数值未在原文出现、备注复述页面、页数超限、要点超密。

`errors` 清零后才构建。

### 步骤 3：构建与导出
```bash
python scripts/deckkit.py build  --ir /app/work/deck_ir.json --outdir /app/output
python scripts/deckkit.py export --ir /app/work/deck_ir.json --outdir /app/output
python scripts/deckkit.py check  --ir /app/work/deck_ir.json --outdir /app/output
```
模板、字体、导出失败按第 6 节处理；不要伪造产物。

### 步骤 4：编辑（按指令改页）
支持的编辑操作（写进页的 `edit_ops`，并记 `edit_log`）：

| 操作 | 做法 | 不变量 |
| --- | --- | --- |
| `compress` | 合并要点、删支撑性细节，细节移入备注 | 主张与数值不变 |
| `expand` | 补充背景或方法步骤 | 新增内容必须有来源 |
| `audience:<谁>` | 调整背景铺垫与术语解释比例 | 术语、符号与论文一致 |
| `language:<语种>` | 翻译页面文字 | 术语与单位不变，数字不变 |
| `figure:insert/redraw/cite` | 插图、重绘或仅引用原图 | 重绘必须给 `redraw_source` |
| `reorder` | 调整页序 | 主线仍成立，引用编号仍对应 |

编辑规则见 `references/edit-operations.md`。

### 步骤 5：迭代与版本
1. 每轮修改前先保存上一版 IR 与 pptx（`deck_v1.pptx`）。
2. 用 `diff` 生成逐页差异：
```bash
python scripts/deckkit.py diff --ir v1.json --ir-b v2.json --outdir /app/output
```
3. `versions` 里记录本轮 `changes` 与 `reason`；改坏时按版本回退。

### 步骤 6：结果与自查
按第 3 节写 `result.json`，逐条走 `references/self-check.md`。

## 5. 硬性规则

1. **改页不改事实**：压缩、换受众、换语言都不能改数值、单位、术语与结论强度。
2. **新增内容必须有来源**：扩写时每条新要点都要挂 `source.locator`。
3. **图表决策要写明**：重绘还是引用原图，为什么，重绘数据来自哪里。
4. **每轮修改留痕**：有 `edit_ops` 必有 `edit_log`，有版本必有 `changes` + `reason`。
5. **不改坏母版**：不动模板的主题字体、配色与页脚；局部改页不牵连其他页。
6. **诚实状态**：无法取数的图、缺失的模板、失败的导出分别说明。

## 6. 异常处理

| 情况 | 处理 |
| --- | --- |
| 论文缺图 | 用编号+图注占位，并在 `figure.substitute` 写明替代方案；或按数据重绘（给 `redraw_source`） |
| 图片为位图无法取数 | 只能引用原图；重绘需另找数据表 |
| 模板槽位不足 | 减少要点或改用两栏版式，记入 `change_log` |
| 字体缺失 | 换可用字体并记录 |
| 页数超限 | 合并支撑页，细节移入备注或备用页 |
| 导出失败 | 记录 soffice 报错与可复现命令；交付 pptx + 说明 |

## 7. 最小调用示例（示例，非正式案例结果）

```bash
python scripts/deckkit.py all --ir examples/minimal_deck_ir.json --outdir /tmp/example_out --profile edit
python scripts/deckkit.py diff --ir examples/minimal_deck_ir.json --ir-b examples/minimal_deck_ir_v2.json --outdir /tmp/example_out
```
示意输出（**示例**）：`validation_report.json` 中 `errors: []`；`version_diff.json` 列出 v1→v2 的逐页字段变化。字段示例见 `examples/expected_result_example.json`。

## 8. 限制与维护

- 换语言编辑不做机器翻译质量保证，只保证术语、单位、数值不变。
- 页数 > 30 时建议按"主线 + 备用页"分层。
- 改动脚本后必须重跑示例自测，确认 `errors=0` 且 diff 结果符合预期。
