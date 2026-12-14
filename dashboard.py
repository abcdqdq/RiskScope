"""Compile offline dashboard. No JS libraries, requests or web server required."""
import json
import hashlib
import base64
from pathlib import Path
from research import IND, OUT, panel


def build(preview=None):
    cols = ['a','b','mkt','rf','vix_lag','dy',*IND]
    data = {k: json.loads((OUT/(k+'.json')).read_text(encoding='utf8')) for k in ['summary','inference','universe']}
    if preview:
        data['preview'] = preview
    else:
        df = panel()
        data['rows'] = [[dt.strftime('%Y-%m-%d'), *vals] for dt,vals in zip(df.index,df[cols].round(14).to_numpy().tolist())]
    data['ind'] = IND
    pdf = OUT/'brief.pdf'
    src = (OUT/'brief.html').read_bytes()
    digest = OUT/'brief.sha256'
    if pdf.exists() and digest.exists() and digest.read_text().strip()==hashlib.sha256(src).hexdigest():
        data['pdf'] = base64.b64encode(pdf.read_bytes()).decode()
    else:
        data['brief'] = base64.b64encode(src).decode()
    ui = Path('ui')
    html = (ui/'index.html').read_text(encoding='utf8')
    for sym,src in [('CSS','style.css'),('JS','app.js')]:
        html = html.replace('/*'+sym+'*/',(ui/src).read_text(encoding='utf8'))
    html = html.replace('/*DATA*/',json.dumps(data,allow_nan=False,separators=(',',':')))
    (OUT/('Preview.html' if preview else 'RiskScope.html')).write_text(html,encoding='utf8')


if __name__ == '__main__':
    build()
