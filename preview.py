"""Build a shareable dashboard with month-end chart points and aggregate metrics."""
import numpy as np
from research import panel, risk, path_stats
from dashboard import build


def states(frame):
    v=frame.vix_lag
    result=[]
    for f in (frame[v<15],frame[(v>=15)&(v<25)],frame[v>=25]):
        result.append(dict(n=len(f),vals=[risk(f[k],f.mkt) for k in ['a','b','mkt']]))
    return result


def snapshot(df):
    months=df.index.to_period('M')
    last=~months.duplicated(keep='last')
    series=[]
    for k in ['a','b','mkt']:
        x=df[k]
        stats=path_stats(x,df.rf,df.index.year.nunique())
        stats['md']=stats['mdd']
        stats['rec']=stats['recovered'] or '期末尚未收复'
        nav=(1+x).cumprod()
        dd=nav/nav.cummax().clip(lower=1)-1
        rolling=x.rolling(63).std()*np.sqrt(252)
        series.append(dict(**stats,**risk(x,df.mkt),sr=stats['sharpe'],
                           nav=nav[last].round(6).tolist(),dd=dd[last].round(6).tolist(),
                           rolling=[float(v) if np.isfinite(v) else None for v in rolling[last]]))
    stress=df[df.vix_lag>=25]
    size=int(np.ceil(len(stress)*.05))
    def tail_days(key):
        return set(stress[key].nsmallest(size).index)
    overlap=dict(count=size,common=len(tail_days('a') & tail_days('b')))
    return dict(series=series,tail=overlap,g=states(df),days=len(df),start=df.index[0].strftime('%Y-%m-%d'),
                dates=df.index[last].strftime('%Y-%m-%d').tolist())


def aggregate(df):
    windows=[(2000,2025),(2000,2012),(2013,2025),(2007,2013),(2020,2025),(2022,2025)]
    envs=[df,df[df.dy>0],df[df.dy<0]]
    return dict(ranges=[snapshot(df.loc[str(x):str(y)]) for x,y in windows],rates=[states(f) for f in envs])


if __name__=='__main__':
    build(aggregate(panel()))
