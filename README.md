# reproducible-statistics

一个面向科研数据分析的 Agent Skill：**给出结果，也保留计算依据**。

针对带缺失值、异常值、重复记录的实验测量表、临床随访表、组学结果表、问卷导出和 SQLite 数据库查询结果，提供一套可复核、可复跑的统计分析工作流。

## 解决的问题

科研统计的常见错误：缺失值当 0、异常值不识别、重复记录放大样本量、三组数据套两样本 t 检验、不检验正态性与方差齐性、只报 p 值不报效应量与置信区间、多重比较不校正、代码换机器就报错、字段单位全程不交代。本 Skill 把这些误用固化成"必须按顺序执行 + 每步留证据"的流程。

## 内容

| 文件 | 作用 |
|-|-|
| `SKILL.md` | Skill 本体：触发条件、核心原则、八步标准工作流、异常处理速查、运行约定 |
| `scripts/profile_data.py` | 原始数据只读快照（校验和、形状、dtype、样例） |
| `scripts/audit_data.py` | 缺失值 / 异常值（IQR + 稳健 z）/ 重复记录审计 |
| `scripts/describe.py` | 描述统计，标注口径（ddof）与单位，含正态性判断 |
| `scripts/infer.py` | 按假设检验自动选方法，效应量 + bootstrap CI + Holm 校正 |
| `scripts/db_audit.py` | SQLite 表/字段/类型/单位线索/NULL/主键重复审计 |
| `references/method_selection.md` | 检验方法选择决策树 |
| `references/effect_size.md` | 效应量 / 置信区间 / 结果解释模板 |
| `templates/result_schema.json` | 结构化输出契约 |
| `examples/minimal_example.md` | 最小调用示例（数值标注为示例，非真实结果） |
| `SUBMISSION.md` | 提交说明（好任务 / 好作品 / 好效果） |

## 覆盖的七类情形

缺失值 · 异常值 · 重复记录 · 统计假设 · 图表选择 · 代码运行 · 数据库字段

## 快速开始

```bash
python scripts/profile_data.py --input data.csv --out profile.json
python scripts/audit_data.py   --input data.csv --out audit.json --group-col GROUP
python scripts/describe.py     --input data.csv --out descriptives.json --group-col GROUP
python scripts/infer.py        --input data.csv --value-col value --group-col GROUP --out infer.json --seed 20240617
python scripts/db_audit.py     --db study.db --out db_audit.json
```

依赖：Python 3.10+、numpy、pandas、scipy、matplotlib。

## 适用范围与边界

适用于描述统计、推断统计、效应量、置信区间、结果解释、数据库字段审计。
**不适用于**实验设计、样本量估算、论文代写；字段单位不明时先追问，不硬算。

## 复现约定

固定随机种子 `20240617`；记录 Python 与各包版本、原始数据 sha256、清洗规则表、全部代码到 `result.json` 的 `evidence` 字段，他人可复算同一组数字。

## 许可

仅用于 Agentic Science Playground「统计分析与结果解读」挑战作品展示。
