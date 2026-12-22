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
        score=25*vol+25*breakout+20*above+15*trend+10*momentum+5*market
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
