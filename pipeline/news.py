"""Public news headlines for the morning note (CNBC, SCMP, Eastmoney 7x24, Fed, HKMA).

Reads only what the public feeds give: headline, short summary, link and time.
It never opens the articles. Each source is best-effort: a failed feed is
logged (counts only, never text) and the note is built without it.
Duplicates are removed here (same link, or nearly the same headline);
the LLM merges stories that the newsletters also cover.
"""
from __future__ import annotations

import html
import logging
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import requests

from .config import HKT

log = logging.getLogger(__name__)
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"}
TIMEOUT = 25
SUMMARY_CHARS = 280
TAG = re.compile(r"<[^>]+>")
WORD = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff]")


@dataclass
class Headline:
    source: str      # short tag shown in the note, e.g. CNBC
    title: str
    summary: str
    link: str
    published_utc: datetime


def clean(text: str | None, limit: int = SUMMARY_CHARS) -> str:
    t = re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", text or ""))).strip()
    return t if len(t) <= limit else t[:limit].rsplit(" ", 1)[0] + " …"


# --- parsers (pure, tested on fixtures) ---

def parse_rss(content: bytes, source: str) -> list[Headline]:
    root = ET.fromstring(content)
    out = []
    for it in root.iter("item"):
        title = clean(it.findtext("title"), 200)
        when = it.findtext("pubDate")
        if not title or not when:
            continue
        try:
            dt = parsedate_to_datetime(when.strip())
        except (TypeError, ValueError):
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        out.append(Headline(source, title, clean(it.findtext("description")), (it.findtext("link") or "").strip(),
                            dt.astimezone(timezone.utc)))
    return out


def parse_eastmoney(data: dict, source: str) -> tuple[list[Headline], str]:
    """One page of the 7x24 list. Returns the items and the cursor for the next (older) page."""
    d = data.get("data") or {}
    out = []
    for it in d.get("fastNewsList") or []:
        title, when = clean(it.get("title"), 200), it.get("showTime") or ""
        try:
            dt = datetime.strptime(when, "%Y-%m-%d %H:%M:%S").replace(tzinfo=HKT)  # Beijing time = HKT
        except ValueError:
            continue
        code = it.get("code") or ""
        link = f"https://finance.eastmoney.com/a/{code}.html" if code else ""
        out.append(Headline(source, title, clean(it.get("summary")), link, dt.astimezone(timezone.utc)))
    return out, str(d.get("sortEnd") or "")


# --- fetchers ---

def fetch_rss(url: str, source: str) -> list[Headline]:
    r = requests.get(url, headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    return parse_rss(r.content, source)


def fetch_eastmoney(url: str, source: str, start: datetime, max_pages: int = 15) -> list[Headline]:
    """Pages back in time (newest first) until items are older than start."""
    out, cursor = [], ""
    for page in range(max_pages):
        if page:
            time.sleep(1)
        r = requests.get(url, params={"client": "web", "biz": "web_724", "fastColumn": "102", "sortEnd": cursor,
                                      "pageSize": "100", "req_trace": str(int(time.time() * 1000))},
                         headers=UA, timeout=TIMEOUT)
        r.raise_for_status()
        items, cursor = parse_eastmoney(r.json(), source)
        out += items
        if not items or not cursor or min(h.published_utc for h in items) < start:
            break
    return out


# --- filter and de-duplicate ---

def keyword_score(h: Headline, keywords: list[str]) -> int:
    text = f"{h.title} {h.summary}".lower()
    return sum(1 for k in keywords if k.lower() in text)


def _tokens(title: str) -> set[str]:
    return set(WORD.findall(title.lower()))


def similar(a: str, b: str, threshold: float = 0.6) -> bool:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    return len(ta & tb) / len(ta | tb) >= threshold


def dedupe(items: list[Headline]) -> list[Headline]:
    """Keep the first of each story (input is newest first): same link or nearly the same headline."""
    kept: list[Headline] = []
    links: set[str] = set()
    for h in items:
        if h.link and h.link in links:
            continue
        if any(similar(h.title, k.title) for k in kept):
            continue
        kept.append(h)
        if h.link:
            links.add(h.link)
    return kept


def select(items: list[Headline], start: datetime, end: datetime, max_items: int, keywords: list[str] | None = None) -> list[Headline]:
    """Window, keyword filter (if keywords), de-duplicate, then keep the best max_items, newest first."""
    inside = [h for h in items if start <= h.published_utc <= end]
    inside.sort(key=lambda h: h.published_utc, reverse=True)
    if keywords:
        inside = [h for h in inside if keyword_score(h, keywords) > 0]
    inside = dedupe(inside)
    if keywords and len(inside) > max_items:
        best = sorted(inside, key=lambda h: (keyword_score(h, keywords), h.published_utc), reverse=True)[:max_items]
        inside = sorted(best, key=lambda h: h.published_utc, reverse=True)
    return inside[:max_items]


def collect(cfg: dict, start: datetime, end: datetime | None = None) -> tuple[list[Headline], dict[str, int]]:
    """All configured sources. Returns headlines (de-duplicated across sources) and counts per source."""
    ncfg = cfg.get("news") or {}
    end = end or datetime.now(timezone.utc)
    if not ncfg.get("enabled", False):
        return [], {}
    all_items: list[Headline] = []
    counts: dict[str, int] = {}
    for src in ncfg.get("sources", []):
        tag = src["tag"]
        try:
            raw: list[Headline] = []
            for url in src.get("urls") or [src["url"]]:
                if src.get("kind") == "eastmoney":
                    raw += fetch_eastmoney(url, tag, start, src.get("max_pages", 15))
                else:
                    raw += fetch_rss(url, tag)
            got = select(raw, start, end, src.get("max_items", 20), src.get("keywords"))
        except Exception as exc:  # best-effort, counts only in logs
            log.warning("news source %s failed: %s", tag, type(exc).__name__)
            counts[tag] = -1
            continue
        counts[tag] = len(got)
        all_items += got
    all_items.sort(key=lambda h: h.published_utc, reverse=True)
    merged = dedupe(all_items)[: ncfg.get("max_total", 80)]
    log.info("news: %s, %d after de-duplication", ", ".join(f"{k}={v}" for k, v in counts.items()), len(merged))
    return merged, counts


def text_block(items: list[Headline]) -> str:
    """Headlines as prompt text. Links are markdown, so the digest turns them into short refs."""
    lines = []
    for h in items:
        when = h.published_utc.astimezone(HKT).strftime("%a %d %b %H:%M")
        title = f"[{h.title}]({h.link})" if h.link else h.title
        lines.append(f"- [{h.source}] {when} HKT | {title}" + (f" — {h.summary}" if h.summary and h.summary != h.title else ""))
    return "\n".join(lines)
