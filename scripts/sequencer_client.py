#!/usr/bin/env python3
"""Unified PlusVibe, Smartlead and Instantly adapter. Send only with --confirm-send."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import BROWSER_UA, auto_send_enabled, env, load_env, load_json

INSTANTLY_VERIFY_NOTE = (
    "Verify Instantly endpoints and field names against the current Instantly API v2 docs before going live."
)


class SequencerError(RuntimeError):
    pass


def _require_confirm(confirm: bool, action: str) -> None:
    load_env()
    if auto_send_enabled():
        print("AUTO_SEND is true, but this repo still requires an explicit confirm flag.", file=sys.stderr)
    if not confirm:
        raise SequencerError(
            f"Refusing to {action}. Draft-first safety is on. Re-run with the explicit confirm flag after human approval."
        )


def _sequencer_name(name: str | None) -> str:
    chosen = (name or env("SEQUENCER", "plusvibe")).lower()
    if chosen not in {"plusvibe", "smartlead", "instantly"}:
        raise SequencerError(f"Unsupported sequencer: {chosen}")
    return chosen


def fetch_thread(thread_id: str, sequencer: str | None = None, extra: dict[str, Any] | None = None) -> Any:
    load_env()
    extra = extra or {}
    name = _sequencer_name(sequencer)
    if name == "plusvibe":
        key = env("PLUSVIBE_API_KEY")
        workspace = env("PLUSVIBE_WORKSPACE_ID")
        if not key or not workspace:
            raise SequencerError("PLUSVIBE_API_KEY and PLUSVIBE_WORKSPACE_ID are required.")
        response = requests.get(
            "https://api.plusvibe.ai/api/v1/unibox/emails",
            params={"workspace_id": workspace, "thread_id": thread_id},
            headers={"x-api-key": key, "User-Agent": BROWSER_UA},
            timeout=30,
        )
    elif name == "smartlead":
        key = env("SMARTLEAD_API_KEY")
        campaign_id = extra.get("campaign_id")
        lead_id = extra.get("lead_id")
        if not key or not campaign_id or not lead_id:
            raise SequencerError("SMARTLEAD_API_KEY, campaign_id and lead_id are required to fetch a thread.")
        response = requests.get(
            f"https://server.smartlead.ai/api/v1/campaigns/{campaign_id}/leads/{lead_id}/message-history",
            params={"api_key": key},
            timeout=30,
        )
    else:
        print(INSTANTLY_VERIFY_NOTE, file=sys.stderr)
        key = env("INSTANTLY_API_KEY")
        if not key:
            raise SequencerError("INSTANTLY_API_KEY is required.")
        response = requests.get(
            "https://api.instantly.ai/api/v2/emails",
            params={"thread_id": thread_id, "limit": 50},
            headers={"Authorization": f"Bearer {key}"},
            timeout=30,
        )
    if response.status_code >= 400:
        raise SequencerError(f"{name} fetch failed ({response.status_code}): {response.text[:300]}")
    return response.json()


def add_block(
    value: str,
    *,
    sequencer: str | None = None,
    confirm_block: bool = False,
    extra: dict[str, Any] | None = None,
) -> Any:
    _require_confirm(confirm_block, "add a blocklist entry")
    load_env()
    extra = extra or {}
    name = _sequencer_name(sequencer)
    if name == "plusvibe":
        # PlusVibe blocklist endpoints vary by workspace plan. Record intent and require the operator
        # to confirm the current blocklist path in PlusVibe if this call 404s.
        key = env("PLUSVIBE_API_KEY")
        workspace = env("PLUSVIBE_WORKSPACE_ID")
        response = requests.post(
            "https://api.plusvibe.ai/api/v1/blocklist",
            params={"workspace_id": workspace},
            headers={"x-api-key": key, "User-Agent": BROWSER_UA, "Content-Type": "application/json"},
            json={"value": value, "type": "email" if "@" in value else "domain"},
            timeout=30,
        )
    elif name == "smartlead":
        key = env("SMARTLEAD_API_KEY")
        response = requests.post(
            "https://server.smartlead.ai/api/v1/leads/add-domain-block-list",
            params={"api_key": key},
            json={"domain_block_list": [value]},
            timeout=30,
        )
    else:
        print(INSTANTLY_VERIFY_NOTE, file=sys.stderr)
        key = env("INSTANTLY_API_KEY")
        response = requests.post(
            "https://api.instantly.ai/api/v2/block-lists-entries",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={"bl_value": value},
            timeout=30,
        )
    if response.status_code >= 400:
        raise SequencerError(f"{name} block failed ({response.status_code}): {response.text[:300]}")
    try:
        return response.json()
    except json.JSONDecodeError:
        return {"status": response.status_code, "text": response.text[:300]}


def _plain_to_plusvibe_html(body: str) -> str:
    paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
    return "<br><br>".join(paragraphs)


def _plain_to_smartlead_html(body: str) -> str:
    paragraphs = [p.strip() for p in body.split("\n\n") if p.strip()]
    return "".join(f"<p>{p}</p>" for p in paragraphs)


def send_approved_reply(
    draft_card: dict[str, Any],
    *,
    sequencer: str | None = None,
    confirm_send: bool = False,
) -> Any:
    _require_confirm(confirm_send, "send a reply")
    load_env()
    body = str(draft_card.get("draft") or "").strip()
    if not body:
        raise SequencerError("This card has no draft. Unsubscribes, skips and auto-replies are never sent.")
    if draft_card.get("classification", {}).get("is_unsubscribe"):
        raise SequencerError("Unsubscribe / DNC cards are never sent.")

    name = _sequencer_name(sequencer or draft_card.get("sequencer"))
    if name == "plusvibe":
        key = env("PLUSVIBE_API_KEY")
        workspace = env("PLUSVIBE_WORKSPACE_ID")
        payload = {
            "reply_to_id": draft_card.get("reply_to_id") or draft_card.get("message_id"),
            "subject": draft_card.get("subject") or "Re:",
            "from": draft_card.get("inbox"),
            "to": draft_card.get("from_email"),
            "body": _plain_to_plusvibe_html(body),
        }
        if draft_card.get("cc"):
            payload["cc"] = draft_card["cc"]
        response = requests.post(
            "https://api.plusvibe.ai/api/v1/unibox/emails/reply",
            params={"workspace_id": workspace},
            headers={"x-api-key": key, "User-Agent": BROWSER_UA, "Content-Type": "application/json"},
            json=payload,
            timeout=30,
        )
    elif name == "smartlead":
        key = env("SMARTLEAD_API_KEY")
        campaign_id = draft_card.get("campaign_id")
        payload = {
            "email_stats_id": draft_card.get("email_stats_id") or draft_card.get("message_id"),
            "email_body": _plain_to_smartlead_html(body),
        }
        response = requests.post(
            f"https://server.smartlead.ai/api/v1/campaigns/{campaign_id}/reply-email-thread",
            params={"api_key": key},
            json=payload,
            timeout=30,
        )
    else:
        print(INSTANTLY_VERIFY_NOTE, file=sys.stderr)
        key = env("INSTANTLY_API_KEY")
        payload = {
            "reply_to_uuid": draft_card.get("reply_to_id") or draft_card.get("message_id"),
            "eaccount": draft_card.get("inbox"),
            "subject": draft_card.get("subject") or "Re:",
            "body": {"text": body},
        }
        response = requests.post(
            "https://api.instantly.ai/api/v2/emails/reply",
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json=payload,
            timeout=30,
        )
    if response.status_code >= 400:
        raise SequencerError(f"{name} send failed ({response.status_code}): {response.text[:300]}")
    try:
        return response.json()
    except json.JSONDecodeError:
        return {"status": response.status_code, "text": response.text[:300]}


def main() -> int:
    parser = argparse.ArgumentParser(description="CCS sequencer adapter (draft-first)")
    sub = parser.add_subparsers(dest="command", required=True)

    fetch = sub.add_parser("fetch-thread")
    fetch.add_argument("--thread-id", required=True)
    fetch.add_argument("--sequencer", default="")
    fetch.add_argument("--campaign-id", default="")
    fetch.add_argument("--lead-id", default="")

    block = sub.add_parser("block")
    block.add_argument("--value", required=True, help="Email or domain")
    block.add_argument("--sequencer", default="")
    block.add_argument("--confirm-block", action="store_true")

    send = sub.add_parser("send")
    send.add_argument("--draft", required=True, help="Path to approved draft JSON card")
    send.add_argument("--sequencer", default="")
    send.add_argument("--confirm-send", action="store_true")

    args = parser.parse_args()
    try:
        if args.command == "fetch-thread":
            data = fetch_thread(
                args.thread_id,
                sequencer=args.sequencer or None,
                extra={"campaign_id": args.campaign_id, "lead_id": args.lead_id},
            )
            print(json.dumps(data, indent=2, ensure_ascii=True)[:8000])
        elif args.command == "block":
            data = add_block(args.value, sequencer=args.sequencer or None, confirm_block=args.confirm_block)
            print(json.dumps(data, indent=2, ensure_ascii=True))
        elif args.command == "send":
            card = load_json(Path(args.draft))
            data = send_approved_reply(card, sequencer=args.sequencer or None, confirm_send=args.confirm_send)
            print(json.dumps(data, indent=2, ensure_ascii=True))
    except SequencerError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
