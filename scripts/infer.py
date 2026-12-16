#!/usr/bin/env python3
"""推断统计：假设检验 → 方法自动选择 → 效应量 → 置信区间 → 多重比较校正。

用法（两组独立/配对）:
    python infer.py --input data.csv --value-col value --group-col group \
        --out infer.json --alpha 0.05 --seed 20240617
用法（≥3组）:
    同上，group 有 ≥3 个水平时自动用 ANOVA/Kruskal 并做事后比较 + Holm 校正。
用法（单样本/配对）:
    --paired --id-col subject 表示配对设计；不给 --group-col 则为单样本。

输出每步理由，禁止三组塞两样本 t 检验。
"""
import argparse, itertools, json, os
import numpy as np
import pandas as pd
from scipy import stats as sps

ALPHA_DEFAULT = 0.05
SEED_DEFAULT = 20240617


def cohens_d(a, b):
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return None
    sp = np.sqrt(((na - 1) * np.var(a, ddof=1) + (nb - 1) * np.var(b, ddof=1)) / (na + nb - 2))
    if sp == 0:
        return None
    d = (np.mean(a) - np.mean(b)) / sp
    J = 1 - 3 / (4 * (na + nb) - 9)
    return {"cohens_d": float(d), "hedges_g": float(d * J), "pooled_sd": float(sp)}


def bootstrap_ci_diff(a, b, alpha, seed, n_boot=10000):
    rng = np.random.default_rng(seed)
    a, b = np.asarray(a), np.asarray(b)
    if len(a) == 0 or len(b) == 0:
        return None
    diffs = np.array([rng.choice(a, len(a), True).mean() - rng.choice(b, len(b), True).mean()
                      for _ in range(n_boot)])
    lo, hi = np.percentile(diffs, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"mean_diff": float(a.mean() - b.mean()),
            "ci95": [float(lo), float(hi)], "n_boot": n_boot, "seed": seed}


def holm(pvals, alpha):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m, float)
    running = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * p[idx]
        running = max(running, val)
        adj[idx] = min(running, 1.0)
    return {"p_holm": adj.tolist(), "reject": (adj < alpha).tolist(),
            "method": "Holm-Bonferroni", "alpha": alpha}


def normality(x):
    x = np.asarray(x, float)
    if len(x) < 3 or np.std(x) == 0:
        return {"ok": False, "reason": "样本不足或零方差"}
    if len(x) <= 5000:
        sh = sps.shapiro(x)
        return {"test": "Shapiro-Wilk", "W": float(sh.statistic), "p": float(sh.pvalue),
                "normal_at_alpha": bool(sh.pvalue > 0.05)}
    return {"test": "skipped", "reason": "n>5000，需结合图形与中心极限定理"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--table")
    ap.add_argument("--value-col", required=True)
    ap.add_argument("--group-col", default=None)
    ap.add_argument("--id-col", default=None)
    ap.add_argument("--paired", action="store_true")
    ap.add_argument("--alpha", type=float, default=ALPHA_DEFAULT)
    ap.add_argument("--seed", type=int, default=SEED_DEFAULT)
    a = ap.parse_args()

    ext = os.path.splitext(a.input)[1].lower()
    if ext in (".db", ".sqlite", ".sqlite3"):
        import sqlite3
        con = sqlite3.connect(a.input)
        try:
            df = pd.read_sql_query(f'SELECT * FROM "{a.table}"', con)
        finally:
            con.close()
    else:
        sep = "\t" if ext in (".tsv", ".tab") else ","
        df = pd.read_csv(a.input, sep=sep) if ext not in (".json",) else pd.read_json(a.input)

    df = df.dropna(subset=[a.value_col])
    result = {"source": os.path.abspath(a.input), "alpha": a.alpha, "seed": a.seed,
              "assumption_checks": {}, "method_reason": "", "tests": {},
              "effect_sizes": {}, "confidence_intervals": {}, "multiple_comparison": None,
              "anomalies": []}

    groups = None
    if a.group_col and a.group_col in df.columns:
        groups = sorted(df[a.group_col].dropna().unique().tolist(), key=str)
    if groups and len(groups) >= 3:
        result["method_reason"] = f"检测到 {len(groups)} 个组，使用单因素方法，禁止两样本 t 检验替代。"
        samples = [pd.to_numeric(df.loc[df[a.group_col] == g, a.value_col], errors="coerce").dropna().values
                   for g in groups]
        result["assumption_checks"] = {"normality_by_group": {str(g): normality(s)
                                       for g, s in zip(groups, samples)}}
        try:
            lev = sps.levene(*samples, center="median")
            result["assumption_checks"]["levene"] = {"W": float(lev.statistic), "p": float(lev.pvalue),
                "equal_variance_at_alpha": bool(lev.pvalue > a.alpha)}
        except Exception as e:
            result["anomalies"].append(f"Levene 失败: {e}")
        all_normal = all(result["assumption_checks"]["normality_by_group"][str(g)].get("normal_at_alpha", False)
                         for g in groups)
        if all_normal:
            st = sps.f_oneway(*samples)
            result["tests"]["anova"] = {"F": float(st.statistic), "p": float(st.pvalue),
                                        "df_between": len(groups) - 1,
                                        "df_within": sum(len(s) for s in samples) - len(groups)}
            grand = np.concatenate(samples).mean()
            ssb = sum(len(s) * (s.mean() - grand) ** 2 for s in samples)
            sst = sum(((np.concatenate(samples) - grand) ** 2))
            eta2 = ssb / sst if sst else None
            k, N = len(groups), sum(len(s) for s in samples)
            msw = (sst - ssb) / (N - k) if N > k else None
            omega2 = (ssb - (k - 1) * msw) / (sst + msw) if msw else None
            result["effect_sizes"]["eta_squared"] = None if eta2 is None else float(eta2)
            result["effect_sizes"]["omega_squared"] = None if omega2 is None else float(omega2)
            result["effect_sizes"]["note"] = "η²/ω²：组别解释的方差比例"
        else:
            st = sps.kruskal(*samples)
            result["tests"]["kruskal_wallis"] = {"H": float(st.statistic), "p": float(st.pvalue),
                "note": "非正态或零方差组，使用非参数方法"}
            result["effect_sizes"]["epsilon_squared"] = float(
                (st.statistic - len(groups) + 1) / (sum(len(s) for s in samples) - len(groups)))
        # 事后两两比较 + Holm
        ps, labels = [], []
        for gi, gj in itertools.combinations(range(len(groups)), 2):
            x, y = samples[gi], samples[gj]
            try:
                if all_normal:
                    t = sps.ttest_ind(x, y, equal_var=True)
                else:
                    t = sps.mannwhitneyu(x, y, alternative="two-sided")
                ps.append(float(t.pvalue))
                labels.append(f"{groups[gi]} vs {groups[gj]}")
            except Exception as e:
                result["anomalies"].append(f"事后比较 {labels} 失败: {e}")
        if ps:
            h = holm(ps, a.alpha)
            h["comparisons"] = labels
            h["raw_p"] = ps
            result["multiple_comparison"] = h
    elif groups and len(groups) == 2:
        x = pd.to_numeric(df.loc[df[a.group_col] == groups[0], a.value_col], errors="coerce").dropna().values
        y = pd.to_numeric(df.loc[df[a.group_col] == groups[1], a.value_col], errors="coerce").dropna().values
        result["assumption_checks"] = {"normality": {str(groups[0]): normality(x),
                                                     str(groups[1]): normality(y)}}
        if a.paired and a.id_col and a.id_col in df.columns:
            w = df.pivot_table(index=a.id_col, columns=a.group_col, values=a.value_col).dropna()
            if w.shape[1] == 2:
                d = (w.iloc[:, 0] - w.iloc[:, 1]).values
                result["tests"]["paired_t"] = {"t": float(sps.ttest_rel(w.iloc[:, 0], w.iloc[:, 1]).statistic),
                    "p": float(sps.ttest_rel(w.iloc[:, 0], w.iloc[:, 1]).pvalue), "df": len(d) - 1}
                result["effect_sizes"]["cohens_dz"] = float(d.mean() / d.std(ddof=1)) if d.std(ddof=1) else None
                result["method_reason"] = "配对设计，使用配对 t / Cohen's dz"
        else:
            lev = sps.levene(x, y, center="median")
            equal_var = bool(lev.pvalue > a.alpha)
            result["assumption_checks"]["levene"] = {"W": float(lev.statistic), "p": float(lev.pvalue),
                "equal_variance_at_alpha": equal_var}
            normal = (result["assumption_checks"]["normality"][str(groups[0])].get("normal_at_alpha", False) and
                      result["assumption_checks"]["normality"][str(groups[1])].get("normal_at_alpha", False))
            if normal:
                t = sps.ttest_ind(x, y, equal_var=equal_var)
                result["tests"]["welch_t" if not equal_var else "student_t"] = {
                    "t": float(t.statistic), "p": float(t.pvalue), "df": float(t.df),
                    "note": "方差不齐→Welch t" if not equal_var else "方差齐→Student t"}
            else:
                u = sps.mannwhitneyu(x, y, alternative="two-sided")
                result["tests"]["mann_whitney_u"] = {"U": float(u.statistic), "p": float(u.pvalue),
                                                    "note": "非正态→Mann-Whitney U"}
            es = cohens_d(x, y)
            if es:
                result["effect_sizes"].update(es)
            ci = bootstrap_ci_diff(x, y, a.alpha, a.seed)
            if ci:
                result["confidence_intervals"]["mean_diff"] = ci
            result["method_reason"] = ("两组独立，按正态性与方差齐性自动选检验；"
                                       "效应量 Cohen's d / Hedges' g，均值差 95% CI 用 bootstrap。")
    else:
        x = pd.to_numeric(df[a.value_col], errors="coerce").dropna().values
        result["assumption_checks"]["normality"] = normality(x)
        t = sps.ttest_1samp(x, 0)
        result["tests"]["one_sample_t"] = {"t": float(t.statistic), "p": float(t.pvalue), "df": len(x) - 1}
        result["effect_sizes"]["cohens_dz"] = float(x.mean() / x.std(ddof=1)) if x.std(ddof=1) else None
        result["method_reason"] = "单样本，对均值是否为 0 做 t 检验"

    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
