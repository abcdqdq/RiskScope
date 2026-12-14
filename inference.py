"""Conditional risk contrasts. Run after creating data/returns.csv."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
FIELDS = ["a", "b", "mkt", "rf", "smb", "hml", "vix_lag", "dgs10_lag"]
SEED = 20261213
DRAWS = 3000
LAG = 20


def _risks(x):
    """Sample annualized volatility, historical one-day ES95 as a loss."""
    k = (x.size + 19) // 20  # ceil(n/20), including exactly k observations at ties
    return x.std(ddof=1) * np.sqrt(252), -np.partition(x, k - 1)[:k].mean()


def _contrast(a, b, groups):
    """Return levels by regime then B minus A in each regime."""
    levels = np.array([[_risks(a[g]), _risks(b[g])] for g in groups])
    return levels, levels[:, 1] - levels[:, 0]


def _draw_indices(n, length, rng):
    """Circular blocks drawn on the *whole* trading calendar, keeping A/B paired."""
    starts = rng.integers(n, size=(n + length - 1) // length)
    return ((starts[:, None] + np.arange(length)).ravel()[:n] % n)


def _interval(x):
    return np.quantile(x, [0.025, 0.975]).tolist()


def _bootstrap(a, b, vix, years, length, draws):
    rng = np.random.default_rng([SEED, length])
    log_a, log_b = np.log1p(a), np.log1p(b)
    gaps, ratios, growth = [], [], []
    for _ in range(draws):
        i = _draw_indices(len(a), length, rng)
        v = vix[i]
        groups = (i[v < 15], i[v >= 25])
        if min(map(len, groups)) < 2:
            continue
        levels, gap = _contrast(a, b, groups)
        gaps.append(gap)
        if levels[:, 0, 0].min() > 0:
            ratios.append(levels[:, 1, 0] / levels[:, 0, 0])
        growth.append(np.exp(log_b[i].sum() / years) - np.exp(log_a[i].sum() / years))
    if len(gaps) < draws * 0.99 or len(ratios) != len(gaps):
        raise ValueError("Insufficient observations or zero volatility in resampled regimes.")
    gaps = np.asarray(gaps)
    ratios = np.asarray(ratios)
    result = {"length": length, "valid_draws": len(gaps), "cagr_ci": _interval(growth),
              "ratio_ci": _interval(ratios[:, 1] / ratios[:, 0])}
    for j, key in enumerate(("vol", "es")):
        lo, hi = gaps[:, 0, j], gaps[:, 1, j]
        result[key] = {"low_ci": _interval(lo), "high_ci": _interval(hi),
                       "ci": _interval(hi - lo)}
    return result


def _hac(x, y, lag=LAG):
    """OLS with Bartlett-kernel Newey-West sandwich, no finite-sample correction."""
    n, k = x.shape
    coef, _, rank, _ = np.linalg.lstsq(x, y, rcond=None)
    if rank < k or n <= lag:
        raise ValueError("Insufficient independent regressors or observations.")
    z = (y - x @ coef)[:, None] * x
    meat = z.T @ z
    for j in range(1, lag + 1):
        cross = z[j:].T @ z[:-j]
        meat += (1 - j / (lag + 1)) * (cross + cross.T)
    bread = np.linalg.inv(x.T @ x)
    return coef, np.sqrt(np.diag(bread @ meat @ bread.T))


def _factors(df):
    x = np.column_stack([np.ones(len(df)), df.mkt - df.rf, df.smb, df.hml])
    a, b = ((df[col] - df.rf).to_numpy() for col in ["a", "b"])
    # Direct spread regression preserves cross-portfolio covariance.
    beta, se = _hac(x, b - a)
    ba = np.linalg.lstsq(x, a, rcond=None)[0]
    bb = np.linalg.lstsq(x, b, rcond=None)[0]
    return {name: {"a": float(ba[i]), "b": float(bb[i]), "estimate": float(beta[i]),
                   "ci": [float(beta[i] - 1.96 * se[i]), float(beta[i] + 1.96 * se[i])]}
            for i, name in enumerate(["alpha_daily", "market", "smb", "hml"])}


def _diagnostics(mask, index):
    counts = pd.Series(index.year[mask]).value_counts().sort_index().sort_values(
        ascending=False, kind="stable")
    return {"n": int(mask.sum()), "tails": int((mask.sum() + 19) // 20),
            "runs": int(mask[0]) + int((mask[1:] & ~mask[:-1]).sum()),
            "top3_years": counts.index[:3].tolist(),
            "top3_share": float(counts.iloc[:3].sum() / mask.sum())}


def run(df, *, draws=DRAWS):
    """Input: full calendar years of daily returns, one record per stock trading day."""
    if not isinstance(df.index, pd.DatetimeIndex) or not df.index.is_monotonic_increasing \
            or not df.index.is_unique or df.empty or df.index.hasnans:
        raise ValueError("Expected a nonempty, strictly increasing DatetimeIndex.")
    df = df[FIELDS + (["dy"] if "dy" in df else [])].astype(float)
    if not np.isfinite(df.to_numpy()).all() or (df[["a", "b"]] <= -1).any().any():
        raise ValueError("Non-finite values or non-positive portfolio gross returns.")
    if df.index[0].month != 1 or df.index[-1].month != 12:
        raise ValueError("Use full calendar years for the CAGR convention.")
    first, last = int(df.index[0].year), int(df.index[-1].year)
    years = last - first + 1
    a, b, v = (df[c].to_numpy() for c in ["a", "b", "vix_lag"])
    groups = (v < 15, v >= 25)
    if min(g.sum() for g in groups) < 100:
        raise ValueError("At least 100 observations required per extreme VIX regime.")
    levels, gap = _contrast(a, b, groups)
    blocks = [_bootstrap(a, b, v, years, length, draws) for length in [20, 5, 60]]
    main = {}
    for j, key in enumerate(["vol", "es"]):
        main[key] = {"low": float(gap[0, j]), "high": float(gap[1, j]),
                     "estimate": float(gap[1, j] - gap[0, j]), **blocks[0][key]}
    for i, name in enumerate(["low", "high"]):
        main[name] = {**_diagnostics(groups[i], df.index),
                      "vol": levels[i, :, 0].tolist(), "es": levels[i, :, 1].tolist()}
    ratios = levels[:, 1, 0] / levels[:, 0, 0]
    main["ratio"] = {"low": float(ratios[0]), "high": float(ratios[1]),
                     "estimate": float(ratios[1] / ratios[0]), "ci": blocks[0]["ratio_ci"]}
    ca, cb = [float(np.expm1(np.log1p(x).sum() / years)) for x in [a, b]]
    main["cagr"] = {"a": ca, "b": cb, "estimate": cb - ca, "ci": blocks[0]["cagr_ci"]}

    # Define subsamples on the original calendar before selecting regimes.
    rates = (df.dy if "dy" in df else df.dgs10_lag.diff(63)).to_numpy()
    year = df.index.year.to_numpy()
    mid = first + years // 2
    all_days = np.ones(len(df), dtype=bool)
    tests = [
        ("全样本", all_days, 15, 25),
        ("更严格的分组", all_days, 13, 30),
        ("更宽的分组", all_days, 17, 22),
        ("近 63 日美债利率上升", rates > 0, 15, 25),
        ("近 63 日美债利率下降", rates < 0, 15, 25),
        (f"{first}–{mid-1}", year < mid, 15, 25),
        (f"{mid}–{last}", year >= mid, 15, 25),
        ("剔除 2008、2009、2020 年", ~np.isin(year, [2008, 2009, 2020]), 15, 25),
    ]
    checks = []
    for label, mask, low, high in tests:
        g = (mask & (v < low), mask & (v >= high))
        n = [int(x.sum()) for x in g]
        row = {"label": label, "cutoffs": [low, high], "n": n, "vol": None, "es": None}
        if min(n) >= 100:
            _, differences = _contrast(a, b, g)
            row["vol"], row["es"] = (differences[1] - differences[0]).tolist()
        checks.append(row)
    return {"start": str(df.index.date[0]), "end": str(df.index.date[-1]),
            "n": len(df), "years": years, "draws": draws, "seed": SEED, "main": main,
            "blocks": blocks, "checks": checks, "factors": _factors(df)}


def _pp(x):
    return "—" if x is None else f"{x*100:+.2f}".replace("-", "−")


def _ci(x, fmt=_pp):
    return f"[{fmt(x[0])}, {fmt(x[1])}]"


def report(r):
    m = r["main"]
    s = [
        "# 风险差距是否随市场压力扩大？", "",
        f"{r['start']} 至 {r['end']}，共 {r['n']:,} 个美股交易日。"
        "A 等权配置十二个行业，B 等权配置商业设备、金融和能源。差值统一用 B 减 A。",
        "",
        "本页区间以两组行业名单固定为前提。B 是事后选取的案例，区间未校正筛选，"
        "需结合[全部 220 个组合的验证](universe.md)解读。", "",
        "## 收益可比性", "",
        f"全期复合年化收益率分别为 **{m['cagr']['a']:.2%}** 和 **{m['cagr']['b']:.2%}**。"
        f"差值为 {_pp(m['cagr']['estimate'])} 个百分点，95% 区间为 {_ci(m['cagr']['ci'])}。"
        "样本内收益相近不能证明总体收益等效。", "",
        "## 两种状态中的风险", "",
        "|状态|天数|连续区段|每组合尾部天数|年化波动 A / B|单日 ES95 A / B|",
        "|---|---:|---:|---:|---:|---:|"]
    for name, key in [("平静", "low"), ("高压", "high")]:
        w = m[key]
        s.append(f"|{name}|{w['n']:,}|{w['runs']}|{w['tails']}|"
                 f"{w['vol'][0]:.2%} / {w['vol'][1]:.2%}|{w['es'][0]:.2%} / {w['es'][1]:.2%}|")
    hi = m["high"]
    s += ["", f"高压日中有 {hi['top3_share']:.1%} 集中在 "
          f"{'、'.join(map(str, hi['top3_years']))} 年。连续多日的同一次冲击可能贡献多条记录。",
          "", "## 核心检验", "",
          "下表均为百分点。括号内为配对循环区块法的 95% 区间。最后一列直接估计高压期的差距比平静期大多少。",
          "", "|指标|平静期差值|高压期差值|差距变化|", "|---|---:|---:|---:|"]
    for name, key in [("年化波动率", "vol"), ("单日 ES95", "es")]:
        w = m[key]
        s.append(f"|{name}|{_pp(w['low'])} {_ci(w['low_ci'])}|{_pp(w['high'])} {_ci(w['high_ci'])}|"
                 f"**{_pp(w['estimate'])}** {_ci(w['ci'])}|")
    ratio = m["ratio"]
    def fmt(x):
        return f"{x:.3f}"
    relative = ("区间覆盖 1，绝对差距扩大的同时，尚无明确证据表明相对差距也扩大。"
                if ratio["ci"][0] <= 1 <= ratio["ci"][1] and m["vol"]["estimate"] > 0
                else "请以 1 为参照值判断相对差距的变化。")
    s += ["", f"用相对尺度复核，B 与 A 的波动率之比从 {ratio['low']:.3f} 变为 {ratio['high']:.3f}。"
          f"高压期比值除以平静期比值为 {ratio['estimate']:.3f}，95% 区间为 {_ci(ratio['ci'], fmt)}。"
          + relative,
          "", "## 稳健性", "",
          "保持观测不变，只改变抽取的连续交易日长度。表内为差距变化的 95% 区间，单位为百分点。",
          "", "|区块长度|有效重复次数|年化波动率|单日 ES95|", "|---|---:|---:|---:|"]
    for w in r["blocks"]:
        s.append(f"|{w['length']} 日|{w['valid_draws']:,}|{_ci(w['vol']['ci'])}|{_ci(w['es']['ci'])}|")
    s += ["", "改变市场状态界限或样本范围。下表仅报告差距变化的点估计，单位为百分点。", "",
          "|样本|平静 < / 高压 ≥|平静 / 高压天数|年化波动率|单日 ES95|", "|---|---:|---:|---:|---:|"]
    for w in r["checks"]:
        s.append(f"|{w['label']}|{w['cutoffs'][0]} / {w['cutoffs'][1]}|{w['n'][0]} / {w['n'][1]}|"
                 f"{_pp(w['vol'])}|{_pp(w['es'])}|")
    s += ["", "## 全期三因子回归", "",
          "市场系数越大，组合在控制规模和价值因子后，对市场涨跌越敏感。"
          "截距按每日基点展示，其他行均为无量纲的因子载荷。", "",
          "|系数|A|B|B − A|差值的 HAC 95% 区间|", "|---|---:|---:|---:|---:|"]
    for name, key in [("截距", "alpha_daily"), ("市场", "market"), ("规模 SMB", "smb"), ("价值 HML", "hml")]:
        w = r["factors"][key]
        scale = 10000 if key == "alpha_daily" else 1
        s.append(f"|{name}|{w['a']*scale:.5f}|{w['b']*scale:.5f}|{w['estimate']*scale:+.5f}|"
                 f"{_ci([x*scale for x in w['ci']], fmt)}|")
    return "\n".join(s + ["", "计算口径、假设及局限见[推断方法](inference.md)。", ""])


if __name__ == "__main__":
    frame = pd.read_csv(ROOT / "data/returns.csv", parse_dates=["date"], index_col="date")
    results = run(frame)
    for directory in ["output", "docs"]:
        (ROOT / directory).mkdir(exist_ok=True)
    (ROOT / "output/inference.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (ROOT / "docs/results.md").write_text(report(results), encoding="utf-8")
