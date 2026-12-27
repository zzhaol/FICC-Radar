import yfinance as yf, requests, json
print("yfinance", yf.__version__)
for s in ["CNH=X","HSTECH.HK","000300.SS","CNY=X","^HSI"]:
    for per in ["2y","1y","6mo"]:
        try:
            h = yf.Ticker(s).history(period=per, interval="1d", auto_adjust=False)
            print(s, per, len(h), h.index[:1].tolist(), h.index[-1:].tolist())
        except Exception as e:
            print(s, per, "ERR", e)
    try:
        r = requests.get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}", params={"range":"1y","interval":"1d"}, headers={"User-Agent":"Mozilla/5.0"}, timeout=20)
        res = r.json()["chart"]["result"][0]
        print(s, "raw chart", r.status_code, len(res.get("timestamp") or []), res["meta"].get("dataGranularity"), res["meta"].get("range"))
    except Exception as e:
        print(s, "raw ERR", e)
