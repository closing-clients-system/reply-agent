#!/usr/bin/env python3
"""Lightweight webhook receiver. Saves payloads and processes replies in draft-only mode."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import INBOX, ensure_output_dirs, env, load_env, slug, utc_now, write_json
from process_reply import process_payload

SECRET_HEADERS = (
    "x-webhook-secret",
    "x-ccs-webhook-secret",
    "authorization",
)


def _extract_secret(headers: Any) -> str:
    for name in SECRET_HEADERS:
        value = headers.get(name) or headers.get(name.title())
        if not value:
            continue
        if name == "authorization" and value.lower().startswith("bearer "):
            return value.split(" ", 1)[1].strip()
        return value.strip()
    return ""


def _valid_secret(provided: str) -> bool:
    expected = env("WEBHOOK_SECRET")
    if not expected:
        return False
    return hmac.compare_digest(provided, expected)


def normalize_payload(raw: dict[str, Any]) -> dict[str, Any]:
    """Map common sequencer webhook shapes onto the reply JSON used by process_reply."""
    if raw.get("is_test") is True:
        return {"ignore": True, "reason": "test event"}
    reply = (
        raw.get("prospect_reply")
        or raw.get("body")
        or raw.get("reply_text")
        or raw.get("email_body")
        or (raw.get("data") or {}).get("body")
        or ""
    )
    return {
        "message_id": raw.get("message_id") or raw.get("id") or raw.get("email_stats_id") or "",
        "thread_id": raw.get("thread_id") or raw.get("conversation_id") or "",
        "from_email": raw.get("from_email") or raw.get("lead_email") or raw.get("from_address_email") or "",
        "from_name": raw.get("from_name") or raw.get("first_name") or raw.get("lead_name") or "",
        "title": raw.get("title") or "",
        "company": raw.get("company") or raw.get("company_name") or "",
        "domain": raw.get("domain") or "",
        "website": raw.get("website") or "",
        "subject": raw.get("subject") or "",
        "original_cold_email": raw.get("original_cold_email") or raw.get("sent_email") or "",
        "prospect_reply": reply,
        "website_content": raw.get("website_content") or "",
        "inbox": raw.get("inbox") or raw.get("eaccount") or raw.get("to_email") or "",
        "sequencer": raw.get("sequencer") or env("SEQUENCER", ""),
        "campaign_id": raw.get("campaign_id") or raw.get("email_campaign_id") or "",
        "raw_keys": sorted(raw.keys()),
    }


def handle_payload(raw: dict[str, Any]) -> dict[str, Any]:
    ensure_output_dirs()
    stamp = utc_now().replace(":", "")
    ident = slug(str(raw.get("message_id") or raw.get("id") or stamp))
    inbox_path = INBOX / f"{stamp}-{ident}.json"
    write_json(inbox_path, raw)
    normalized = normalize_payload(raw)
    if normalized.get("ignore"):
        return {"saved": str(inbox_path), "ignored": True, "reason": normalized.get("reason")}
    result = process_payload(normalized, dry_run=False, skip_scrape=False)
    return {
        "saved": str(inbox_path),
        "card": result["paths"],
        "action": result["draft"].get("action"),
        "sent": False,
        "auto_send": False,
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "CCSReplyAgentWebhook/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
        sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))

    def _send(self, code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if urlparse(self.path).path in {"/", "/health"}:
            self._send(200, {"ok": True, "draft_only": True, "auto_send": False})
            return
        self._send(404, {"ok": False})

    def do_POST(self) -> None:  # noqa: N802
        if urlparse(self.path).path not in {"/webhook", "/"}:
            self._send(404, {"ok": False})
            return
        provided = _extract_secret(self.headers)
        if not _valid_secret(provided):
            self._send(401, {"ok": False, "error": "invalid webhook secret"})
            return
        length = int(self.headers.get("Content-Length") or "0")
        raw_body = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw_body.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self._send(400, {"ok": False, "error": "invalid json"})
            return
        if not isinstance(payload, dict):
            self._send(400, {"ok": False, "error": "json object required"})
            return

        def _run() -> None:
            try:
                handle_payload(payload)
            except Exception as exc:  # pragma: no cover - logged for the operator
                sys.stderr.write(f"webhook processing error: {exc}\n")

        threading.Thread(target=_run, daemon=True).start()
        digest = hashlib.sha256(raw_body).hexdigest()[:12]
        self._send(202, {"ok": True, "accepted": True, "draft_only": True, "id": digest})


def main() -> int:
    load_env()
    parser = argparse.ArgumentParser(description="CCS Reply Agent webhook receiver (draft-only)")
    parser.add_argument("--host", default=env("WEBHOOK_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(env("WEBHOOK_PORT", "8787") or "8787"))
    args = parser.parse_args()
    if not env("WEBHOOK_SECRET"):
        print("WEBHOOK_SECRET is empty. Set it in .env before receiving live events.", file=sys.stderr)
    ensure_output_dirs()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"CCS webhook listening on http://{args.host}:{args.port}/webhook (draft-only, never auto-sends)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
