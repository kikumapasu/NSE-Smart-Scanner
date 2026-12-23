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
st.title('NSE Smart Scanner V7.0 — Momentum & trade journal')
st.caption('Free data • Delayed quotes possible • Walk-forward price models and separately labelled technical scanner')
capital=st.sidebar.number_input('Capital (₹)',min_value=1000,value=60000,step=1000)
risk=st.sidebar.number_input('Risk per trade (₹)',min_value=10,value=150)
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
