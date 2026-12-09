# 自查清单（学术 PPT 模板与格式适配）

## A. 任务完成度
- [ ] 读的是 `case.json` / `task.md` 与模板文件的实际内容
- [ ] 页数、导出格式符合任务要求
- [ ] `result.json` 含 `case_id` 与 `output_contract` 全部字段
- [ ] 产物在 `/app/output`

## B. 模板与版式
- [ ] `meta.template` 声明了路径或 `provided_by_case`
- [ ] 版式清单与模板实际版式一致
- [ ] 每页 `layout` 都取自模板版式列表
- [ ] 每页声明 `placeholders`，内容确实写入对应占位符
- [ ] 未覆盖母版的标题样式、主题字体、配色与页脚
- [ ] `master_inherited: false` 的页已写明原因与补救方式

## C. 样式与批量一致性
- [ ] 西文字体、中文字体、标题字号、正文字号全册统一
- [ ] 配色只使用模板调色板
- [ ] 页脚文本与位置全册一致
- [ ] 页码规则统一且连续（封面是否编号已写进 `page_number_rule`）
- [ ] 图注字号与位置统一

## D. 图表
- [ ] 图片等比缩放（`aspect_locked: true`），无拉伸、无关键信息裁切
- [ ] 重绘图给出 `redraw_source`
- [ ] 图注保留原编号与原图注文字
- [ ] 缺图已用编号+图注占位并写入 `uncertainty`

## E. 导出与渲染一致性
- [ ] 导出页数与源文件一致
- [ ] 字体未被替换（font-discovery 已确认）
- [ ] 文字未溢出占位符（`check_report.json` 的 `overflow_risk` 已处理）
- [ ] 页脚、页码、图片比例在导出件中与源文件一致
- [ ] 导出件由源文件生成，未手工修改

## F. 可核验与诚实性
- [ ] `deck_ir.json` 可复跑出同一版式
- [ ] `validation_report.json` errors 为 0，warnings 逐条处理
- [ ] 模板缺失、字体替换、导出失败分别说明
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
