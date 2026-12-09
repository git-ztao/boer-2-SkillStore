# 自查清单（数据图表）

## A. 任务完成度
- [ ] 读的是 `case.json` / `task.md` 与源数据文件的实际内容
- [ ] 图型、面板数、导出格式符合任务要求
- [ ] `result.json` 含 `case_id` 与 `output_contract` 全部字段
- [ ] 产物在 `/app/output`，中间件在 `/app/work`

## B. 数值正确性
- [ ] `validation_report.json` 的 `errors` 为 0，`checked_cells` > 0
- [ ] `glyph_ledger.json` 中 `matches_source` 无 false
- [ ] 单位、量级、符号与源数据一致
- [ ] 轴标签含单位；刻度范围未误导（柱状图 y 轴从 0 起或已标注）
- [ ] 科学实体名称（基因/蛋白/物种/化合物）拼写正确

## C. 标注完整性
- [ ] 图例项数 = 系列数，且名称一一对应
- [ ] 误差线含义（SD/SEM/CI）已声明
- [ ] 样本量 n 已声明
- [ ] 显著性标记有 `between` + `symbol`，尽量有 `p` 与检验方法
- [ ] 图注/标题与数据表一致

## D. 可编辑与导出
- [ ] 矢量源文件文字可编辑（`check_report.json` 中 `editable_text` 为 true）
- [ ] PNG 像素尺寸 ≈ 画布毫米 × dpi / 25.4
- [ ] PDF 为矢量且字体尽量嵌入
- [ ] 导出件与源文件同源生成，未手工改图

## E. 可核验与诚实性
- [ ] `chart_ir.json` 可复跑出同一张图
- [ ] `change_log` 记录每处修改及依据
- [ ] 渲染器/字体/数据缺项等问题写入 `uncertainty`
- [ ] `status` 与实际完成度一致
- [ ] 未提交预制答案或冒充正式案例结果的示例

## v2 增补核对项
- [ ] `chart.svg` / `chart.png` / `chart.pdf` 三件齐备，`render_report.json` 记录了实际使用的渲染器与转换器
- [ ] 转换器缺失时如实写 `unavailable`/`partial` 并给出可复现命令，没有伪造预览图
- [ ] 若做了编辑：`edit_report.json` 中每条 op 都有 before/after，源版本文件仍保留可回退，且 `ledger` 的 `mismatch` 仍为 0
