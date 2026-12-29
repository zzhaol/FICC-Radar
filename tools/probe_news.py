"""Temporary: show feed field names and date formats (no article text)."""
import json, requests, xml.etree.ElementTree as ET
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"}
for k, u in {"cnbc": "https://www.cnbc.com/id/15839069/device/rss/rss.html", "cnbc_top": "https://www.cnbc.com/id/100003114/device/rss/rss.html", "fed2": "https://www.federalreserve.gov/feeds/press_monetary.xml", "scmp": "https://www.scmp.com/rss/92/feed",
             "fed": "https://www.federalreserve.gov/feeds/press_all.xml", "hkma": "https://www.hkma.gov.hk/eng/other-information/rss/rss_press-release.xml"}.items():
    r = requests.get(u, headers=UA, timeout=20)
    try:
        root = ET.fromstring(r.content); it = root.findall(".//item")
    except Exception as e:
        print(k, "FAIL", r.status_code, r.headers.get("content-type"), repr(r.content[:60])); continue
    print(k, len(it), [c.tag for c in it[0]], "| pub:", [i.findtext("pubDate") for i in it[:2]], "| desc len:", len(it[0].findtext("description") or ""))
    print("  last pub:", it[-1].findtext("pubDate"))
u = "https://np-listapi.eastmoney.com/comm/web/getFastNewsList"
p = {"client": "web", "biz": "web_724", "fastColumn": "102", "sortEnd": "", "pageSize": "100", "req_trace": "1"}
j = requests.get(u, params=p, headers=UA, timeout=20).json()
print("em top keys", list(j.keys()), "data keys", list((j.get("data") or {}).keys()))
lst = j["data"]["fastNewsList"]; print("n", len(lst), "item keys", list(lst[0].keys()))
print("first time", lst[0].get("showTime"), "last time", lst[-1].get("showTime"), "sortEnd", j["data"].get("sortEnd"))
p["sortEnd"] = j["data"].get("sortEnd") or ""
j2 = requests.get(u, params=p, headers=UA, timeout=20).json(); l2 = j2["data"]["fastNewsList"]
print("page2 n", len(l2), "first", l2[0].get("showTime") if l2 else None, "last", l2[-1].get("showTime") if l2 else None)
print("summary len", len(lst[0].get("summary") or ""), "title len", len(lst[0].get("title") or ""))
