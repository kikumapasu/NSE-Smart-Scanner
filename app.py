import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime
from zoneinfo import ZoneInfo
from streamlit_autorefresh import st_autorefresh
st.set_page_config(page_title='NSE Smart Scanner',layout='wide')
st.title('NSE Smart Scanner')
st.caption('Free Yahoo Finance data • May be delayed or unavailable • Research only, not a validated trading strategy')
capital=st.sidebar.number_input('Capital (₹)',min_value=1000,value=60000,step=1000)
risk=st.sidebar.number_input('Risk per trade (₹)',min_value=10,value=150)
goal=st.sidebar.number_input('Daily aspirational goal (₹)',min_value=0,value=2000)
auto=st.sidebar.checkbox('Refresh every 60 seconds',True)
if auto: st_autorefresh(interval=60000,key='refresh')
if st.sidebar.button('Refresh now'): st.cache_data.clear()

@st.cache_data(ttl=60, show_spinner=False)
def metal_data():
    return yf.download(['GC=F','SI=F','INR=X'],period='6mo',interval='1d',group_by='ticker',auto_adjust=False,progress=False,threads=True,timeout=15)

def metals_panel():
    st.subheader('Gold & Silver — market outlook')
    st.caption('Global USD futures converted using latest available USD/INR. Indicative INR equivalents only; excludes duties, GST, local premiums and MCX basis. Daily bars may be delayed or provisional.')
    try:
        raw=metal_data()
        fx=raw['INR=X']['Close'].dropna()
        if fx.empty or float(fx.iloc[-1])<=0: raise ValueError('FX unavailable')
        rate=float(fx.iloc[-1]); st.caption(f'USD/INR: {rate:.2f} | FX bar date: {fx.index[-1]:%d %b %Y}')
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
                a,b=st.columns(2); a.metric(f'Indicative ₹/{unit}',f'₹{latest*factor:,.0f}',f'{(latest/prev-1)*100:+.2f}% USD futures'); b.metric('USD / troy oz',f'${latest:,.2f}')
                st.caption(f'Latest futures bar: {d.index[-1]:%d %b %Y} • May be provisional. Indicators exclude latest bar.')
                st.write(f'**Trend:** {bias} | RSI: {rsi:.1f}')
                st.write(f'**Next-session volatility scenario:** ₹{max(0,latest-atr)*factor:,.0f} – ₹{(latest+atr)*factor:,.0f} per {unit}')
                st.caption('Scenario = latest price ± prior 14-session average true range, holding FX fixed. Not a calibrated prediction or confidence interval.')
                st.write(f'20-session support: ₹{support*factor:,.0f} | resistance: ₹{resistance*factor:,.0f}')
                st.line_chart((c.tail(60)*factor).rename(f'Indicative INR/{unit} at latest FX'))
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
            st.line_chart(c.tail(60))
        except Exception: st.warning('NO TRADE — insufficient or unavailable data')
    st.caption('Unvalidated rule-based signals. Free data may be delayed. Range is close ± ATR, not a probability forecast.')

section=st.sidebar.radio('Dashboard section',['NSE stocks','Gold & Silver','Gold & Silver ETF signals'])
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
        signal='Bullish watch' if score>=85 and breakout and above and vol and qty>0 and 100<=price<=1500 and market else 'Wait'
        rows.append({'Stock':s,'Price ₹':entry,'Score':int(score),'Signal':signal,'RSI':round(rsi,1),'VWAP':round(vwap,2),'EMA 9':round(ema9,2),'EMA 21':round(ema21,2),'Relative volume':round(rv,2),'Opening high':round(opening,2),'Illustrative entry':entry,'Stop':stop,'2R target':round(entry+2*distance,2),'Quantity':qty,'Gross risk ₹':round(qty*distance,2),'Gross target ₹':round(qty*2*distance,2),'Candle IST':t.index[-1].strftime('%H:%M')})
    except Exception: failures+=1
st.caption(f'Coverage: {len(rows)}/{len(SYMBOLS)} stocks • stale/insufficient: {stale} • errors: {failures}')
if not rows: st.warning('NO TRADE — no sufficiently recent completed candles.'); st.stop()
f=pd.DataFrame(rows).sort_values(['Score','Relative volume'],ascending=False)
open_now=now.weekday()<5 and (9,35)<= (now.hour,now.minute)<(15,15)
if not open_now or not (f.Signal=='Bullish watch').any(): st.warning('NO TRADE — outside scan window or no qualifying candidates.')
if not open_now: f['Signal']='Market window closed'
st.subheader('Top 10 ranked stocks'); st.dataframe(f.head(10),hide_index=True,use_container_width=True)
with st.expander('All scanned stocks'): st.dataframe(f,hide_index=True,use_container_width=True)
st.download_button('Download scan CSV',f.to_csv(index=False),'scan.csv','text/csv')
st.caption('Scores are rule weights, not probabilities. VWAP is approximated from 5-minute candles. Relative volume compares the same time slot over available prior sessions. Entry/stop/target are hypothetical; costs, slippage and gaps can increase losses. Position sizes are alternatives, not simultaneous allocations. Verify live prices and market status in Groww. Not a financial advisor.')