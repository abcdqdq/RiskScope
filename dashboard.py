"""Compile offline dashboard. No JS libraries, requests or web server required."""
import json
import hashlib
import base64
import csv
from pathlib import Path
from research import IND, OUT, panel


def build(preview=None):
    cols = ['a','b','mkt','rf','vix_lag','dy',*IND]
    data = {k: json.loads((OUT/(k+'.json')).read_text(encoding='utf8')) for k in ['summary','inference','universe']}
    with (OUT/'universe.csv').open(encoding='utf8') as source:
        early = [r for r in csv.DictReader(source) if r['early_matched'] == 'True']
    data['holdout'] = {
        'count': len(early),
        'signed': sum(float(r['late_widen']) > 0 for r in early),
        'absolute': sum(float(r['late_magnitude_change']) > 0 for r in early),
        'matched': sum(r['late_matched'] == 'True' for r in early),
        'case': any(r['names'] == 'Enrgy|BusEq|Money' for r in early)
    }
    if preview:
        data['preview'] = preview
    else:
        df = panel()
        data['rows'] = [[dt.strftime('%Y-%m-%d'), *vals] for dt,vals in zip(df.index,df[cols].round(14).to_numpy().tolist())]
    data['ind'] = IND
    for name, pdf_key, html_key in [('brief','pdf','brief'),('research-en','pdfEN','htmlEN')]:
        pdf = OUT/(name+'.pdf')
        src = (OUT/(name+'.html')).read_bytes()
        digest = OUT/(name+'.sha256')
        if pdf.exists() and digest.exists() and digest.read_text().strip()==hashlib.sha256(src).hexdigest():
            data[pdf_key] = base64.b64encode(pdf.read_bytes()).decode()
        else:
            data[html_key] = base64.b64encode(src).decode()
    ui = Path('ui')
    html = (ui/'index.html').read_text(encoding='utf8')
    for sym,src in [('CSS','style.css'),('JS','app.js')]:
        html = html.replace('/*'+sym+'*/',(ui/src).read_text(encoding='utf8'))
    html = html.replace('/*DATA*/',json.dumps(data,allow_nan=False,separators=(',',':')))
    (OUT/('Preview.html' if preview else 'RiskScope.html')).write_text(html,encoding='utf8')


if __name__ == '__main__':
    build()
