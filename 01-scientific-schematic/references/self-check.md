# 自查清单（示意图）

交付前逐条核对，**任何一条不过都要在 `result.json` 里说明**，不能默认通过。

## A. 任务完成度
- [ ] 读的是 `/input/case.json` 与 `task.md` 的实际内容，不是文件名推断
- [ ] 任务要求的图型、面板数、导出格式都已产出
- [ ] `result.json` 含 `case_id` 与 `output_contract` 的全部字段
- [ ] 产物已写入 `/app/output`，中间文件留在 `/app/work`

## B. 结果正确性
- [ ] 每个实体都有 `source.locator`，且能在材料中定位
- [ ] 每条关系的方向与材料一致；材料未写方向的用 `unknown`
- [ ] 激活/抑制未混用；同一对实体没有同时激活与抑制
- [ ] 数值、单位、时间点与材料逐字一致（未取整、未改写）
- [ ] 图中没有材料里不存在的名称（基因名、浓度、单位等）

## C. 结果完整性
- [ ] 实体、关系、分组、图例、面板编号、必要标注齐全
- [ ] 图例覆盖全部实际用到的关系类型，且无多余项
- [ ] 可编辑源文件（SVG）与导出件（PNG/PDF）同时交付
- [ ] 导出件尺寸/分辨率符合目标场景

## D. 可核验性
- [ ] `figure_ir.json` 可复跑出同一张图
- [ ] `validation_report.json` 的 errors 为 0，warnings 已逐条处理或解释
- [ ] `layout_report.json` 的 overflow / overlaps 已处理
- [ ] `change_log` 记录了每一处取舍与修改依据

## E. 可靠性与诚实性
- [ ] 转换器/字体缺失等环境问题已写入 `uncertainty`
- [ ] 材料缺失、无法判断、运行失败三类问题**分别**说明
- [ ] `status` 与实际完成度一致（不要用 `complete` 掩盖缺口）
- [ ] 未提交任何预制答案或冒充正式案例结果的示例

## v2 增补核对项
- [ ] 导出件同时含 PNG 与 PDF（或逐页 PNG 预览），`export_report.json` 记录了实际使用的转换器
- [ ] 转换器缺失时如实写 `unavailable`/`partial`，并给出可复现命令，没有伪造预览图
- [ ] 若做了编辑：`edit_report.json` 中每条 op 都有 before/after，且源版本文件仍保留可回退
