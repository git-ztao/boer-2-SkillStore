# 自查清单（学术汇报内容组织）

## A. 任务完成度
- [ ] 读的是 `case.json` / `task.md` 与材料的实际内容
- [ ] 场合、听众、时长、页数上限、导出格式均已满足
- [ ] `result.json` 含 `case_id` 与 `output_contract` 全部字段
- [ ] 产物在 `/app/output`

## B. 目标与听众
- [ ] `talk_plan.goal` 是一句可判断成败的话
- [ ] 听众画像写清 who / knows / lacks / attention_span
- [ ] 背景页只铺垫共识，未重复听众已知内容
- [ ] 材料未说明听众时已按保守假设处理并写入 `uncertainty`

## C. 时长与页数
- [ ] 页数 ≤ 任务上限，且与时长预算自洽
- [ ] 预留了问答时间（`qa_min`），正片未排满
- [ ] 按备注估算的讲述时长落在设定时长 0.6–1.15 倍内

## D. 叙事与主张
- [ ] 叙事顺序与页序一致，主线页（问题/方法/结果/结论）齐全
- [ ] 每页一个主张，标题为结论式而非空标题
- [ ] 每页标注 `evidence_strength`，且措辞强度与证据匹配
- [ ] 数值、单位、结论表述与材料一致，未改写

## E. 问答与备用页
- [ ] `qa` 覆盖机制/数据/对照/局限四类
- [ ] 每条问答有 `answer_points` 或 `backup_slide`
- [ ] 所有 `backup_slide` 指向真实存在的备用页
- [ ] 材料没有的答案写明"未给出"及补做计划，未现场编造

## F. 可核验与诚实性
- [ ] `deck_ir.json` 可复跑出同一结构
- [ ] `validation_report.json` errors 为 0，warnings 逐条处理
- [ ] 缺图、缺模板、导出失败、样本量未知分别说明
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
