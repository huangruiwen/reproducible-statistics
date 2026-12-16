#!/usr/bin/env python3
"""SQLite 数据库审计：表/字段/类型/单位线索/NULL/主键重复/查询健康检查。

用法:
    python db_audit.py --db data.db --out db_audit.json [--sql "SELECT ..."]

只读。查询失败会捕获异常写入 errors，status=partial，不编造结果。
"""
import argparse, json, os, sqlite3
import pandas as pd

UNIT_HINTS = ["unit", "units", "mg", "ug", "μg", "浓度", "剂量", "浓度_单位", "单位"]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sql", default=None, help="可选：执行一条查询并记录结果摘要")
    a = ap.parse_args()

    result = {"db_path": os.path.abspath(a.db), "tables": {}, "errors": [], "status": "complete"}
    con = None
    try:
        con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
        cur = con.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        result["table_names"] = tables
        for t in tables:
            info = list(cur.execute(f'PRAGMA table_info("{t}")'))
            cols = []
            for cid, name, typ, notnull, default, pk in info:
                col = {"cid": cid, "name": name, "declared_type": typ,
                       "not_null": bool(notnull), "primary_key": bool(pk)}
                # 单位线索（字段名）
                col["unit_hint_from_name"] = [h for h in UNIT_HINTS if h.lower() in name.lower()] or None
                cols.append(col)
            n = cur.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            nulls = {}
            for c in cols:
                try:
                    nulls[c["name"]] = cur.execute(
                        f'SELECT COUNT(*) FROM "{t}" WHERE "{c["name"]}" IS NULL').fetchone()[0]
                except Exception as e:
                    result["errors"].append(f"NULL 统计失败 {t}.{c['name']}: {e}")
            dup_pk = None
            pks = [c["name"] for c in cols if c["primary_key"]]
            if pks:
                pk_sel = ",".join(f'"{p}"' for p in pks)
                dup_pk = cur.execute(
                    f'SELECT COUNT(*) FROM (SELECT {pk_sel} FROM "{t}" GROUP BY {pk_sel} HAVING COUNT(*)>1)'
                ).fetchone()[0]
            result["tables"][t] = {"n_rows": n, "columns": cols, "null_counts": nulls,
                                   "duplicate_pk_groups": dup_pk}
        if a.sql:
            try:
                df = pd.read_sql_query(a.sql, con)
                result["query"] = {"sql": a.sql, "shape": list(df.shape),
                                   "columns": list(map(str, df.columns)),
                                   "head": json.loads(df.head(5).to_json(orient="records", date_format="iso"))}
            except Exception as e:
                result["errors"].append(f"查询失败: {e}")
                result["status"] = "partial"
    except Exception as e:
        result["errors"].append(f"连接/读取失败: {e}")
        result["status"] = "failed"
    finally:
        if con:
            con.close()

    result["uncertainty"] = ("字段单位/类型若仅凭名称无法确定，须查数据字典或向数据源确认；"
                             "本脚本只提供线索，不做推断填充。")
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    print(f"wrote {a.out} (status={result['status']})")


if __name__ == "__main__":
    main()
