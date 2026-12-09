# boer-2-SkillStore

玻尔（play.bohrium.com）郑州大学分站赛·第二期「科研绘图与学术 PPT」九个赛题的 Skill 作品集合。每个子目录是一个独立、可提交的 Skill 项目。

| 目录 | 赛题 | 核心脚本 | 自测 |
| --- | --- | --- | --- |
| `01-scientific-schematic` | 科研示意图生成与编辑 | `scripts/schemakit.py` | errors=0 |
| `02-scientific-data-chart` | 科研数据图表生成与编辑 | `scripts/chartkit.py` | errors=0 |
| `03-bio-mechanism-pathway` | 生物机制图与通路图 | `scripts/pathwaykit.py` | errors=0 |
| `04-apparatus-tech-route` | 实验装置图与技术路线图 | `scripts/apparatuskit.py` | errors=0 |
| `05-graphical-abstract` | 可编辑的 Graphical Abstract | `scripts/gakit.py` | errors=0 |
| `06-paper-to-academic-ppt` | 论文转学术 PPT | `scripts/deckkit.py --profile paper` | errors=0 |
| `07-academic-ppt-create-edit` | 学术 PPT 生成与编辑 | `scripts/deckkit.py --profile edit` | errors=0 |
| `08-academic-talk-organization` | 学术汇报内容组织 | `scripts/deckkit.py --profile talk` | errors=0 |
| `09-ppt-template-fit` | 学术 PPT 模板与格式适配 | `scripts/deckkit.py --profile template` | errors=0 |

## 目录结构（每个赛题相同）

```
<赛题目录>/
├── SKILL.md                     # 技能说明（YAML frontmatter: name / description）
├── SUBMISSION.md                # 好任务 / 好作品 / 好效果（06–09 必交）
├── GITHUB_URL.txt               # 本目录的 GitHub 链接
├── scripts/                     # 仅用 Python 标准库的校验/构建/导出工具
├── references/                  # 规则与自查清单
└── examples/                    # 最小示例输入与输出字段示例（均标注 EXAMPLE ONLY）
```

## 自测

```bash
python 01-scientific-schematic/scripts/schemakit.py all \
  --ir 01-scientific-schematic/examples/minimal_ir.json --outdir /tmp/out01

python 06-paper-to-academic-ppt/scripts/deckkit.py all \
  --ir 06-paper-to-academic-ppt/examples/minimal_deck_ir.json --outdir /tmp/out06 --profile paper
```

脚本仅依赖 Python 标准库；缺少 python-pptx / soffice / cairosvg 时走降级路径并如实标记，不伪造产物。
v2：绘图四题导出同时产出 PNG+PDF（cairosvg → inkscape → rsvg-convert → soffice → 无头浏览器），并新增 `edit` 源保留式编辑；PPT 四题按模板版式与占位符构建、导出 PDF + 逐页 PNG 预览，python-pptx 缺失时降级为可编辑 `deck.fodp`。

## 说明

- 所有 `examples/` 下的文件均为**示意示例**（虚构论文/模板），用于演示字段结构与调用方式，不是任何正式案例的材料或答案。
- 每个赛题目录自包含，不跨目录依赖。
