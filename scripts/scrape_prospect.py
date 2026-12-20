#!/usr/bin/env python3
"""Scrape a prospect homepage and key subpages into clean text."""

from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import BROWSER_UA, load_env, prospect_domain

SKIP_TAGS = {"script", "style", "noscript", "svg", "iframe", "nav", "footer", "header", "form"}
SUBPATHS = ["", "/about", "/about-us", "/services", "/what-we-do", "/pricing"]
MAX_CHARS = 12000


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in SKIP_TAGS:
            self._skip_depth += 1
        if tag in {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "section"}:
            self._chunks.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in SKIP_TAGS and self._skip_depth:
            self._skip_depth -= 1
        if tag in {"p", "div", "li", "h1", "h2", "h3", "section"}:
            self._chunks.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        text = data.strip()
        if text:
            self._chunks.append(text + " ")

    def text(self) -> str:
        raw = "".join(self._chunks)
        raw = re.sub(r"[ \t]+", " ", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        return raw.strip()


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        stripped = re.sub(r"<[^>]+>", " ", html)
        return re.sub(r"\s+", " ", stripped).strip()
    return parser.text()


def _normalize_base(domain_or_url: str) -> str:
    value = domain_or_url.strip()
    if not value:
        return ""
    if not re.match(r"^https?://", value, flags=re.I):
        value = "https://" + value
    parsed = urlparse(value)
    host = parsed.netloc or parsed.path
    return f"https://{host}".rstrip("/")


def fetch_url(url: str, timeout: int = 15) -> dict[str, Any]:
    try:
        response = requests.get(
            url,
            headers={"User-Agent": BROWSER_UA, "Accept": "text/html,application/xhtml+xml"},
            timeout=timeout,
            allow_redirects=True,
        )
        content_type = response.headers.get("Content-Type", "")
        text = ""
        if response.ok and ("html" in content_type or not content_type or "<html" in response.text[:500].lower()):
            text = html_to_text(response.text)
        return {
            "url": str(response.url),
            "status": response.status_code,
            "ok": bool(response.ok and text),
            "text": text,
            "thin": len(text) < 280,
        }
    except requests.RequestException as exc:
        return {
            "url": url,
            "status": 0,
            "ok": False,
            "text": "",
            "thin": True,
            "error": str(exc),
        }


def scrape_prospect(
    domain_or_url: str,
    *,
    provided_text: str = "",
    dry_run: bool = False,
) -> dict[str, Any]:
    load_env()
    if provided_text.strip():
        text = provided_text.strip()[:MAX_CHARS]
        return {
            "domain": prospect_domain({"domain": domain_or_url}) or domain_or_url,
            "website_status": "ok" if len(text) >= 80 else "thin",
            "pages": [{"url": domain_or_url, "status": 200, "ok": True, "thin": len(text) < 280}],
            "websiteContent": text,
            "source": "provided",
        }

    base = _normalize_base(domain_or_url)
    host = urlparse(base).netloc if base else ""
    if dry_run or host.endswith(".example") or not base:
        status = "missing" if not base else "thin"
        return {
            "domain": host or domain_or_url,
            "website_status": status,
            "pages": [],
            "websiteContent": "",
            "source": "skipped",
        }

    pages: list[dict[str, Any]] = []
    chunks: list[str] = []
    homepage = fetch_url(base)
    pages.append({k: homepage[k] for k in ("url", "status", "ok", "thin") if k in homepage})
    if homepage.get("text"):
        chunks.append(homepage["text"])

    need_more = (not homepage.get("ok")) or homepage.get("thin")
    if need_more or True:
        for path in SUBPATHS[1:]:
            if sum(len(c) for c in chunks) >= MAX_CHARS:
                break
            page = fetch_url(urljoin(base + "/", path.lstrip("/")))
            pages.append({k: page[k] for k in ("url", "status", "ok", "thin") if k in page})
            if page.get("text"):
                chunks.append(page["text"])
            if homepage.get("ok") and not homepage.get("thin") and path in {"/about", "/about-us"}:
                # Homepage was usable; still grab about/services/pricing when reachable.
                continue

    combined = "\n\n".join(chunks).strip()[:MAX_CHARS]
    if not combined:
        website_status = "dead" if not homepage.get("status") else "thin"
    elif len(combined) < 280:
        website_status = "thin"
    else:
        website_status = "ok"

    return {
        "domain": host,
        "website_status": website_status,
        "pages": pages,
        "websiteContent": combined,
        "source": "scrape",
        "homepage_status": homepage.get("status"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Scrape a prospect website for qualification")
    parser.add_argument("--domain", required=True, help="Domain or URL, e.g. apexindustrial.example")
    parser.add_argument("--text", default="", help="Optional pre-scraped website text")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--out", default="", help="Optional JSON output path")
    args = parser.parse_args()
    result = scrape_prospect(args.domain, provided_text=args.text, dry_run=args.dry_run)
    payload = json.dumps(result, indent=2, ensure_ascii=True)
    if args.out:
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
