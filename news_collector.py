#!/usr/bin/env python3
"""Collect daily news and send a weekly summary by email."""

from __future__ import annotations

import argparse
import json
import os
import re
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import feedparser

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REPORT_DIR = BASE_DIR / "reports"
LOG_DIR = BASE_DIR / "logs"
DB_FILE = DATA_DIR / "news_db.json"

FEEDS = [
    {
        "category": "政治",
        "source": "BBC World",
        "url": "http://feeds.bbci.co.uk/news/world/rss.xml",
    },
    {
        "category": "经济",
        "source": "BBC Business",
        "url": "http://feeds.bbci.co.uk/news/business/rss.xml",
    },
    {
        "category": "政治",
        "source": "Reuters World",
        "url": "https://www.reuters.com/world/rss.xml",
    },
    {
        "category": "经济",
        "source": "Reuters Business",
        "url": "https://www.reuters.com/business/rss.xml",
    },
    {
        "category": "AI",
        "source": "MIT Technology Review",
        "url": "https://www.technologyreview.com/feed/",
    },
    {
        "category": "AI",
        "source": "Wired",
        "url": "https://www.wired.com/feed/rss",
    },
    {
        "category": "AI",
        "source": "The Verge",
        "url": "https://www.theverge.com/rss/index.xml",
    },
    {
        "category": "AI",
        "source": "TechCrunch AI",
        "url": "https://techcrunch.com/tag/artificial-intelligence/feed/",
    },
]

DEFAULT_MAX_ITEMS = 20
WEEK_PERIOD_DAYS = 7

HTML_TAG_RE = re.compile(r"<[^>]+>")


class SimpleHtmlStripper(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.text_parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.text_parts.append(data)

    def get_text(self) -> str:
        return "".join(self.text_parts).strip()


def ensure_directories() -> None:
    for path in (DATA_DIR, REPORT_DIR, LOG_DIR):
        path.mkdir(parents=True, exist_ok=True)


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def datetime_to_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def strip_html(value: str) -> str:
    stripper = SimpleHtmlStripper()
    stripper.feed(value or "")
    return stripper.get_text()


def parse_datetime(entry: dict[str, Any]) -> datetime:
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        parsed = entry.get(key)
        if parsed:
            try:
                return datetime(*parsed[:6], tzinfo=timezone.utc)
            except Exception:
                continue

    published = entry.get("published") or entry.get("updated") or entry.get("created")
    if published:
        try:
            return datetime.fromisoformat(published.replace("Z", "+00:00"))
        except Exception:
            pass

    return now_utc()


def load_db() -> dict[str, Any]:
    if not DB_FILE.exists():
        return {"items": [], "last_report": None}

    with DB_FILE.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def save_db(data: dict[str, Any]) -> None:
    with DB_FILE.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)


def normalize_item(entry: dict[str, Any], feed_info: dict[str, str]) -> dict[str, Any]:
    title = entry.get("title", "").strip()
    link = entry.get("link", "").strip()
    summary = strip_html(entry.get("summary", entry.get("description", "")))
    published = parse_datetime(entry)
    item_id = entry.get("id") or link or title
    return {
        "id": item_id,
        "title": title,
        "link": link,
        "summary": summary,
        "category": feed_info["category"],
        "source": feed_info["source"],
        "published": datetime_to_iso(published),
        "fetched_at": datetime_to_iso(now_utc()),
    }


def dedupe_items(existing: list[dict[str, Any]], new_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = {item["id"] for item in existing}
    merged = existing.copy()
    for item in new_items:
        if item["id"] not in seen and item["link"]:
            merged.append(item)
            seen.add(item["id"])
    return merged


def collect_news() -> None:
    ensure_directories()
    db = load_db()
    existing_items = db.get("items", [])
    new_items: list[dict[str, Any]] = []

    for feed_info in FEEDS:
        print(f"Fetching {feed_info['source']} ({feed_info['category']})")
        feed = feedparser.parse(feed_info["url"])
        for entry in feed.entries:
            item = normalize_item(entry, feed_info)
            new_items.append(item)

    merged_items = dedupe_items(existing_items, new_items)
    merged_items.sort(key=lambda x: x["published"], reverse=True)
    db["items"] = merged_items[:2000]
    save_db(db)
    print(f"Collected {len(new_items)} items, saved {len(db['items'])} total items.")


def select_weekly_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    cutoff = now_utc() - timedelta(days=WEEK_PERIOD_DAYS)
    weekly = [item for item in items if datetime.fromisoformat(item["published"]).astimezone(timezone.utc) >= cutoff]
    weekly.sort(key=lambda x: x["published"], reverse=True)
    return weekly[:DEFAULT_MAX_ITEMS]


def render_report(items: list[dict[str, Any]]) -> str:
    lines = ["每周新闻摘要报告", "==========================", ""]
    lines.append(f"生成时间：{datetime_to_iso(now_utc())}")
    lines.append("")

    for index, item in enumerate(items, start=1):
        lines.append(f"{index}. {item['title']}")
        lines.append(f"   来源：{item['source']} | 分类：{item['category']} | 发布：{item['published']}")
        lines.append(f"   链接：{item['link']}")
        if item["summary"]:
            lines.append(f"   摘要：{item['summary']}")
        lines.append("")

    return "\n".join(lines)


def send_email(subject: str, body: str, html_body: str | None = None) -> None:
    email_from = os.getenv("EMAIL_FROM")
    email_to = os.getenv("EMAIL_TO")
    smtp_server = os.getenv("SMTP_SERVER", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    password = os.getenv("EMAIL_PASSWORD")

    if not email_from or not email_to or not password:
        raise ValueError(
            "EMAIL_FROM、EMAIL_TO 和 EMAIL_PASSWORD 环境变量必须设置才能发送邮件。"
        )

    message = EmailMessage()
    message["From"] = email_from
    message["To"] = email_to
    message["Subject"] = subject
    message.set_content(body)
    if html_body:
        message.add_alternative(html_body, subtype="html")

    print(f"Sending email to {email_to} via {smtp_server}:{smtp_port}")
    with smtplib.SMTP(smtp_server, smtp_port, timeout=60) as smtp:
        smtp.starttls()
        smtp.login(email_from, password)
        smtp.send_message(message)
    print("Email sent.")


def generate_report(send_email_flag: bool = False) -> Path:
    ensure_directories()
    db = load_db()
    items = select_weekly_items(db.get("items", []))
    report_text = render_report(items)
    report_name = f"weekly_report_{now_utc().strftime('%Y-%m-%d')}.txt"
    report_path = REPORT_DIR / report_name

    with report_path.open("w", encoding="utf-8") as handle:
        handle.write(report_text)

    print(f"Weekly report saved to: {report_path}")

    if send_email_flag:
        html_lines = [line.replace("\n", "<br />") for line in report_text.splitlines()]
        send_email(
            subject="每周政治、经济与AI科技新闻报告",
            body=report_text,
            html_body="<br />".join(html_lines),
        )

    db["last_report"] = datetime_to_iso(now_utc())
    save_db(db)
    return report_path


def build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="每日新闻收集与每周报告发送脚本。"
    )
    parser.add_argument(
        "command",
        choices=["collect", "report"],
        help="collect: 收集最新新闻; report: 生成并保存每周报告。",
    )
    parser.add_argument(
        "--send-email",
        action="store_true",
        help="发送邮件（需要环境变量 EMAIL_FROM/EMAIL_TO/EMAIL_PASSWORD）。",
    )
    return parser


def main() -> int:
    parser = build_cli()
    args = parser.parse_args()

    if args.command == "collect":
        collect_news()
    elif args.command == "report":
        generate_report(send_email_flag=args.send_email)
    else:
        parser.print_help()
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
