#!/usr/bin/env python3
"""
Automated Post-BSc Grad School & Fellowship Scouring Engine
Fetches RSS feeds and official notice boards, filters for Post-BSc STEM/Engineering
opportunities, extracts deadlines & requirements, updates data/opportunities.json,
and optionally dispatches Telegram / Discord alerts.
"""

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import urljoin

import feedparser
import requests
import yaml
from bs4 import BeautifulSoup

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.yaml")
DATA_PATH = os.path.join(BASE_DIR, "data", "opportunities.json")
META_PATH = os.path.join(BASE_DIR, "data", "last_run.json")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

DATE_PATTERNS = [
    r"\b(202[6-9]-\d{2}-\d{2})\b",
    r"\b(\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+202[6-9])\b",
    r"\b((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+202[6-9])\b",
]


def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_existing():
    if not os.path.exists(DATA_PATH):
        return []
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def make_id(url: str, title: str) -> str:
    raw = (url or title).strip().lower().encode("utf-8")
    return "auto-" + hashlib.sha256(raw).hexdigest()[:12]


def extract_deadline(text: str) -> str:
    if not text:
        return "Check Portal"
    for pattern in DATE_PATTERNS:
        m = re.search(pattern, text, flags=re.IGNORECASE)
        if m:
            raw_date = m.group(1).replace(",", "")
            for fmt in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y", "%b %d %Y", "%B %d %Y"):
                try:
                    dt = datetime.strptime(raw_date, fmt)
                    return dt.strftime("%Y-%m-%d")
                except ValueError:
                    continue
    return "Check Portal"


def detect_requirements(text: str) -> dict:
    low = (text or "").lower()
    moi = any(k in low for k in ["medium of instruction", "moi", "without ielts"])
    gre = "Required" if "gre required" in low else ("Optional" if "gre" in low else "Not Specified")
    english = "IELTS / TOEFL" if any(k in low for k in ["ielts", "toefl"]) else "Check Portal"
    return {
        "min_cgpa": None,
        "english": english,
        "gre": gre,
        "moi_accepted": moi,
    }


def detect_funding(text: str) -> str:
    low = (text or "").lower()
    if any(k in low for k in ["fully funded", "full scholarship", "stipend", "tuition waiver", "fellowship"]):
        return "Fully Funded / Stipend"
    if "partial" in low:
        return "Partial Funding"
    return "Check Portal"


def score_item(title: str, summary: str, include_kws: list, exclude_kws: list):
    blob = f"{title} {summary}".lower()
    for ex in exclude_kws:
        if ex.lower() in blob:
            return -1, []
    matched = []
    score = 0
    for kw in include_kws:
        if kw.lower() in blob:
            matched.append(kw.lower())
            # Title matches carry extra weight
            score += 2 if kw.lower() in title.lower() else 1
    return score, matched[:6]


def fetch_rss_source(source: dict, max_items: int):
    items = []
    resp = requests.get(source["url"], headers=HEADERS, timeout=20)
    resp.raise_for_status()
    feed = feedparser.parse(resp.content)
    for entry in feed.entries[:max_items]:
        title = (entry.get("title") or "").strip()
        link = (entry.get("link") or "").strip()
        summary = BeautifulSoup(entry.get("summary", ""), "html.parser").get_text(" ", strip=True)
        if title and link:
            items.append({"title": title, "url": link, "summary": summary[:400]})
    return items


def fetch_html_source(source: dict, max_items: int):
    items = []
    resp = requests.get(source["url"], headers=HEADERS, timeout=20)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    selector = source.get("link_selector", "a[href]")
    seen_links = set()
    for a in soup.select(selector):
        title = a.get_text(" ", strip=True)
        href = a.get("href", "").strip()
        if not title or len(title) < 12 or not href:
            continue
        full_url = urljoin(source["url"], href)
        if full_url in seen_links:
            continue
        seen_links.add(full_url)
        items.append({"title": title[:200], "url": full_url, "summary": title})
        if len(items) >= max_items:
            break
    return items


def send_alerts(new_items: list):
    if not new_items:
        return
    lines = [f"🎓 {len(new_items)} New Grad/Fellowship Match(es) Found:"]
    for item in new_items[:8]:
        lines.append(f"• {item['title']} ({item['track']}) — Deadline: {item['deadline']}\n  {item['url']}")
    if len(new_items) > 8:
        lines.append(f"...and {len(new_items) - 8} more in your dashboard.")
    message = "\n".join(lines)

    # Telegram
    tg_token = os.getenv("TELEGRAM_BOT_TOKEN")
    tg_chat = os.getenv("TELEGRAM_CHAT_ID")
    if tg_token and tg_chat:
        try:
            requests.post(
                f"https://api.telegram.org/bot{tg_token}/sendMessage",
                json={"chat_id": tg_chat, "text": message, "disable_web_page_preview": True},
                timeout=15,
            )
            print("Telegram alert sent.")
        except Exception as e:
            print(f"Telegram alert failed: {e}")

    # Discord
    discord_url = os.getenv("DISCORD_WEBHOOK_URL")
    if discord_url:
        try:
            requests.post(discord_url, json={"content": message[:1950]}, timeout=15)
            print("Discord alert sent.")
        except Exception as e:
            print(f"Discord alert failed: {e}")


def main():
    cfg = load_config()
    include_kws = cfg["profile_keywords"]["include"]
    exclude_kws = cfg["profile_keywords"]["exclude"]
    min_score = cfg.get("scoring", {}).get("min_score_to_save", 2)
    max_items = cfg.get("scoring", {}).get("max_items_per_source", 25)

    existing = load_existing()
    existing_ids = {item["id"] for item in existing}
    existing_urls = {item.get("url", "").strip().lower() for item in existing}

    newly_found = []
    source_stats = []
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    for src in cfg.get("sources", []):
        name = src["name"]
        print(f"Scouring: {name} ...")
        try:
            if src["type"] == "rss":
                raw_items = fetch_rss_source(src, max_items)
            else:
                raw_items = fetch_html_source(src, max_items)

            kept = 0
            for raw in raw_items:
                score, matched_tags = score_item(raw["title"], raw["summary"], include_kws, exclude_kws)
                if score < min_score:
                    continue
                item_id = make_id(raw["url"], raw["title"])
                if item_id in existing_ids or raw["url"].strip().lower() in existing_urls:
                    continue

                entry = {
                    "id": item_id,
                    "title": raw["title"],
                    "institution": name.split("(")[0].strip(),
                    "country": src.get("track", "Global"),
                    "track": src.get("track", "Global"),
                    "degree_type": src.get("default_degree", "MSc / PhD"),
                    "funding": detect_funding(raw["title"] + " " + raw["summary"]),
                    "deadline": extract_deadline(raw["title"] + " " + raw["summary"]),
                    "url": raw["url"],
                    "tags": matched_tags or ["stem", "fellowship"],
                    "requirements": detect_requirements(raw["title"] + " " + raw["summary"]),
                    "checklist_template": src.get("checklist_template", "eu_ms_phd"),
                    "source": name,
                    "discovered_at": today_str,
                    "summary": raw["summary"],
                }
                existing.insert(0, entry)
                existing_ids.add(item_id)
                existing_urls.add(raw["url"].strip().lower())
                newly_found.append(entry)
                kept += 1

            source_stats.append({"source": name, "status": "ok", "scanned": len(raw_items), "new": kept})
        except Exception as exc:
            print(f"  [WARN] Failed to scour {name}: {exc}")
            source_stats.append({"source": name, "status": "error", "error": str(exc), "new": 0})

    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)

    meta = {
        "last_run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "total_opportunities": len(existing),
        "new_found_last_run": len(newly_found),
        "sources": source_stats,
    }
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    print(f"Done. Total saved: {len(existing)} | New this run: {len(newly_found)}")
    send_alerts(newly_found)


if __name__ == "__main__":
    main()
