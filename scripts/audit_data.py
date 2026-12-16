#!/usr/bin/env python3
"""数据质量审计：缺失值、异常值、重复记录。只读原数据，输出结构化审计 JSON。

用法:
    python audit_data.py --input data.csv --out audit.json \
        [--group-col SPECIES] [--key-cols id,date] [--id-col sample_id]

输出字段:
  missing:  逐列缺失数/比例与缺失模式
  outliers: IQR 与稳健 z(MAD) 双规则标记，保留原始值并列出受影响行
  duplicates: 全字段重复 + 关键字段重复的条数与示例索引
  decisions: 需人工填写的处置规则占位（规则/影响行数/理由）
"""
import argparse, json, os
import numpy as np
import pandas as pd


def robust_z(s):
    x = pd.to_numeric(s, errors="coerce").dropna()
    if len(x) < 3:
        return pd.Series(np.nan, index=s.index)
    med = x.median()
    mad = (x - med).abs().median()
    if mad == 0:
        return pd.Series(np.nan, index=s.index)
    return (pd.to_numeric(s, errors="coerce") - med) / (1.4826 * mad)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--table")
    ap.add_argument("--group-col", default=None, help="分组列：按组内做异常值检测更稳健")
    ap.add_argument("--key-cols", default=None, help="逗号分隔的关键字段，用于判重")
    ap.add_argument("--id-col", default=None, help="行标识列，便于列出受影响行")
    ap.add_argument("--iqr-k", type=float, default=1.5)
    ap.add_argument("--z-threshold", type=float, default=3.5)
    a = ap.parse_args()

    ext = os.path.splitext(a.input)[1].lower()
    if ext in (".db", ".sqlite", ".sqlite3"):
        import sqlite3
        con = sqlite3.connect(a.input)
        try:
            df = pd.read_sql_query(f'SELECT * FROM "{a.table}"', con)
        finally:
            con.close()
    elif ext in (".json",):
        df = pd.read_json(a.input)
    else:
        sep = "\t" if ext in (".tsv", ".tab") else ","
        df = pd.read_csv(a.input, sep=sep)

    n = len(df)
    result = {"n_rows": n, "source": os.path.abspath(a.input)}

    # ---- 缺失值 ----
    miss = {}
    for c in df.columns:
        k = int(df[c].isna().sum())
        miss[str(c)] = {"n_missing": k, "ratio": round(k / n, 6) if n else 0.0,
                        "dtype": str(df[c].dtype)}
    result["missing"] = miss
    result["missing_pattern"] = {
        "complete_rows": int(df.notna().all(axis=1).sum()),
        "rows_with_any_missing": int(df.isna().any(axis=1).sum()),
    }

    # ---- 异常值（数值列）----
    outliers = {}
    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    groups = [(None, df)] if not a.group_col or a.group_col not in df.columns else \
             [(str(g), sub) for g, sub in df.groupby(a.group_col)]
    for c in num_cols:
        flags = {}
        for gname, sub in groups:
            s = pd.to_numeric(sub[c], errors="coerce")
            q1, q3 = s.quantile(0.25), s.quantile(0.75)
            iqr = q3 - q1
            iqr_mask = (s < q1 - a.iqr_k * iqr) | (s > q3 + a.iqr_k * iqr)
            z = robust_z(s)
            z_mask = z.abs() > a.z_threshold
            idx = s.index[iqr_mask | z_mask.fillna(False)]
            ids = df.loc[idx, a.id_col].tolist() if a.id_col and a.id_col in df.columns else []
            flags[gname or "ALL"] = {
                "n_flagged": int(len(idx)),
                "iqr_bounds": [None if pd.isna(q1 - a.iqr_k * iqr) else float(q1 - a.iqr_k * iqr),
                               None if pd.isna(q3 + a.iqr_k * iqr) else float(q3 + a.iqr_k * iqr)],
                "flagged_row_ids": ids[:50],
                "flagged_values": [float(x) for x in s.loc[idx].dropna().head(50)],
            }
        outliers[str(c)] = flags
    result["outliers"] = {"rule_iqr_k": a.iqr_k, "rule_robust_z_threshold": a.z_threshold,
                          "by_column": outliers,
                          "note": "仅标记，未修改原始值；处置须在 decisions 中记录理由。"}

    # ---- 重复记录 ----
    full_dup = df.duplicated(keep="first")
    dupinfo = {"full_row_duplicates": int(full_dup.sum()),
               "full_row_duplicate_index": [int(i) for i in df.index[full_dup][:50]],
               "n_after_full_dedup": int(n - full_dup.sum())}
    if a.key_cols:
        keys = [k.strip() for k in a.key_cols.split(",")]
        missing_keys = [k for k in keys if k not in df.columns]
        if missing_keys:
            dupinfo["key_duplicates"] = {"error": f"关键字段不存在: {missing_keys}"}
        else:
            kd = df.duplicated(subset=keys, keep="first")
            dupinfo["key_columns"] = keys
            dupinfo["key_duplicates"] = {
                "n": int(kd.sum()),
                "example_index": [int(i) for i in df.index[kd][:50]],
            }
    result["duplicates"] = dupinfo

    result["decisions"] = {
        "missing": {"rule": "", "affected_rows": None, "reason": ""},
        "outliers": {"rule": "", "affected_rows": None, "reason": ""},
        "duplicates": {"rule": "", "affected_rows": None, "reason": ""},
        "warning": "以上占位必须由分析者填写；不得静默采用默认值。",
    }

    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
