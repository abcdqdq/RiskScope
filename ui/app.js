'use strict';
const $=id=>document.getElementById(id), A='#008979', B='#df672e', M='#77859a';
const paths={
 down:'M6 9l6 6 6-6', calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2M7 3v4m10-4v4M3 10h18',
 file:'M6 3h8l5 5v13H5V3Z M14 3v6h5 M9 13h6 M9 17h4',
 info:'M22 12A10 10 0 1 1 2 12a10 10 0 0 1 20 0M12 11v5M12 7.5v.4',
 download:'M12 3v12m-5-5 5 5 5-5M3 15v5h18v-5',
 trend:'M2 18l7-7 4 4 9-10M15 5h7v7',
 wave:'M2 13h5l3-10 4 18 3-11 2 3h3',
 fall:'M2 6l7 7 4-4 9 10M15 19h7v-7',
 shield:'M12 2l9 4v5q-1 7-9 11-8-4-9-11V6Z M12 8v5m0 3v.1',
 right:'M3 12h18m-6-6 6 6-6 6',
 bulb:'M9 18h6m-5 3h4M9 15C9 13 5 12 5 8a7 7 0 1 1 14 0c0 4-4 5-4 7Z',
 close:'M5 5l14 14M5 19 19 5'
};
const icon=(k,w=17)=>`<svg width="${w}" height="${w}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[k]}"/></svg>`;
let english=location.hash==='#en'||(location.hash!=='#zh'&&!navigator.language.startsWith('zh'));
const L=(zh,en)=>english?en:zh;
let names,labels,tabs,states;
function language(){
 document.documentElement.lang=L('zh-CN','en');
 document.title='RiskScope · '+L('组合风险研究','Portfolio risk across market regimes');
 names=english?['Non-durables','Durables','Manufacturing','Energy','Chemicals','Business equipment','Telecom','Utilities','Retail & services','Health','Finance','Other']:['非耐用品','耐用品','制造','能源','化工','商业设备','电信','公用事业','零售服务','医疗','金融','其他'];
 labels=L(['十二行业等权','三行业等权','美国股市'],['12 industries','3 industries','US market']);
 states=L(['平静','常态','高压'],['Calm','Normal','Stress']);
 tabs=L(['风险总览','市场状态','风险归因','组合检验'],['Overview','Regimes','Attribution','Portfolios']);
 $('actions').innerHTML=`<button onclick="toggleLanguage()" id="language">${L('EN','中文')}</button>
   <button onclick="about()">${icon('info')}${L('研究说明','Methods')}</button>
   <button class="primary" onclick="report()">${icon('file')}${L('下载简报','Report')}</button>`;
 document.querySelector('footer').innerHTML=`<span>${L('数据来源','Sources')}　Kenneth R. French Data Library　/　Cboe　/　FRED</span><span>${L('美元名义毛收益　·　历史模拟仅供研究','Gross USD returns · Historical simulation for research only')}</span>`;
}
function toggleLanguage(){
 english=!english;
 language();render();
}
const keys=['a','b','m'], colors=[A,B,M];
const fmt=(x,d=2)=>x.toFixed(d).replace('-','−'), pct=x=>fmt(x*100)+'%', pp=x=>(x>0?'+':'')+fmt(x*100), nfmt=n=>n.toLocaleString('en-US');
const mean=x=>x.reduce((s,v)=>s+v,0)/x.length;
function cov(x,y){let a=mean(x),b=mean(y);return x.reduce((s,v,i)=>s+(v-a)*(y[i]-b),0)/(x.length-1)}
const sd=x=>Math.sqrt(cov(x,x)), vol=x=>sd(x)*Math.sqrt(252), es=x=>-mean(x.slice().sort((a,b)=>a-b).slice(0,Math.ceil(.05*x.length)));
const dot=(i,t)=>`<span class="name"><i class="dot ${keys[i]}"></i>${t||labels[i]}</span>`;
const legend=()=>`<div class="legend">${dot(0,'A · '+labels[0])}${dot(1,'B · '+labels[1])}</div>`;
const seg=(labels,p,key)=>`<div class="segment">${labels.map((l,i)=>`<button aria-pressed="${i===p}" class="${i===p?'on':''}" onclick="change('${key}',${i})">${l}</button>`).join('')}</div>`;
const line=(x,y,u,v,c='guide')=>`<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" class="${c}"/>`;
const txt=(x,y,t,a='middle',c='')=>`<text x="${x}" y="${y}" text-anchor="${a}" class="${c}">${t}</text>`;
const svg=(w,h,s)=>`<svg viewBox="0 0 ${w} ${h}" width="100%" height="${h}">${s}</svg>`;
const table=(heads,rows,id='')=>`<div class="scroller" id="${id}"><table><thead><tr>${heads.map(x=>'<th>'+x+'</th>').join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
const hint=(t,p,go='',target=1)=>`<div class="insight row"><div class="line">${icon('bulb',21)}<div><h3>${t}</h3><p>${p}</p></div></div>${go?`<button class="link" onclick="go(${target})">${go} ${icon('right')}</button>`:''}</div>`;
function tip(e,html){
 const t=$('tip');t.innerHTML=html;t.hidden=false;
 t.style.left=Math.max(6,Math.min(innerWidth-t.offsetWidth-8,e.clientX+15))+'px';
 t.style.top=Math.max(6,Math.min(innerHeight-t.offsetHeight-8,e.clientY-t.offsetHeight-10))+'px';
}
function hide(){ $('tip').hidden=true }
const dates=[[2000,2025],[2000,2012],[2013,2025],[2007,2013],[2020,2025],[2022,2025]];
const state={page:0,range:0,measure:0,mode:0,metric:0,group:0,port:0,tol:1,rate:0,market:false};
const preview=DB.preview;
const db=(DB.rows||[]).map(([date,a,b,m,rf,v,dy,...ind])=>({date,a,b,m,rf,v,dy,ind,year:+date.slice(0,4)}));

function change(key,v){state[key]=v;render()}
function go(i){change('page',i);window.scrollTo(0,0)}
function title(t,p,actions=''){return `<div class="title row"><div><h1>${t}</h1><div class="desc">${p}</div></div><div class="line">${actions}</div></div>`}
function rangeSelect(){
 return `<label class="select">${icon('calendar')}<select aria-label="${L('分析区间','Analysis period')}" onchange="change('range',+this.value)">${dates.map(([a,b],i)=>`<option value="${i}" ${i===state.range?'selected':''}>${a} – ${b}${i===0?L('　全样本',' · Full period'):''}</option>`).join('')}</select>${icon('down')}</label>`;
}
function downloadBtn(t=L('导出数据','Export CSV')){if(preview && state.page!==3)return "";return `<button class="btn" onclick="download()">${icon('download')}${t}</button>`}
function download(){
 let rows,filename;
 if(state.page===3){
  rows=[['industries','cagr','vol','low','high','gap_change','magnitude_change','matched'],...universe().map(r=>[r.names.join('|'),r.cagr,r.vol,r.low,r.high,r.delta,r.distance,+r.ok])];
  filename='universe';
 }else{
  const rowsInView=state.page===0?sample():state.page===2?groups(db)[state.group]:byRate();
  rows=[['date','a','b','market','rf','vix_lag','dgs10_change_63d_lag2_pp',...DB.ind],...rowsInView.map(r=>[r.date,r.a,r.b,r.m,r.rf,r.v,r.dy,...r.ind])];
  filename='returns';
 }
 let link=document.createElement('a');link.download=filename+'.csv';link.href=URL.createObjectURL(new Blob(['\uFEFF'+rows.map(r=>r.join(',')).join('\r\n')],{type:'text/csv'}));link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
function sample(){let [a,b]=dates[state.range];return db.filter(x=>x.year>=a&&x.year<=b)}
function groups(f){return [f,f.filter(x=>x.v<15),f.filter(x=>x.v>=15&&x.v<25),f.filter(x=>x.v>=25)]}
function byRate(){return db.filter(x=>state.rate===0||(state.rate===1?x.dy>0:x.dy<0))}
function stats(f,k){
 const r=f.map(x=>x[k]),ex=f.map(x=>x[k]-x.rf);
 let cur=1,peak=1,nav=[],dd=[],md=0,t=-1,p=-1,top=-1;
 r.forEach((v,i)=>{cur*=1+v;nav.push(cur);if(cur>peak){peak=cur;top=i}
  dd.push(cur/peak-1);if(dd[i]<md){md=dd[i];t=i;p=top}});
 let rec=nav.findIndex((x,i)=>i>t&&x>=(nav[p]??1));
 return {nav,dd,md,peak:f[p]?.date||'期初',trough:f[t]?.date,rec:f[rec]?.date||'期末尚未收复',cagr:cur**(1/(f.at(-1).year-f[0].year+1))-1,vol:vol(r),es:es(r),sr:mean(ex)/sd(ex)*Math.sqrt(252),total:cur-1,r};
}
function conditional(f){
 return groups(f).slice(1).map(g=>({n:g.length,vals:keys.map(k=>{let r=g.map(x=>x[k]);return {vol:vol(r),es:es(r),worst:Math.min(...r)}})}))
}
const cuts=['VIX < 15','15 ≤ VIX < 25','VIX ≥ 25'];
function bars(id,g,metric,h=246){
 let el=$(id),w=el.clientWidth,mob=w<355,base=h-32,top=25;
 let max=Math.max(...g.flatMap(x=>x.vals.map(y=>y[metric]))),unit=max>.15?.1:.02,cap=Math.ceil(max/unit)*unit;
 let left=mob?31:41,right=w-4,step=(right-left)/3,bw=Math.min(42,step*.29),gap=Math.max(3,step*.04),s='';
 for(let i=0;i<=Math.round(cap/unit);i++){
  let y=base-(base-top)*i*unit/cap;
  s+=line(left,y,right,y,i?'guide':'axis')+txt(left-8,y+4,Math.round(i*unit*100)+'%','end');
 }
 g.forEach(({n,vals},i)=>{
  let cx=left+step*(i+.5);
  s+=txt(cx,h-8,states[i]);
  vals.slice(0,2).forEach((v,j)=>{
   let y=base-(base-top)*v[metric]/cap,x=cx+(j?gap/2:-bw-gap/2);
   s+=`<rect x="${x}" y="${y}" width="${bw}" height="${base-y}" fill="${colors[j]}" rx="3"/>`+txt(x+bw/2+(j?4:-4),y-7,fmt(v[metric]*100,metric==='vol'?1:2),'middle','barlabel');
  });
  s+=`<rect x="${cx-step/2}" y="0" width="${step}" height="${base+30}" fill="transparent" data-i="${i}"/>`;
 });
 el.innerHTML=svg(w,h,s);
 el.querySelectorAll('[data-i]').forEach(rect=>{
  let i=+rect.dataset.i,{n,vals}=g[i];
  rect.onpointermove=e=>tip(e,`<b>${states[i]} · ${cuts[i]}</b><br>${nfmt(n)} ${L('个交易日','trading days')}${vals.slice(0,2).map((v,k)=>`<div class="row">${dot(k)}<b>${pct(v[metric])}</b></div>`).join('')}B − A　${pp(vals[1][metric]-vals[0][metric])} ${L('个百分点','pp')}`);
 });el.onpointerleave=hide;
}
function timeChart(f,series){
 let el=$('timeline'),w=el.clientWidth,h=246,l=42,r=w-10,base=h-32,m=state.mode;
 let values=series.map(s=>m===0?s.nav:m===1?s.dd:preview?s.rolling:s.r.map((v,i,a)=>i<62?null:vol(a.slice(i-62,i+1))));
 let max=m===1?-Math.min(...values.flat()):Math.max(...values.flat());
 let raw=max/5,mag=10**Math.floor(Math.log10(raw)),step=[1,1.5,2,2.5,3,4,5,6,8,10].find(x=>x*mag>=raw)*mag;
 let count=Math.ceil(max/step),cap=count*step;
 let X=i=>l+(r-l)*i/(f.length-1),Y=v=>base-(base-14)*(m===1?1+v/cap:v/cap);
 let s='';
 for(let i=0;i<=count;i++){
  let v=step*i*(m===1?-1:1),y=Y(v);
  s+=line(l,y,r,y,i?'guide':'axis')+txt(l-9,y+4,m?Math.round(v*100)+'%':+v.toFixed(2)+'×','end');
 }
 let [a,b]=dates[state.range],stride=Math.ceil((b-a+1)/(w<500?4:7));
 for(let y=a;y<=b;y+=stride){
  let i=f.findIndex(t=>t.year===y);if(y===a||b-y>=stride*.5)s+=txt(X(i),h-8,y,i?'middle':'start')
 }
 s+=txt(X(f.findIndex(t=>t.year===b)),h-8,b);
 values.forEach((v,j)=>{
  let start=v.findIndex(t=>t!==null);
  let d='M'+v.slice(start).map((x,i)=>X(i+start).toFixed(2)+','+Y(x).toFixed(2)).join('L');
  if(j===0)s+=`<defs><linearGradient id="shade" x2="0" y2="1"><stop stop-color="${A}" stop-opacity=".14"/><stop offset="1" stop-color="${A}" stop-opacity=".015"/></linearGradient></defs><path d="${d}L${r},${Y(0)}H${X(start)}Z" fill="url(#shade)"/>`;
  s+=`<path d="${d}" stroke="${colors[j]}" fill="none" stroke-width="${j===2?1.15:1.65}" stroke-linecap="round" stroke-linejoin="round"/>`;
 });
 s+='<g id="cross"></g>';el.innerHTML=svg(w,h,s);
 el.onpointermove=e=>{
  const i=Math.max(values[0].findIndex(t=>t!==null),Math.min(f.length-1,Math.round((e.clientX-el.getBoundingClientRect().left-l)/(r-l)*(f.length-1))));
  $('cross').innerHTML=`<path d="M${X(i)} 12V${base}" stroke="#789097" stroke-dasharray="4 3"/>`+values.map((v,j)=>`<circle cx="${X(i)}" cy="${Y(v[i])}" r="4" fill="${colors[j]}" stroke="white" stroke-width="1.5"/>`).join('');
  tip(e,'<b>'+f[i].date+'</b>'+(preview?'':'　VIX₋₁ '+fmt(f[i].v))+values.map((v,j)=>`<div class="row">${dot(j)}<b>${m?pct(v[i]):fmt(v[i],3)+'×'}</b></div>`).join(''));
 };el.onpointerleave=()=>{hide();$('cross').innerHTML=''};
}
function tailOverlap(f){
 const stress=f.filter(x=>x.v>=25), count=Math.ceil(stress.length*.05);
 const bottom=k=>stress.slice().sort((x,y)=>x[k]-y[k]).slice(0,count);
 const dates=new Set(bottom('a').map(r=>r.date));
 return {count,common:bottom('b').filter(r=>dates.has(r.date)).length}
}
function overview(){
 const view=preview?.ranges[state.range];
 const f=view?view.dates.map(date=>({date,year:+date.slice(0,4)})):sample();
 const s=view?view.series:keys.map(k=>stats(f,k)),g=view?view.g:conditional(f),m=state.mode;
 let gap=i=>g[i].vals[1].vol-g[i].vals[0].vol;
 const stamp=preview?L('月末值','Month-end'):L('每日值','Daily');
 const caption=[
   L('期初净值为 1，计入股息再投资。','Growth of $1 with dividends reinvested.'),
   preview?L('最大回撤按每日收盘计算，月末曲线可能错过月中谷底。','Daily closes determine max drawdown. Month-end points can miss a mid-month trough.'):L('回撤相对区间内此前最高净值计算。','Drawdown from the running peak in the selected period.'),
   L('过去 63 个交易日的日收益标准差，按 252 天年化。','Trailing 63-day volatility, annualised using 252 trading days.')
 ][m];
 const tail=preview?view.tail:tailOverlap(f);
 let cards=[['复合年化收益','trend','cagr'],['年化波动率','wave','vol'],['最大回撤','fall','md'],['尾部日均损失','shield','es']].map(([name,ic,k],i)=>
 `<section class="panel kpi"><div class="row">${L(name,['Annualised return','Volatility','Max drawdown','Daily ES 95%'][i])}${icon(ic,19)}</div><div class="nums">${s.slice(0,2).map((v,j)=>`<div><div class="num ${keys[j]}">${fmt(v[k]*100)}<small>%</small></div>${dot(j,j?L('B 三行业','B · 3 ind.'):L('A 十二行业','A · 12 ind.'))}</div>`).join('')}</div></section>`).join('');
 $('page').innerHTML=title(L('组合风险总览','Portfolio risk overview'),L('十二行业等权 vs. 商业设备、金融与能源等权　·　','Equal weights in 12 US industries vs. business equipment, finance and energy · ')+nfmt(view?.days??f.length)+L(' 个交易日　·　指标按日计算',' trading days · Daily risk metrics'),rangeSelect()+downloadBtn())+
 `<div class="cards">${cards}</div>
 <div class="duo"><section class="panel">
 <div class="row"><h2>${L(['累计净值','历史回撤','滚动年化波动率'],['Growth of $1','Drawdown','Rolling volatility'])[m]} <span class="stamp">${stamp}</span></h2>${seg(L(['净值','回撤','波动率'],['Growth','Drawdown','Volatility']),m,'mode')}</div>
 <div class="legend" style="margin-top:14px">${legend()}<button class="name" style="color:${state.market?M:'#637982'}" onclick="change('market',${!state.market})" aria-pressed="${state.market}">${state.market?L('− 隐藏美股基准','− US market'):L('+ 美股基准','+ US market')}</button></div>
 <div class="plot" id="timeline"></div>
 <div class="note chartfoot">${caption} ${preview&&m===1?'':(view?.start??f[0].date)+' — '+f.at(-1).date}</div></section>
 <section class="panel"><div class="row"><h2>${L('不同市场状态下的风险','Risk by regime')}</h2>${seg(L(['波动率','尾损'],['Volatility','ES 95%']),state.metric,'metric')}</div>
 <div style="margin-top:14px">${legend()}</div>
 <div class="plot" id="bars"></div><div class="note chartfoot">${L('按前一交易日 VIX 分组','Prior close VIX')} · ${state.metric?L('各自最差 5% 交易日的平均损失','Mean loss on each portfolio’s worst 5% of days'):L('年化波动率','Annualised volatility')} (%)</div></section></div>`+
 hint(L(`从平静到高压，B 与 A 的波动率差从 ${pp(gap(0))} 变为 ${pp(gap(2))} 个百分点`,
 `The volatility gap (B − A) moved from ${pp(gap(0))} pp in calm markets to ${pp(gap(2))} pp under stress`),
 L(`高压期各自最差的 5% 交易日中，A 平均亏损 ${pct(g[2].vals[0].es)}，B 平均亏损 ${pct(g[2].vals[1].es)}。两组各有 ${tail.count} 个尾部交易日，其中 ${tail.common} 天重合。`,
 `On each portfolio’s worst 5% of stress days, A lost ${pct(g[2].vals[0].es)} on average and B lost ${pct(g[2].vals[1].es)}. The two sets of ${tail.count} days overlapped on ${tail.common} dates.`),L('全样本状态分析','Full sample'))+
 `<section class="panel"><div class="row"><h2>${L('从下跌到收复前高','Peak, trough and recovery')}</h2><span class="note">${L('区间内最大回撤事件 · 按日计算','Worst drawdown in this period · Daily closes')}</span></div>
 ${table(L(['投资组合','累计收益','夏普比率','最大回撤','前高日期','谷底日期','首次收复前高'],['Portfolio','Total return','Sharpe','Max drawdown','Peak','Trough','Recovered']),s.map((v,i)=>[dot(i),pct(v.total),fmt(v.sr),pct(v.md),v.peak==='期初'?L('期初','Start'):v.peak,v.trough,v.rec==='期末尚未收复'?L('期末尚未收复','Unrecovered'):v.rec]))}</section>`;
 timeChart(f,s.slice(0,state.market?3:2));bars('bars',g,state.metric?'es':'vol')
}
function regime(){
 const f=byRate(),g=preview?preview.rates[state.rate]:conditional(f),inf=DB.inference.main;
 const gap=(i,k)=>g[i].vals[1][k]-g[i].vals[0][k];
 const ratio=i=>g[i].vals[1].vol/g[i].vals[0].vol;
 $('page').innerHTML=title(L('市场状态与风险差','Risk across market regimes'),L('2000 – 2025　·　前一日 VIX 衡量市场压力，十年期美债收益率近 63 日变化衡量利率方向','2000–2025 · Prior VIX close and 63-day change in the US 10-year Treasury yield'),seg(L(['全部利率环境','利率上行','利率下行'],['All rates','Rising','Falling']),state.rate,'rate')+downloadBtn())+
 `<div class="pair">${L(['年化波动率','尾部日均损失'],['Annualised volatility','Daily expected shortfall']).map((t,i)=>`<section class="panel"><div class="row"><h2>${t} (%)</h2>${legend()}</div><div class="plot" id="reg${i}"></div></section>`).join('')}</div>`+
 hint(L('从平静到高压，年化波动率差变化 ','Change in the volatility gap from calm to stress　')+pp(gap(2,'vol')-gap(0,'vol'))+L(' 个百分点',' pp'),
 L(`B 与 A 的波动率之比从 ${fmt(ratio(0),3)} 变为 ${fmt(ratio(2),3)}。同一时期，两者的尾部日均损失差变化 ${pp(gap(2,'es')-gap(0,'es'))} 个百分点。`,`The B/A volatility ratio moved from ${fmt(ratio(0),3)} to ${fmt(ratio(2),3)}. The gap in daily expected shortfall changed by ${pp(gap(2,'es')-gap(0,'es'))} pp.`),L('查看风险来源','Risk drivers'),2)+
 `<div class="stack"><section class="panel"><div class="row"><h2>${L("各状态下的风险对照","Risk by regime")}</h2><span class="note">${nfmt(g.reduce((n,o)=>n+o.n,0))} ${L("个交易日 · 差值按未舍入的 B − A 计算","trading days · B − A before rounding")}</span></div>
 ${table(L(['市场状态','交易日','A 波动率','B 波动率','波动差 (百分点)','A 尾损','B 尾损','尾损差 (百分点)'],['Regime','Days','Vol. A','Vol. B','Vol. gap (pp)','ES A','ES B','ES gap (pp)']),g.map(({n,vals:v},i)=>[states[i]+'　'+cuts[i],nfmt(n),pct(v[0].vol),pct(v[1].vol),pp(gap(i,'vol')),pct(v[0].es),pct(v[1].es),pp(gap(i,'es'))]))}</section>
 <section class="panel"><h2>${L("波动差的变化有多可靠？","How precise are the estimates?")}</h2><p class="desc">${L("以下检验固定使用 2000 – 2025 全样本，不随利率筛选变化。每次成组抽取连续 20 个交易日，重复 3,000 次。","All rates, 2000–2025. We resampled 20-day blocks 3,000 times, keeping both portfolios together.")}</p>
 ${table(L(['从平静到高压','平静','高压','变化估计','95% 区间'],['Calm to stress','Calm','Stress','Change','95% interval']),['vol','es','ratio'].map((k,i)=>{let o=inf[k],format=i===2?x=>fmt(x,3):pp;return [L(['波动率差（百分点）','尾损差（百分点）','波动率之比（高压 ÷ 平静）'],['Volatility gap (pp)','ES gap (pp)','B/A volatility ratio (stress ÷ calm)'])[i],format(o.low),format(o.high),format(o.estimate),o.ci.map(format).join(L(' 至 ',' to '))]}))}
 <p class="note chartfoot">${L("绝对差扩大，但波动倍率的变化区间覆盖 1。数据与两个组合的风险同步放大相容。区间以固定持仓为条件，未校正事后选取案例的影响。","The gap in percentage points rose. The interval for the ratio change includes 1, consistent with proportional increases in both portfolios. These intervals condition on the chosen holdings and omit selection uncertainty.")}</p></section>
 <section class="panel"><h2>${L("改变分组和样本，结论是否一致？","Sensitivity to definitions and sample periods")}</h2><p class="desc">${L("下表显示高压差减平静差，单位为百分点。","Stress minus calm gaps, in percentage points (pp).")}</p>
 ${table(L(['检验口径','平静低于 / 高压不低于','平静 / 高压天数','波动率差变化','尾损差变化'],['Specification','VIX thresholds (< / ≥)','Calm / stress days','Vol. gap change','ES gap change']),DB.inference.checks.map((c,i)=>[L(c.label,['Full sample','Stricter thresholds','Wider calm and stress groups','Rising 10Y yield','Falling 10Y yield','2000–2012','2013–2025','Excluding 2008, 2009 and 2020'][i]),c.cutoffs.join(' / '),c.n.join(' / '),pp(c.vol),pp(c.es)]))}</section></div>`;
 bars('reg0',g,'vol',235);bars('reg1',g,'es',235)
}
function attribution(){
 const s=DB.summary[['full','low','mid','high'][state.group]],k=keys[state.port],v=s[k],c=Object.entries(v.contributions),labels=c.map(([n])=>names[DB.ind.indexOf(n)]),n=c.length;
 const strips=c.sort((x,y)=>y[1]-x[1]).map(([name,q])=>`<div class="strip"><span>${names[DB.ind.indexOf(name)]}</span><div class="track"><div style="width:${100*q/c[0][1]}%;background:${colors[state.port]}"></div></div><b>${pct(q)}</b></div>`).join('');
 let grid='<div></div>'+labels.map((_,i)=>'<div>'+(i+1)+'</div>').join('');
 v.corr.forEach((r,i)=>{grid+='<div>'+(i+1)+' '+labels[i]+'</div>'+r.map((x,j)=>`<div title="${labels[i]} / ${labels[j]}　${fmt(x,4)}" style="background:rgba(0,121,111,${Math.max(.03,x*x)});color:${x>.71?'white':'#173b42'}">${i===j?'1':fmt(x)}</div>`).join('')});
 $('page').innerHTML=title(L('风险归因','Risk attribution'),'2000 – 2025　·　'+nfmt(v.n)+L(' 个交易日　·　行业风险贡献与相关性',' trading days · Risk contributions and correlations'),seg([L('所有状态','All'),...states],state.group,'group')+downloadBtn())+
 `<div class="row" style="margin-bottom:17px;flex-wrap:wrap">${seg(L(['A 十二行业等权','B 三行业等权'],['A · 12 industries','B · 3 industries']),state.port,'port')}<span class="note">${L('每个行业资金权重','Capital per industry')} ${pct(1/n)}</span></div>
 <div class="three">${[[L('行业间平均相关系数','Mean pairwise correlation'),fmt(v.mean_corr,3),L('越接近 1，行业越倾向于同步涨跌','Closer to 1 means stronger co-movement')],[L('有效风险贡献行业数','Effective industry count'),fmt(v.effective),L('衡量风险贡献的均匀度，上限为 ','Maximum with equal risk shares · ')+n],[L('市场敏感度 β','Market beta'),fmt(v.beta,3),L('美国股票市场自身的 β 为 1','The US market has a beta of 1')]].map(([t,y,h])=>`<section class="panel"><p>${t}</p><div class="big ${k}">${y}</div><p class="note">${h}</p></section>`).join('')}</div>
 <div class="duo"><section class="panel"><h2>${L("行业收益相关矩阵","Industry correlations")}</h2><div class="desc">${L("皮尔逊相关系数　·　颜色越深，正相关越强","Pearson coefficients · Darker cells indicate stronger positive correlation")}</div><div class="scroller"><div class="matrix ${n===3?'short':''}" style="grid-template-columns:${english?110:80}px repeat(${n},1fr)">${grid}</div></div></section>
 <section class="panel"><h2>${L("各行业对波动率的贡献","Contributions to volatility")}</h2><div class="desc">${L("按风险贡献占比排序　·　合计 100%","Risk shares, ranked · Total 100%")}</div><div style="margin-top:20px">${strips}</div></section></div>`+
 hint(L('风险分配均匀，行业仍可能一起下跌','Even risk shares can hide common exposure'),L(`从平静到高压，${labelsOf(k)}的行业间平均相关系数从 ${fmt(DB.summary.low[k].mean_corr)} 升至 ${fmt(DB.summary.high[k].mean_corr)}。有效行业数接近持有数量只代表风险分配均匀，不能保证风险相互独立。`,`Average correlation in ${k.toUpperCase()} rose from ${fmt(DB.summary.low[k].mean_corr)} to ${fmt(DB.summary.high[k].mean_corr)}. A high effective count indicates even risk contributions. Industries can still move together.`),L('检验其他组合','Compare portfolios'),3)+
 `<section class="panel"><h2>${L("等额资金是否承担了等量风险？","Do equal weights mean equal risk?")}</h2>${table(L(['组合','行业数','年化波动率','平均相关系数','最大单行业贡献','有效行业数','市场 β'],['Portfolio','Industries','Volatility','Mean correlation','Largest risk share','Effective count','Market β']),[s.a,s.b].map((o,i)=>[dot(i),Object.keys(o.contributions).length,pct(o.vol),fmt(o.mean_corr,3),pct(Math.max(...Object.values(o.contributions))),fmt(o.effective),fmt(o.beta,3)]))}<p class="note chartfoot">${L("行业风险占比 = 行业权重 × 行业与组合的协方差 ÷ 组合方差。有效行业数为各行业风险占比平方和的倒数。市场 β 按组合与美国股市收益的协方差除以市场方差计算。","Risk share equals weight times covariance with the portfolio divided by portfolio variance. The effective count is the reciprocal sum of squared risk shares. Market beta is covariance with the US market divided by market variance.")}</p></section>
 <section class="panel" style="margin-top:18px"><h2>${L("风险差扩大，来自行业波动还是行业间相关性？","What drove the change in the gap?")}</h2>
 <div class="desc">${L("固定比较平静与高压两组，轮流替换各行业波动率和相关矩阵，取两种替换顺序的平均贡献。单位为百分点。","Calm to stress, in pp. We replace industry volatilities and correlations in both orders and average their contributions.")}</div>
 ${table(L(['波动率变化','行业自身波动变化','行业相关性变化','合计'],['Volatility change','Industry volatility','Correlations','Total']),['a','b','gap'].map((key,i)=>[i===2?'B − A':dot(i),...['scale','dependence','total'].map(j=>pp(i===2?DB.summary.shift.b[j]-DB.summary.shift.a[j]:DB.summary.shift[key][j]))]))}
 <p class="note chartfoot">${L("高压时两组行业的相关性都上升，但它对 A 的波动影响更大，部分抵消了 B 所持行业自身波动上升带来的额外差距。这项分解只描述风险变化，无法证明因果关系。","Correlations rose in both portfolios. This raised volatility more for A, partly offsetting the extra volatility of B’s individual industries. The decomposition is descriptive.")}</p></section>`
}
function labelsOf(k){return k==='a'?'十二行业组合':'三行业组合'}
const tolerances=[.0025,.005,.01];
function universe(){
 const s=DB.summary;
 return DB.universe.map(r=>{
  const calm=r.low-s.low.a.vol,stress=r.high-s.high.a.vol;
  const delta=stress-calm,distance=Math.abs(stress)-Math.abs(calm);
  return {...r,delta,distance,score:state.measure?distance:delta,
   ok:Math.abs(r.cagr-s.full.a.cagr)<=tolerances[state.tol],
   b:r.names.join()==='Enrgy,BusEq,Money',label:r.names.map(k=>names[DB.ind.indexOf(k)]).join(' · ')};
 }).sort((a,b)=>b.score-a.score)
}
function compare(){
 const split=DB.holdout;
 const u=universe(),inside=u.filter(r=>r.ok),rank=inside.findIndex(r=>r.b)+1,ref=DB.summary.full.a.cagr,t=tolerances[state.tol];
 const signed=L('有符号差上升','Signed gap rose'),absolute=L('绝对差距扩大','Distance grew');
 const heading=state.measure?L('绝对差距变化','change in distance'):L('有符号差变化','change in signed gap');
 const definition=state.measure?
  L('纵轴 = |高压差| − |平静差|。正值意味着两组波动率相距更远，无论哪一组风险更高。','Vertical axis = |stress gap| − |calm gap|. Positive values mean the volatilities moved further apart, regardless of which was higher.'):
  L('纵轴 = 高压差 − 平静差。正值意味着三行业组合的波动率增幅超过 A。','Vertical axis = stress gap − calm gap. Positive values mean volatility increased more for the three-industry portfolio than for A.');
 const cards=[
  [L('年化收益接近 A','Return matches'),inside.length+' / 220',pct(ref-t)+' – '+pct(ref+t)],
  [signed,inside.filter(r=>r.delta>0).length+' / '+inside.length,L('三行业组合的波动率增幅超过 A','Volatility rose more than A’s')],
  [absolute,inside.filter(r=>r.distance>0).length+' / '+inside.length,L('与 A 的波动率相距更远','Further from A in either direction')]
 ];
 $('page').innerHTML=title(L('组合检验','Portfolio comparisons'),L('2000 – 2025　·　12 个行业中任选 3 个，按与 A 的年化收益差筛选','2000–2025 · Filter all 220 triples by their annualised return relative to A'),
  seg(['±0.25','±0.50','±1.00'].map(v=>v+L(' 个百分点',' pp')),state.tol,'tol')+downloadBtn())+
 `<div class="three">${cards.map(([l,v,n])=>`<section class="panel"><p>${l}</p><div class="big">${v}</div><p class="note">${n}</p></section>`).join('')}</div>
 <section class="panel" style="margin-bottom:18px">
 <div class="row"><h2>${L('收益与风险差的变化','Returns and risk gaps')}</h2>${seg(L(['有符号差','绝对差距'],['Signed gap','Distance']),state.measure,'measure')}</div>
 <div class="desc">${definition}</div>
 <div class="row chartfoot"><div class="legend">${dot(0,L('收益匹配','Matched'))}${dot(1,L('案例 B','Case B'))}${dot(2,L('其余组合','Other'))}</div>
 <strong class="b" id="rank">${L('案例 B 排名','B ranks')}　${rank||'—'} / ${inside.length}</strong></div>
 <div class="plot" id="scatter"></div>
 <p class="note chartfoot">${L('横轴为复合年化收益率，阴影为匹配区间。纵轴以百分点计，波动率差均用三行业组合减 A。指向散点可查看行业构成。','The horizontal axis shows CAGR. Shading marks the selected return band. Gaps equal three-industry volatility minus A, in percentage points (pp). Hover or tap a point for details.')}</p></section>`+
 hint(L('方向与距离回答不同的问题','Direction and distance answer different questions'),L('例如，波动率差从 −3 变为 −1 个百分点，有符号差上升了 2 个百分点，绝对差距却缩小了 2 个百分点。各组合共享行业和交易日，计数只描述历史分布。','If the gap moves from −3 pp to −1 pp, it rises by 2 pp while the distance shrinks by 2 pp. These portfolios share industries and trading days. Counts describe the historical sample.'))+
 `<section class="panel"><h2>${L('收益匹配的组合明细','Return-matched portfolios')}</h2><div class="desc">${L('按','Sorted by ')}${heading}${L('从大到小排列',' in descending order')}</div>
 ${table(L(['行业搭配','年化收益','平静波动率','高压波动率','有符号差变化 (百分点)','绝对差距变化 (百分点)'],['Industries','CAGR','Calm vol.','Stress vol.','Signed change (pp)','Distance change (pp)']),inside.map((r,i)=>[(i+1)+'　'+(r.b?'<b class="b">B　'+r.label+'</b>':r.label),pct(r.cagr),pct(r.low),pct(r.high),pp(r.delta),pp(r.distance)]),'scrollTable')}
 <p class="note chartfoot">${L(`时间切分复核　·　固定采用 ±0.50 个百分点，2000 – 2012 年选出 ${split.count} 组。2013 – 2025 年有 ${split.signed} 组有符号差上升，${split.absolute} 组绝对差距扩大，${split.matched} 组仍符合收益条件。B ${split.case?'通过':'未通过'}早期筛选。全期匹配是事后比较。`,`Time split · At ±0.50 pp, ${split.count} portfolios qualified in 2000–2012. In 2013–2025, ${split.signed} saw the signed gap rise, ${split.absolute} moved further from A and ${split.matched} still matched returns. B ${split.case?'qualified':'did not qualify'} in the early period. The full-period match is retrospective.`)}</p></section>`;
 let el=$('scatter'),w=el.clientWidth,h=310,l=39,r=w-18,base=h-32;
 let min=Math.floor(Math.min(...u.map(x=>x.cagr*100))),max=Math.ceil(Math.max(...u.map(x=>x.cagr*100)));
 let limit=Math.ceil(Math.max(...u.map(x=>Math.abs(x.score*100)))/2)*2;
 const X=x=>l+(r-l)*(x*100-min)/(max-min),Y=y=>16+(base-16)*(limit-y*100)/limit/2;
 let s=`<rect x="${X(ref-t)}" y="16" width="${X(ref+t)-X(ref-t)}" height="${base-16}" fill="#e8f6f2"/>`+line(X(ref),16,X(ref),base,'axis');
 for(let v=-limit;v<=limit;v+=2)s+=line(l,Y(v/100),r,Y(v/100),v?'guide':'axis')+txt(l-9,Y(v/100)+4,v,'end');
 for(let v=min;v<=max;v+=w<480?2:1)s+=txt(X(v/100),h-8,v+'%');
 s+=u.map((d,i)=>`<circle data-i="${i}" cx="${X(d.cagr)}" cy="${Y(d.score)}" fill="${d.b?B:d.ok?A:M}" fill-opacity="${d.ok?.93:.38}" stroke="white" stroke-width="1" r="${d.b?7:w<480?3.7:5}"/>`).join('');
 el.innerHTML=svg(w,h,s);let b=el.querySelector('[data-i="'+u.findIndex(r=>r.b)+'"]');b.parentNode.append(b);
 el.querySelectorAll('circle').forEach(e=>{e.onpointermove=ev=>{let d=u[+e.dataset.i];tip(ev,`<b>${d.label}</b><br>${L('年化收益','CAGR')}　${pct(d.cagr)}<br>${L('波动率','Volatility')}　${pct(d.low)} → ${pct(d.high)}<br>${heading}　${pp(d.score)} ${L('个百分点','pp')}`)};e.onpointerleave=hide;e.onclick=e.onpointermove})
}
function about(){
 $('aboutBody').innerHTML=`<div class="row"><h2>${L("研究说明","Research methods")}</h2><button onclick="$('about').close()" aria-label="${L('关闭','Close')}">${icon('close',23)}</button></div>
 ${english?`
 <h3>Portfolios</h3><p>A holds all 12 US industries in equal weights. B holds business equipment (including software), finance and energy. Both rebalance daily using value-weighted industry returns. Results are gross of costs and taxes, in USD. The US market benchmark adds the risk-free return to the market excess return.</p>
 <h3>Risk measures</h3><p>CAGR compounds over complete calendar years. Volatility is the daily sample standard deviation times √252. Drawdown measures the fall from the running peak. Daily expected shortfall (ES 95%) averages losses over each portfolio’s own worst 5% of days, rounding the count up. Sharpe uses daily excess returns and annualises with √252. Differences are in percentage points (pp).</p>
 <h3>Regimes and filters</h3><p>Calm means yesterday’s VIX close was below 15. Stress begins at 25. The 10-year yield is lagged two trading days and compared with 63 sessions earlier. Flat days enter the all-rates view only. The date filter applies to Overview only. CSV returns are decimals. ${preview?'This preview has month-end chart points. Run python run.py --download locally for daily charts.':''}</p>
 <h3>Limitations</h3><p>B was selected after observing returns. Historical proximity does not establish long-run equivalence. Industry mix and count change together, so the comparison cannot isolate a causal effect.</p>`:`
 <h3>比较对象</h3><p>组合 A 每日等权配置美国 12 个行业。组合 B 每日等权配置商业设备（含计算机与软件）、金融和能源。行业内部按市值加权。美股基准为市场超额收益加无风险收益。2000 – 2025 共 26 个完整年度，按美元名义毛收益计算，不扣交易成本和税费。</p>
 <h3>如何阅读指标</h3><p>复合年化收益由期末净值按完整年数开方后减 1 得到。日收益样本标准差乘 √252 得到年化波动率。最大回撤保留负号。尾部日均损失（ES95）为各自最差 5% 交易日平均收益取负，天数向上取整。夏普比率为日超额收益均值除以其标准差再乘 √252。</p>
 <h3>状态与样本</h3><p>前一交易日 VIX 收盘低于 15 为平静，达到 25 为高压，其余为常态。十年期美债收益率滞后两日，再与 63 个交易日前相比，持平日仅计入全部环境。总览的日期筛选仅作用于总览，其他页面固定完整研究期。CSV 中收益均为小数。${preview?" 本预览使用月末曲线和汇总数据。可在本地运行 python run.py --download 生成日频完整版。":""}</p>
 <h3>推断边界</h3><p>B 是观察历史收益后挑出的案例。事后收益相近无法证明未来收益等效。市场状态用于事后描述，行业数量与行业构成同时变化，无法识别单一因果关系。</p>`}
 <h3>${L("公开原始数据","Sources")}</h3><p><a target="_blank" rel="noopener" href="https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html">Kenneth R. French</a>　·　<a target="_blank" rel="noopener" href="https://www.cboe.com/tradable_products/vix/vix_historical_data/">Cboe VIX</a>　·　<a target="_blank" rel="noopener" href="https://fred.stlouisfed.org/series/DGS10">FRED DGS10</a></p>`;
 $('about').showModal();
}
function report(){
 const a=document.createElement('a');
 const pdf=english?DB.pdfEN:DB.pdf,html=english?DB.htmlEN:DB.brief;
 a.href=pdf?'data:application/pdf;base64,'+pdf:'data:text/html;base64,'+html;
 a.download=(english?'RiskScope-research-en':'RiskScope-brief')+(pdf?'.pdf':'.html');a.click()
}
function render(){
 hide();$('tabs').innerHTML=tabs.map((t,i)=>`<button onclick="go(${i})" class="${i===state.page?'on':''}" aria-pressed="${i===state.page}">${t}</button>`).join('');
 [overview,regime,attribution,compare][state.page]()
}
language();
let timer;
window.addEventListener('resize',()=>{clearTimeout(timer);timer=setTimeout(render,130)});
window.addEventListener('scroll',hide);
window.addEventListener('pointerdown',hide);
render();
