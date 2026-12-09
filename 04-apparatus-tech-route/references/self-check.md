# 自查清单（装置图 / 流程图 / 技术路线图）

## A. 任务完成度
- [ ] 读的是 `case.json` / `task.md` 与材料的实际内容
- [ ] 任务要求的图型（装置/流程/技术路线）与导出格式已产出
- [ ] `result.json` 含 `case_id` 与 `output_contract` 全部字段
- [ ] 产物在 `/app/output`

## B. 实体与连接正确性
- [ ] 每个部件有 `source.locator`，名称与数量与材料一致
- [ ] 每条连接的端点、接口、流向类型与材料一致
- [ ] 没有凭空补齐的管路或接口
- [ ] 关键参数（温度/流量/型号等）与材料一致，未取整或改写
- [ ] 分流、合流、回流、废料出口表达清楚，无断头箭头、无反向箭头

## C. 步骤与阶段
- [ ] 步骤编号唯一，且与正文顺序（`text_order`）一致，可逐条对照
- [ ] 并行支路已声明，未画成先后
- [ ] 循环回流目标早于自身；终止条件已标注
- [ ] 阶段有目标与产出；阶段依赖为 DAG，无循环依赖

## D. 图例与可编辑性
- [ ] 图例覆盖全部实际流向类型，无多余项
- [ ] 同名部件已加编号或限定词区分
- [ ] `check_report.json` 中 `svg.editable_text` 为 true
- [ ] 图层与 id 语义化（`layer-*` / `unit-*` / `conn-*` / `step-*` / `phase-*`）

## E. 可核验与诚实性
- [ ] `apparatus_ir.json` 可复跑出同一张图
- [ ] `validation_report.json` errors 为 0，warnings 已逐条处理
- [ ] `layout_report.json` 的 overflow / overlaps 已处理
- [ ] 参数缺失、描述歧义、接口冲突、字体缺失、导出失败分别说明
- [ ] `change_log` 记录取舍与修改依据；`status` 与实际一致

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
