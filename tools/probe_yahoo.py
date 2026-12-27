import yfinance as yf, requests
UA={"User-Agent":"Mozilla/5.0"}
for s in ["USDCNH=X","CNHUSD=X","CNH=F","^HSTECH","3033.HK","3067.HK","^CSI300","000300.SZ","510300.SS","ASHR"]:
    try:
        h = yf.Ticker(s).history(period="1y", interval="1d", auto_adjust=False)
        print("Y", s, len(h), h["Close"].iloc[-1] if len(h) else None)
    except Exception as e:
        print("Y", s, "ERR", e)
# Eastmoney kline: 1.000300 = CSI300 (SH), 124.HSTECH = HS Tech, 133.USDCNH = offshore CNH
for secid in ["1.000300","124.HSTECH","133.USDCNH"]:
    try:
        r = requests.get("https://push2his.eastmoney.com/api/qt/stock/kline/get", params={"secid":secid,"klt":101,"fqt":0,"lmt":400,"end":"20500101","fields1":"f1,f2,f3","fields2":"f51,f53"}, headers=UA, timeout=20)
        d = (r.json().get("data") or {})
        k = d.get("klines") or []
        print("EM", secid, r.status_code, d.get("name"), len(k), k[:1], k[-1:])
    except Exception as e:
        print("EM", secid, "ERR", type(e).__name__, str(e)[:120])
