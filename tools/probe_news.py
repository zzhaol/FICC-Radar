"""Temporary: check which public news feeds answer from a GitHub runner. Prints counts and one title only."""
import json, re, requests, xml.etree.ElementTree as ET
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"}
FEEDS = {
 "cnbc_top": "https://www.cnbc.com/id/100003114/device/rss/rss.html",
 "cnbc_markets": "https://www.cnbc.com/id/15839069/device/rss/rss.html",
 "cnbc_bonds": "https://www.cnbc.com/id/10000664/device/rss/rss.html",
 "cnbc_asia": "https://www.cnbc.com/id/19832390/device/rss/rss.html",
 "cnbc_china": "https://www.cnbc.com/id/27154596/device/rss/rss.html",
 "yahoo_index": "https://finance.yahoo.com/news/rssindex",
 "yahoo_hsi": "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EHSI&region=US&lang=en-US",
 "marketwatch": "https://feeds.content.dowjones.io/public/rss/mw_topstories",
 "scmp_business": "https://www.scmp.com/rss/92/feed",
 "scmp_china_econ": "https://www.scmp.com/rss/318421/feed",
 "rthk_business": "https://rthk.hk/rthk/news/rss/e_expressnews_ebusiness.xml",
 "thestandard_hk": "https://www.thestandard.com.hk/newsfeed/latest/news.xml",
 "chinadaily_biz": "https://www.chinadaily.com.cn/rss/bizchina_rss.xml",
 "nikkei_asia": "https://asia.nikkei.com/rss/feed/nar",
 "investing_news": "https://www.investing.com/rss/news_25.rss",
 "fed_press": "https://www.federalreserve.gov/feeds/press_all.xml",
 "ecb_press": "https://www.ecb.europa.eu/rss/press.html",
 "boj_whatsnew": "https://www.boj.or.jp/en/rss/whatsnew.xml",
 "hkma_press": "https://www.hkma.gov.hk/eng/other-information/rss/rss_press-release.xml",
 "ust_auctions": "https://www.treasurydirect.gov/TA_WS/securities/announced?format=json&pagesize=5",
 "em_724": "https://np-listapi.eastmoney.com/comm/web/getFastNewsList?client=web&biz=web_724&fastColumn=102&sortEnd=&pageSize=20&req_trace=1",
 "em_724_hk": "https://np-listapi.eastmoney.com/comm/web/getFastNewsList?client=web&biz=web_724&fastColumn=105&sortEnd=&pageSize=20&req_trace=1",
}
for k, u in FEEDS.items():
    try:
        r = requests.get(u, headers=UA, timeout=20)
        t = r.text
        if t.lstrip().startswith(("{", "[")):
            j = r.json(); s = json.dumps(j, ensure_ascii=False)
            n = len(re.findall(r'"title"', s)) or len(j) if isinstance(j, list) else len(re.findall(r'"title"', s))
            first = (re.search(r'"title"\s*:\s*"([^"]{0,80})', s) or [None, ""])[1]
        else:
            root = ET.fromstring(r.content)
            items = root.findall(".//item") or root.findall(".//{http://www.w3.org/2005/Atom}entry") or root.findall(".//{http://purl.org/rss/1.0/}item")
            n = len(items)
            first = ""
            if items:
                el = items[0].find("title") or items[0].find("{http://www.w3.org/2005/Atom}title") or items[0].find("{http://purl.org/rss/1.0/}title")
                first = (el.text or "")[:80] if el is not None else ""
        print(f"{k:16} {r.status_code} items={n} | {first}")
    except Exception as e:
        print(f"{k:16} FAIL {type(e).__name__}: {str(e)[:100]}")
