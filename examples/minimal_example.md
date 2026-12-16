# 最小调用示例（互相教学用；以下输出为"示例"，非真实案例结果）

> 警告：本节所有数值仅示意接口，不是任何正式案例的结果。正式结果必须用真实输入运行脚本后生成。

## 输入（示例 toy 数据 toys.csv）
```csv
group,value
A,10.1
A,9.8
A,,
B,12.3
B,11.9
A,10.0
```

## 调用步骤
```bash
# 0. 快照 + 审计
python scripts/profile_data.py --input toys.csv --out /app/output/profile.json
python scripts/audit_data.py --input toys.csv --out /app/output/audit.json --group-col group
# 1. 描述统计（单位按数据字典填写）
python scripts/describe.py --input toys.csv --out /app/output/descriptives.json \
    --group-col group --units '{"value":"mg/L"}'
# 2. 推断：两组 → 自动假设检验 + 效应量 + CI
python scripts/infer.py --input toys.csv --value-col value --group-col group \
    --out /app/output/infer.json --seed 20240617
# 3. 数据库（若输入是 .db）
python scripts/db_audit.py --db study.db --out /app/output/db_audit.json
```

## 示意输出（片段，仅示意结构与口径，数值为示例）
```json
{
  "case_id": "toy-example",
  "status": "complete",
  "main_results": {
    "tests": {"welch_t": {"t": -4.21, "df": 2.9, "p": 0.031,
                          "method_reason": "方差不齐→Welch t"}},
    "effect_sizes": {"hedges_g": -3.4},
    "confidence_intervals": {"mean_diff": {"estimate": -1.5, "ci95": [-2.7, -0.3]}}
  },
  "evidence": {"random_seed": 20240617, "cleaning_rules": [
    {"step": "缺失值", "rule": "保留并标注，均值基于有效n", "affected_rows": 1, "reason": "缺失比例低"}]},
  "uncertainty": ["每组 n 很小，参数方法结论需谨慎"],
  "interpretation": "A 组均值低于 B 组（示例数值，不可写入正式报告）。"
}
```

## 要点
- 真实运行时把 case_id、单位、规则理由替换为真实内容。
- 任何示意数值都必须标明"示例"，不得冒充正式案例结果。
