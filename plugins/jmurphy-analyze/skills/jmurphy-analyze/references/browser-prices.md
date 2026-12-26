# Getting prices through a browser

Use this only when `prices.py` cannot reach the price source and a browser tool can run JavaScript.

1. Open `https://query1.finance.yahoo.com/v8/finance/chart/<SYMBOL>?range=5d&interval=1d` in the browser. To look a symbol up first, open `https://query1.finance.yahoo.com/v1/finance/search?q=<name>&quotesCount=10&newsCount=0`.
2. Run this on that page, with the symbol filled in. It reads 20 years of daily prices and returns recent daily, weekly and monthly bars in a compact form.

```js
const s='SYMBOL';const x=(await(await fetch(`/v8/finance/chart/${encodeURIComponent(s)}?range=20y&interval=1d`)).json()).chart.result[0],q=x.indicators.quote[0],m=x.meta,o=m.gmtoffset;
const D=x.timestamp.map((t,k)=>q.close[k]==null?0:[new Date((t+o+3600)*1000).toISOString().slice(0,10),q.open[k],q.high[k],q.low[k],q.close[k],q.volume[k]||0]).filter(r=>r&&!(r[5]==0&&r[2]==r[3]));
const wk=d=>{const t=new Date(d+'T00:00Z');t.setUTCDate(t.getUTCDate()-(t.getUTCDay()+6)%7);return t.toISOString().slice(0,10)},mo=d=>d.slice(0,8)+'01';
const R=k=>{const a=[];for(const r of D){const d=k(r[0]),p=a[a.length-1];if(p&&p[0]==d){p[2]=Math.max(p[2],r[2]);p[3]=Math.min(p[3],r[3]);p[4]=r[4];p[5]+=r[5]}else a.push([d,...r.slice(1)])}return a};
const F=(a,i,n)=>{a=a.slice(-n);const u=Math.max(1,10**(Math.floor(Math.log10(Math.max(...a.map(r=>r[5]),1)))-2));return `#symbol=${m.symbol};name=${m.longName||m.shortName};currency=${m.currency};interval=${i};volume_unit=${u};gmtoffset=${o};last_trade=${m.regularMarketTime};session_end=${m.currentTradingPeriod.regular.end}\n`+a.map(r=>[r[0],...r.slice(1,5).map(v=>+v.toPrecision(6)),Math.round(r[5]/u)].join()).join('\n')};
[F(D,'1d',210),F(R(wk),'1wk',110),F(R(mo),'1mo',110)].join('\n')
```

3. Save the returned text to `prices.csv` exactly as it came, with real line breaks, every row and all three `#` lines. If the session saved the tool result to a file, copy it from there instead of retyping it.
4. Check it before use: the script reports the first and last date of each horizon. Compare the last date and last price with the page. If any row was dropped or altered, fetch again rather than repairing it by hand.

To replay a past date with `--as-of`, raise the 210 so that the daily rows start at least ten months before that date.

This path holds fewer bars than the direct one: about ten months of daily, two years of weekly and nine years of monthly prices. Say so if a finding depends on older history.
