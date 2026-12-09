# 自查清单（图形摘要）

## A. 任务完成度
- [ ] 读的是 `case.json` / `task.md` 与材料的实际内容
- [ ] 画布尺寸、导出格式符合任务要求
- [ ] `result.json` 含 `case_id` 与 `output_contract` 全部字段
- [ ] 产物在 `/app/output`

## B. 四要素与叙事
- [ ] 问题 / 方法 / 结果 / 结论四个面板齐全
- [ ] `reading_order` 是全部面板的排列，且顺序正确
- [ ] 每个面板只有一个主张（`headline`）
- [ ] 结论与核心结果一致，未夸大

## C. 正确性
- [ ] 每个要点、实体、数值都有 `source.locator`
- [ ] 关键数值的数值与单位与原文一致，未取整或改写
- [ ] 换算值标了 `derived` 并说明换算方式
- [ ] 实体名称、空间/因果关系与材料一致
- [ ] 编码通道含义与数据一致，图例覆盖全部使用通道

## D. 版面与可编辑
- [ ] `layout_report.json` 的 `overflow` 为空
- [ ] `caption_only` 的内容没有上图
- [ ] `check_report.json` 中 `svg.editable_text` 为 true
- [ ] 图层与 id 语义化（`layer-*` / `panel-*` / `kn-*`）

## E. 可核验与诚实性
- [ ] `ga_ir.json` 可复跑出同一张图
- [ ] `validation_report.json` errors 为 0，warnings 已逐条处理
- [ ] 材料缺关键数值、实体歧义、字体缺失、导出失败分别说明
- [ ] `change_log` 记录取舍与修改依据；`status` 与实际一致

## v2 增补核对项
- [ ] 导出件同时含 PNG 与 PDF（或逐页 PNG 预览），`export_report.json` 记录了实际使用的转换器
- [ ] 转换器缺失时如实写 `unavailable`/`partial`，并给出可复现命令，没有伪造预览图
- [ ] 若做了编辑：`edit_report.json` 中每条 op 都有 before/after，且源版本文件仍保留可回退
