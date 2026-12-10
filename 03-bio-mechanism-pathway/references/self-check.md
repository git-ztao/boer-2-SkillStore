# 自查清单（机制图 / 通路图）

## A. 任务完成度
- [ ] 读的是 `case.json` / `task.md` 与材料的实际内容
- [ ] 通路类型、区室、导出格式符合任务要求
- [ ] `result.json` 含 `case_id` 与 `output_contract` 全部字段
- [ ] 产物在 `/app/output`

## B. 科学正确性
- [ ] 每个实体有 `source.locator`，符号、类别、物种与材料一致
- [ ] 基因与蛋白未混用；复合物成员写清；家族成员未擅自合并
- [ ] 别名/旧名记录在 `aliases` 并给出来源
- [ ] 激活/抑制/结合/修饰/转运/转录等类型与材料措辞对应
- [ ] 方向与材料一致；材料未写方向的用 `unknown`
- [ ] 反馈环已标注 `feedback` 与 `feedback_note`
- [ ] 受体/跨膜实体位于膜区室；跨区室过程用 `transports` 表达

## C. 完整性与图例
- [ ] 实体、关系、并行分支、反馈环齐全
- [ ] 图例覆盖全部实际关系类型，且无多余项
- [ ] 数据编码（颜色/线宽/大小）含义、来源、分箱范围已声明，且与实体 `data_value` 一致
- [ ] 必要的单位、比例尺、条件标签已标注

## D. 可编辑与导出
- [ ] `check_report.json` 中 `svg.editable_text` 为 true
- [ ] 图层与节点/关系 id 语义化（`layer-*` / `ent-*` / `rel-*`）
- [ ] 导出件尺寸/分辨率符合目标场景；缺失时如实写 `unavailable`
- [ ] 导出件与源文件同源生成

## E. 可核验与诚实性
- [ ] `pathway_ir.json` 可复跑出同一张图
- [ ] `validation_report.json` errors 为 0，warnings 已逐条处理
- [ ] `layout_report.json` 的 overflow / overlaps 已处理
- [ ] `change_log` 记录取舍与修改依据
- [ ] 材料缺失、名称歧义、导出失败分别说明；`status` 与实际一致

## v2 增补核对项
- [ ] 导出件同时含 PNG 与 PDF（或逐页 PNG 预览），`export_report.json` 记录了实际使用的转换器
- [ ] 转换器缺失时如实写 `unavailable`/`partial`，并给出可复现命令，没有伪造预览图
- [ ] 若做了编辑：`edit_report.json` 中每条 op 都有 before/after，且源版本文件仍保留可回退
