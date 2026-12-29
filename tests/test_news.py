from datetime import datetime, timedelta, timezone

from pipeline import digest, news
from pipeline.clean import Newsletter

RSS = b"""<?xml version="1.0"?><rss><channel>
<item><title>Treasury yields rise after jobs data</title><link>https://x.com/a</link>
<description>&lt;p&gt;Yields rose &amp;amp; the dollar firmed.&lt;/p&gt;</description><pubDate>Tue, 29 Dec 2026 09:05:36 GMT</pubDate></item>
<item><title>Old story</title><link>https://x.com/b</link><pubDate>Mon, 23 Nov 2026 12:00:20 GMT</pubDate></item>
<item><title>No date</title><link>https://x.com/c</link></item>
</channel></rss>"""
EM = {"data": {"sortEnd": "123", "fastNewsList": [
    {"code": "202612290001", "title": "央行开展逆回购操作", "summary": "人民银行今日开展1000亿元7天逆回购。", "showTime": "2026-12-29 09:20:00"},
    {"code": "202612290002", "title": "某公司发布新手机", "summary": "新品发布。", "showTime": "2026-12-29 09:10:00"}]}}
T = datetime(2026, 12, 29, 10, tzinfo=timezone.utc)


def h(title, minutes=0, src="CNBC", link=""):
    return news.Headline(src, title, "", link, T - timedelta(minutes=minutes))


def test_parse_rss_cleans_html_and_skips_undated():
    items = news.parse_rss(RSS, "CNBC")
    assert [i.title for i in items] == ["Treasury yields rise after jobs data", "Old story"]
    assert items[0].summary == "Yields rose & the dollar firmed." and items[0].published_utc == datetime(2026, 12, 29, 9, 5, 36, tzinfo=timezone.utc)


def test_parse_eastmoney_beijing_time_and_cursor():
    items, cursor = news.parse_eastmoney(EM, "Eastmoney")
    assert cursor == "123" and len(items) == 2
    assert items[0].published_utc == datetime(2026, 12, 29, 1, 20, tzinfo=timezone.utc)
    assert items[0].link == "https://finance.eastmoney.com/a/202612290001.html"


def test_keyword_filter_keeps_market_items_only():
    items, _ = news.parse_eastmoney(EM, "Eastmoney")
    got = news.select(items, T - timedelta(days=1), T, 30, ["逆回购", "央行"])
    assert [g.title for g in got] == ["央行开展逆回购操作"]


def test_dedupe_same_link_and_near_same_title():
    items = [h("Fed holds rates steady, signals two cuts in 2027", 0, link="https://a/1"),
             h("Fed holds rates steady and signals two cuts in 2027", 5, "SCMP", link="https://b/2"),
             h("Different story on oil", 6, link="https://a/1"),
             h("HKMA keeps base rate unchanged", 7, "HKMA")]
    got = news.dedupe(items)
    assert [g.title for g in got] == ["Fed holds rates steady, signals two cuts in 2027", "HKMA keeps base rate unchanged"]


def test_select_window_and_cap_newest_first():
    words = ["oil", "gold", "yen", "bunds", "copper", "bitcoin"]
    items = [h(f"{w} moves", i * 60) for i, w in enumerate(words)] + [h("too old", 3000)]
    got = news.select(items, T - timedelta(hours=24), T, 3)
    assert [g.title for g in got] == ["oil moves", "gold moves", "yen moves"]


def test_collect_survives_failing_source(monkeypatch):
    def boom(url, tag):
        raise ConnectionError("down")
    monkeypatch.setattr(news, "fetch_rss", lambda url, tag: [h("Fed statement", 1, tag, "https://f/1")] if "fed" in url else boom(url, tag))
    cfg = {"news": {"enabled": True, "sources": [{"tag": "CNBC", "url": "https://cnbc/x"}, {"tag": "Fed", "url": "https://fed/x"}]}}
    items, counts = news.collect(cfg, T - timedelta(days=1), T)
    assert counts == {"CNBC": -1, "Fed": 1} and [i.title for i in items] == ["Fed statement"]


def test_headlines_go_into_prompt_with_short_link_refs():
    block = news.text_block([h("Yields rise", 0, "CNBC", "https://www.cnbc.com/very/long/link")])
    letter = Newsletter("id", "a@news.bloomberg.com", "s", T, "Body [read](https://bbg/x)")
    msg, refs = digest.build_user_message(T, "MKT", [letter], {"llm": {"max_input_tokens": 5000}, "focus": {}}, None, block)
    assert "NEWS HEADLINES" in msg and "[CNBC] Tue 29 Dec 18:00 HKT | [Yields rise](L2)" in msg
    assert msg.index("NEWS HEADLINES") < msg.index("NEWSLETTERS (1)")
    assert refs == {"L1": "https://bbg/x", "L2": "https://www.cnbc.com/very/long/link"}
