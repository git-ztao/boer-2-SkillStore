# 基础 Agent 直接做 vs 本 Skill（增益证据依据）

本文件给 `result.json.gain_evidence` 提供可核对的对照依据：左列是"不做校验、直接让基础 Agent 画图"最常出现的失败，右列是本 Skill 的拦截点与可核对证据。

| 常见失败（基础 Agent） | 本 Skill 的拦截点 | 可核对证据 |
| --- | --- | --- |
| 图中出现材料里没有的实体/关系/数值 | `validate` 强制每个实体与关系带 `source.locator`，缺来源即 error | `validation_report.json` 的 `errors` 与 `entity_ledger` 的来源覆盖率 |
| 激活/抑制方向凭常识补齐 | 关系方向必须来自材料，未写则用 `unknown` 并标注 | `relation_ledger` 的 `evidence_strength` 与 `uncertainty` |
| 同一对实体既激活又抑制 | `validate` 报矛盾，禁止私自选一个 | `validation_report.json` 的矛盾 error |
| 图例与实际图元对不上 | 图例 `maps_to` 必须与实际关系类型一一对应 | `legend_mapping` 与校验 warnings |
| 文字溢出、节点重叠、标签压线 | `layout` 产出 `overflow` / `overlaps`，需处理后重渲染 | `layout_report.json` |
| 导出后文字被转曲，改不了 | 源文件保持 `<text>`，`check` 校验 `editable_text` | `check_report.json` |
| 只有位图截图，没有可编辑源 | 强制交付分层 SVG + IR + 导出件 | `result.json.editable_source` 与 `export_artifact` |
| 改一处就整张重画，风格漂移 | `edit` 子命令做源保留式局部改写 | `edit_report.json` 的 before/after |

## 写 `gain_evidence` 的要求
- 每条都要能指回某个报告字段或文件，不要写主观形容词。
- 数字用"分子/分母"形式（如 `entities_with_source: 6/6`）。
- 没拦住就写空数组，并在 `uncertainty` 说明原因。
