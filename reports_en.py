"""Render a three-page English research note from the public aggregate files only."""
import argparse
import csv
import hashlib
import json
import math
import shutil
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parent / "output"
CASE = "Enrgy|BusEq|Money"
EXAMPLE = "NoDur|Shops|Hlth"
BAND = 0.005
TEAL, ORANGE, INK = "#008575", "#d95e29", "#123942"

CSS = """
@page {size:A4;margin:0}
* {box-sizing:border-box}
body {margin:0;color:#15343d;font:14px/1.4 Arial,'Liberation Sans',sans-serif;
      font-variant-numeric:tabular-nums;-webkit-print-color-adjust:exact}
article {width:210mm;height:296.8mm;position:relative;padding:10mm 14mm 11mm;break-after:page;background:white}
article:last-child {break-after:auto}
header,footer,.logo,.row,.legend,.duo {display:flex;align-items:center;justify-content:space-between}
header {border-bottom:2px solid #123942;padding-bottom:13px}
.logo {font-weight:700;font-size:22px;letter-spacing:-.8px;gap:7px}
.tag, .kicker {font-size:11.5px;letter-spacing:1.6px;font-weight:bold;text-transform:uppercase}
.tag {color:#4b666f}
.kicker {color:#00796b;margin:14px 0 6px}
h1,h2,h3,p,figure {margin:0}
h1 {font-size:32px;line-height:1.15;letter-spacing:-1.1px}
h2 {font-size:19px;line-height:1.3;letter-spacing:-.4px;margin:17px 0 6px}
h3 {font-size:16px}
p {color:#334f57;margin-top:7px}
.lead {color:#264951;font-size:16px;line-height:1.39;margin-top:10px}
.note,figcaption {color:#526c73;font-size:12.5px;line-height:1.4;margin:8px 0 0}
.row {margin:17px 0 6px}
.row h2 {margin:0}
.legend {gap:15px;color:#38565f;font-size:12.5px}
.legend i {display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}
table {border-collapse:collapse;width:100%;margin-top:12px;font-size:14px}
th,td {border-bottom:1px solid #d3e2e2;padding:7px 10px;white-space:nowrap;text-align:right}
th {background:#edf4f4;font-size:13px;color:#36555e}
th:first-child,td:first-child {text-align:left}
td:first-child {font-weight:bold}
.a {color:#007869}.b {color:#b04b22}
figure {margin-top:12px}
figure svg {display:block;width:97%;margin:auto;font:13px Arial,'Liberation Sans',sans-serif;fill:#47636b}
figure svg .big {font-size:14px;font-weight:bold;fill:#15343d}
.box {margin-top:15px;background:#123942;color:white;border-radius:7px;padding:13px 17px}
.box p {font-size:14px;color:#eef8f7;margin:4px 0 0}
.duo {align-items:stretch;gap:14px;margin:14px 0}
.duo div {flex:1;background:#eaf6f3;padding:13px 17px;border-radius:6px}
.duo div+div {background:#fcf1ea}
.duo strong {font-size:25px;line-height:1.2;display:block;letter-spacing:-.7px;margin-bottom:4px}
.duo p {color:inherit;font-size:14px;line-height:1.37;margin:0}
footer {position:absolute;left:14mm;right:14mm;bottom:10mm;padding-top:11px;
        border-top:1px solid #b9ccce;color:#4b666f;font-size:12px;line-height:1.5}
footer b {font-size:13px;color:#15343d}
@media screen {body{background:#dce6e8}article{margin:18px auto;box-shadow:0 1px 12px #163d4615}}
"""

LOGO = """<div class="logo"><svg width="30" height="29" viewBox="0 0 36 36" aria-hidden="true">
<path d="M2 23 13 4h9L7 30Z" fill="#008575"/><path d="M11 31 26 5l5 8-10 18Z" fill="#123942"/>
<path d="M25 31 33 17l2 14Z" fill="#008575"/></svg>RiskScope</div>"""


def read_csv(name):
    with (OUT / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def long_date(value):
    d = date.fromisoformat(value)
    return f"{d:%B} {d.day}, {d.year}"


def pct(x):
    return f"{x:.2%}".replace("-", "−")


def pp(x):
    return f"{x*100:+.2f}".replace("-", "−")


def bounds(ci, formatter=pp):
    return " to ".join(map(formatter, ci))


def table(headers, rows):
    head = "".join(f'<th scope="col">{h}</th>' for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in rows)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def legend(a, b, colors=(TEAL, ORANGE)):
    return '<div class="legend">' + "".join(
        f'<span><i style="background:{color}"></i>{key}</span>'
        for key, color in zip((a, b), colors)) + "</div>"


def page(number, section, title, contents):
    return f"""<article><header>{LOGO}<div class="tag">US equity research &nbsp; / &nbsp; 2000–2025</div></header>
    <main><div class="kicker">0{number} &nbsp; / &nbsp; {section}</div><h1>{title}</h1>{contents}</main>
    <footer><span>Kenneth R. French Data Library &nbsp; · &nbsp; Cboe VIX &nbsp; · &nbsp; Federal Reserve H.15 via FRED<br>
    Python simulation in US dollars &nbsp; · &nbsp; Volatility and tail losses cross-checked in SQLite</span>
    <b>0{number} &nbsp; / &nbsp; 03</b></footer></article>"""


def svg(height, description, body):
    return f'<svg viewBox="0 0 680 {height}" role="img" aria-label="{description}">{body}</svg>'


def bars(summary):
    parts = ['<text x="660" y="13" text-anchor="end">B − A in pp</text>']
    width = 363 / max(summary[state][key]["vol"] for state in ["low", "mid", "high"] for key in "ab")
    for i, (regime, label) in enumerate([("low", "Calm"), ("mid", "Intermediate"), ("high", "Stress")]):
        row = summary[regime]
        y = 39 + 59 * i
        parts.append(f'<text x="1" y="{y-4}" class="big">{label}</text>'
                     f'<text x="1" y="{y+14}">{row["a"]["n"]:,} days</text>')
        for key, color, offset in [("a", TEAL, -16), ("b", ORANGE, 3)]:
            w = width * row[key]["vol"]
            parts.append(f'<rect x="115" y="{y+offset}" width="{w:.1f}" height="14" fill="{color}"/>'
                         f'<text x="{122+w:.1f}" y="{y+offset+12}">{pct(row[key]["vol"])}</text>')
        parts.append(f'<text x="660" y="{y+5}" class="big" text-anchor="end">'
                     f'{pp(row["b"]["vol"]-row["a"]["vol"])}</text>')
    return svg(181, "Annualized volatility of each portfolio by prior VIX close", "".join(parts))


def overview(s, inference):
    main = inference["main"]
    a, b = s["full"]["a"], s["full"]["b"]
    rows = []
    for name, key in [('<span class="a">A · 12 industries</span>', "a"),
                      ('<span class="b">B · 3 industries</span>', "b"), ("US market", "mkt")]:
        r = s["full"][key]
        rows.append([name, pct(r["cagr"]), pct(r["vol"]), pct(r["mdd"]), f'{r["sharpe"]:.2f}'])
    tail = s["high"]
    return page(1, "Portfolio comparison", "The risk behind a 9% annual return", f"""
    <p class="lead">Two portfolios beat the US market over {inference['years']} years. Their annualized returns were just
    {abs(main['cagr']['estimate'])*100:.2f} percentage points apart. The three-industry portfolio took two years longer to recover
    from the financial crisis.</p>
    <h2>Two ways to allocate the same capital</h2>
    <p>A splits capital equally across Kenneth French’s 12 US industry portfolios. B splits it equally across business equipment, financials and energy. Both rebalance daily and weight stocks by market value within industries. B was selected after reviewing returns.</p>
    {table(["Portfolio", "Annualized return", "Volatility", "Max drawdown", "Sharpe"], rows)}
    <p class="note">Returns compound over {inference['n']:,} days with dividends, before fees and taxes. Volatility is the daily
    sample standard deviation times √252. Sharpe = √252 × mean daily excess return ÷ its standard deviation.</p>
    <div class="row"><h2>Annualized volatility by market regime</h2>{legend("A · 12 industries", "B · 3 industries")}</div>
    <figure>{bars(s)}<figcaption>The prior trading day’s VIX close sets the regime. Below 15 is calm, 25 or higher is stress and the rest is intermediate. Differences in percentage points (pp) use unrounded figures.</figcaption></figure>
    <h2>How much could an investor lose?</h2>
    <p>On $100,000, the average loss across each portfolio’s worst 5% of stress days
    was <b>${tail['a']['es']*100000:,.0f} for A</b> and <b>${tail['b']['es']*100000:,.0f} for B</b>.
    Each average covers {main['high']['tails']} days, which can differ by portfolio. Single-day losses can be larger.</p>
    <div class="box"><h3>Time to recovery matters for cash needs</h3>
    <p>Both portfolios hit their trough on {long_date(a['trough'])}.
    A regained its 2007 peak on {long_date(a['recovered'])}.
    B regained its own peak on {long_date(b['recovered'])}.
    Earlier withdrawals could have locked in losses.</p></div>""")


def decomposition(s):
    data = s["shift"]
    scale = 464 / max(r["total"] for r in data.values())
    parts = []
    for i, key in enumerate("ab"):
        r, y = data[key], 3 + 38*i
        w1, w2 = r["scale"]*scale, r["dependence"]*scale
        parts.append(f'<text x="1" y="{y+18}" class="big">Portfolio {key.upper()}</text>')
        for x, w, field, color in [(99, w1, "scale", TEAL), (99+w1, w2, "dependence", INK)]:
            parts.append(f'<rect x="{x:.2f}" y="{y}" width="{w:.2f}" height="27" fill="{color}"/>'
                         f'<text x="{x+w/2:.1f}" y="{y+18}" text-anchor="middle" fill="white">'
                         f'{r[field]*100:.2f}</text>')
        parts.append(f'<text x="{111+w1+w2:.1f}" y="{y+18}" class="big">{pp(r["total"])} pp</text>')
    return svg(72, "Contributions of industry volatility and correlation to the change in portfolio volatility",
               "".join(parts))


def evidence(s, f):
    m = f["main"]
    rows = []
    for name, k in [("Volatility gap, pp", "vol"), ("Daily ES gap, pp", "es"), ("Volatility ratio", "ratio")]:
        r = m[k]
        fmt = "{:.3f}".format if k == "ratio" else pp
        rows.append([name, *(fmt(r[field]) for field in ("low", "high", "estimate")), bounds(r["ci"], fmt)])
    diff = {k: s["shift"]["b"][k] - s["shift"]["a"][k] for k in ("scale", "dependence")}
    market = f["factors"]["market"]
    return page(2, "Inference and attribution", "Why did the volatility gap widen?", f"""
    <p class="lead">B was about 1.23 times as volatile as A in both regimes. That ratio translated into a
    much larger difference in percentage points when market volatility rose.</p>
    <h2>How much did the gap change?</h2>
    <p>Each gap is B minus A. Expected shortfall (ES) is the average loss on each portfolio’s
    worst 5% of days in a regime, rounding the day count up. For the volatility ratio, divide B by A.</p>
    {table(["Measure", "Calm", "Stress", "Change", "95% interval for change"], rows)}
    <p class="note">Change equals stress minus calm for the gaps and stress divided by calm for the ratio.
    The ratio interval includes 1, consistent with proportional increases in volatility.</p>
    <p>A circular block bootstrap resampled {f['blocks'][0]['length']} consecutive trading days at a time,
    keeping both returns and the VIX label together. Intervals use the 2.5th and 97.5th percentiles of
    {f['draws']:,} resamples. The 95% intervals for the change in the volatility gap also excluded zero with 5- and 60-day blocks. Longer periods of dependence may still affect precision.</p>
    <div class="row"><h2>From calm to stress</h2>{legend("Industry volatility", "Correlations", (TEAL, INK))}</div>
    <figure>{decomposition(s)}
    <figcaption>Change in annualized volatility, in percentage points. The two-factor Shapley decomposition
    replaces industry volatilities and correlations in both orders and averages each input’s contribution.</figcaption></figure>
    <p>Changes in industry volatility added <b>{diff['scale']*100:.2f} pp</b> to the gap.
    Average correlations rose from {s['low']['a']['mean_corr']:.2f} to {s['high']['a']['mean_corr']:.2f}
    for A and from {s['low']['b']['mean_corr']:.2f} to {s['high']['b']['mean_corr']:.2f} for B.
    The correlation changes raised A’s volatility more, offsetting <b>{-diff['dependence']*100:.2f} pp</b>
    of the increase in the gap.</p>
    <h2>Market exposure and sensitivity checks</h2>
    <p>Controlling for size and value in a Fama–French regression, B’s market beta was
    {market['b']:.3f} versus {market['a']:.3f} for A. The 95% interval for the difference was
    {bounds(market['ci'], '{:.3f}'.format)} using Newey–West standard errors with 20 lags.
    The interval for the daily alpha difference included zero.</p>
    <p>Excluding 2008, 2009 and 2020 reduced the change in the volatility gap to
    {pp(f['checks'][7]['vol'])} pp. The change was {pp(f['checks'][3]['vol'])} pp with rising 10-year Treasury yields and {pp(f['checks'][4]['vol'])} pp with falling yields, using 63-day changes lagged two trading days.</p>
    <p class="note">Intervals treat the portfolio choices as fixed. They do not adjust for case selection or multiple comparisons.</p>""")


def scatter(rows):
    x0, x1 = math.floor(min(r["cagr"] for r in rows)*100), math.ceil(max(r["cagr"] for r in rows)*100)
    bound = math.ceil(max(abs(r["change"]) for r in rows)*100/4)*4
    x = lambda v: 42 + (v-x0)*605/(x1-x0)
    y = lambda v: 12 + (bound-v)*200/(2*bound)
    center = (rows[0]["cagr"]-rows[0]["gap_cagr"])*100
    left, right = x(center-100*BAND), x(center+100*BAND)
    parts = [f'<rect x="{left:.2f}" y="12" width="{right-left:.2f}" height="200" fill="#e4f4f0"/>']
    for v in range(-bound, bound+1, 4):
        line = "#778f97" if not v else "#d7e3e5"
        parts.append(f'<path d="M42 {y(v):.1f}h605" stroke="{line}"/>'
                     f'<text x="32" y="{y(v)+4:.1f}" text-anchor="end">{v}</text>')
    for v in range(x0, x1+1):
        parts.append(f'<text x="{x(v):.1f}" y="232" text-anchor="middle">{v}%</text>')
    for r in sorted(rows, key=lambda row: (row["matched"], row["names"] in [CASE, EXAMPLE])):
        cx, cy = x(r["cagr"]*100), y(r["change"]*100)
        special = r["names"] in [CASE, EXAMPLE]
        color = ORANGE if special else TEAL if r["matched"] else "#9baeb6"
        parts.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{5.6 if special else 3.45}" '
                     f'fill="{color}" fill-opacity="{1 if special else .82}" stroke="white" stroke-width=".7"/>')
        if special:
            label = "Portfolio B" if r["names"] == CASE else "Counterexample"
            parts.append(f'<path d="M{cx+6:.1f} {cy:.1f}H550" stroke="{ORANGE}"/>'
                         f'<text x="556" y="{cy+4:.1f}" fill="#a44016" font-weight="bold">{label}</text>')
    return svg(239, "Change in the signed volatility gap against annualized return for all three-industry portfolios",
               "".join(parts))


def selection(f):
    rows = []
    for raw in read_csv("universe.csv"):
        r = {key: float(raw[key]) for key in ("gap_cagr", "cagr", "gap_low", "gap_high", "high",
                                               "early_gap_cagr", "late_gap_cagr", "late_gap_low", "late_gap_high")}
        r.update(names=raw["names"], matched=abs(r["gap_cagr"]) <= BAND, change=r["gap_high"]-r["gap_low"])
        rows.append(r)
    sample = sorted((r for r in rows if r["matched"]), key=lambda r: -r["change"])
    count = len(sample)
    rank = next(i for i, r in enumerate(sample, 1) if r["names"] == CASE)
    example = next(r for r in sample if r["names"] == EXAMPLE)
    candidates = [r for r in rows if abs(r["early_gap_cagr"]) <= BAND]
    costs = {r["portfolio"]: float(r["cagr"]) for r in read_csv("implementation.csv")
             if r["rebalance"] == "monthly" and float(r["bps"]) == 10}
    return page(3, "Selection and validation", "How representative was portfolio B?", f"""
    <p class="lead">Of {len(rows)} possible three-industry portfolios, {count} earned annualized returns within
    ±{BAND*100:.2f} pp of A. Among those matches, B ranked <b>#{rank}</b> by the increase in its signed volatility gap.</p>
    <h2>Change in the signed volatility gap vs. annualized return</h2>
    <p class="note">Vertical axis in percentage points. Each dot represents an equal-weight portfolio.
    The shaded band marks the return screen. Orange dots highlight two portfolios inside that band.</p>
    <figure>{scatter(rows)}</figure>
    <div class="duo"><div><strong class="a">{sum(r['change'] > 0 for r in sample)} / {count}</strong>
    <p>The signed gap rose. Subtracting A’s volatility gave a higher value under stress.</p></div>
    <div><strong class="b">{sum(abs(r['gap_high']) > abs(r['gap_low']) for r in sample)} / {count}</strong>
    <p>The absolute gap widened. Volatility moved farther from A’s in either direction.</p></div></div>
    <p>An equal mix of consumer nondurables, wholesale and retail services, and health care returned {pct(example['cagr'])} a year. Its volatility gap went from {pp(example['gap_low'])} to {pp(example['gap_high'])} pp.
    It moved farther <b>below</b> A, increasing the absolute gap as the signed gap fell.</p>
    <h2>Would an earlier screen have picked the same portfolios?</h2>
    <p>The 2000–2012 screen selected {len(candidates)} portfolios and excluded B. Keeping that list fixed,
    only {sum(abs(r['late_gap_cagr']) <= BAND for r in candidates)} still matched in 2013–2025.
    Over that later period, {sum(r['late_gap_high'] > r['late_gap_low'] for r in candidates)} had a higher signed gap
    under stress and {sum(abs(r['late_gap_high']) > abs(r['late_gap_low']) for r in candidates)} had a wider absolute gap.
    Shared holdings and dates make these observations dependent.</p>
    <p class="note">Over the full sample with monthly rebalancing at 10 basis points per dollar traded, A and B earned {pct(costs['a'])}
    and {pct(costs['b'])} a year. This excludes trading within industries, taxes and market impact.</p>
    <div class="box"><h3>Implications for portfolio review</h3>
    <p>Compare stress losses and recovery time alongside returns. Industry count alone cannot isolate the
    effect of diversification because the holdings change as well. The 95% interval for the annualized return gap spans {bounds(f['main']['cagr']['ci'])} pp, so the historical match leaves considerable uncertainty.</p></div>""")


def generate(pdf=False):
    s, f = [json.loads((OUT / (name + ".json")).read_text(encoding="utf-8"))
            for name in ["summary", "inference"]]
    html = (f'<!doctype html><html lang="en"><meta charset="utf-8">'
            f'<title>RiskScope | The risk behind a 9% annual return</title><style>{CSS}</style><body>'
            + overview(s, f) + evidence(s, f) + selection(f) + "</body></html>")
    source = OUT / "research-en.html"
    source.write_bytes(html.encode("utf-8"))
    if not pdf:
        return

    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(offline=True)
        page.emulate_media(media="print")
        page.set_content(html)
        page.evaluate("document.fonts.ready")
        gaps = page.evaluate("""Array.from(document.querySelectorAll('article'), e =>
            e.querySelector('footer').getBoundingClientRect().top -
            e.querySelector('main').getBoundingClientRect().bottom)""")
        print("Space above footers in pixels", gaps)
        if min(gaps) < 8:
            raise ValueError("Insufficient clearance above a footer. Check fonts and line breaks.")
        page.pdf(path=str(OUT / "research-en.pdf"), print_background=True, prefer_css_page_size=True)
        browser.close()
    (OUT / "research-en.sha256").write_text(hashlib.sha256(source.read_bytes()).hexdigest(), encoding="ascii")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pdf", action="store_true", help="Also print A4 pages in headless Chromium")
    generate(cli.parse_args().pdf)
