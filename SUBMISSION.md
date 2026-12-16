# 提交说明：可复核统计分析 Skill（reproducible-statistics）

## 好任务：解决什么真实问题，为什么值得做

科研人员拿到的是带缺失值、异常值、重复记录的测量表、随访表、组学表、问卷导出或数据库查询结果，要回答"两组有没有差异、差异多大、结论有多确定、能不能写进报告"。现有 AI/统计工具能在几分钟算出一串数字，但问题出在数字之外：缺失当 0、异常不识别、重复不放宽样本量、三组塞进两样本 t 检验、不查正态性与方差齐性、只有 p 值没有效应量和区间、多重比较不校正、代码换台机器就报错、字段单位全程不交代。结果是任务边界不清、过程不可复核、关键证据缺失，数字无法进入科研流程。本题把这些高频误用做成有固定输入/输出/完成标准/适用边界的可复核 Skill，新增价值明确且可核验。

## 好作品：方案怎么用，关键流程、输入输出与适用条件

- **本体**：`SKILL.md`（含合法 name/description frontmatter），定义触发条件、核心原则、八步标准工作流、异常处理速查与运行约定。
- **配套脚本**（纯文本、UTF-8、`--help` 可用，依赖 numpy/pandas/scipy/matplotlib）：
  - `scripts/profile_data.py`：原始数据只读快照（sha256、形状、列名、dtype、前几行）。
  - `scripts/audit_data.py`：缺失值/异常值(IQR+MAD稳健z)/重复记录审计，输出规则占位待填写。
  - `scripts/describe.py`：描述统计，标注口径(ddof)与单位，含正态性判断。
  - `scripts/infer.py`：按假设检验自动选方法（Student/Welch t、Mann-Whitney、配对t/Wilcoxon、ANOVA/Kruskal + Holm 事后校正），给效应量与 bootstrap CI。
  - `scripts/db_audit.py`：SQLite 表/字段/类型/单位线索/NULL/主键重复审计，查询失败捕获异常。
- **参考与模板**：`references/method_selection.md`（决策树）、`references/effect_size.md`（效应量/CI/解释模板）、`templates/result_schema.json`（输出契约）、`examples/minimal_example.md`（最小调用示例，数值标注示例）。
- **输入**：case.json + task.md + 数据文件（CSV/JSON/SQLite）；**输出**：`/app/output/result.json`（含 case_id、status、sources、main_results、evidence、uncertainty、anomalies、changes、interpretation，覆盖 output_contract 全部字段）+ 快照/审计/图表等可复核产物。
- **适用条件**：描述/推断统计、效应量、置信区间、结果解释与数据库字段审计。**不适用**：实验设计、样本量估算、论文代写；字段单位不明时先追问不硬算。

## 好效果：对比与效果

- **质量增益**：同一数据同一问题下，加载 Skill 的 Agent 被强制走"读字典→审计→查假设→选方法→效应量+CI→解释→留证据"，相对基础 Agent 在统计正确性、假设检验规范性与解释质量上稳定提升；七类情形（缺失/异常/重复/假设/图表/代码/数据库字段）逐项覆盖。
- **可核验**：固定种子 20240617、记录包版本、原始快照 sha256、清洗规则表与全部代码写入 result.json 的 evidence，他人可复算同一组数字。
- **增益可验证性**：公平对照由平台在 3 个固定案例上以加载 vs 不加载两组原始输出提供；本作品不提供预制答案或白板，不冒充正式案例结果。
- **可靠性**：脚本对样本不足、零方差、缺失过高、查询失败等返回明确 status 与异常说明，不静默掩盖。
