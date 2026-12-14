"""Enumerate the 220 industry triples and evaluate return-matched subsets."""
import json
import sqlite3
from contextlib import closing
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
INDUSTRIES = "NoDur Durbl Manuf Enrgy Chems BusEq Telcm Utils Shops Hlth Money Other".split()
TRIPLES = list(combinations(INDUSTRIES, 3))
CASE = TRIPLES.index(("Enrgy", "BusEq", "Money"))
WIDTH = 0.005
WIDTHS = (0.0025, WIDTH, 0.01)


def gap_changes(low, high):
    """Return signed and magnitude changes in the triple-minus-A volatility gap."""
    return high - low, abs(high) - abs(low)


def measure(panel):
    """Return benchmark and triples measured on the same complete calendar years."""
    years = panel.index.year.nunique()
    if panel.isna().any().any() or not panel.index.is_unique:
        raise ValueError("Incomplete or duplicate panel")
    returns = panel[INDUSTRIES].to_numpy()
    weights = np.array([[k in trio for k in INDUSTRIES] for trio in TRIPLES]) / 3
    # Put the benchmark in the first column. Each remaining column is one fixed mix.
    daily = returns @ np.vstack([np.full(12, 1 / 12), weights]).T
    low = panel.vix_lag.to_numpy() < 15
    high = panel.vix_lag.to_numpy() >= 25
    if min(low.sum(), high.sum()) < 2 or daily.min() <= -1:
        raise ValueError("Invalid state count or return")

    def vol(x):
        return x.std(axis=0, ddof=1) * np.sqrt(252)

    stats = pd.DataFrame(dict(cagr=np.expm1(np.log1p(daily).sum(axis=0) / years),
                              vol=vol(daily), low=vol(daily[low]), high=vol(daily[high])))
    bench = stats.iloc[0]
    pairs = stats.iloc[1:].reset_index(drop=True)
    diff = pairs.sub(bench, axis="columns").add_prefix("gap_")
    # Preserve the original CSV field "widen" as the signed change.
    diff["widen"], diff["magnitude_change"] = gap_changes(diff.gap_low, diff.gap_high)
    diff["matched"] = diff.gap_cagr.abs() <= WIDTH
    return bench, pd.concat([pairs, diff], axis=1)


def summary(calibration, evaluation):
    """The mask may only use the selection window."""
    rows = []
    for width in WIDTHS:
        selected = evaluation[calibration.gap_cagr.abs() <= width]
        rows.append(f"| ±{width*100:.2f} | {len(selected)} | "
                    f"{(selected.gap_high > 0).sum()} | {(selected.widen > 0).sum()} | "
                    f"{(selected.magnitude_change > 0).sum()} | "
                    f"{selected.gap_low.median()*100:+.2f} | {selected.gap_high.median()*100:+.2f} | "
                    f"{selected.widen.median()*100:+.2f} | {selected.magnitude_change.median()*100:+.2f} |")
    return "\n".join(rows)


def document(full, train, test):
    a, p = full
    early, t = train
    late, u = test
    b = p.iloc[CASE]
    sample = p[p.matched]
    lowest = sample.widen.idxmin()
    counter = sample.loc[lowest]
    holdout = u[t.matched]
    rank = int(sample.widen.rank(ascending=False).loc[CASE]) if b.matched else None
    position = (f"在 {len(sample)} 个收益相近的组合中，B 按有符号变化从大到小排第 {rank}。"
                if rank else "B 在本次数据更新后未达到主匹配条件。")
    table = """| 收益容差 | 入选数 | 高压波动更高 | 有符号差上升 | 绝对差距扩大 | 平静差中位数 | 高压差中位数 | 有符号变化中位数 | 绝对差距变化中位数 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|"""
    return f"""# 三行业组合的跨组合验证

## 选中的案例有多典型？

把美国 12 个行业中任取 3 个的所有搭配都纳入，共 220 个。每个组合在行业间每日恢复等权，行业内部沿用 French 市值加权收益。基准 A 是 12 个行业每日等权。B 持有能源、商业设备与金融。所有结果均为美元名义毛收益，未扣税费和再平衡成本。

2000–2025 年，A 与 B 的复合年收益分别为 {a.cagr:.2%} 和 {b.cagr:.2%}。按与 A 相差不超过 0.50 个百分点筛选，得到 {len(sample)} 个三行业组合，其中 {int((sample.gap_high>0).sum())} 个在高压日比 A 波动更大。从平静到高压，{int((sample.widen>0).sum())} 个组合相对 A 的有符号波动率差上升，{int((sample.magnitude_change>0).sum())} 个与 A 的绝对差距扩大。{position}

## 方向与距离如何区分？

前一交易日 VIX 收盘值低于 15 为平静，不低于 25 为高压。每个状态的波动率等于该状态内日收益样本标准差乘 √252。分别用三行业组合的年化波动率减去同期 A 的年化波动率，得到平静差 gL 和高压差 gH。以下三种计数可以重叠。

| 问题 | 条件 | 如何解读 |
|---|---|---|
| 高压时谁的波动率更高？ | gH > 0 | 三行业组合在高压期比 A 波动更大。 |
| 有符号差是否上升？ | gH − gL > 0 | 三行业组合的波动率增幅超过 A，即使高压期波动率仍低于 A。 |
| 绝对差距是否扩大？ | abs(gH) − abs(gL) > 0 | 两者的波动率相距更远，无论哪一方波动更高。 |

例如，某组合相对 A 的波动率差从 −3 变为 −1 个百分点，有符号差上升 2 个百分点，绝对差距却缩小 2 个百分点。若从 −2 变为 +2 个百分点，有符号差上升 4 个百分点，绝对差距保持不变。

| 年化波动率 | 平静 | 高压 | 高压减平静 |
|---|---:|---:|---:|
| A | {a.low:.2%} | {a.high:.2%} | {(a.high-a.low)*100:.2f} 个百分点 |
| B | {b.low:.2%} | {b.high:.2%} | {(b.high-b.low)*100:.2f} 个百分点 |
| B 减 A（百分点） | {b.gap_low*100:+.2f} | {b.gap_high*100:+.2f} | {b.widen*100:+.2f} |

B 的有符号变化为 {b.widen*100:+.2f} 个百分点，绝对差距变化为 {b.magnitude_change*100:+.2f} 个百分点。作为对照，匹配集合中有符号变化最小的三行业组合（{'、'.join(TRIPLES[lowest])}）复合年收益为 {counter.cagr:.2%}，平静与高压波动率分别为 {counter.low:.2%} 和 {counter.high:.2%}，两种状态下相对 A 的波动差分别为 {counter.gap_low*100:+.2f} 和 {counter.gap_high*100:+.2f} 个百分点。其有符号变化为 {counter.widen*100:+.2f} 个百分点，绝对差距变化为 {counter.magnitude_change*100:+.2f} 个百分点。这个例子同样经过事后选择，说明只看行业数量无法判断风险的方向。

表内各数均先按未取整数据计算，显示时保留两位小数。

## 收益容差敏感性

下表以 2000–2025 年复合年收益匹配，并在同一时期测量波动。收益容差和四列中位数的单位都是百分点。最后两列先逐组合计算变化，再分别取中位数。

{table}
{summary(p,p)}

## 在较早时期选取，冻结名单后检验

仅按 2000–2012 年与 A（复合年收益 {early.cagr:.2%}）的收益距离选取，冻结行业名单。下表所有风险指标均使用 2013–2025 年的独立时间段，基准也换为同期 A。两个阶段各按 13 个完整日历年计算复合收益。

{table}
{summary(t,u)}

以 ±0.50 个百分点为准，早期入选的 {len(holdout)} 个组合中，后期有 {int((holdout.widen>0).sum())} 个有符号差上升，{int((holdout.magnitude_change>0).sum())} 个绝对差距扩大。后期仍与 A（复合年收益 {late.cagr:.2%}）收益相近的有 {int(holdout.matched.sum())} 个。验证表保留全部早期入选组合。B 在早期的年收益差为 {t.iloc[CASE].gap_cagr*100:+.2f} 个百分点，{'入选' if t.iloc[CASE].matched else '未入选'}该组。

本检验描述所列行业集合与历史区间。全样本匹配和 B 的选择用到了已实现收益，存在事后筛选。时间切分可检验这套筛选规则在另一时段的表现，但没有预注册。组合间大量共享行业和交易日，比例不能当作独立抽样下的成功概率。行业集中度与行业构成同时变化，无法单独识别集中度的因果效应。

## 复核

运行 `python universe.py` 从 `data/risk.db` 的 `panel` 重建本页和明细。`output/universe.csv` 每行代表一个三行业组合，`names` 用竖线分隔行业代码。`cagr` 按期末财富的 1/年数 次方减一计算，`vol`、`low`、`high` 分别为全部、平静和高压交易日的年化波动率。`gap_` 表示三行业组合相对 A 的差，`widen` 沿用原字段名，记录有符号变化 gH − gL，`magnitude_change` 记录绝对差距变化 abs(gH) − abs(gL)，`matched` 为是否落入主容差。无前缀、`early_`、`late_` 依次对应完整、早期、后期样本。所有收益与风险数值均为小数。仪表盘用 `output/universe.json` 的全样本指标。
"""


def main():
    with closing(sqlite3.connect((ROOT / "data/risk.db").as_uri() + "?mode=ro", uri=True)) as db:
        panel = pd.read_sql_query(
            f"SELECT date, {', '.join(INDUSTRIES)}, vix_lag FROM panel "
            "WHERE date BETWEEN '2000-01-01' AND '2025-12-31' ORDER BY date",
            db, parse_dates=["date"], index_col="date")
    if panel.index.year.nunique() != 26 or len(panel) != 6539:
        raise ValueError("Unexpected sample, check the trading calendar")
    full = measure(panel)
    train = measure(panel.loc[:"2012"])
    test = measure(panel.loc["2013":])
    out = ROOT / "output"
    docs = ROOT / "docs"
    out.mkdir(exist_ok=True)
    docs.mkdir(exist_ok=True)
    records = [{"names": list(trio), **m} for trio, m in zip(
        TRIPLES, full[1][["cagr", "vol", "low", "high"]].to_dict("records"), strict=True)]
    (out / "universe.json").write_text(json.dumps(records, allow_nan=False), encoding="utf-8")
    rows = pd.concat([full[1], train[1].add_prefix("early_"), test[1].add_prefix("late_")], axis=1)
    rows.insert(0, "names", ["|".join(s) for s in TRIPLES])
    # Append new measures after all legacy columns, preserving their positions.
    for prefix in ("", "early_", "late_"):
        field = prefix + "magnitude_change"
        rows[field] = rows.pop(field)
    rows.to_csv(out / "universe.csv", index=False)
    (docs / "universe.md").write_text(document(full, train, test), encoding="utf-8")
    print(f"Universe: {len(rows)} triples, {rows.matched.sum()} within 50 bp, "
          f"{rows.early_matched.sum()} selected in 2000-2012")


if __name__ == "__main__":
    main()
