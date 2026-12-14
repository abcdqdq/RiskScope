"""Build the reproducible portfolio paths, state statistics and risk attribution."""
import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

IND = 'NoDur Durbl Manuf Enrgy Chems BusEq Telcm Utils Shops Hlth Money Other'.split()
FOCUS = ['BusEq','Money','Enrgy']
SETS = {'a':IND, 'b':FOCUS}
OUT = Path('output')


def panel():
    with sqlite3.connect('data/risk.db') as con:
        frame = pd.read_sql('SELECT * FROM panel ORDER BY date',con,parse_dates=['date'],index_col='date')
    frame['dy'] = frame.dgs10_lag.diff(63)
    frame = frame.loc['2000':'2025'].copy()
    if frame.isna().any().any() or not frame.index.is_unique:
        raise ValueError('Check SQL joins and pre-sample lags')
    for key,cols in SETS.items():
        frame[key] = frame[cols].mean(axis=1)
    return frame


def path_stats(x, rf, years):
    nav = np.r_[1, (1+x).cumprod().to_numpy()]
    draw = nav/np.maximum.accumulate(nav)-1
    trough = draw.argmin()
    peak = nav[:trough+1].argmax()
    days = ['期初', *x.index.strftime('%Y-%m-%d')]
    recovery = np.flatnonzero(nav[trough:] >= nav[peak])
    return dict(cagr=nav[-1]**(1/years)-1, total=nav[-1]-1,
                mdd=draw[trough], peak=days[peak], trough=days[trough],
                recovered=days[trough+recovery[0]] if recovery.size else None,
                sharpe=(x-rf).mean()/(x-rf).std()*np.sqrt(252))


def risk(x, market):
    n = int(np.ceil(.05*len(x)))
    return dict(vol=x.std()*np.sqrt(252), es=-x.nsmallest(n).mean(),
                beta=x.cov(market)/market.var(), worst=x.min(), n=len(x))


def attribution(frame, cols):
    """Euler decomposition for constant weights. Sum of relative contributions = 1."""
    cov = frame[cols].cov().values
    corr = frame[cols].corr().values
    parts = cov.sum(axis=1)/cov.sum()
    return dict(contributions=dict(zip(cols,parts)), effective=1/(parts@parts),
                mean_corr=corr[np.triu_indices(len(cols),1)].mean(), corr=corr.tolist())


def simulate(x, monthly=False, cost=0):
    # Reset at the close, calculate costs per dollar traded on both sides.
    target = np.ones(x.shape[1])/x.shape[1]
    weights = target.copy()
    dates = x.index.to_period('M')
    results = []
    for i,r in enumerate(x.to_numpy()):
        gross = 1+weights@r
        weights = weights*(1+r)/gross
        turnover = 0
        if i+1 < len(x) and (not monthly or dates[i+1] != dates[i]):
            turnover = abs(weights-target).sum()
            weights = target.copy()
        results.append(gross*(1-turnover*cost)-1)
    return pd.Series(results,index=x.index)


def explain_shift(calm, stress, cols):
    """Shapley split of the volatility change into scale and dependence."""
    def cross_vol(scale, dependence):
        exposure = scale[cols].std().to_numpy() / len(cols)
        corr = dependence[cols].corr().to_numpy()
        return np.sqrt(252 * exposure @ corr @ exposure)

    ll, lh, hl, hh = [cross_vol(x, y) for x in (calm, stress) for y in (calm, stress)]
    return dict(scale=((hl-ll)+(hh-lh))/2, dependence=((lh-ll)+(hh-hl))/2,
                total=hh-ll, calm_scale_high_corr=lh, high_scale_calm_corr=hl)


def calculate(df):
    v = df.vix_lag
    regimes = {'full':df,'low':df[v<15],'mid':df[(v>=15)&(v<25)],'high':df[v>=25]}
    result = {}
    for name,f in regimes.items():
        result[name] = {}
        for k in ['a','b','mkt']:
            s = risk(f[k],f.mkt)
            if name == 'full':
                s.update(path_stats(f[k],f.rf,26))
            if k in SETS:
                s.update(attribution(f,SETS[k]))
            result[name][k] = s
    result['shift'] = {key:explain_shift(regimes['low'],regimes['high'],cols)
                       for key,cols in SETS.items()}
    return result


def run():
    OUT.mkdir(exist_ok=True)
    df = panel()
    df[['a','b','mkt','rf','smb','hml','vix_lag','dgs10_lag','dy']].to_csv('data/returns.csv')
    s = calculate(df)
    (OUT/'summary.json').write_text(json.dumps(s,indent=2,ensure_ascii=False))
    rows = []
    for k,cols in SETS.items():
        for monthly in [False,True]:
            for cost in [0,.001]:
                y = simulate(df[cols],monthly,cost)
                rows.append(dict(portfolio=k,rebalance='monthly' if monthly else 'daily',bps=cost*10000,
                                 **path_stats(y,df.rf,26), vol=y.std()*np.sqrt(252),
                                 high=y[df.vix_lag>=25].std()*np.sqrt(252),
                                 low=y[df.vix_lag<15].std()*np.sqrt(252)))
    pd.DataFrame(rows).to_csv(OUT/'implementation.csv',index=False)
    for reg,data in s.items():
        print(reg,pd.DataFrame(data).drop(['contributions','corr'],errors='ignore').T.to_string())


if __name__=='__main__':
    run()
