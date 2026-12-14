# RiskScope | Financial Data Analytics & Risk Dashboard

[中文说明](README.zh-CN.md) · [English research note](output/research-en.pdf) · [中文简报](output/brief.pdf) · [Download dashboard and code](https://github.com/abcdqdq/RiskScope/archive/refs/heads/main.zip)

**Two portfolios earned about 9% a year. One took two years longer to recover its previous peak.** RiskScope compares a portfolio of 12 US industries with an equally weighted mix of business equipment, finance and energy across 6,539 trading days from 2000 to 2025.

**Try it offline.** [Download the ZIP](https://github.com/abcdqdq/RiskScope/archive/refs/heads/main.zip), extract it and open `output/Preview.html` in a browser. Switch between English and Chinese in the header. No installation or network connection is needed to explore the preview.

[![RiskScope portfolio overview with daily risk measures and a month-end growth chart](docs/dashboard-en.png)](https://github.com/abcdqdq/RiskScope/archive/refs/heads/main.zip)

## Why the difference mattered

Both portfolios hit their deepest trough on 9 March 2009. A regained its old peak on 18 January 2011. B took until 22 January 2013. For investors with a spending deadline, the recovery dates tell a story that annualised returns miss.

| 2000–2025 | A · 12 industries | B · 3 industries | US market |
|---|---:|---:|---:|
| Compound annual return | 9.02% | 9.22% | 8.31% |
| Maximum drawdown | −53.98% | −58.33% | −54.57% |
| Annualised volatility | 18.60% | 22.93% | 19.66% |
| Volatility in calm markets | 9.15% | 11.30% | 9.47% |
| Volatility under stress | 33.14% | 40.72% | 34.58% |

A prior VIX close below 15 defines a calm day. A reading of 25 or more defines stress. The volatility gap between B and A increased by **5.44 percentage points** from calm to stress. A paired block bootstrap puts the 95% interval at 4.07 to 6.73 points. The volatility ratio stayed near 1.23 in both regimes. The two portfolios could have scaled up proportionally.

## Explore the evidence

1. **Overview** · Choose 2007–2013 and select Drawdown. The preview plots month-end observations. Daily closes determine the maximum drawdown and recovery dates, so the chart can miss a mid-month low.
2. **Regimes** · Compare rising and falling Treasury yields. Each portfolio has its own 63 worst stress days in the full sample. Only 53 dates overlap.
3. **Attribution** · Switch portfolios to compare risk contributions and correlation matrices. Higher individual industry volatility contributed +6.03 points to the change in the gap. Correlations offset 0.59 points.
4. **Portfolios** · Compare all 220 three-industry mixes. At a return tolerance of ±0.50 percentage points relative to A, 80 qualified. Toggle **Signed gap** and **Distance** to see why they give different counts.

| Question | Definition, with gap = three-industry volatility minus A | Full sample | Later period¹ |
|---|---|---:|---:|
| Did volatility rise more than A’s? | Stress gap exceeds calm gap | 40 / 80 | 16 / 36 |
| Did the portfolios move further apart? | Absolute stress gap exceeds absolute calm gap | 68 / 80 | 29 / 36 |

¹ The later period evaluates 2013–2025 using only the 36 portfolios selected on 2000–2012 returns. Only five still matched returns. B was chosen retrospectively and did not qualify in the early period. The estimates illustrate an observed contrast. They cannot isolate a causal effect of industry count or establish equal expected returns.

## Reproduce the study

Tested with Python 3.12, NumPy 2.3.5, pandas 2.2.3 and SQLite. From the extracted project directory, run the following commands.

```bash
python -m venv .venv
source .venv/bin/activate
# Windows PowerShell users can activate with .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py --download
```

Open `output/RiskScope.html` for daily charts and data exports. Subsequent runs of `python run.py` reuse local inputs. The public version excludes source files, the database and embedded daily series. Data vendors may revise history. The PDF files represent the published research snapshot.

| Stage | Implementation |
|---|---|
| Download and validate | [Python ETL](etl.py), [SQLite schema](sql/schema.sql), [as-of joins and lags](sql/panel.sql) |
| Measure risk | [Portfolio paths and attribution](research.py), [independent SQL checks](sql/risk_check.sql) |
| Quantify uncertainty | [Paired block bootstrap and three-factor HAC regressions](inference.py) |
| Check selection bias | [Combinations and time split](universe.py), [all results](output/universe.csv) |
| Build and verify | [Monthly preview](preview.py), [dashboard](dashboard.py), [tests](tests), [browser checks](check_ui.py) |

To rebuild print-ready PDFs and run optional browser checks, install Chromium and the Noto Sans CJK SC font for Chinese text. The following commands use Playwright's local Chromium installation when no system Chromium is available.

```bash
python -m pip install -r requirements-pdf.txt
python -m playwright install chromium
python run.py --pdf
python check_ui.py --preview
python check_ui.py
```

## Data and scope

The [Kenneth R. French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) provides value-weighted industry portfolios and market factors. [Cboe](https://www.cboe.com/tradable_products/vix/vix_historical_data/) supplies VIX closes. [FRED](https://fred.stlouisfed.org/series/DGS10) supplies 10-year US Treasury yields. The rate filter uses the 63-trading-day change lagged two sessions. The main comparison rebalances across industries daily and reports nominal USD returns before costs and taxes. [Implementation checks](output/implementation.csv) vary costs and rebalancing frequency.

[Chinese research report](output/research.pdf) · [Data dictionary](docs/data.md) · [Statistical methods](docs/inference.md) · [Portfolio comparisons](docs/universe.md)
