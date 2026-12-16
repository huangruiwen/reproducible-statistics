#!/usr/bin/env python3
"""对原始数据做只读快照：校验和、形状、列名、dtype、前若干行。

用法:
    python profile_data.py --input data.csv --out profile.json [--nrows 5]

支持 csv / tsv / json / parquet(需 pyarrow) / sqlite(.db + --table)。
只读，不修改输入。输出 JSON 写入 --out。
"""
import argparse, hashlib, json, os, sys
from datetime import datetime, timezone


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path, table=None):
    import pandas as pd
    ext = os.path.splitext(path)[1].lower()
    if ext in (".db", ".sqlite", ".sqlite3"):
        if not table:
            raise SystemExit("SQLite 输入需要 --table 指定表")
        import sqlite3
        con = sqlite3.connect(path)
        try:
            return pd.read_sql_query(f'SELECT * FROM "{table}"', con)
        finally:
            con.close()
    if ext in (".json",):
        return pd.read_json(path)
    if ext in (".parquet",):
        return pd.read_parquet(path)
    sep = "\t" if ext in (".tsv", ".tab") else ","
    return pd.read_csv(path, sep=sep)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--table")
    ap.add_argument("--nrows", type=int, default=5)
    a = ap.parse_args()

    df = load(a.input, a.table)
    profile = {
        "source_path": os.path.abspath(a.input),
        "table": a.table,
        "sha256": sha256(a.input),
        "profiled_at_utc": datetime.now(timezone.utc).isoformat(),
        "shape": {"rows": int(df.shape[0]), "cols": int(df.shape[1])},
        "columns": [
            {"name": str(c), "dtype": str(df[c].dtype),
             "non_null": int(df[c].notna().sum()),
             "null": int(df[c].isna().sum())}
            for c in df.columns
        ],
        "head": json.loads(df.head(a.nrows).to_json(orient="records", date_format="iso")),
        "python_version": sys.version.split()[0],
        "pandas_version": __import__("pandas").__version__,
    }
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(profile, f, ensure_ascii=False, indent=2, default=str)
    print(f"wrote {a.out}: {df.shape[0]} rows x {df.shape[1]} cols")


if __name__ == "__main__":
    main()
