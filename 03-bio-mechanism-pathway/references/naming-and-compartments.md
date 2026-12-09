# 命名规范与区室约束（机制图）

## 1. 实体类别词表（`kind`）

| kind | 含义 | 图上写法建议 |
| --- | --- | --- |
| `gene` | 基因 / 位点 / 转录本 | 符号大写（人/小鼠），必要时斜体（在 SVG 中用 `font-style: italic`） |
| `protein` | 蛋白 | 符号大写；与基因同名时必须加限定（如 "TP53 protein"） |
| `complex` | 蛋白复合物 | 用 `A–B` 形式，成员写在 `members` 或 label 中 |
| `receptor` | 受体（跨膜） | 必须位于膜区室 |
| `ligand` | 配体 | 通常位于胞外 |
| `metabolite` / `small_molecule` | 代谢物 / 小分子药物 | 写全称或通用缩写 |
| `rna` | RNA（mRNA/miRNA/lncRNA） | 标明类型 |
| `cell_type` | 细胞类型 | 用于组织/细胞层级图 |
| `compartment` | 亚细胞区室 | 一般作为区室带而不是节点 |
| `process` | 过程（转录、凋亡、迁移等） | 用动词短语 |
| `phenotype` | 表型 / 结局 | 放在通路末端 |

## 2. 命名归一规则

1. **基因 vs 蛋白必须区分**。同一符号不能同时作为 `gene` 和 `protein` 出现（校验判 error）。处理方式：
   - 分别建两个实体，用 `label` 区分（如 `TP53 gene` / `TP53 protein`）；
   - 或只保留材料中实际讨论的那一层，并在 `change_log` 说明取舍。
2. **物种前缀**：跨物种同名符号（如 `TP53` / `Trp53`）必须写 `species`；人用 `Homo sapiens`，小鼠 `Mus musculus`。
3. **同义名与旧名**：写进 `aliases: [{name, source}]`；图上只画规范名，旧名进图注或 `change_log`。
4. **复合物与家族成员**：复合物写清成员；家族成员（`AKT1/2/3`）不要画成一个"AKT"节点，除非材料本身就是泛指。
5. **ID 与来源**：若材料或数据库给出 UniProt/Ensembl/Entrez ID，写进 `external_ids`，便于复核。
6. **不要造名**：材料里没有的基因名、蛋白名、浓度、时间点一律不写。

## 3. 区室约束

| 区室 kind | 说明 | 约束 |
| --- | --- | --- |
| `extracellular` | 细胞外 | 配体、分泌因子 |
| `membrane` | 细胞膜 | 受体、跨膜蛋白、通道；渲染为双线带 |
| `cytoplasm` | 细胞质 | 胞内信号蛋白 |
| `organelle` | 细胞器（线粒体、内质网等） | 可细分命名 |
| `nucleus` | 细胞核 | 转录因子、基因 |
| `secretion` | 分泌/胞吐 | 输出端 |
| `tissue` | 组织/器官层级 | 用于多细胞图 |

规则：
- `kind=receptor` 或 `transmembrane=true` 的实体**必须**位于 `membrane` 区室，否则校验判 error。
- 关系跨区室时（如胞质→核），优先用 `transports` 表示位置变化，不要直接画一条跨区室长箭头代替转运过程。
- 区室顺序按上表自上而下排列（胞外→膜→胞质→细胞器→核→分泌→组织）；未声明 `kind` 的区室排在最后。

## 4. 关系语义（`type`）

| type | 含义 | 线型 | 端点 |
| --- | --- | --- | --- |
| `activates` | 激活 / 促进 | 实线 | 箭头 |
| `inhibits` | 抑制 / 阻断 | 实线 | T 形横杠 |
| `binds` | 结合 | 虚线 | 空心圆 |
| `phosphorylates` / `ubiquitinates` / `acetylates` | 修饰 | 实线 | 菱形 |
| `cleaves` | 切割 | 实线 | 箭头 |
| `degrades` | 降解 | 点线 | T 形横杠 |
| `recruits` | 募集 | 虚线 | 箭头 |
| `transports` | 转运 / 定位变化 | 虚线 | 箭头 |
| `transcribes` / `translates` | 转录 / 翻译 | 实线 | 箭头 |
| `regulates` | 调控（方向未定） | 点线 | 箭头 |
| `unknown` | 关系未明 | 虚线 | `?` |

补充规则：
- **反馈环**：成环的关系必须设 `feedback=true` 并写 `feedback_note`（反馈条件/时间尺度）；未标注的环会被判 error（这通常意味着方向写反了）。
- **证据强度** `evidence_strength`：`high/medium/low/unknown`；`low/unknown` 的边用灰色。
- **图例**必须覆盖实际用到的全部关系类型，且不包含未使用的类型。
