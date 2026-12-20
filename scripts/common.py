#!/usr/bin/env python3
"""Shared helpers for the CCS Reply Agent."""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
PROMPTS = ROOT / "prompts"
TRAINING = ROOT / "training"
OUTPUT = ROOT / "output"
DRAFTS = OUTPUT / "drafts"
INBOX = OUTPUT / "inbox"
DOCS = ROOT / "docs"

PERSONAL_MAILBOXES = {
    "gmail.com",
    "googlemail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "icloud.com",
    "aol.com",
    "proton.me",
    "protonmail.com",
    "me.com",
    "msn.com",
}

BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


def load_env() -> None:
    load_dotenv(ROOT / ".env")
    load_dotenv(ROOT / ".env.example", override=False)


def env(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def env_bool(name: str, default: bool = False) -> bool:
    raw = env(name, "true" if default else "false").lower()
    return raw in {"1", "true", "yes", "on"}


def auto_send_enabled() -> bool:
    return env_bool("AUTO_SEND", False)


def sender_config() -> dict[str, Any]:
    return {
        "first_name": env("SENDER_FIRST_NAME", "Alex"),
        "company": env("SENDER_COMPANY", "Northbeam Partners"),
        "timezone": env("HOME_TIME_ZONE", "America/New_York"),
        "slot_1": env("DEFAULT_SLOT_1", "Tuesday at 12pm ET"),
        "slot_2": env("DEFAULT_SLOT_2", "Wednesday at 3:30pm ET"),
        "booking_link": env("BOOKING_LINK", ""),
        "overview_link": env("OVERVIEW_LINK", ""),
        "min_acv_usd": int(env("MIN_ACV_USD", "30000") or "30000"),
        "borderline_rule": env("BORDERLINE_RULE", "book_and_size"),
        "skip_unqualified": env_bool("SKIP_UNQUALIFIED", True),
        "meeting_length_minutes": int(env("MEETING_LENGTH_MINUTES", "20") or "20"),
    }


def ensure_output_dirs() -> None:
    DRAFTS.mkdir(parents=True, exist_ok=True)
    INBOX.mkdir(parents=True, exist_ok=True)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_prompt(name: str) -> str:
    return read_text(PROMPTS / name)


def load_training_examples() -> list[dict[str, Any]]:
    path = TRAINING / "training-examples.jsonl"
    examples: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                examples.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_no} of {path}") from exc
    return examples


def slug(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return cleaned or "reply"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def domain_from_email(email: str) -> str:
    if "@" not in email:
        return ""
    return email.split("@", 1)[1].strip().lower()


def is_personal_mailbox(domain: str) -> bool:
    return domain.lower() in PERSONAL_MAILBOXES


def prospect_domain(payload: dict[str, Any]) -> str:
    for key in ("domain", "website", "company_domain"):
        raw = str(payload.get(key) or "").strip()
        if raw:
            raw = re.sub(r"^https?://", "", raw, flags=re.I)
            raw = raw.split("/")[0].lower()
            if raw:
                return raw
    email = str(payload.get("from_email") or payload.get("email") or "")
    domain = domain_from_email(email)
    if domain and not is_personal_mailbox(domain):
        return domain
    return ""


def lint_draft(draft: str, booking_link: str = "", overview_link: str = "") -> list[str]:
    issues: list[str] = []
    if not draft.strip():
        return issues
    if "\u2014" in draft or "\u2013" in draft:
        issues.append("em dash")
    if re.search(r"\bquick call\b", draft, flags=re.I):
        issues.append("quick call")
    first_line = draft.strip().splitlines()[0].strip()
    if re.match(r"^(hey|hi|hello)\b", first_line, flags=re.I):
        issues.append("Hey/Hi/Hello opener")
    if draft.count("?") > 1:
        issues.append("more than one question")
    if re.search(r"\{\{[^}]+\}\}", draft):
        issues.append("leftover template variable")
    if re.search(r"\bcool\.", draft, flags=re.I):
        issues.append("Cool.")
    banned_phrases = [
        "thanks for reaching out",
        "we appreciate your interest",
        "please do not hesitate",
        "i'd be happy to assist",
        "i would be happy to assist",
    ]
    lowered = draft.lower()
    for phrase in banned_phrases:
        if phrase in lowered:
            issues.append(phrase)
    urls = re.findall(r"https?://[^\s)]+", draft)
    allowed = {link for link in (booking_link, overview_link) if link}
    for url in urls:
        if url.rstrip(".,") not in allowed:
            issues.append(f"unconfigured link: {url}")
    return issues


def render_card(card: dict[str, Any]) -> str:
    who = card.get("who") or {}
    qualification = card.get("qualification") or {}
    lines = [
        f"# Decision card: {card.get('card_id', 'reply')}",
        "",
        f"Status: **{card.get('status', 'DRAFT')}**  ",
        f"Action: **{card.get('action', '')}**  ",
        f"Draft-first: AUTO_SEND={str(auto_send_enabled()).lower()}  ",
        f"Created: {card.get('created_at', utc_now())}",
        "",
        "## 1. Who they are",
        "",
        f"- Name: {who.get('name') or 'unknown'}",
        f"- Title: {who.get('title') or 'unknown'}",
        f"- Company: {who.get('company') or 'unknown'}",
        f"- Domain: {who.get('domain') or 'unknown'}",
        f"- What they do: {who.get('what_they_do') or 'unknown'}",
        "",
        "## 2. Fit verdict",
        "",
        f"- Verdict: **{qualification.get('verdict') or card.get('verdict') or 'n/a'}**",
        f"- Reason: {qualification.get('reason') or card.get('reason') or 'n/a'}",
        f"- Next move: {qualification.get('next_move') or card.get('next_move') or 'n/a'}",
        f"- Block recommendation: {qualification.get('block_recommendation') or card.get('block_recommendation') or 'none'}",
        "",
        "## 3. What we sent",
        "",
        "```text",
        str(card.get("original_cold_email") or "").strip() or "(not provided)",
        "```",
        "",
        "## 4. What they said",
        "",
        f"> {str(card.get('prospect_reply') or '').strip() or '(empty)'}",
        "",
        "## 5. Suggested reply",
        "",
    ]
    draft = (card.get("draft") or "").strip()
    if draft:
        lines.extend(["```text", draft, "```", ""])
        times = card.get("times_offered") or []
        if times:
            lines.append("Times offered: " + ", ".join(times))
            lines.append("")
    else:
        lines.extend(["_No draft. Do not send a reply._", ""])
    notes = (card.get("notes_for_human") or "").strip()
    if notes:
        lines.extend(["## Notes for human", "", notes, ""])
    lines.extend(
        [
            "## Options",
            "",
            "- Approve",
            "- Edit",
            "- Skip",
            "- Skip and block",
            "",
            "Nothing is sent until a human approves this card and a send is invoked with `--confirm-send`.",
            "Unsubscribes and DNCs never receive a reply.",
            "",
        ]
    )
    return "\n".join(lines)


def append_skip_log(row: str) -> None:
    ensure_output_dirs()
    path = OUTPUT / "skips.log"
    with path.open("a", encoding="utf-8") as handle:
        handle.write(row.rstrip() + "\n")
