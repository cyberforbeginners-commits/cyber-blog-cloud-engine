#!/usr/bin/env python3
"""
CyberSecurityForBeginners — 100% Cloud Autonomous Blog Engine (0 DH)
Runs on GitHub Actions (Public Repo cron) + Gemini Flash Free API -> Make.com.
Make.com publishes to Blogger first, captures the live URL, and distributes to
Facebook Page, Instagram Business, LinkedIn, and Pinterest in one scenario.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

import requests

from poster_builder import build_pinterest_pin, build_square_poster

ROOT = Path(__file__).resolve().parent
ASSETS_DIR = ROOT / "assets" / "backgrounds"
STATE_DIR = ROOT / "state"
LEDGER_PATH = STATE_DIR / "ledger.json"
OUT_DIR = ROOT / "out"

BLOG_ID = "2556729992010548437"
BLOG_FEED_URL = "https://www.cybersecuritytips.site/feeds/posts/default?alt=json&max-results=100"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CyberSecurityForBeginnersBot/2.0"

REMOTE_3D_BACKGROUNDS = [
    ("featured_321_backup_3d.jpg", "https://iili.io/ounm02n.jpg"),
    ("featured_walletlink_chrome_3d.jpg", "https://iili.io/ouo9Tmb.jpg"),
    ("featured_chrome_zero_day_3d.jpg", "https://iili.io/o2VIkOb.jpg"),
    ("featured_cleverbridge_breach_3d.jpg", "https://blogger.googleusercontent.com/img/b/R29vZ2xl/AVvXsEgwxMY52-C9f_GXi-qfBXkk4kiZZRK7dcPlZR9bkrfBCPoChCigD1TYuxhw-ha_yKeVeWBp29N5Mc0KwFQ0RuhRiru0aOLejV02U52_HkCfqz0SaC2cGf8dDvPeyMh-pWisD7EVAfkufcYDPphxTxBab6hGv9JEC7tZC_AZYs-c7g5D6Nu5qGo9JFauuZU/s1376/featured_cleverbridge_breach_3d.jpg"),
    ("featured_encrypted_dns_3d.jpg", "https://blogger.googleusercontent.com/img/b/R29vZ2xl/AVvXsEhFEDCaPK6Iwpbs05-PRXL58-apZwxssryX6Nxj7xce90Nz5brjtxQH1JkfW4x7LjjfBtCBKQhlb8KcrDZ0T-zZSaetkYpi6DZT3STNBlj34hZ4bjefJvNWVV9FuRnWXCSWXsElkhYLDeZqMjIw4717IoGUWL8H82Q2abMchN5fZUAYnp_UL9zoQ_v9qTw/s1376/featured_encrypted_dns_3d.jpg"),
    ("featured_supply_chain_skimmer_3d.jpg", "https://blogger.googleusercontent.com/img/b/R29vZ2xl/AVvXsEjpITs06_8EZynTQv91Rll6hQI-bnlw09fIJINhrV9qRO6Gw37F4WDx7GwCv_4v3bpOqU5bvVNcFRXPs2hraUZV1P0KXJ-tPn1en1zpAa_7pk7gY-ByoXP_gxTIZYrtZ47ibsdA3KuYkkO4xJgRUZzXJtfrJb5QZjYSzNmlyLEDphj8p9O4qpYxaWaSATo/s1376/featured_supply_chain_skimmer_3d.jpg"),
    ("featured_voice_scam_3d.jpg", "https://i.postimg.cc/8cQ6t17z/featured-voice-scam.jpg"),
]


def load_ledger() -> List[Dict[str, Any]]:
    if not LEDGER_PATH.exists():
        return []
    raw = LEDGER_PATH.read_text(encoding="utf-8").strip()
    if not raw:
        return []
    data = json.loads(raw)
    return data if isinstance(data, list) else []


def save_ledger(items: List[Dict[str, Any]]) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def sanitize_html(html: str) -> str:
    # Remove any accidental <h1> tags
    html = re.sub(r"<h1\b[^>]*>", "<h2>", html, flags=re.I)
    html = re.sub(r"</h1>", "</h2>", html, flags=re.I)
    return html


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:64].strip("-") or "cyber-post"


def fetch_existing_posts() -> List[Dict[str, str]]:
    posts: List[Dict[str, str]] = []
    try:
        r = requests.get(BLOG_FEED_URL, headers={"User-Agent": USER_AGENT}, timeout=20)
        r.raise_for_status()
        entries = r.json().get("feed", {}).get("entry", [])
        for e in entries:
            title = e.get("title", {}).get("$t", "")
            link = ""
            for l in e.get("link", []):
                if l.get("rel") == "alternate":
                    link = l.get("href", "")
                    break
            labels = ", ".join(c.get("term", "") for c in e.get("category", []))
            if title and link:
                posts.append({"title": title, "url": link, "labels": labels})
    except Exception as exc:
        print(f"[WARN] Could not fetch Blogger feed: {exc}", file=sys.stderr)
    return posts


def fetch_rss_titles(url: str, limit: int = 12) -> List[str]:
    titles: List[str] = []
    try:
        r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=20)
        r.raise_for_status()
        root = ET.fromstring(r.text)
        for item in root.findall(".//item")[:limit]:
            t = item.findtext("title")
            pub = item.findtext("pubDate") or ""
            if t:
                titles.append(f"{t.strip()} ({pub.strip()})")
    except Exception as exc:
        print(f"[WARN] RSS fetch failed for {url}: {exc}", file=sys.stderr)
    return titles


def fetch_reddit_scams(limit: int = 12) -> List[str]:
    titles: List[str] = []
    try:
        r = requests.get(
            f"https://www.reddit.com/r/Scams/hot.json?limit={limit}",
            headers={"User-Agent": USER_AGENT},
            timeout=20,
        )
        r.raise_for_status()
        for child in r.json().get("data", {}).get("children", []):
            d = child.get("data", {})
            if not d.get("stickied") and d.get("title"):
                titles.append(f"[Score {d.get('ups', 0)}] {d['title'].strip()}")
    except Exception as exc:
        print(f"[WARN] Reddit r/Scams fetch failed: {exc}", file=sys.stderr)
    return titles


def pick_background(label: str, ledger: List[Dict[str, Any]]) -> Path:
    all_imgs = sorted(ASSETS_DIR.glob("*.jpg"))
    recent = {item.get("background_file", "") for item in ledger[-6:]}
    pref_keywords = {
        "news": ("walletlink", "chrome", "cleverbridge", "doordash", "supply", "whatsapp_ios", "voice"),
        "roadmap": ("backup", "passkeys", "password", "vpn"),
        "tools": ("dns", "authenticator", "vpn", "backup"),
        "q&a": ("phishing", "whatsapp_hacked", "backup", "voice"),
    }.get(label.lower(), ())

    if all_imgs:
        candidates = [p for p in all_imgs if p.name not in recent] or all_imgs
        for p in candidates:
            if any(k in p.name.lower() for k in pref_keywords):
                return p
        return candidates[0]

    # Fallback: download a rotating 3D image from permanent CDN pack
    cache_dir = OUT_DIR / "bg_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    remote_candidates = [x for x in REMOTE_3D_BACKGROUNDS if x[0] not in recent] or REMOTE_3D_BACKGROUNDS
    chosen_name, chosen_url = remote_candidates[0]
    for name, url in remote_candidates:
        if any(k in name.lower() for k in pref_keywords):
            chosen_name, chosen_url = name, url
            break
    local_path = cache_dir / chosen_name
    if not local_path.exists():
        r = requests.get(chosen_url, headers={"User-Agent": USER_AGENT}, timeout=30)
        r.raise_for_status()
        local_path.write_bytes(r.content)
    return local_path


def upload_to_freeimage(image_path: Path, api_key: str) -> str:
    url = f"https://freeimage.host/api/1/upload?key={api_key}&format=txt"
    with image_path.open("rb") as fh:
        r = requests.post(
            url,
            headers={"User-Agent": USER_AGENT},
            files={"source": (image_path.name, fh, "image/jpeg")},
            timeout=45,
        )
    r.raise_for_status()
    cdn_url = r.text.strip()
    if not cdn_url.startswith("http"):
        raise RuntimeError(f"Unexpected freeimage.host response: {cdn_url[:200]}")
    return cdn_url


def call_gemini_json(api_key: str, model: str, prompt: str) -> Dict[str, Any]:
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json",
        },
    }
    r = requests.post(endpoint, json=payload, timeout=120)
    r.raise_for_status()
    data = r.json()
    text = data["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)


def build_news_prompt(existing_posts: List[Dict[str, str]], headlines: List[str], today_str: str) -> str:
    existing_text = "\n".join(f"- [{p['labels']}] {p['title']} -> {p['url']}" for p in existing_posts[:40])
    feeds_text = "\n".join(f"- {h}" for h in headlines[:30])
    return f"""You are the Autonomous Blog Engine for CyberSecurityForBeginners (https://www.cybersecuritytips.site/).
Today is {today_str} (US Eastern).

EXISTING PUBLISHED POSTS (NEVER duplicate these topics; use 2-3 of these exact URLs for natural internal links):
{existing_text}

TODAY'S SECURITY & SCAM FEEDS:
{feeds_text}

TASK:
1. Evaluate today's feeds strictly for EVERYDAY CONSUMERS (Gmail, iPhone, Android, WhatsApp, Windows, Chrome/Edge, Online Banking, Passwords, AI Scams). Ignore enterprise-only server/Kubernetes/firewall CVEs.
2. Pick the SINGLE freshest, highest-impact consumer story NOT already on our blog, and score its Consumer Virality from 1 to 10.
3. If consumer_virality_score < 8, return ONLY: {{"publish": false, "consumer_virality_score": <int>, "reason": "<short reason>"}}.
4. If consumer_virality_score >= 8, generate a complete, high-craft 850-1,100 word TEMPLATE 1 (News) article in clean HTML + tailored social copy.

STRICT RULES:
- NO <h1> tags anywhere in html_content.
- Always describe deceptive security popups as "fake security prompt" or "fake browser check".
- Start html_content with the featured image block using exact placeholder src="PLACEHOLDER_FEATURED_IMAGE_URL" and href="PLACEHOLDER_FEATURED_IMAGE_URL".
- Immediately follow with <h2>Article Summary</h2> (2-3 sentences), <h2>Table of Contents</h2> (anchor links), a red-accent 🚨 THREAT BRIEFING box, <h2 id="what-is-happening">, styled scam example quote box, <h2 id="red-flags"> with a 2-column HTML comparison table, <h2 id="protect-yourself"> with 3 click-by-click steps + blue Bridge Box linking to 2-3 existing posts, and <h2 id="faq"> with 3 Q&As.
- For social captions:
  - facebook_caption_template: punchy alert + literal placeholder {{{{BLOG_URL}}}} (Make.com replaces it with live URL) + share prompt + hashtags (NEVER say "Link in bio").
  - instagram_caption: punchy alert + "Save this post & check the full guide on CyberSecurityTips.site (Link in bio!)" + hashtags.
  - linkedin_post_template: professional hook + 3 numbered takeaways + literal placeholder {{{{BLOG_URL}}}} + hashtags (AVOID parentheses (), brackets [], braces {{}} inside text except {{{{BLOG_URL}}}}).
  - pinterest_title (<= 100 chars), pinterest_description (<= 500 chars), pinterest_board ("Scam Alerts & Online Safety").
  - x_thread: 3 numbered tweets (1/, 2/, 3/) with {{{{BLOG_URL}}}} ONLY in Tweet 3.
  - reddit_title & reddit_body: helpful value-first PSA ending with {{{{BLOG_URL}}}}.

Return valid JSON with exact keys:
{{
  "publish": true,
  "consumer_virality_score": 9,
  "title": "Urgent Consumer Warning: ...",
  "label": "News",
  "search_description": "140-150 char SEO description",
  "html_content": "<div class=\"separator\">...</div>...",
  "poster_badge": "URGENT SCAM ALERT • DEC 2026",
  "poster_headline": "SHORT 3-5 WORD HEADLINE",
  "poster_subline": "Short 8-12 word subtitle",
  "key_points": ["Point 1", "Point 2", "Point 3"],
  "facebook_caption_template": "...",
  "instagram_caption": "...",
  "linkedin_post_template": "...",
  "pinterest_title": "...",
  "pinterest_description": "...",
  "pinterest_board": "Scam Alerts & Online Safety",
  "pinterest_keywords": "comma, separated, keywords",
  "x_thread": "...",
  "reddit_title": "...",
  "reddit_body": "..."
}}"""


def build_pillar_prompt(label: str, existing_posts: List[Dict[str, str]], today_str: str) -> str:
    existing_text = "\n".join(f"- [{p['labels']}] {p['title']} -> {p['url']}" for p in existing_posts[:50])
    if label == "Q&A":
        template_instructions = """Use TEMPLATE 2 (Q&A Scam Recovery + Interactive JS Risk Checker — 1,400 to 1,700 words):
- Title formula: [What to Do If / How to Tell If] [Specific Consumer Problem]? ([N] Warning Signs & Emergency Fix)
- Start with featured image block using src="PLACEHOLDER_FEATURED_IMAGE_URL" and href="PLACEHOLDER_FEATURED_IMAGE_URL".
- Include <h2>Article Summary</h2>, <h2>Table of Contents</h2>, ⚡ FIRST 60 SECONDS EMERGENCY CHECKLIST box, <h2 id="warning-signs"> with 3-column HTML table (Suspicious Sign / Harmless Cause / Real Hack Indicator), <h2 id="interactive-checker"> with a self-contained dark royal blue (#131c31 / #2563eb) HTML+JS 4-checkbox Risk Checker widget, <h2 id="step-by-step-recovery"> with exact iPhone/Android/PC click paths, <h2 id="lock-down"> with 2-3 internal links, and <h2 id="faq"> with 4 Q&As."""
        board = "What to Do If Hacked"
        badge = "EMERGENCY Q&A • 2026 GUIDE"
    else:
        template_instructions = f"""Use TEMPLATE 3 ({label} Explain Like I'm 12 + Setup Guide — 1,500 to 1,800 words):
- Title formula: [Concept/Tool Name] Explained Simply: How to Protect Your [Device/Data] in 5 Minutes (2026 Guide)
- Start with featured image block using src="PLACEHOLDER_FEATURED_IMAGE_URL" and href="PLACEHOLDER_FEATURED_IMAGE_URL".
- Include <h2>Article Summary</h2>, <h2>Table of Contents</h2>, 💡 EXPLAIN LIKE I'M 12 analogy box, <h2 id="why-it-matters">, <h2 id="comparison-table"> with 4-column HTML table (Option / Best For / Ease of Use / Cost), <h2 id="interactive-selector"> with a working dark royal blue (#131c31 / #2563eb) HTML+JS 3-button Quick Quiz picker, <h2 id="setup-guide"> with exact iPhone/Android/PC click paths, <h2 id="common-mistakes"> with 3 mistakes + 2-3 internal links, and <h2 id="faq"> with 4 Q&As."""
        board = "Privacy & Security Tools" if label == "Tools" else "Cybersecurity Tips for Beginners"
        badge = f"{label.upper()} PILLAR • 2026 GUIDE"

    return f"""You are the Autonomous Blog Engine for CyberSecurityForBeginners (https://www.cybersecuritytips.site/).
Today is {today_str} (US Eastern).

EXISTING PUBLISHED POSTS (NEVER duplicate any of these topics; pick a fresh, high-value everyday consumer topic and link naturally to 2-3 of these exact URLs):
{existing_text}

TASK:
Generate 1 complete, beginner-friendly [{label}] pillar article.
{template_instructions}

STRICT RULES:
- NO <h1> tags anywhere in html_content.
- Always describe deceptive security popups as "fake security prompt" or "fake browser check".
- Social captions:
  - facebook_caption_template: punchy beginner hook + literal placeholder {{{{BLOG_URL}}}} + share prompt + hashtags (NO "Link in bio").
  - instagram_caption: punchy hook + "Save this post & check the full guide on CyberSecurityTips.site (Link in bio!)" + hashtags.
  - linkedin_post_template: professional hook + 3 numbered takeaways + literal placeholder {{{{BLOG_URL}}}} + hashtags (AVOID parentheses (), brackets [], braces {{}} except {{{{BLOG_URL}}}}).
  - pinterest_title (<= 100 chars), pinterest_description (<= 500 chars), pinterest_board ("{board}").
  - x_thread: 3 numbered tweets (1/, 2/, 3/) with {{{{BLOG_URL}}}} ONLY in Tweet 3.
  - reddit_title & reddit_body: value-first tutorial summary ending with {{{{BLOG_URL}}}}.

Return valid JSON with exact keys:
{{
  "publish": true,
  "title": "...",
  "label": "{label}",
  "search_description": "140-150 char SEO description",
  "html_content": "<div class=\"separator\">...</div>...",
  "poster_badge": "{badge}",
  "poster_headline": "SHORT 3-5 WORD HEADLINE",
  "poster_subline": "Short 8-12 word subtitle",
  "key_points": ["Point 1", "Point 2", "Point 3"],
  "facebook_caption_template": "...",
  "instagram_caption": "...",
  "linkedin_post_template": "...",
  "pinterest_title": "...",
  "pinterest_description": "...",
  "pinterest_board": "{board}",
  "pinterest_keywords": "comma, separated, keywords",
  "x_thread": "...",
  "reddit_title": "...",
  "reddit_body": "..."
}}"""


def dispatch_article(
    article: Dict[str, Any],
    ledger: List[Dict[str, Any]],
    freeimage_key: str,
    make_webhook_url: str,
    dry_run: bool,
) -> Dict[str, Any]:
    title = article["title"].strip()
    label = article["label"].strip()
    slug = slugify(title)
    html_content = sanitize_html(article["html_content"])

    bg_path = pick_background(label, ledger)
    post_out = OUT_DIR / slug
    sq_path = build_square_poster(
        bg_path=bg_path,
        out_path=post_out / "poster_square_1080x1080.jpg",
        badge=article.get("poster_badge", f"{label.upper()} • 2026"),
        headline=article.get("poster_headline", title[:32]),
        subline=article.get("poster_subline", article.get("search_description", "")[:72]),
        label=label,
    )
    pin_path = build_pinterest_pin(
        bg_path=bg_path,
        out_path=post_out / "poster_pinterest_1000x1500.jpg",
        badge=article.get("poster_badge", f"{label.upper()} • 2026"),
        headline=article.get("poster_headline", title[:32]),
        subline=article.get("poster_subline", article.get("search_description", "")[:72]),
        key_points=article.get("key_points", [])[:3],
        label=label,
    )

    if dry_run:
        feat_url = "https://iili.io/dry-run-featured.jpg"
        sq_url = "https://iili.io/dry-run-square.jpg"
        pin_url = "https://iili.io/dry-run-pin.jpg"
    else:
        feat_url = upload_to_freeimage(bg_path, freeimage_key)
        sq_url = upload_to_freeimage(sq_path, freeimage_key)
        pin_url = upload_to_freeimage(pin_path, freeimage_key)

    html_content = html_content.replace("PLACEHOLDER_FEATURED_IMAGE_URL", feat_url)

    webhook_payload = {
        "publish_to_blogger": True,
        "blog_id": BLOG_ID,
        "slug": slug,
        "title": title,
        "label": label,
        "search_description": article.get("search_description", "")[:150],
        "html_content": html_content,
        "featured_image_url": feat_url,
        "square_image_url": sq_url,
        "pinterest_image_url": pin_url,
        "facebook_caption_template": article.get("facebook_caption_template", ""),
        "instagram_caption": article.get("instagram_caption", ""),
        "linkedin_post_template": article.get("linkedin_post_template", ""),
        "pinterest_title": article.get("pinterest_title", title)[:100],
        "pinterest_description": article.get("pinterest_description", "")[:500],
        "pinterest_board": article.get("pinterest_board", "Cybersecurity Tips for Beginners"),
        "pinterest_keywords": article.get("pinterest_keywords", ""),
        "x_thread": article.get("x_thread", ""),
        "reddit_title": article.get("reddit_title", ""),
        "reddit_body": article.get("reddit_body", ""),
    }

    (post_out / "make_webhook_payload.json").write_text(
        json.dumps(webhook_payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    if dry_run:
        print(f"[DRY-RUN] Built posters & payload for [{label}] {slug} -> {post_out}")
    else:
        resp = requests.post(
            make_webhook_url,
            json=webhook_payload,
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=30,
        )
        resp.raise_for_status()
        print(f"[SENT] Make.com accepted [{label}] {slug} -> HTTP {resp.status_code}: {resp.text.strip()}")

    return {
        "slug": slug,
        "title": title,
        "label": label,
        "created_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "background_file": bg_path.name,
        "featured_image_url": feat_url,
        "square_image_url": sq_url,
        "pinterest_image_url": pin_url,
        "sent_to_make": not dry_run,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="CyberSecurityForBeginners 0 DH Cloud Blog Engine")
    parser.add_argument("--dry-run", action="store_true", help="Test poster generation and payload offline without calling APIs")
    parser.add_argument("--force-mode", default=os.getenv("FORCE_MODE", "auto"), choices=["auto", "news", "roadmap", "tools", "qa"])
    args = parser.parse_args()

    try:
        tz_est = ZoneInfo("America/New_York")
    except Exception:
        tz_est = dt.timezone(dt.timedelta(hours=-5))
    now_est = dt.datetime.now(tz_est)
    day_name = now_est.strftime("%A")
    today_str = now_est.strftime("%Y-%m-%d (%A)")
    print(f"=== CyberSecurityForBeginners Cloud Engine | {today_str} | mode={args.force_mode} | dry_run={args.dry_run} ===")

    ledger = load_ledger()

    if args.dry_run:
        sample = {
            "publish": True,
            "title": "Dry Run Test: Home Wi-Fi Router Security Explained Simply (2026 Guide)",
            "label": "Roadmap",
            "search_description": "Lock down your home Wi-Fi router in 5 minutes with WPA3, guest networks, and strong admin passwords.",
            "html_content": '<div class="separator"><a href="PLACEHOLDER_FEATURED_IMAGE_URL"><img src="PLACEHOLDER_FEATURED_IMAGE_URL" /></a></div><h2>Article Summary</h2><p>Dry run verification.</p>',
            "poster_badge": "ROADMAP PILLAR • 2026 GUIDE",
            "poster_headline": "LOCK DOWN HOME WI-FI",
            "poster_subline": "Secure Your Router & Smart Home Devices in 5 Minutes",
            "key_points": [
                "Change default router admin passwords immediately",
                "Switch Wi-Fi encryption to WPA3 or WPA2-AES",
                "Put smart TVs and cameras on a separate Guest Network",
            ],
            "facebook_caption_template": "Lock down your home Wi-Fi in 5 minutes! {{BLOG_URL}}",
            "instagram_caption": "Lock down your home Wi-Fi! Link in bio!",
            "linkedin_post_template": "Three quick home router checks: {{BLOG_URL}}",
            "pinterest_title": "Home Wi-Fi Router Security in 5 Minutes (2026)",
            "pinterest_description": "Simple beginner router checklist.",
            "pinterest_board": "Cybersecurity Tips for Beginners",
        }
        dispatch_article(sample, ledger, freeimage_key="", make_webhook_url="", dry_run=True)
        return 0

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    make_url = os.environ.get("MAKE_WEBHOOK_URL", "").strip()
    freeimage_key = os.environ.get("FREEIMAGE_API_KEY", "").strip()
    gemini_model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()

    missing = [name for name, val in [("GEMINI_API_KEY", gemini_key), ("MAKE_WEBHOOK_URL", make_url), ("FREEIMAGE_API_KEY", freeimage_key)] if not val]
    if missing:
        print(f"[ERROR] Missing required secrets/env vars: {', '.join(missing)}", file=sys.stderr)
        return 1

    existing_posts = fetch_existing_posts()
    existing_titles_lower = {p["title"].lower() for p in existing_posts} | {x.get("title", "").lower() for x in ledger}

    published_any = False

    # 1. Scheduled Pillar Guide (Mon/Wed/Fri or forced)
    pillar_map = {"Monday": "Roadmap", "Wednesday": "Tools", "Friday": "Q&A"}
    forced_pillar = {"roadmap": "Roadmap", "tools": "Tools", "qa": "Q&A"}.get(args.force_mode)
    pillar_label = forced_pillar if forced_pillar else (pillar_map.get(day_name) if args.force_mode == "auto" else None)

    if pillar_label:
        print(f"[INFO] Generating scheduled [{pillar_label}] pillar guide via {gemini_model}...")
        pillar_article = call_gemini_json(gemini_key, gemini_model, build_pillar_prompt(pillar_label, existing_posts, today_str))
        if pillar_article.get("publish") and pillar_article.get("title", "").lower() not in existing_titles_lower:
            rec = dispatch_article(pillar_article, ledger, freeimage_key, make_url, dry_run=False)
            ledger.append(rec)
            published_any = True

    # 2. Daily Consumer News Check (auto or forced news)
    if args.force_mode in ("auto", "news"):
        headlines = (
            fetch_rss_titles("https://www.bleepingcomputer.com/feed/", 12)
            + fetch_rss_titles("https://feeds.feedburner.com/TheHackersNews", 12)
            + fetch_reddit_scams(10)
        )
        if headlines:
            print(f"[INFO] Evaluating {len(headlines)} headlines for consumer News (>=8/10)...")
            news_article = call_gemini_json(gemini_key, gemini_model, build_news_prompt(existing_posts, headlines, today_str))
            score = int(news_article.get("consumer_virality_score", 0))
            if news_article.get("publish") and score >= 8 and news_article.get("title", "").lower() not in existing_titles_lower:
                rec = dispatch_article(news_article, ledger, freeimage_key, make_url, dry_run=False)
                ledger.append(rec)
                published_any = True
            else:
                print(f"[INFO] No News published today (score={score}, reason={news_article.get('reason', 'below threshold or duplicate')}).")

    if published_any:
        save_ledger(ledger)
        print(f"[DONE] Saved updated ledger ({len(ledger)} entries).")
    else:
        print("[DONE] Nothing needed publishing today.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
