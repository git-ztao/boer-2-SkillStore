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

## P0 核对项
- [ ] `result.json` 含 `gain_evidence`，且每条都能对应到报告里的可核对数字
- [ ] 脚本导出不可用时，已改用 office-renderer / browser-automation / pdf-render-tool 并真实落盘预览
- [ ] 产物路径与 `exports` / `previews` 一致，没有把不存在的文件写进结果
- [ ] 已读取并复用 `assets/` 中的预设（色板/主题/版式映射），未与任务硬性要求冲突

## 平台契约核对项（output_contract）
- [ ] `result.json` 根字段含 `case_id / status / editable_source / export_artifact / content_map / compliance_checks / exceptions`，且与 `case.json.output_contract` 完全一致（不缺失、不改名）
- [ ] 导出件与逐页预览路径真实存在，且与 `export_artifact` 记录一致
- [ ] `compliance_checks.pixel_inspection` 已填写，且确实查看过渲染出的 PNG/PDF
- [ ] `exceptions` 分别写明：材料缺失 / 无法判断 / 运行失败 / 导出降级，不混成一句
- [ ] （PPT 题）`/app/output/presentation.pptx` 存在且可编辑；`plan_record.json`、`claim_source_record.json`、`time_record.json`、`change_record.json` 齐备
- [ ] （绘图题）可编辑 SVG + PNG + PDF 齐备；案例要求编辑时存在 `edit_report.json`
