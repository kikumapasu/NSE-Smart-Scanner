import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import streamlit.components.v1 as components
from plotly.subplots import make_subplots
from datetime import datetime
from zoneinfo import ZoneInfo
from streamlit_autorefresh import st_autorefresh
st.set_page_config(page_title='NSE Smart Scanner',layout='wide')
st.title('NSE Smart Scanner V6.0 — ML forecasts & backtesting')
st.caption('Free data • Delayed quotes possible • Walk-forward price models and separately labelled technical scanner')
capital=st.sidebar.number_input('Capital (₹)',min_value=1000,value=60000,step=1000)
risk=st.sidebar.number_input('Risk per trade (₹)',min_value=10,value=150)
goal=st.sidebar.number_input('Daily aspirational goal (₹)',min_value=0,value=2000)
cost_bps=st.sidebar.number_input('Backtest round-trip cost (bps)',min_value=0,max_value=500,value=25,step=5,help='Assumed combined fees, taxes and slippage. 25 bps = 0.25%. Adjust for your actual costs.')
auto=st.sidebar.checkbox('Refresh scanner every 60 seconds',True)
if st.sidebar.button('Refresh now'): st.cache_data.clear()

def trading_chart(d, support, resistance, intraday=False, signal=None, unit='₹', factor=1.0, chart_key='stock'):
    d=d.dropna(subset=['Open','High','Low','Close']).sort_index().copy()
    if d.empty: return
    c=d.Close
    e9=c.ewm(span=9,adjust=False).mean(); e21=c.ewm(span=21,adjust=False).mean()
    vwap=None
    if intraday:
        vol=d.Volume; dates=d.index.date
        vwap=(((d.High+d.Low+c)/3*vol).groupby(dates).cumsum()/vol.groupby(dates).cumsum().replace(0,np.nan))
    d=d.tail(160); x=list(range(len(d))); labels=d.index.strftime('%d %b %H:%M' if intraday else '%d %b %Y').tolist()
    fig=make_subplots(rows=2,cols=1,shared_xaxes=True,vertical_spacing=.035,row_heights=[.82,.18])
    fig.add_trace(go.Candlestick(x=x,open=(d.Open*factor).tolist(),high=(d.High*factor).tolist(),low=(d.Low*factor).tolist(),close=(d.Close*factor).tolist(),text=labels,increasing_line_color='#16a34a',decreasing_line_color='#ef4444',name='OHLC'),row=1,col=1)
    for name,series,color in [('EMA 9',e9,'#0284c7'),('EMA 21',e21,'#d97706'),('VWAP',vwap,'#8b5cf6')]:
        if series is not None: fig.add_trace(go.Scatter(x=x,y=(series.reindex(d.index)*factor).tolist(),text=labels,name=name,line=dict(color=color,width=1.3),hovertemplate='%{text}<br>₹%{y:,.2f}<extra>'+name+'</extra>'),row=1,col=1)
    for name,level,color in [('Support',support,'#16a34a'),('Resistance',resistance,'#ef4444')]:
        if np.isfinite(level): fig.add_hline(y=float(level*factor),line_color=color,line_dash='dash',line_width=1.2,row=1,col=1)
    if signal in ('BUY WATCH','SELL WATCH'):
        fig.add_trace(go.Scatter(x=[x[-1]],y=[float(d.Close.iloc[-1]*factor)],mode='markers',name=signal,marker=dict(size=14,symbol='triangle-up' if signal=='BUY WATCH' else 'triangle-down',color='#16a34a' if signal=='BUY WATCH' else '#ef4444')),row=1,col=1)
    if 'Volume' in d: fig.add_trace(go.Bar(x=x,y=d.Volume.fillna(0).tolist(),text=labels,name='Volume',marker_color=np.where(d.Close>=d.Open,'#16a34a','#ef4444').tolist(),hovertemplate='%{text}<br>Volume %{y:,.0f}<extra></extra>'),row=2,col=1)
    visible=min(60,len(d)); left=len(d)-visible-.6; right=len(d)+1
    ticks=np.linspace(max(0,len(d)-visible),len(d)-1,min(4,visible),dtype=int).tolist()
    fig.update_xaxes(type='linear',range=[left,right],showgrid=False,rangeslider_visible=False,fixedrange=False,tickmode='array',tickvals=ticks,ticktext=[labels[i] for i in ticks],tickfont=dict(size=10))
    fig.update_yaxes(side='right',rangemode='normal',fixedrange=False,tickprefix='₹',tickformat=',.2f' if factor==1 else ',.0f',automargin=True,tickfont=dict(size=11),nticks=7,row=1,col=1)
    fig.update_yaxes(side='right',rangemode='tozero',tickformat='.2s',automargin=True,nticks=3,tickfont=dict(size=10),row=2,col=1)
    lo=float(d.Low.tail(visible).min()*factor); hi=float(d.High.tail(visible).max()*factor); pad=max((hi-lo)*.12,abs(hi)*.001,.01)
    fig.update_yaxes(range=[lo-pad,hi+pad],row=1,col=1)
    fig.update_layout(autosize=True,margin=dict(l=12,r=100,t=12,b=46),showlegend=False,template='plotly_white',hovermode='closest',dragmode='pan',paper_bgcolor='#ffffff',plot_bgcolor='#ffffff')
    # Explicit size in an iframe prevents the previous fixed-width overflow.
    chart_id='mobile-chart'
    html=fig.to_html(full_html=False,include_plotlyjs=True,div_id=chart_id,default_width='100%',default_height='100%',config={'scrollZoom':True,'displaylogo':False,'responsive':True,'displayModeBar':False,'doubleClick':'reset'})
    import json
    js_labels=json.dumps(labels)
    shell='''<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><style>
    *{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;background:white;color:#172033;font:12px system-ui,sans-serif}
    #frame{height:100%;width:100%;display:flex;flex-direction:column;overflow:hidden;background:#fff}#tools{display:flex;gap:5px;align-items:center;padding:6px;flex-wrap:wrap}button{font:inherit;font-weight:600;padding:8px 11px;border:1px solid #cbd5e1;background:#f8fafc;color:#172033;border-radius:6px;cursor:pointer;touch-action:manipulation}#legend{padding:0 7px 5px;display:flex;gap:7px;flex-wrap:wrap;font-size:10px}#plotwrap{flex:1;min-height:0;width:100%;overflow:hidden}#mobile-chart{width:100%!important;height:100%!important;touch-action:none;overscroll-behavior:contain}#frame:fullscreen{height:100dvh;width:100vw}#notice{font-size:10px;padding:0 6px;color:#64748b}
    </style></head><body><div id="frame"><div id="tools"><button id="minus" aria-label="Zoom out">−</button><button id="plus" aria-label="Zoom in">+</button><button id="reset">Reset</button><button id="full">⛶ Full screen</button><span id="notice"></span></div><div id="legend"><span style="color:#16a34a">● Up / Support</span><span style="color:#ef4444">● Down / Resistance</span><span style="color:#0284c7">━ EMA 9</span><span style="color:#d97706">━ EMA 21</span>'''
    if intraday: shell+='<span style="color:#8b5cf6">━ VWAP</span>'
    shell+='<span>▥ Volume</span></div><div id="plotwrap">'+html+'</div></div>'
    script='''<script>
    const gd=document.getElementById('mobile-chart'), frame=document.getElementById('frame'), labels=__LABELS__;
    const n=labels.length, initial=[__LEFT__,__RIGHT__]; let busy=false,pinch=null,raf=0,pending=null;
    function bounds(){return gd._fullLayout.xaxis.range.map(Number);}
    function clamp(r){let w=Math.min(n+2,Math.max(3,r[1]-r[0]));let a=Math.max(-1,Math.min(n+1-w,r[0]));return [a,a+w];}
    function update(r){if(busy){pending=r;return;}r=clamp(r);let lo=[],hi=[],vol=[];const t=gd.data[0];
      for(let i=Math.max(0,Math.ceil(r[0]));i<=Math.min(n-1,Math.floor(r[1]));i++){lo.push(+t.low[i]);hi.push(+t.high[i]);}
      if(!lo.length)return;let a=Math.min(...lo),b=Math.max(...hi),pad=Math.max((b-a)*.12,Math.abs(b)*.001,.01);
      const i0=Math.max(0,Math.ceil(r[0])),i1=Math.min(n-1,Math.floor(r[1]));let count=Math.min(i1-i0+1,Math.max(2,Math.floor(gd.clientWidth/95)));let ticks=[];for(let j=0;j<count;j++)ticks.push(Math.round(i0+(i1-i0)*j/Math.max(1,count-1)));ticks=[...new Set(ticks)];
      let patch={'xaxis.range':r,'xaxis2.range':r,'yaxis.range':[a-pad,b+pad],'xaxis.tickvals':ticks,'xaxis.ticktext':ticks.map(i=>labels[i]),'xaxis2.tickvals':ticks,'xaxis2.ticktext':ticks.map(i=>labels[i])};
      const vt=gd.data.find(t=>t.name==='Volume');if(vt){for(let i=i0;i<=i1;i++)vol.push(+vt.y[i]||0);patch['yaxis2.range']=[0,Math.max(1,...vol)*1.15];}
      busy=true;Plotly.relayout(gd,patch).finally(()=>{busy=false;if(pending){const q=pending;pending=null;update(q);}});
    }
    function queue(r){pending=r;if(raf)return;raf=requestAnimationFrame(()=>{raf=0;const q=pending;pending=null;if(q)update(q);});}
    function zoom(f){let r=bounds(),m=(r[0]+r[1])/2,w=(r[1]-r[0])*f;update([m-w/2,m+w/2]);}
    gd.on('plotly_relayout',e=>{if(!busy&&Object.keys(e).some(k=>/^xaxis2?\.(range|autorange)/.test(k)))queue(e['xaxis.autorange']||e['xaxis2.autorange']?initial:bounds());});
    const dist=e=>Math.hypot(e.touches[0].clientX-e.touches[1].clientX,e.touches[0].clientY-e.touches[1].clientY);
    gd.addEventListener('touchstart',e=>{if(e.touches.length===2){e.preventDefault();e.stopImmediatePropagation();pinch={d:dist(e),r:bounds()};}},{passive:false,capture:true});
    gd.addEventListener('touchmove',e=>{if(e.touches.length===2&&pinch){e.preventDefault();e.stopImmediatePropagation();let m=(pinch.r[0]+pinch.r[1])/2,w=(pinch.r[1]-pinch.r[0])*pinch.d/Math.max(1,dist(e));queue([m-w/2,m+w/2]);}},{passive:false,capture:true});
    gd.addEventListener('touchend',()=>{pinch=null;});gd.addEventListener('touchcancel',()=>{pinch=null;});
    // Keep taps inside the component; do not ask Streamlit to rerun or focus a widget.
    gd.addEventListener('click',e=>e.stopPropagation());
    document.getElementById('minus').onclick=()=>zoom(1.5);document.getElementById('plus').onclick=()=>zoom(.67);document.getElementById('reset').onclick=()=>update(initial);
    document.getElementById('full').onclick=async()=>{try{if(document.fullscreenElement){await document.exitFullscreen();return;}if(!frame.requestFullscreen)throw Error();await frame.requestFullscreen();}catch(e){document.getElementById('notice').textContent='Browser blocked fullscreen. Use Maximize graph above the chart.';}};
    function resize(){Plotly.Plots.resize(gd).then(()=>queue(bounds())).catch(()=>{});}
    document.addEventListener('fullscreenchange',()=>{document.getElementById('full').textContent=document.fullscreenElement?'Exit full screen':'⛶ Full screen';resize();});
    new ResizeObserver(()=>{if(gd._fullLayout)resize();}).observe(document.getElementById('plotwrap'));update(initial);
    </script></body></html>'''.replace('__LABELS__',js_labels).replace('__LEFT__',str(left)).replace('__RIGHT__',str(right))
    # Streamlit fallback: dedicated viewport overlay even when iframe fullscreen is blocked.
    state_key='max_'+chart_key; container_key='chart_'+chart_key
    def toggle(): st.session_state[state_key]=not st.session_state.get(state_key,False)
    focused=st.session_state.get(state_key,False)
    if focused:
        st.markdown(f'''<style>.st-key-{container_key}{{position:fixed!important;inset:0!important;z-index:999999!important;background:#fff!important;padding:8px!important;overflow:auto!important;width:100vw!important;max-width:100vw!important;height:100dvh!important;}}.st-key-{container_key} iframe{{height:calc(100dvh - 65px)!important;width:100%!important;}}.st-key-{container_key} button{{color:#172033!important;background:#f1f5f9!important;}}</style>''',unsafe_allow_html=True)
    with st.container(key=container_key):
        st.button('✕ Close maximized graph' if focused else '⛶ Maximize graph',key='btn_'+chart_key,on_click=toggle)
        components.html(shell+script,height=720 if focused else 510,scrolling=False)
    st.caption('Pinch or +/− to zoom, drag to pan. Right-hand prices are in '+unit+'. Use Maximize graph for a larger view. Chart pages do not auto-refresh.')

# Headline research and price-model forecasts. No paid API keys.
from urllib.parse import urlencode, urlparse
from email.utils import parsedate_to_datetime
from datetime import timezone
import requests
import xml.etree.ElementTree as ET
import re
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

NEWS_NAMES={'RELIANCE':'Reliance Industries','SBIN':'State Bank of India','LT':'Larsen Toubro','ITC':'ITC Limited','M&M':'Mahindra Mahindra','TCS':'Tata Consultancy Services','INFY':'Infosys','BEL':'Bharat Electronics','HAL':'Hindustan Aeronautics','GOLDBEES':'Nippon India Gold ETF','SILVERBEES':'Nippon India Silver ETF','GC=F':'Gold price','SI=F':'Silver price'}

def safe_url(url):
    return isinstance(url,str) and urlparse(url).scheme in ('http','https') and bool(urlparse(url).netloc)

@st.cache_data(ttl=900,show_spinner=False)
def company_name(symbol):
    if symbol in NEWS_NAMES:return NEWS_NAMES[symbol]
    try:
        info=yf.Ticker(symbol+'.NS').get_info(); name=info.get('shortName') or info.get('longName')
        if name:return re.sub(r'\s+(LTD\.?|LIMITED|LIMITE[D]?)$','',name,flags=re.I)
    except Exception:pass
    return symbol

@st.cache_data(ttl=600,show_spinner=False)
def get_headlines(symbol,name):
    now=datetime.now(timezone.utc); articles=[]; sources={}; seen=set()
    def add(title,publisher,url,dt,summary='',feed=''):
        if not title or not safe_url(url) or not dt:return
        try:
            dt=pd.Timestamp(dt)
            dt=dt.tz_localize('UTC') if dt.tzinfo is None else dt.tz_convert('UTC')
            age=(now-dt.to_pydatetime()).total_seconds()/3600
            if not 0<=age<=7*24:return
        except Exception:return
        title=str(title).strip(); key=re.sub(r'[^a-z0-9]+',' ',title.lower()).strip()
        if key in seen:return
        seen.add(key); articles.append({'title':title,'publisher':str(publisher or 'Unknown'),'url':url,'published':dt.isoformat(),'age':age,'summary':str(summary or '')[:500],'feed':feed})
    query=f'"{name}" '+('market price' if symbol in ('GC=F','SI=F') else 'stock NSE')+' when:7d'
    try:
        url='https://news.google.com/rss/search?'+urlencode({'q':query,'hl':'en-IN','gl':'IN','ceid':'IN:en'})
        response=requests.get(url,headers={'User-Agent':'Mozilla/5.0'},timeout=8);response.raise_for_status();root=ET.fromstring(response.content)
        sources['Google News']='responded'
        for item in root.findall('./channel/item')[:35]:
            title=item.findtext('title',''); publisher=item.findtext('source',''); link=item.findtext('link','')
            if publisher and title.endswith(' - '+publisher):title=title[:-len(publisher)-3]
            try:dt=parsedate_to_datetime(item.findtext('pubDate',''))
            except Exception:continue
            add(title,publisher,link,dt,feed='Google News')
    except Exception:sources['Google News']='unavailable'
    try:
        t=yf.Ticker(symbol if symbol in ('GC=F','SI=F') else symbol+'.NS')
        raw=t.get_news(count=20) or [];sources['Yahoo Finance']='responded'
        for item in raw:
            c=item.get('content') or item; prov=c.get('provider') or {}; link=(c.get('canonicalUrl') or {}).get('url') or (c.get('clickThroughUrl') or {}).get('url') or c.get('link')
            dt=c.get('pubDate') or c.get('displayTime')
            if not dt and c.get('providerPublishTime'):dt=pd.Timestamp(c['providerPublishTime'],unit='s',tz='UTC')
            add(c.get('title'),prov.get('displayName') or c.get('publisher'),link,dt,c.get('summary'),feed='Yahoo Finance')
    except Exception:sources['Yahoo Finance']='unavailable'
    analyzer=SentimentIntensityAnalyzer()
    articles=sorted(articles,key=lambda a:a['age'])[:30]
    # Headline sentiment is linguistic, not a reliable measure of future returns.
    for a in articles:
        score=analyzer.polarity_scores(a['title'])['compound'];a['sentiment']=float(score)
    return articles,sources

"""Time-ordered price research. No network or UI dependencies."""
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge, LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer


def features(d):
    c=d.Close.astype(float); o=d.Open.astype(float); hi=d.High; lo=d.Low
    r=np.log(c/c.shift()); x=pd.DataFrame(index=d.index)
    for h in (1,2,5,10,20,60): x[f'ret{h}']=np.log(c/c.shift(h))
    for h in (5,10,20,60):
        x[f'vol{h}']=r.rolling(h).std(); x[f'ema{h}']=c/c.ewm(span=h,adjust=False).mean()-1
    g=c.diff().clip(lower=0).ewm(alpha=1/14,adjust=False).mean(); l=(-c.diff().clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    x['rsi']=g/(g+l).replace(0,np.nan)
    x['range']=(hi-lo)/c; x['gap']=o/c.shift()-1; x['body']=c/o-1
    tr=pd.concat([hi-lo,(hi-c.shift()).abs(),(lo-c.shift()).abs()],axis=1).max(axis=1)
    x['atr']=tr.rolling(14).mean()/c; x['high20']=c/hi.rolling(20).max()-1; x['low20']=c/lo.rolling(20).min()-1
    if 'Volume' in d:
        v=d.Volume.astype(float); x['volratio']=np.log((v+1)/(v.rolling(20).mean()+1))
    x['weekday']=d.index.dayofweek/4
    return x.replace([np.inf,-np.inf],np.nan).iloc[60:]


def models(X,y):
    reg=make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),Ridge(alpha=30.0)); reg.fit(X,y)
    direction=(y>0).astype(int); cls=None
    if direction.nunique()==2:
        cls=make_pipeline(SimpleImputer(strategy='median'),StandardScaler(),LogisticRegression(C=.1,max_iter=500)); cls.fit(X,direction)
    return reg,cls


def proba(cls,X,y):
    return cls.predict_proba(X)[:,1] if cls is not None else np.full(len(X),float((y>0).mean()))


def evaluate(d,h=1,cost_bps=25):
    """Fit close-to-close log returns; test expanding chronological blocks with purged labels.
    Prediction at close t uses only rows whose outcome was known by that close.
    Strategy separately tests next open to next close (h=1 only)."""
    d=d.sort_index().loc[lambda a:~a.index.duplicated(keep='last')].copy()
    d=d.dropna(subset=['Open','High','Low','Close']); d=d[(d[['Open','High','Low','Close']]>0).all(axis=1)]
    X=features(d); c=d.Close.reindex(X.index); y=np.log(c.shift(-h)/c)
    n=len(X)-h; cost=cost_bps/10000
    if n<260: raise ValueError('At least 260 usable labeled sessions required after warmup.')
    start=max(160,int(n*.55)); edges=np.linspace(start,n,6,dtype=int); out=[]
    for fold,(a,b) in enumerate(zip(edges[:-1],edges[1:])):
        # Strict purge: latest training target ends before the first test feature date.
        end=a-h; tx=X.iloc[:end]; ty=y.iloc[:end]; test=X.iloc[a:b]
        reg,cls=models(tx,ty); pred=reg.predict(test); p=proba(cls,test,ty)
        out.append(pd.DataFrame({'actual':y.iloc[a:b].to_numpy(),'pred':pred,'prob':p,'fold':fold},index=test.index))
    hist=pd.concat(out); test=hist[hist.fold>=2].copy()
    # Purge calibration outcomes that touch the first evaluation origin.
    cal=hist[(hist.fold<2)&(hist.index<X.index[edges[2]-h])]
    # First two out-of-sample folds calibrate empirical error bands; never use later test errors to set bands.
    qlo,qhi=np.quantile(cal.actual-cal.pred,[.1,.9]); test['lo']=test.pred+qlo; test['hi']=test.pred+qhi
    test['covered']=(test.actual>=test.lo)&(test.actual<=test.hi)
    reg,cls=models(X.iloc[:n],y.iloc[:n]); pred=float(reg.predict(X.iloc[[-1]])[0]); p=float(proba(cls,X.iloc[[-1]],y.iloc[:n])[0]); ref=float(c.iloc[-1])
    actual_pct=np.expm1(test.actual); pred_pct=np.expm1(test.pred)
    stats={'horizon':h,'reference':ref,'date':str(X.index[-1].date()),'train_rows':n,'cal_rows':len(cal),'test_rows':len(test),
           'forecast':ref*np.exp(pred),'lower':ref*np.exp(pred+qlo),'upper':ref*np.exp(pred+qhi),'change_pct':100*np.expm1(pred),'up_score':p,
           'mae_pct':float(100*np.mean(abs(actual_pct-pred_pct))), 'baseline_mae_pct':float(100*np.mean(abs(actual_pct))),
           'direction_accuracy':float(np.mean((test.prob>=.5)==(test.actual>0))), 'baseline_direction':float(np.mean(test.actual>0)),
           'coverage':float(test.covered.mean()),'brier':float(np.mean((test.prob-(test.actual>0).astype(int))**2)),
           'test_start':str(test.index[0].date()),'test_end':str(test.index[-1].date())}
    test['realized_return_pct']=100*actual_pct; test['forecast_return_pct']=100*pred_pct
    test['forecast_price']=c.reindex(test.index)*np.exp(test.pred); test['actual_price']=c.shift(-h).reindex(test.index)
    if h==1:
        # Signal is generated at prior close. No impossible execution at that close.
        session_return=(d.Close.shift(-1)/d.Open.shift(-1)-1).reindex(test.index)
        trade=(test.prob>=.55)&(pred_pct>cost+.002)
        net=(session_return-cost)*trade.astype(int); passive=session_return-cost
        test['trade']=trade; test['net_return']=net; test['equity']=(1+net).cumprod(); test['baseline_equity']=(1+passive).cumprod()
        eq=test.equity; peak=np.maximum.accumulate(np.r_[1.,eq.to_numpy()])[1:]
        stats.update(trades=int(trade.sum()),strategy_return=float(eq.iloc[-1]-1),baseline_strategy_return=float(test.baseline_equity.iloc[-1]-1),max_drawdown=float(np.min(eq.to_numpy()/peak-1)),win_rate=float((net[trade]>0).mean()) if trade.any() else None,cost_bps=cost_bps)
    return stats,test

@st.cache_data(ttl=900,show_spinner=False)
def forecast_daily(symbol):
    d=yf.download(symbol if symbol in ('GC=F','SI=F') else symbol+'.NS',period='5y',interval='1d',auto_adjust=True,progress=False,timeout=20)
    if isinstance(d.columns,pd.MultiIndex):d.columns=d.columns.get_level_values(0)
    d=d.dropna(subset=['Close','Open','High','Low']).sort_index()
    now=datetime.now(TZ)
    # NSE: today's bar may be used after a conservative 16:00 IST cutoff.
    completed=d.index.date<now.date()
    if symbol not in ('GC=F','SI=F') and now.hour>=16: completed=d.index.date<=now.date()
    return d[completed]

@st.cache_data(ttl=900,show_spinner=False,max_entries=64)
def fit_forecasts(symbol,cost,horizons=(1,5,20)):
    d=forecast_daily(symbol)
    if d.empty: raise ValueError('No daily history returned.')
    if (datetime.now(TZ).date()-d.index[-1].date()).days>4: raise ValueError('Daily history is stale.')
    return [evaluate(d,h,cost) for h in horizons]


def ml_panel(symbol,factor=1):
    st.subheader('Trained price forecast & walk-forward test')
    st.caption('Ridge return regression + logistic direction model. Five expanding chronological test folds; first two calibrate error bands, last three report performance. No future bars are used for training earlier predictions. News is separate from the model.')
    try:
        with st.spinner('Training and testing on historical daily bars…'):
            results=fit_forecasts(symbol,cost_bps)
    except Exception as exc:
        st.warning(f'Model unavailable: {exc}'); return
    s,t=results[0]; st.metric('Reference close',f'₹{s["reference"]*factor:,.2f}')
    st.caption(f'Completed bar: {s["date"]} • Adjusted history • Metal INR estimates hold latest FX fixed.')
    st.dataframe(pd.DataFrame([{'Sessions':v['horizon'],'Forecast ₹':round(v['forecast']*factor,2),'Lower estimate ₹':round(v['lower']*factor,2),'Upper estimate ₹':round(v['upper']*factor,2),'Return %':round(v['change_pct'],2),'Model up score %':round(v['up_score']*100,1),'Training rows':v['train_rows']} for v,_ in results]),hide_index=True,use_container_width=True)
    st.caption('Up score = logistic model output, not a guaranteed or calibrated probability. Error bands use earlier out-of-sample residuals; nominal 80% historical interval, not guaranteed future coverage.')
    fig=go.Figure(); hs=[0]+[v['horizon'] for v,_ in results]; ref=s['reference']*factor
    for field,label,color in [('lower','Lower estimate','#ef4444'),('forecast','Model forecast','#0284c7'),('upper','Upper estimate','#16a34a')]:
        fig.add_scatter(x=hs,y=[ref]+[v[field]*factor for v,_ in results],name=label,line=dict(color=color),mode='lines+markers')
    fig.update_layout(height=350,xaxis_title='Future trading sessions',yaxis=dict(tickprefix='₹',automargin=True),margin=dict(l=65,r=25,t=20,b=50),legend=dict(orientation='h',y=1.12))
    st.plotly_chart(fig,use_container_width=True,config={'displaylogo':False,'scrollZoom':True})
    st.markdown('#### Out-of-sample forecast performance')
    st.dataframe(pd.DataFrame([{'Sessions':v['horizon'],'Test rows':v['test_rows'],'MAE %':round(v['mae_pct'],2),'No-change MAE %':round(v['baseline_mae_pct'],2),'Direction accuracy %':round(v['direction_accuracy']*100,1),'Always-up accuracy %':round(v['baseline_direction']*100,1),'Band coverage %':round(v['coverage']*100,1),'Brier score':round(v['brier'],3)} for v,_ in results]),hide_index=True,use_container_width=True)
    st.caption('Lower MAE and Brier score are better. The always-up baseline predicts positive direction every session. Longer-horizon samples overlap, so rows are not independent. Data-provider adjustments and survivorship can bias results.')
    if s['mae_pct']>=s['baseline_mae_pct'] or s['direction_accuracy']<=max(.5,s['baseline_direction']):
        st.warning('WAIT / weak validation: 1-day model does not beat both simple forecast and direction benchmarks on this test.')
    elif s['up_score']>=.55 and s['change_pct']>cost_bps/100+.2:
        st.info('Bullish model watch — research candidate, not an execution instruction.')
    elif s['up_score']<=.45 and s['change_pct']<0:
        st.info('Bearish model watch — research candidate; no automatic short selling.')
    else: st.info('WAIT / mixed model signals.')
    st.markdown('#### One-session trading-rule backtest')
    st.caption(f'Test signal dates: {s["test_start"]} to {s["test_end"]}. Signal at completed close; hypothetical buy at next session open and exit at next close. Long only; up score ≥55% and forecast exceeds costs + 0.2%. Assumes full notional per trade, cash otherwise; no leverage. Round-trip cost {cost_bps} bps. Forecast targets close-to-close, while strategy earns open-to-close; these are different.')
    a,b,c=st.columns(3);a.metric('Net strategy return',f'{s["strategy_return"]:.1%}');b.metric('Max drawdown',f'{s["max_drawdown"]:.1%}');c.metric('Trades',s['trades'])
    st.write(f'Win rate: {s["win_rate"]:.1%}' if s['win_rate'] is not None else 'Win rate: N/A (no trades)')
    st.write(f'Always trade next session baseline: {s["baseline_strategy_return"]:.1%}')
    equity=go.Figure();equity.add_scatter(x=t.index,y=capital*t.equity,name='ML rule');equity.add_scatter(x=t.index,y=capital*t.baseline_equity,name='Always trade');equity.update_layout(height=320,yaxis=dict(tickprefix='₹',automargin=True),xaxis_title='Signal date',margin=dict(l=60,r=20,t=25,b=40));st.plotly_chart(equity,use_container_width=True,config={'displaylogo':False,'scrollZoom':True})
    with st.expander('Actual vs forecast returns and test records'):
        h=st.selectbox('Test horizon (sessions)',[1,5,20],key='test_h_'+symbol)
        v,records=next((v,r) for v,r in results if v['horizon']==h)
        f=go.Figure();f.add_scatter(x=records.index,y=records.realized_return_pct,name='Actual');f.add_scatter(x=records.index,y=records.forecast_return_pct,name='Forecast');f.update_layout(yaxis_title='Return %',xaxis_title='Forecast origin date',height=340);st.plotly_chart(f,use_container_width=True)
        st.dataframe(records.tail(30),use_container_width=True)
        st.download_button('Download out-of-sample results CSV',records.to_csv(),f'{symbol}_{h}_backtest.csv','text/csv',key='csv_'+symbol)
    st.caption('Historical simulated results, not live trades. No guaranteed profit. Not a financial advisor.')

def news_panel(symbol,factor=1):
    st.subheader('News intelligence')
    st.caption('Free web headline feeds, previous 7 days. Headline sentiment is not a verified event impact or a probability. No paid AI API key required.')
    with st.spinner('Checking available headlines and daily history…'):
        name=company_name(symbol); articles,sources=get_headlines(symbol,name)
    st.caption(' • '.join(f'{k}: {v}' for k,v in sources.items()))
    score=None
    if articles:
        weights=np.array([np.exp(-a['age']/48) for a in articles]);score=float(np.average([a['sentiment'] for a in articles],weights=weights))
        positive=sum(a['sentiment']>=.2 for a in articles);negative=sum(a['sentiment']<=-.2 for a in articles)
        st.write(f'**Headline tone:** {"Positive" if score>=.15 else "Negative" if score<=-.15 else "Mixed / neutral"} | {positive} positive · {negative} negative · {len(articles)-positive-negative} neutral')
        with st.expander(f'Read {len(articles)} available headlines',expanded=False):
            for a in articles:
                tone='Positive' if a['sentiment']>=.2 else 'Negative' if a['sentiment']<=-.2 else 'Neutral'
                st.write(a['title']);st.caption(f"{a['publisher']} • {pd.Timestamp(a['published']).tz_convert(TZ):%d %b %H:%M IST} • {tone} • {a['feed']}")
                if a['summary']:st.write(a['summary'])
                st.link_button('Read source',a['url'])
    else:st.warning('No recent accessible headlines. Missing news is not neutral news.')
    st.caption('Headline tone is a separate, untrained context indicator. No timestamped historical news corpus is available, so headlines are not used to train or backtest the price model. Available headlines only; no full-web or paywalled coverage.')
    ml_panel(symbol,factor)

@st.cache_data(ttl=60, show_spinner=False)
def metal_data():
    return yf.download(['GC=F','SI=F','INR=X'],period='6mo',interval='1d',group_by='ticker',auto_adjust=False,progress=False,threads=True,timeout=15)

def metals_panel():
    st.subheader('Gold & Silver — market outlook')
    st.caption('Global USD futures converted using latest available USD/INR. Indicative INR equivalents only; excludes duties, GST, local premiums and MCX basis. Daily bars may be delayed or provisional.')
    try:
        raw=metal_data()
        fx=raw['INR=X']['Close'].dropna()
        if fx.empty or float(fx.iloc[-1])<=0 or (datetime.now(TZ).date()-fx.index[-1].date()).days>4: raise ValueError('FX unavailable')
        rate=float(fx.iloc[-1]); st.caption(f'Currency conversion date: {fx.index[-1]:%d %b %Y}')
    except Exception:
        st.warning('Metal or currency data unavailable. Refresh later.'); return
    for name,ticker,grams,unit in [('Gold','GC=F',10,'10 g'),('Silver','SI=F',1000,'kg')]:
        with st.container():
            st.markdown('### '+name)
            try:
                d=raw[ticker].dropna(subset=['High','Low','Close']).copy()
                if len(d)<25: raise ValueError('Insufficient data')
                c=d.Close; latest=float(c.iloc[-1]); prev=float(c.iloc[-2]); factor=rate*grams/31.1034768
                # Use prior daily bars for indicators to avoid treating today's provisional bar as final.
                h=d.iloc[:-1]; x=h.Close; e9=float(x.ewm(span=9,adjust=False).mean().iloc[-1]); e21=float(x.ewm(span=21,adjust=False).mean().iloc[-1]); delta=x.diff(); gain=float(delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean().iloc[-1]); loss=float((-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean().iloc[-1]); rsi=100-100/(1+gain/loss) if loss>0 else (100 if gain>0 else 50)
                tr=pd.concat([h.High-h.Low,(h.High-x.shift()).abs(),(h.Low-x.shift()).abs()],axis=1).max(axis=1); atr=float(tr.tail(14).mean()); support=float(h.Low.tail(20).min()); resistance=float(h.High.tail(20).max()); bias='Bullish' if latest>e9>e21 and rsi>=50 else 'Bearish' if latest<e9<e21 and rsi<=50 else 'Sideways / mixed'
                st.metric(f'Indicative price (₹ per {unit})', f'₹{latest*factor:,.0f}')
                st.caption(f'Latest futures bar: {d.index[-1]:%d %b %Y} • May be provisional. Indicators exclude latest bar.')
                st.write(f'**Trend:** {bias} | RSI: {rsi:.1f}')
                st.write(f'**Next-session volatility scenario:** ₹{max(0,latest-atr)*factor:,.0f} – ₹{(latest+atr)*factor:,.0f} per {unit}')
                st.caption('Scenario = latest price ± prior 14-session average true range, holding FX fixed. Not a calibrated prediction or confidence interval.')
                scenarios=[]
                for horizon in [1,7,30]:
                    width=atr*np.sqrt(horizon)
                    scenarios.append({'Trading sessions':horizon,'Reference ₹':round(latest*factor),'Lower ₹':round(max(0,latest-width)*factor),'Upper ₹':round((latest+width)*factor),'Downside %':round(-min(latest,width)/latest*100,2),'Upside %':round(width/latest*100,2)})
                st.dataframe(pd.DataFrame(scenarios),hide_index=True)
                forecast=pd.DataFrame({'Session':range(31),'Reference':[latest*factor]*31,'Lower':[max(0,latest-atr*np.sqrt(i))*factor for i in range(31)],'Upper':[(latest+atr*np.sqrt(i))*factor for i in range(31)]}).set_index('Session')
                fig=go.Figure()
                fig.add_scatter(x=forecast.index,y=forecast.Lower,name='Lower scenario',line=dict(color='#ef4444'))
                fig.add_scatter(x=forecast.index,y=forecast.Upper,name='Upper scenario',fill='tonexty',fillcolor='rgba(100,116,139,0.15)',line=dict(color='#16a34a'))
                fig.add_scatter(x=forecast.index,y=forecast.Reference,name='Reference',line=dict(dash='dash'))
                fig.update_layout(height=350,xaxis_title='Trading sessions',yaxis_title=f'₹ per {unit}',margin=dict(l=8,r=8,t=25,b=10))
                st.plotly_chart(fig,use_container_width=True)
                st.caption('1, 7 and 30 trading-session scenarios use ATR × square root of horizon and fixed FX. No directional price prediction or calibrated probability; actual prices can fall outside these bands.')

                st.write(f'20-session support: ₹{support*factor:,.0f} | resistance: ₹{resistance*factor:,.0f}')
                trading_chart(d,support,resistance,unit=f'₹ per {unit}',factor=factor,chart_key=name.lower())
                if st.checkbox(f'Load {name} news & trained forecasts',key='news_'+name): news_panel(ticker,factor)
                st.caption('Historical chart uses constant latest FX, not historical Indian retail prices.')
                if (datetime.now(TZ).date()-d.index[-1].date()).days>4: st.warning('Data appears stale; do not rely on this outlook.')
            except Exception:
                st.warning(f'{name} data insufficient or unavailable.')
    st.caption('Research only. No guaranteed forecast; not a financial advisor.')

TZ=ZoneInfo('Asia/Kolkata')

@st.cache_data(ttl=60, show_spinner=False)
def etf_data():
    return yf.download(['GOLDBEES.NS','SILVERBEES.NS'],period='6mo',interval='1d',group_by='ticker',auto_adjust=False,progress=False,timeout=15)

def etf_signals():
    st.subheader('Gold & Silver ETF signals — Groww')
    st.caption('Daily swing signals, not intraday predictions. SELL means consider exiting an existing holding, not short selling. Research only; not a financial advisor.')
    try: raw=etf_data()
    except Exception: st.warning('NO TRADE — data unavailable'); return
    now=datetime.now(TZ)
    for ticker in ['GOLDBEES','SILVERBEES']:
        st.markdown('### '+ticker)
        try:
            d=raw[ticker+'.NS'].dropna(subset=['Close','High','Low','Volume']).copy().sort_index()
            if d.index.tz is not None: d.index=d.index.tz_convert(TZ)
            # Always exclude current session: only completed prior daily bars.
            d=d[d.index.date<now.date()]
            if len(d)<40: raise ValueError('Insufficient candles')
            c=d.Close; price=float(c.iloc[-1]); e9=c.ewm(span=9,adjust=False).mean(); e21=c.ewm(span=21,adjust=False).mean(); macd=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean(); sig=macd.ewm(span=9,adjust=False).mean()
            delta=c.diff(); g=float(delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean().iloc[-1]); l=float((-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean().iloc[-1]); rsi=100-100/(1+g/l) if l>0 else (100 if g>0 else 50)
            support=float(d.Low.iloc[-21:-1].min()); resistance=float(d.High.iloc[-21:-1].max()); avg=float(d.Volume.iloc[-21:-1].mean()); rv=float(d.Volume.iloc[-1])/avg if avg>0 else 0
            atr=float(pd.concat([d.High-d.Low,(d.High-c.shift()).abs(),(d.Low-c.shift()).abs()],axis=1).max(axis=1).tail(14).mean())
            stale=(now.date()-d.index[-1].date()).days>3 or price<=0 or atr<=0 or not np.isfinite(atr)
            bull=price>e9.iloc[-1]>e21.iloc[-1] and 55<=rsi<=70 and macd.iloc[-1]>sig.iloc[-1] and price>resistance and rv>=1.5
            bear=price<e9.iloc[-1]<e21.iloc[-1] and 30<=rsi<=45 and macd.iloc[-1]<sig.iloc[-1] and price<support and rv>=1.5
            st.metric('Last completed daily close',f'₹{price:,.2f}')
            st.caption(f'Bar date: {d.index[-1]:%d %b %Y} | RSI {rsi:.1f} | Relative volume {rv:.2f}x')
            if stale: st.warning('NO TRADE — stale or invalid data')
            elif bull:
                st.success('BUY WATCH — bullish conditions met')
                entry=price; sl=max(0,entry-atr); target=entry+2*atr; qty=max(0,min(int(capital/entry),int(risk/(entry-sl))))
                st.write(f'Illustrative entry ₹{entry:.2f} | Target ₹{target:.2f} | Stop ₹{sl:.2f} | Max quantity {qty}')
                st.caption('Recheck current Groww quote before entry; skip if price has moved materially. Stop execution is not guaranteed.')
            elif bear: st.error('SELL WATCH — consider exit if already holding; no short trade')
            else: st.info('HOLD / WAIT — indicators do not confirm a breakout')
            st.write(f'Support ₹{support:.2f} | Resistance ₹{resistance:.2f} | Indicative next-session range ₹{max(0,price-atr):.2f}–₹{price+atr:.2f}')
            trading_chart(d,support,resistance,signal=('BUY WATCH' if bull else 'SELL WATCH' if bear else None) if not stale else None,chart_key=ticker.lower())
            if st.checkbox(f'Load {ticker} news & trained forecasts',key='news_'+ticker): news_panel(ticker)
        except Exception: st.warning('NO TRADE — insufficient or unavailable data')
    st.caption('Unvalidated rule-based signals. Free data may be delayed. Range is close ± ATR, not a probability forecast.')

section=st.sidebar.radio('Dashboard section',['NSE stocks','Individual stock analysis','Gold & Silver','Gold & Silver ETF signals','ML shortlist'])
if section=='NSE stocks' and auto: st_autorefresh(interval=60000,key='refresh')
else: st.sidebar.caption('Auto-refresh paused in chart views. Use Refresh now for new data.')
if section=='Gold & Silver ETF signals':
    etf_signals()
    st.stop()
if section=='Gold & Silver':
    metals_panel()
    st.stop()

SYMBOLS='RELIANCE HDFCBANK ICICIBANK SBIN INFY TCS AXISBANK KOTAKBANK LT ITC TATASTEEL HINDALCO JSWSTEEL ONGC NTPC POWERGRID BHARTIARTL SUNPHARMA DRREDDY CIPLA WIPRO HCLTECH TECHM BEL HAL BHEL BANKBARODA PNB CANBK IDFCFIRSTB FEDERALBNK INDUSINDBK COALINDIA IOC BPCL GAIL TATAPOWER ADANIPORTS ADANIENT MARUTI M&M BAJFINANCE BAJAJFINSV TITAN ASIANPAINT ULTRACEMCO GRASIM EICHERMOT HEROMOTOCO DLF'.split()
TZ=ZoneInfo('Asia/Kolkata')
@st.cache_data(ttl=60,show_spinner=False)
def fetch():
    return yf.download([s+'.NS' for s in SYMBOLS]+['^NSEI'],period='5d',interval='5m',group_by='ticker',auto_adjust=False,progress=False,threads=True,timeout=15)

@st.cache_data(ttl=60, show_spinner=False)
def individual_data(symbol, interval):
    return yf.download(symbol, period='5d' if interval=='5m' else '1y', interval=interval, auto_adjust=False, progress=False, timeout=15)

def individual_panel():
    st.subheader('Individual stock analysis')
    symbol=st.selectbox('Select NSE stock', sorted(SYMBOLS+['GOLDBEES','SILVERBEES']))
    with st.form('custom_stock_form'):
        entered=st.text_input('Or enter NSE trading symbol (optional)',value=st.session_state.get('custom_symbol',''))
        submitted=st.form_submit_button('Apply custom symbol / clear')
    if submitted: st.session_state['custom_symbol']=entered.strip().upper()
    custom=st.session_state.get('custom_symbol','')
    symbol=custom.removesuffix('.NS') if custom else symbol
    if not re.fullmatch(r'[A-Z0-9&_.-]{1,24}',symbol): st.error('Enter a valid NSE trading symbol.');return
    interval=st.radio('Timeframe', ['5m','1d'], horizontal=True)
    try:
        d=individual_data(symbol+'.NS',interval).copy()
        if isinstance(d.columns,pd.MultiIndex): d.columns=d.columns.get_level_values(0)
        d=d.dropna(subset=['Close','High','Low','Open','Volume']).sort_index()
        now=datetime.now(TZ)
        if interval=='5m':
            if d.index.tz is None: d.index=d.index.tz_localize('UTC')
            d.index=d.index.tz_convert(TZ)
            d=d[d.index+pd.Timedelta(minutes=5)<=pd.Timestamp(now)]
        else:
            d=d[d.index.date<now.date()]
        if len(d)<40: raise ValueError('Insufficient candles')
        c=d.Close; price=float(c.iloc[-1]); e9=c.ewm(span=9,adjust=False).mean(); e21=c.ewm(span=21,adjust=False).mean()
        delta=c.diff(); g=float(delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean().iloc[-1]); l=float((-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean().iloc[-1]); rsi=100-100/(1+g/l) if l>0 else (100 if g>0 else 50)
        macd=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean(); sig=macd.ewm(span=9,adjust=False).mean()
        support=float(d.Low.iloc[-21:-1].min()); resistance=float(d.High.iloc[-21:-1].max())
        atr=float(pd.concat([d.High-d.Low,(d.High-c.shift()).abs(),(d.Low-c.shift()).abs()],axis=1).max(axis=1).tail(14).mean())
        base=float(d.Volume.iloc[-21:-1].mean()); rv=float(d.Volume.iloc[-1])/base if base>0 else 0
        fresh=(now-d.index[-1]).total_seconds()<=1200 and now.weekday()<5 and (9,35)<=(now.hour,now.minute)<(15,15) if interval=='5m' else (now.date()-d.index[-1].date()).days<=3
        session=d[d.index.date==d.index[-1].date()]; vwap=float(((session.High+session.Low+session.Close)/3*session.Volume).sum()/session.Volume.sum()) if session.Volume.sum()>0 else np.nan
        bull=price>e9.iloc[-1]>e21.iloc[-1] and 55<=rsi<=70 and macd.iloc[-1]>sig.iloc[-1] and price>resistance and rv>=1.5 and (interval=='1d' or price>vwap)
        bear=price<e9.iloc[-1]<e21.iloc[-1] and 30<=rsi<=45 and macd.iloc[-1]<sig.iloc[-1] and price<support and rv>=1.5 and (interval=='1d' or price<vwap)
        a,b,c1=st.columns(3); a.metric('Last completed close',f'₹{price:,.2f}'); b.metric('Support',f'₹{support:,.2f}'); c1.metric('Resistance',f'₹{resistance:,.2f}')
        st.caption(f'Bar: {d.index[-1]} | RSI {rsi:.1f} | Volume ratio {rv:.2f}x | MACD {macd.iloc[-1]:.2f}')
        if interval=='5m': st.write(f'Session VWAP approximation: ₹{vwap:.2f}')
        trading_chart(d,support,resistance,intraday=interval=='5m',signal=('BUY WATCH' if bull else 'SELL WATCH' if bear else None) if fresh and np.isfinite(atr) and atr>0 and price>0 else None,chart_key='individual')
        st.caption('Horizontal levels are prior 20-bar extremes, not guaranteed reversal points. Volume ratio uses prior 20 bars.')
        if not fresh or not np.isfinite(atr) or atr<=0 or price<=0: st.warning('NO TRADE — stale data, closed window or invalid prices')
        elif bull:
            st.success('BUY WATCH — bullish breakout')
            stop=max(0,price-atr); distance=price-stop; qty=max(0,min(int(capital/price),int(risk/distance))) if distance>0 else 0
            st.write(f'Illustrative entry ₹{price:.2f} | Target ₹{price+2*distance:.2f} | Stop ₹{stop:.2f} | Quantity {qty}')
            st.write(f'Gross target ₹{qty*2*distance:.2f} | Planned risk ₹{qty*distance:.2f}')
        elif bear: st.error('SELL WATCH — consider exit of existing holding; no short selling')
        else: st.info('HOLD / WAIT — no confirmed setup')
        st.caption('Technical-rule signals are separate from the trained daily model. Daily signals use prior completed sessions; intraday signals use completed five-minute bars. Verify quotes in Groww. Unvalidated rules, not financial advice.')
        news_panel(symbol)
    except Exception: st.warning('NO TRADE — data unavailable or insufficient for this symbol.')


if section=='Individual stock analysis':
    individual_panel()
    st.stop()
if section=='ML shortlist':
    st.subheader('Trained model shortlist — 1 trading session')
    st.caption('Choose up to 8 NSE symbols per run to stay within free-hosting resources. Ranking is research, not an estimate of guaranteed profit. Models that do not beat simple baselines are flagged.')
    chosen=st.multiselect('Stocks',sorted(SYMBOLS+['GOLDBEES','SILVERBEES']),default=['RELIANCE','SBIN','INFY','TCS','HDFCBANK'],max_selections=8)
    if st.button('Train and rank selected stocks',type='primary'):
        rows=[]; errors=[]; progress=st.progress(0)
        for i,symbol in enumerate(chosen):
            try:
                s,_=fit_forecasts(symbol,cost_bps,(1,))[0]
                ok=s['mae_pct']<s['baseline_mae_pct'] and s['direction_accuracy']>max(.5,s['baseline_direction'])
                rows.append({'Stock':symbol,'Reference ₹':round(s['reference'],2),'Forecast ₹':round(s['forecast'],2),'Forecast %':round(s['change_pct'],2),'Up score %':round(s['up_score']*100,1),'Test accuracy %':round(s['direction_accuracy']*100,1),'Test MAE %':round(s['mae_pct'],2),'Beats baselines':ok,'Reference date':s['date']})
            except Exception as exc: errors.append(f'{symbol}: {exc}')
            progress.progress((i+1)/len(chosen))
        st.session_state['ml_shortlist']=(tuple(chosen),cost_bps,rows,errors)
    previous=st.session_state.get('ml_shortlist')
    if previous and previous[:2]==(tuple(chosen),cost_bps):
        rows,errors=previous[2:]
        if rows:
            f=pd.DataFrame(rows).sort_values(['Beats baselines','Up score %','Forecast %'],ascending=False)
            st.dataframe(f,hide_index=True,use_container_width=True);st.download_button('Download ML shortlist',f.to_csv(index=False),'ml_shortlist.csv','text/csv')
        if errors:st.warning('Unavailable: '+'; '.join(errors))
    st.stop()

now=datetime.now(TZ)
a,b,c=st.columns(3); a.metric('Capital',f'₹{capital:,}'); b.metric('Daily goal',f'₹{goal:,}'); c.metric('Daily loss limit','₹600')
st.caption('Scan time: '+now.strftime('%d %b %Y %H:%M:%S IST'))
try: data=fetch()
except Exception as e: st.error('Data feed unavailable. Try again later.'); st.stop()
def candles(ticker):
    d=data[ticker].dropna(subset=['Open','High','Low','Close','Volume']).copy()
    if d.index.tz is None: d.index=d.index.tz_localize('UTC')
    d.index=d.index.tz_convert(TZ)
    return d[d.index+pd.Timedelta(minutes=5)<=pd.Timestamp(now)]
try:
    m=candles('^NSEI'); mt=m[m.index.date==now.date()]; market=bool(len(mt) and mt.Close.iloc[-1]>mt.Open.iloc[0] and (now-mt.index[-1]).total_seconds()<1200)
except Exception: market=False
rows=[]; failures=0; stale=0
for s in SYMBOLS:
    try:
        d=candles(s+'.NS'); t=d[d.index.date==now.date()]; p=d[d.index.date<now.date()]
        if len(t)<4 or len(p)<20 or (now-t.index[-1]).total_seconds()>1200: stale+=1; continue
        close=d.Close; price=float(t.Close.iloc[-1]); ema9=close.ewm(span=9,adjust=False).mean().iloc[-1]; ema21=close.ewm(span=21,adjust=False).mean().iloc[-1]
        delta=close.diff(); gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean().iloc[-1]; loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean().iloc[-1]; rsi=100-100/(1+gain/loss) if loss else 100
        vwap=((t.High+t.Low+t.Close)/3*t.Volume).sum()/t.Volume.sum(); same=p[p.index.time==t.index[-1].time()]; base=same.Volume.mean(); rv=t.Volume.iloc[-1]/base if base>0 else np.nan
        opening=t.iloc[:3].High.max(); breakout=price>opening; vol=rv>=2; trend=ema9>ema21; above=price>vwap; momentum=55<=rsi<=70
        score=25*int(vol)+25*int(breakout)+20*int(above)+15*int(trend)+10*int(momentum)+5*int(market)
        entry=round(price,2); stop=round(float(min(t.Low.iloc[-3:])),2); distance=entry-stop
        qty=min(int(capital/entry),int(risk/distance)) if distance>0 else 0
        signal='Bullish watch' if score>=85 and breakout and above and vol and qty>0 and market else 'Wait'
        rows.append({'Stock':s,'Price ₹':entry,'Score':int(score),'Signal':signal,'RSI':round(rsi,1),'VWAP':round(vwap,2),'EMA 9':round(ema9,2),'EMA 21':round(ema21,2),'Relative volume':round(rv,2),'Opening high':round(opening,2),'Illustrative entry':entry,'Stop':stop,'2R target':round(entry+2*distance,2),'Quantity':qty,'Gross risk ₹':round(qty*distance,2),'Gross target ₹':round(qty*2*distance,2),'Candle IST':t.index[-1].strftime('%H:%M')})
    except Exception: failures+=1
st.caption(f'Coverage: {len(rows)}/{len(SYMBOLS)} stocks • stale/insufficient: {stale} • errors: {failures}')
if not rows: st.warning('NO TRADE — no sufficiently recent completed candles.'); st.stop()
f=pd.DataFrame(rows).sort_values(['Score','Relative volume'],ascending=False)
open_now=now.weekday()<5 and (9,35)<= (now.hour,now.minute)<(15,15)
if not open_now or not (f.Signal=='Bullish watch').any(): st.warning('NO TRADE — outside scan window or no qualifying candidates.')
if not open_now: f['Signal']='Market window closed'
st.subheader('Top 10 ranked stocks — technical rules, not ML'); st.dataframe(f.head(10),hide_index=True,use_container_width=True)
with st.expander('All scanned stocks'): st.dataframe(f,hide_index=True,use_container_width=True)
st.download_button('Download scan CSV',f.to_csv(index=False),'scan.csv','text/csv')
st.caption('Scores are rule weights, not probabilities. VWAP is approximated from 5-minute candles. Relative volume compares the same time slot over available prior sessions. Entry/stop/target are hypothetical; costs, slippage and gaps can increase losses. Position sizes are alternatives, not simultaneous allocations. Verify live prices and market status in Groww. Not a financial advisor.')
