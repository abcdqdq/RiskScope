# 数据字典与复现审计

## 复现入口

在项目根目录用 Python 3.10 或更高版本首次运行 `python etl.py --download`，若已有本地数据则运行 `python etl.py`，仅依赖标准库及 Python 自带的 SQLite（需支持窗口函数）。脚本读取 `data/raw/`，按顺序执行 `sql/schema.sql`、Python 清洗入库、`sql/panel.sql` 和审计，生成 `data/risk.db`。所有时间均按美国市场交易日解释。

`python etl.py --download` 可联网重新拉取四份文件。下载和校验在临时目录进行，通过后替换本地文件。历史数据会修订，需要精确复现时保留原始快照。重新下载不会自动延长研究窗口。每次构建都将文件名、原始链接、原文件 SHA-256 和源文件最后观测日写入 `sources` 表。源文件使用权归各提供方，公开再发布前应核对其条款。

## 数据来源和口径

| 原始数据 | 数据库位置 | 处理依据 |
|---|---|---|
| [Kenneth R. French，12 Industry Portfolios](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/det_12_ind_port.html) | `industry_returns` | 美国股票按 SIC 分行业，取每日市值加权含分红收益段。行业内部市值加权，外层策略可另行配置。跳过同文件的等权段。 |
| [Kenneth R. French，Fama/French 3 Factors](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/Data_Library/f-f_factors.html) | `stock_factors` | 美国股票市场超额收益、规模因子、价值因子及无风险收益。市场日收益由超额收益加无风险日收益还原。 |
| [Cboe，VIX 历史行情](https://www.cboe.com/tradable_products/vix/vix_historical_data/) | `macro` 中的 `vix` | 保留收盘值，表示标普 500 期权隐含的未来约 30 日年化波动水平。VIX 与股票市场基准覆盖范围不同。 |
| [美联储 H.15，经 FRED 发布的 DGS10](https://fred.stlouisfed.org/series/DGS10) | `macro` 中的 `dgs10` | 美国 10 年期固定期限国债收益率，按年利率的百分数读取。该序列用于描述利率环境，不可当作债券投资日回报。 |

本项目的股票数据以美国股票市场和行业组合为单位，不含逐只股票的价格或持仓。使用历史行业组合可避免用今天的成分股名单重建过去，但无法回答个股层面的风险归属。行业分类遵循 Kenneth French 的 12 类标准，不能与 GICS 直接互换。

## 研究面板

`panel` 每个股票交易日一行，涵盖 1999-01-04 至 2025-12-31。原始库额外保留 1998 年 12 月，使窗口起点就有历史滞后值。数据库面板的起点可以早于策略的评价期。

| 字段 | 含义与单位 |
|---|---|
| `date` | 美国交易日期，ISO 8601 文本 |
| `NoDur`、`Durbl`、`Manuf`、`Enrgy` | 非耐用消费品、耐用消费品、制造、能源 |
| `Chems`、`BusEq`、`Telcm`、`Utils` | 化工、商业设备（含计算机与软件）、电信、公用事业 |
| `Shops`、`Hlth`、`Money`、`Other` | 批零与部分服务、医疗保健、金融、其他 |
| `mkt`、`rf` | 美国股票市场日收益率、短期国库券无风险日收益率 |
| `smb`、`hml` | 小市值减大市值、高账面市值比减低账面市值比的因子日收益 |
| `vix`、`dgs10` | 当日可匹配的最新观测，分别以指数点和年利率百分数表示。利率从 4.0 到 4.5 对应上行 50 个基点。 |
| `vix_lag`、`dgs10_lag` | 按股票交易日分别滞后 1 日和 2 日，供当日收益分组使用。 |

所有行业、市场、因子及无风险日收益均为小数，0.01 表示 1%。French 原始收益按百分数发布，入库时除以 100 一次。若出现 -99.99 或 -999 占位符、非有限数字、重复日期、行业与股票交易日错配等问题，脚本报错，不用零收益补缺。

## 时点和质量控制

以股票市场收益日期为主键，先寻找宏观变量观测日不晚于该日期的最新有效值，再按股票交易日执行 `LAG`。这样债市休市不致删去股票交易，且收益分组不会引用当日收盘后才可见的值。利率多滞后一天，用于容纳发布时间差异。历史文件为事后下载，未取得每个交易日原始发布版本，滞后无法消除源数据事后修订的影响。

本次分析使用的快照由 2026 年 10 月版 CRSP 的两份 French 文件、截至 2026-12-11 的 VIX、截至 2026-12-10 的 DGS10 构成。原始文件未纳入公开仓库，重下后的历史值可能受修订影响。SQL 在计算前排除 2025 年后观测。6,791 个股票交易日的面板无空值，VIX 前填 1 日、利率前填 50 日，最长沿用间隔分别为 1 和 3 个自然日。超过 5 个自然日会中止重建，提示复核数据源。

可在任意 SQLite 客户端运行下列检查，结果分别显示文件版本、面板覆盖、逐日补值来源以及一次极端行情的时点关系。

```sql
SELECT * FROM sources;
SELECT * FROM quality;

SELECT date, vix_date, dgs10_date
FROM aligned
WHERE date >= '1999-01-01' AND (date <> vix_date OR date <> dgs10_date)
ORDER BY date;

SELECT date, ROUND(mkt*100,2) AS market_pct, vix, vix_lag, dgs10, dgs10_lag
FROM panel
WHERE date BETWEEN '2020-03-12' AND '2020-03-17'
ORDER BY date;
```

2020-03-16 美股市场下跌 11.99%，VIX 收盘为 82.69。当天分组参考 3 月 13 日的 57.83，利率参考 3 月 12 日的 0.88%。82.69 最早进入 3 月 17 日的分组。
