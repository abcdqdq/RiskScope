"""Generate print layouts from model outputs. Optional --pdf needs Playwright + Chromium."""
import argparse
import json
import hashlib
import shutil
from pathlib import Path
import pandas as pd
import numpy as np
from research import OUT

def load(name):
    return json.loads((OUT/(name+'.json')).read_text(encoding='utf8'))

s=load('summary')
f=load('inference')
a,b=s['full']['a'],s['full']['b']
inf=f['main']
u=pd.read_csv(OUT/'universe.csv')
matched=u[u.matched]
early=u[u.early_matched]
ret=pd.read_csv('data/returns.csv',index_col='date',parse_dates=True,
                usecols=['date','a','b','vix_lag'])
stress=ret.loc[ret.vix_lag>=25]
tail_n=int(np.ceil(.05*len(stress)))
# As in research.risk, ties are resolved in chronological order.
tail_days=[stress[k].nsmallest(tail_n).index for k in 'ab']
overlap=len(tail_days[0].intersection(tail_days[1]))


def gap_counts(group, prefix=''):
    # Count a directional shift and a change in distance separately.
    high=group[prefix+'gap_high']
    low=group[prefix+'gap_low']
    return int((high>low).sum()), int((high.abs()>low.abs()).sum())


signed, farther=gap_counts(matched)
late_signed, late_farther=gap_counts(early,'late_')
impl=pd.read_csv(OUT/'implementation.csv')
A,B='#008575','#d95e29'
colors=[A,B]
css="""
@page{size:A4;margin:0}*{box-sizing:border-box}
body{margin:0;color:#13333c;font:15px/1.7 Arial,'Noto Sans CJK SC','Microsoft YaHei',sans-serif;font-variant-numeric:tabular-nums;-webkit-print-color-adjust:exact}
article{height:296.8mm;width:210mm;padding:11mm 15mm 10mm;position:relative;break-after:page}
article:last-child{break-after:auto}
header,footer,.row,.legend,.two,.barrow{display:flex;align-items:center;justify-content:space-between}
header{border-bottom:2px solid #123841;padding-bottom:12px;margin-bottom:24px;font-weight:bold;font-size:13px;letter-spacing:.7px}
.logo{font-size:21px;letter-spacing:-.65px;display:flex;align-items:center;gap:7px}
footer{position:absolute;bottom:10mm;left:15mm;right:15mm;border-top:1px solid #b7c9cc;padding-top:10px;font-size:11.5px;color:#57717b;line-height:1.65}
h1,h2,h3,p{margin:0}h1{font-size:31px;line-height:1.42;letter-spacing:-.75px}h2{font-size:19px;letter-spacing:-.4px;margin:20px 0 7px}h3{font-size:16px}
p{margin:7px 0;color:#3d575e}.lead{font-size:16px;line-height:1.8;margin:11px 0 18px}.kicker{color:#008575;font-size:12px;letter-spacing:1.6px;font-weight:bold;margin-bottom:8px}
.two{gap:18px;align-items:stretch;margin:18px 0}.two>div{flex:1}
.card{background:#edf6f4;padding:14px 18px;border-radius:8px}.card.alt{background:#fcf2ec}
.a,.card b{color:#007c70}.b,.alt b{color:#bd4e1c}
.num{font:bold 29px/1.4 Arial;margin:3px 0;letter-spacing:-.65px}
.sub,.legend{font-size:13px;color:#51686f}.legend{gap:16px}.legend i{background:#008575;width:10px;height:10px;display:inline-block;margin-right:6px;border-radius:2px}
.graph{margin:14px 0 10px}.barrow{margin:11px 0;line-height:1.4;font-size:13px}
.barrow strong{width:95px}.barrow>div{width:443px}.barrow aside{width:115px;text-align:right;font-weight:bold}
.bar{display:flex;align-items:center;gap:6px;font-size:12px;height:21px;font-weight:600}
.bar i{display:inline-block;height:13px;border-radius:0 2px 2px 0}
.box{padding:17px 20px;background:#123942;color:white;border-radius:8px;margin-top:18px}
.box p{color:#e2f1f1;margin:4px 0 0;font-size:14px}
.section{border-top:1px solid #d7e1e1;margin-top:19px;padding-top:15px}
table{width:100%;border-collapse:collapse;font-size:13.5px;margin:13px 0}
td,th{padding:8px 9px;text-align:right;border-bottom:1px solid #d9e3e4;white-space:nowrap}
td:first-child,th:first-child{text-align:left}
th{background:#ebf3f2;color:#284d53;font-size:13px;font-weight:600}
tr.key{background:#fcf2ec;font-weight:600}
.formula{padding:12px 16px;background:#f1f5f6;border-left:3px solid #008575;font-size:14px;margin:14px 0}
small{font-size:12.5px;color:#5c727a}
figure{margin:10px 0 4px}svg{display:block}
@media screen{body{background:#dae5e7}article{margin:20px auto;background:white}}
"""
logo='<span class="logo"><svg width="30" height="29" viewBox="0 0 36 36"><path d="M2 23 13 4h9L7 30Z" fill="#008575"/><path d="M11 31 26 5l5 8-10 18Z" fill="#123942"/><path d="M25 31 33 17l2 14Z" fill="#008575"/></svg>RiskScope</span>'
legend=f'<div class="legend"><span><i></i>A 十二行业</span><span><i style="background:{B}"></i>B 三行业</span></div>'
def pct(x): return f'{x:.2%}'.replace('-','−')
def pp(x): return f'{x*100:+.2f}'.replace('-','−')
def ci(r): return ' 至 '.join(pp(x) for x in r['ci'])
def table(head,rows,focus=-1):
    cells=lambda row,t: ''.join(f'<{t}>{v}</{t}>' for v in row)
    return '<table><tr>'+cells(head,'th')+'</tr>'+''.join('<tr class="'+('key' if j==focus else '')+'">'+cells(row,'td')+'</tr>' for j,row in enumerate(rows))+'</table>'
def page(i,title,body):
    heading='研究简报　 /　 美股组合　 2000 – 2025' if not i else '研究方法与证据　 /　 '+title
    foot=f'来源　Kenneth R. French Data Library、Cboe VIX、FRED DGS10　｜　2000 – 2025 年，{len(ret):,} 个交易日。'
    foot+='<br>按前一交易日 VIX 收盘分组，低于 15 为平静，达到 25 为高压。每日恢复等权，美元收益未扣税费。' if not i else '<br>Financial Data Analytics &amp; Risk Dashboard　 /　 美国行业组合的状态风险研究'
    return f'<article><header>{logo}<span>{heading}</span></header><main>{body}</main><footer><span>{foot}</span><b>{i or 1} / {4 if i else 1}</b></footer></article>'
def bars():
    out=''
    for key,title in zip(['low','mid','high'],['平静','常态','高压']):
        r=s[key]
        pair=''.join(f"""<div class="bar"><i style="width:{r[k]['vol']*860:.2f}px;background:{c}"></i>{pct(r[k]['vol'])}</div>""" for k,c in zip('ab',colors))
        out+=f"""<div class="barrow"><strong>{title}<br><small>{r['a']['n']:,} 天</small></strong><div>{pair}</div><aside>{pp(r['b']['vol']-r['a']['vol'])} 个百分点</aside></div>"""
    return '<div class="graph">'+out+'</div>'

def brief():
    head=f"""<h1>年化收益相差 {100*(b['cagr']-a['cagr']):.2f} 个百分点，重返前高却相差两年</h1>
    <p class="lead">把资金平分到美国十二个行业，或只投商业设备、金融和能源，26 年的年化收益都在 9% 左右。市场承压时，三行业组合波动更大，遭遇严重亏损时损失也更重。</p>
    <div class="two">"""
    for i,(x,name) in enumerate([(a,'A　十二行业等权'),(b,'B　三行业等权')]):
        head+=f"""<div class="card {'alt' if i else ''}"><h3>{name}</h3><div class="num"><b>{pct(x['cagr'])}</b> <small>年化收益</small></div><div class="sub">最大回撤 <strong>{pct(x['mdd'])}</strong>　·　{pd.Timestamp(x['recovered']).year} 年 {pd.Timestamp(x['recovered']).month} 月收复前高</div></div>"""
    head+=f"""</div><div class="row section"><h3>市场压力越大，两个组合的波动相差越多</h3>{legend}</div>
    <p class="sub">各市场状态下的年化波动率，数值越大代表涨跌越剧烈。右侧为 B 减 A。</p>{bars()}
    <p>从平静到高压，B 高于 A 的幅度从 <b>{inf['vol']['low']*100:.2f}</b> 增至 <b>{inf['vol']['high']*100:.2f} 个百分点</b>。两种环境下，B 的波动率都约为 A 的 1.23 倍。两组波动同步放大，原有的差距随之拉大。</p>
    <h2>如果投入 10 万美元，差距意味着什么？</h2>
    <p>按日初各有 10 万美元估算，高压期各自最差的 5% 交易日里，A 平均每天损失 <b>{s['high']['a']['es']*100000:,.0f} 美元</b>，B 损失 <b>{s['high']['b']['es']*100000:,.0f} 美元</b>。两组各取 {tail_n} 天，只有 {overlap} 天重合。单日损失仍可能更高。</p>
    <p>两组都在 2009 年 3 月 9 日跌到谷底。若在各自 2007 年的高点买入，持有 B 的投资者要多等约两年才回本。若有明确用款日期，这段等待尤其重要。</p>
    <div class="box"><h3>筛选组合时，先看能承受的损失和等待时间</h3>
    <p>在年化收益与 A 相差不超过 0.5 个百分点的 {len(matched)} 种三行业搭配中，从平静到高压，有 {farther} 种与 A 的波动率距离拉大，但只有 {signed} 种的「三行业减 A」差值上升。有些搭配本来就比 A 平稳，高压时优势更大。B 是事后选出的案例，单看行业数量无法判断风险。</p></div>"""
    return page(0,'',head)

def paths():
    nav=(ret[['a','b']]+1).cumprod()
    dd=(nav/nav.cummax().clip(lower=1)-1).loc['2007':'2013'].resample('ME').last()
    x=lambda i:48+i*610/(len(dd)-1)
    y=lambda d:17-224*d
    svg='<svg width="677" height="189" style="font:12px Arial;fill:#5b727b">'
    for tick in [0,-.2,-.4,-.6]:
        svg+=f'<text x="38" text-anchor="end" y="{y(tick)+4}">{tick:.0%}</text><path stroke="#d7e0e1" d="M48 {y(tick)}h610"/>'
    for k,c in zip('ab',colors):
        coords=' '.join(f'{x(i):.1f},{y(v):.1f}' for i,v in enumerate(dd[k]))
        svg+=f'<polyline points="{coords}" fill="none" stroke="{c}" stroke-width="1.55"/>'
    for year in range(2007,2014):
        svg+=f'<text x="{x(np.where(dd.index.year==year)[0][0])}" y="178">{year}</text>'
    for k,c in zip([a,b],colors):
        pos=x(dd.index.searchsorted(k['recovered']))
        svg+=f'<circle cx="{pos}" cy="17" r="4" fill="{c}"/><text fill="{c}" x="{pos}" text-anchor="middle" y="10">{k["recovered"][:7]}</text>'
    return svg+'</svg>'

def paper():
    rows=[[n,pct(r['cagr']),pct(r['vol']),pct(r['mdd']),pct(r['es']),f"{r['sharpe']:.3f}"] for n,r in zip(['A 十二行业','B 三行业','美股市场'],[a,b,s['full']['mkt']])]
    first=f"""<div class="kicker">01　/　RESEARCH DESIGN</div><h1>收益相近时，风险差如何随市场压力变化？</h1>
    <p class="lead">2000–2025 年，两个组合的年化收益都超过美股市场，且相差不到 0.50 个百分点。用这个容差筛选历史案例，无法证明未来收益相等。</p>
    <h2>比较对象与研究设计</h2>
    <p>A 对 12 个行业每日等权，B 对商业设备（含计算机与软件）、金融、能源每日等权。行业内部采用 French 市值加权含分红收益。B 是看过收益后选出的案例。所有组合使用共同的美元交易日历，基准由市场超额收益加回无风险收益构造。</p>
    {table(['组合','复合年收益','年化波动率','最大回撤','单日 ES95','夏普比率'],rows)}
    <p class="sub">日收益按权重求和，逐日复利后按 26 个日历年折算。年化波动率为样本标准差乘 √252。夏普比率用超额日收益的均值除以其标准差再乘 √252。主表未扣税费。</p>
    <div class="row section"><h3>金融危机及其后的回撤路径（月末）</h3>{legend}</div>
    <figure>{paths()}</figure>
    <p>折线只取每月最后一个交易日的回撤。最大回撤和首次收复前高均按日净值计算，圆点标记收复月份。两组在 2009 年 3 月 9 日同日触底，B 的最大回撤多出 {100*(a['mdd']-b['mdd']):.2f} 个百分点，恢复时间晚了约两年。</p>
    <h2>为什么使用滞后状态？</h2>
    <p>用前一交易日的 VIX 收盘值分组，避免以当日冲击定义压力。SQL 只取截至相应日期的最新观测。持仓不随状态变化，回撤按连续净值计算，避免拼接不相邻的高压日期。</p>"""
    second=f"""<div class="kicker">02　/　CONDITIONAL RISK</div><h1>波动率相差更多，B 与 A 的比值基本稳定</h1>
    <p class="lead">按前一交易日收盘的 VIX 分组，达到 25 为高压日 H，低于 15 为平静日 L。比较各状态内 B 减 A 的有符号风险差，再衡量这一差值从平静到高压的变化。</p>
    <div class="formula">D(s) = 风险(B, s) − 风险(A, s)　　　Δ = D(H) − D(L)　　　原假设为 Δ = 0</div>
    {table(['分组','交易日','A 年化波动','B 年化波动','A 单日 ES95','B 单日 ES95'],[[n,s[k]['a']['n'],*[pct(s[k][p][t]) for t in ['vol','es'] for p in 'ab']] for n,k in zip(['平静','常态','高压'],['low','mid','high'])])}
    <p class="sub">单日 ES95 为各组合最差 5% 交易日的平均损失，天数向上取整。{len(stress):,} 个高压日中，两组各取 {tail_n} 天，仅 {overlap} 天重合。因此 ES95 差衡量各自极端损失的差异，不能当作同一批日期的平均亏损差。</p>
    <h2>按日期配对的区块重抽样</h2>
    <p>有放回地抽取连续 20 个交易日，样本末尾接回开头。收益与状态标签同步移动，保留共同冲击和短期波动聚集。每次取 {len(ret):,} 天，重复 3,000 次，报告第 2.5 和 97.5 百分位。差值以百分点计，倍率的变化用高压值除以平静值。</p>
    {table(['指标','平静','高压','变化','95% 区间'],[[n,pp(inf[k]['low']),pp(inf[k]['high']),pp(inf[k]['estimate']),ci(inf[k])] for k,n in [('vol','波动率差'),('es','单日 ES95 差')]]+[['波动倍率 B / A',*[f"{x:.3f}" for x in [inf['ratio']['low'],inf['ratio']['high'],inf['ratio']['estimate']]],' 至 '.join(f'{x:.3f}' for x in inf['ratio']['ci'])]])}
    <p>波动差与尾损差的区间均在零之上。倍率变化区间覆盖 1，这与两组波动同比例放大的解释相容。高压样本集中于少数危机，20 日区块可能无法保留更长周期的依赖关系。</p>
    <h2>收益相近的证据有多强？</h2>
    <p>全期年化收益差为 {pp(inf['cagr']['estimate'])} 个百分点，95% 区间为 {ci(inf['cagr'])} 个百分点，超出 ±0.50 的筛选容差。两者历史收益相近，无法据此证明长期预期收益等价。所有区间均以 A、B 名单固定为条件，未校正案例选择或多重比较。第 4 页进一步检验结论的适用范围。</p>"""
    shift=s['shift']
    rows=[[n,*[pp(shift[key][t] if key else shift['b'][t]-shift['a'][t]) for t in ['scale','dependence','total']]] for key,n in zip(['a','b',None],['A 十二行业','B 三行业','B − A'])]
    factors=f['factors']
    third=f"""<div class="kicker">03　/　RISK ATTRIBUTION</div><h1>波动差主要来自行业自身涨跌幅的变化</h1>
    <p class="lead">平静到高压期间，A 的平均行业相关系数从 {s['low']['a']['mean_corr']:.2f} 升至 {s['high']['a']['mean_corr']:.2f}，B 从 {s['low']['b']['mean_corr']:.2f} 升至 {s['high']['b']['mean_corr']:.2f}。两个组合的分散效果都减弱了。要解释两者的差距，还需分别计算行业波动率和相关结构的贡献。</p>
    <h2>固定资金权重，交换两组协方差矩阵的组成部分</h2>
    <div class="formula">V(d, R) = √[ (w ⊙ d)ᵀ R (w ⊙ d) ]　　d 为各行业年化波动率向量，R 为相关矩阵。</div>
    <p>从平静状态出发，先替换 d 再替换 R，并按相反顺序重复。把每个因素在两条路径上的边际变化取平均，即两因素 Shapley 分解。两项之和严格等于该组合的波动变化。下表按百分点展示，计算先于舍入。</p>
    {table(['高压减平静','行业波动率贡献','相关性贡献','波动率变化'],rows,2)}
    <p>相关性上升给 A 增加了更多波动，抵消了约 {100*(shift['a']['dependence']-shift['b']['dependence']):.2f} 个百分点的差距。该分解描述观察到的协方差变化，不代表改变某个行业权重会产生相同的因果效应。</p>
    <h2>谁在承担风险？</h2>
    <p>按欧拉分解，行业风险占比为 wᵢ(Σw)ᵢ / (wᵀΣw)。高压期，金融、能源、商业设备分别承担 B 的 {pct(s['high']['b']['contributions']['Money'])}、{pct(s['high']['b']['contributions']['Enrgy'])}、{pct(s['high']['b']['contributions']['BusEq'])}。取风险占比平方和的倒数，A 和 B 分别相当于 {s['high']['a']['effective']:.2f} 和 {s['high']['b']['effective']:.2f} 个均匀贡献的行业。该数字不度量独立风险源的数量。</p>
    <h2>控制规模与价值后，B 仍更敏感于市场</h2>
    {table(['三因子载荷','A','B','差值','HAC 95% 区间'],[[n,*[f"{round(factors[k][v],3) or 0:.3f}" for v in ['a','b','estimate']],' 至 '.join(f'{x:.3f}' for x in factors[k]['ci'])] for k,n in [('market','市场'),('smb','规模'),('hml','价值')]])}
    <p class="sub">分别将两组日超额收益及其差值对市场超额收益、SMB、HML 与截距回归。差值使用 Newey–West 20 阶稳健标准误。日截距差的区间覆盖零，风险暴露差异无法解读为超额回报能力。</p>"""
    r=u[u.names=='NoDur|Shops|Hlth'].iloc[0]
    case=matched.loc[matched.names=='Enrgy|BusEq|Money']
    rank=(f"第 {int(matched.widen.rank(ascending=False).loc[case.index[0]])} 名"
          if len(case) else '未入选')
    before='入选' if 'Enrgy|BusEq|Money' in early.names.values else '未入选'
    rows=[]
    for tol in [.0025,.005,.01]:
        group=u[u.gap_cagr.abs()<=tol]
        rows.append([f'±{100*tol:.2f}',len(group),sum(group.gap_high>0),*gap_counts(group)])
    costs=impl[(impl.rebalance=='monthly')&(impl.bps==10)].set_index('portfolio')
    fourth=f"""<div class="kicker">04　/　EXTERNAL VALIDITY</div><h1>三行业组合的风险并不总是更高</h1>
    <p class="lead">按年化收益与 A 的距离筛选 {len(u)} 种搭配。设 D 为三行业组合波动率减 A 的波动率。比较平静和高压时的 D 及其绝对值 |D|。前者保留方向，后者只看两者相距多远。</p>
    {table(['容差（百分点）','组合数','高压时波动高于 A','D 上升','|D| 扩大'],rows,1)}
    <p>按主容差，有符号差值上升的有 <b>{signed}/{len(matched)}</b>，绝对距离扩大的有 <b>{farther}/{len(matched)}</b>。B 的差值变化排{rank}。非耐用品、零售服务和医疗等权组合的 D 从 {pp(r.gap_low)} 降至 {pp(r.gap_high)} 个百分点，波动低于 A，距离反而扩大。</p>
    <h2>把挑选与检验分到两个时段</h2>
    <p>2000–2012 年按 ±0.50 个百分点选出 {len(early)} 组，B {before}。冻结名单，在 2013–2025 年复核。有符号差值上升 <b>{late_signed}/{len(early)}</b>，绝对距离扩大 <b>{late_farther}/{len(early)}</b>，仅 {sum(early.late_matched)} 组仍满足收益条件。时间切分仍受事后选择影响。</p>
    <h2>市场定义和危机年份是否主导结果？</h2>
    {table(['对照口径','平静 / 高压天数','波动差变化','尾损差变化'],[[c['label'] if i>2 else 'VIX 界限 '+str(c['cutoffs'][0])+' / '+str(c['cutoffs'][1]),' / '.join(map(str,c['n'])),pp(c['vol']),pp(c['es'])] for i,c in enumerate(f['checks']) if i in [1,2,3,4,7]])}
    <p class="sub">差值单位为百分点。10 年期美债收益率滞后两日再取 63 日变化，持平日不入方向组。改用 5 日或 60 日区块后，主案例波动差变化的 95% 区间仍在零以上。</p>
    <div class="box"><h3>交易摩擦与适用范围</h3><p>改为月末恢复等权，对每美元买卖金额收取 10 个基点，A 和 B 的年化收益分别为 {pct(costs.loc['a','cagr'])} 和 {pct(costs.loc['b','cagr'])}。行业组合是研究序列，模拟未计内部换股、税费及跟踪误差。各搭配共享行业与日期，组合占比无法解释为独立成功概率。</p></div>"""
    return ''.join(page(i,n,x) for i,(n,x) in enumerate(zip(['样本与路径','风险推断','风险来源','稳健性与边界'],[first,second,third,fourth]),1))

def generate(pdf=False):
    htmls={'brief':brief(),'research':paper()}
    for k,v in htmls.items():
        extra="" if k=="brief" else """
        body{font-size:14.5px;line-height:1.63}h2{margin:15px 0 6px;font-size:18px}
        p{margin:6px 0}.lead{font-size:15.5px;line-height:1.72;margin:9px 0 12px}
        table{margin:10px 0}th,td{padding:6px 9px}
        .formula{margin:10px 0;padding:10px 13px}
        article:nth-child(4) td{padding:5px 9px} article:nth-child(4) .box{padding:13px 18px;margin-top:12px} article:nth-child(4) h2{margin-top:12px}
        """
        html=f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>RiskScope · {k}</title><style>{css}{extra}</style><body>{v}</body></html>'
        htmls[k]=html
        (OUT/(k+'.html')).write_text(html,encoding='utf8')
    if pdf:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=shutil.which('chromium'))
            for k,html in htmls.items():
                pg=browser.new_page(offline=True)
                pg.emulate_media(media='print')
                pg.set_content(html)
                gaps=pg.evaluate("""Array.from(document.querySelectorAll('article'),e=>
                e.querySelector('footer').getBoundingClientRect().top-e.querySelector('main').getBoundingClientRect().bottom)""")
                print(k,'space before footers (px)',gaps)
                if min(gaps)<0:
                    raise ValueError('Report layout overflow. Check local Chinese fonts.')
                pg.pdf(path=str(OUT/(k+'.pdf')),print_background=True,prefer_css_page_size=True)
                (OUT/(k+'.sha256')).write_text(hashlib.sha256(html.encode()).hexdigest())
                pg.close()
            browser.close()

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--pdf',action='store_true')
    generate(cli.parse_args().pdf)
