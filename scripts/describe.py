#!/usr/bin/env python3
"""描述统计：n/有效n、中心、离散、分位数、分布形态，含口径与单位标注。

用法:
    python describe.py --input data.csv --out descriptives.json \
        [--group-col SPECIES] [--units '{"sepal_length":"cm"}'] [--ddof 1]

每个统计量写入 method 说明，标准差默认样本口径 ddof=1。
"""
import argparse, json, os
import numpy as np
import pandas as pd
from scipy import stats as sps


def describe_series(s, ddof=1):
    x = pd.to_numeric(s, errors="coerce").dropna()
    out = {"n_valid": int(x.size), "n_missing": int(s.isna().sum())}
    if x.size == 0:
        out["error"] = "无有效数值"
        return out
    out.update({
        "mean": float(x.mean()),
        "median": float(x.median()),
        "std": float(x.std(ddof=ddof)),
        "std_method": f"样本标准差 ddof={ddof}",
        "min": float(x.min()), "max": float(x.max()),
        "q1": float(x.quantile(0.25)), "q3": float(x.quantile(0.75)),
        "iqr": float(x.quantile(0.75) - x.quantile(0.25)),
        "p05": float(x.quantile(0.05)), "p95": float(x.quantile(0.95)),
    })
    if x.size >= 3 and x.std(ddof=0) > 0:
        out["skewness"] = float(sps.skew(x, bias=False))
        out["kurtosis_excess"] = float(sps.kurtosis(x, bias=False))
        if x.size <= 5000:
            try:
                sh = sps.shapiro(x)
                out["shapiro"] = {"W": float(sh.statistic), "p": float(sh.pvalue),
                                  "note": "p<0.05 提示拒绝正态性"}
            except Exception as e:
                out["shapiro"] = {"error": str(e)}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--table")
    ap.add_argument("--group-col", default=None)
    ap.add_argument("--units", default=None, help='JSON 字符串，列名->单位')
    ap.add_argument("--ddof", type=int, default=1)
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

    units = json.loads(a.units) if a.units else {}
    num_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    result = {"source": os.path.abspath(a.input),
              "units": {c: units.get(c, "未标注（须查数据字典）") for c in num_cols}}
    result["overall"] = {str(c): describe_series(df[c], a.ddof) for c in num_cols}
    if a.group_col and a.group_col in df.columns:
        result["by_group"] = {}
        for g, sub in df.groupby(a.group_col):
            result["by_group"][str(g)] = {str(c): describe_series(sub[c], a.ddof)
                                          for c in num_cols if c != a.group_col}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
