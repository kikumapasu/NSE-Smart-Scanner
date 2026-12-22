# NSE Smart Scanner
Free research dashboard. No Groww credentials or order execution.
## Permanent link
1. Create a GitHub repository and upload app.py and requirements.txt.
2. Sign in at https://share.streamlit.io/ with GitHub.
3. Create an app from the repository, select app.py, choose an available app URL, and deploy.
4. Bookmark the generated URL. Free hosting can sleep or impose limits.
## Local use
Install Python 3.11+, then run `pip install -r requirements.txt` and `streamlit run app.py`.
## Limitations
Yahoo Finance is unofficial and may be delayed, unavailable, or subject to usage restrictions. Check applicable data terms before public deployment. No guaranteed live feed. The app scans 50 selected stocks, not all NSE listings. It uses completed 5-minute candles and refreshes every 60 seconds while open. The ranking is unvalidated. No holiday calendar integration; missing current-day candles trigger no-trade. No trade execution or tracking of actual daily losses. Verify all signals independently. Syntax checked only; live integration has not been tested in this environment.
