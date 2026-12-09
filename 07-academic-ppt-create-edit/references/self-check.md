# 自查清单（学术 PPT 生成与编辑）

## A. 任务完成度
- [ ] 读的是 `case.json` / `task.md` 与材料的实际内容
- [ ] 受众、时长、页数上限、模板、导出格式均已满足
- [ ] `result.json` 含 `case_id` 与 `output_contract` 全部字段
- [ ] 产物在 `/app/output`

## B. 内容正确性
- [ ] 每页一个主张，要点 ≤5 条且为可讲述短语
- [ ] 数值、单位、术语、结论强度与原文一致
- [ ] 扩写新增内容均有 `source.locator`
- [ ] 图表引用 `ref` 均可在台账中解析
- [ ] 换语言后术语、单位、数值未变

## C. 编辑与版本
- [ ] 有 `edit_ops` 的页都有 `edit_log`
- [ ] `versions` 每项都有 `changes` 与 `reason`
- [ ] 已生成 `version_diff.json`，差异与实际改动一致
- [ ] 未出现"在坏版本上叠改"，必要时已回退

## D. 图表
- [ ] 每张图写明 `cite` / `redraw` 决策与理由
- [ ] 重绘图给出 `redraw_source`，未凭空重绘
- [ ] 缺图已用编号+图注占位并写进 `uncertainty`

## E. 模板与导出
- [ ] 模板的主题字体、配色、页脚未被覆盖
- [ ] 文字未溢出（`check_report.json` 的 `overflow_risk` 已处理）
- [ ] 导出 PDF 字体未替换、版面未崩
- [ ] 源文件可逐页编辑；导出件与源文件同源

## F. 可核验与诚实性
- [ ] `deck_ir.json` 可复跑出同一版式
- [ ] `validation_report.json` errors 为 0，warnings 逐条处理
- [ ] 无法提取的图、缺失模板、导出失败分别说明
- [ ] `change_log` 记录每轮修改及依据；`status` 与实际一致

## v2 增补核对项
- [ ] 导出件同时含 PNG 与 PDF（或逐页 PNG 预览），`export_report.json` 记录了实际使用的转换器
- [ ] 转换器缺失时如实写 `unavailable`/`partial`，并给出可复现命令，没有伪造预览图
- [ ] 若做了编辑：`edit_report.json` 中每条 op 都有 before/after，且源版本文件仍保留可回退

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
