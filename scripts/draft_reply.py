#!/usr/bin/env python3
"""Draft a human-reviewable reply using the playbook and few-shot examples."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (
    DRAFTS,
    ensure_output_dirs,
    lint_draft,
    load_env,
    load_prompt,
    load_training_examples,
    render_card,
    sender_config,
    slug,
    utc_now,
    write_json,
)
from llm_client import chat

CATEGORY_ALIASES = {
    "interested": ["interested_qualified", "interested"],
    "interested_qualified": ["interested_qualified"],
    "send_more_info": ["send_more_info", "how_does_this_work_busy"],
    "how_does_this_work_busy": ["how_does_this_work_busy", "send_more_info"],
    "pricing_question": ["pricing_question", "skeptical_whats_the_catch"],
    "pricing_commission_only": ["pricing_commission_only"],
    "timing_later_window": ["timing_later_window"],
    "not_now_circle_back": ["not_now_circle_back"],
    "referral": ["referral"],
    "referral_forwarded": ["referral_forwarded"],
    "skeptical": ["skeptical_whats_the_catch", "skeptical_ai_or_domain"],
    "skeptical_whats_the_catch": ["skeptical_whats_the_catch"],
    "skeptical_ai_or_domain": ["skeptical_ai_or_domain"],
    "picked_a_time": ["picked_a_time"],
    "named_time": ["timing_later_window", "interested_qualified"],
    "borderline_conditional": ["borderline_conditional"],
    "unsubscribe": ["unsubscribe"],
    "out_of_office": ["out_of_office"],
}


def match_examples(category: str, limit: int = 3) -> list[dict[str, Any]]:
    examples = load_training_examples()
    wanted = CATEGORY_ALIASES.get(category, [category])
    matched = [ex for ex in examples if ex.get("category") in wanted]
    if not matched:
        matched = [ex for ex in examples if ex.get("draft_action", "").startswith("DRAFT")]
    return matched[:limit]


def _signoff(cfg: dict[str, Any]) -> str:
    return cfg["first_name"]


def heuristic_draft(
    payload: dict[str, Any],
    classification: dict[str, Any],
    qualification: dict[str, Any] | None,
) -> dict[str, Any]:
    cfg = sender_config()
    slot1, slot2 = cfg["slot_1"], cfg["slot_2"]
    name = str(payload.get("from_name") or payload.get("first_name") or "").split()[0]
    category = classification.get("category") or "interested"
    reply = str(payload.get("prospect_reply") or "")
    verdict = (qualification or {}).get("verdict")
    next_move = (qualification or {}).get("next_move")
    sender = _signoff(cfg)

    if classification.get("is_unsubscribe") or category == "unsubscribe":
        return {
            "draft": "",
            "times_offered": [],
            "notes_for_human": "Unsubscribe or DNC. No reply. Recommend email block after human approval.",
            "include_booking_link": False,
            "action": "NO_REPLY_DO_NOT_CONTACT_AND_BLOCK_EMAIL",
        }
    if classification.get("is_auto_generated") or category in {"out_of_office", "auto_responder", "bounce"}:
        action = "NO_REPLY_NOTE_RETURN_DATE" if category == "out_of_office" else "NO_REPLY_MARK"
        return {
            "draft": "",
            "times_offered": [],
            "notes_for_human": classification.get("reason") or "Auto-generated message. No reply.",
            "include_booking_link": False,
            "action": action,
        }
    if verdict == "UNQUALIFIED":
        return {
            "draft": "",
            "times_offered": [],
            "notes_for_human": (qualification or {}).get("reason") or "Unqualified. Skip with no reply.",
            "include_booking_link": False,
            "action": "NO_DRAFT_SKIP",
        }
    if next_move == "ASK_CLARIFYING" or category == "borderline_conditional" or verdict == "BORDERLINE_ASK" and "depend" in reply.lower():
        return {
            "draft": f"Understood. What kind of arrangements did you have in mind?\n\n{sender}",
            "times_offered": [],
            "notes_for_human": (qualification or {}).get("doubt_for_human")
            or "Asked one clarifying question. Do not offer times yet.",
            "include_booking_link": False,
            "action": "DRAFT_FOR_APPROVAL_FLAG_DOUBT",
        }
    if category == "picked_a_time":
        picked = payload.get("picked_slot") or slot2
        return {
            "draft": (
                f"Sounds good, sending the invite over for {picked} now.\n\n"
                f"Look forward to speaking.\n\n{sender}"
            ),
            "times_offered": [picked],
            "notes_for_human": "Re-verify the slot, then book after approval.",
            "include_booking_link": False,
            "action": "DRAFT_FOR_APPROVAL_THEN_BOOK_AND_CONFIRM",
        }
    if category == "not_now_circle_back":
        return {
            "draft": f"Sounds good, {name}. I'll check back in early January.\n\n{sender}" if name else f"Sounds good. I'll check back in early January.\n\n{sender}",
            "times_offered": [],
            "notes_for_human": "Set a dated reconnect reminder.",
            "include_booking_link": False,
            "action": "DRAFT_FOR_APPROVAL_AND_SET_REMINDER",
        }
    if category == "timing_later_window":
        return {
            "draft": (
                f"No problem, next week works. Would {slot1} or {slot2} work?\n\n"
                f"Let me know and I'll send an invite over.\n\n{sender}"
            ),
            "times_offered": [slot1, slot2],
            "notes_for_human": "Offer times only inside the window they named. Replace default slots with real availability in that window.",
            "include_booking_link": False,
            "action": "DRAFT_FOR_APPROVAL",
        }
    if category in {"send_more_info", "how_does_this_work_busy"}:
        overview = f"\n\nOverview: {cfg['overview_link']}" if cfg["overview_link"] else ""
        extra = ""
        if category == "how_does_this_work_busy" or "cost" in reply.lower() or "process" in reply.lower():
            extra = "\n\nCost depends on the scope and how many new clients you're looking to take on, which we'd size together."
        body = (
            "Sure. We build and run cold email outreach for B2B companies: we research the companies most likely "
            "to need what you sell, write the outreach, run it from dedicated sending domains, and pass the "
            f"interested replies to your team.{extra}{overview}\n\n"
            f"Would {slot1} or {slot2} work to walk through how that would look for you?\n\n"
            f"Let me know and I'll send an invite over.\n\n{sender}"
        )
        return {
            "draft": body,
            "times_offered": [slot1, slot2],
            "notes_for_human": (qualification or {}).get("doubt_for_human") or "",
            "include_booking_link": False,
            "action": "DRAFT_FOR_APPROVAL",
        }
    if category == "pricing_question":
        return {
            "draft": (
                "Fair question. Cost depends on the scope and how many new accounts you're looking to take on, "
                f"so we'd size it on a short call.\n\nWould {slot1} or {slot2} work?\n\n"
                f"Let me know and I'll send an invite over.\n\n{sender}"
            ),
            "times_offered": [slot1, slot2],
            "notes_for_human": "Pricing replies stay supervised. Exact numbers stay on the call unless approved in settings.",
            "include_booking_link": False,
            "action": "DRAFT_FOR_APPROVAL",
        }
    if category in {"skeptical", "skeptical_whats_the_catch"} or "catch" in reply.lower():
        return {
            "draft": (
                "No catch. We're a paid service. We find the buyers most likely to need what you sell, run cold "
                "email outreach, and pass you the ones who reply interested.\n\n"
                f"Would {slot1} or {slot2} work?\n\nLet me know and I'll send an invite over.\n\n{sender}"
            ),
            "times_offered": [slot1, slot2],
            "notes_for_human": "",
            "include_booking_link": False,
            "action": "DRAFT_FOR_APPROVAL",
        }
    if category == "referral":
        return {
            "draft": (
                f"Thanks for letting me know, {name}.\n\n"
                f"Who would be the best person to speak with, and what is their email?\n\n{sender}"
                if "jason" not in reply.lower()
                else (
                    f"Thanks for letting me know, {name}.\n\n"
                    f"Jason, {name} mentioned you lead business development. Would {slot1} or {slot2} work for a brief intro?\n\n"
                    f"Let me know and I'll send an invite over.\n\n{sender}"
                )
            ),
            "times_offered": [slot1, slot2] if "jason" in reply.lower() else [],
            "notes_for_human": "Keep the referrer copied if they were on the thread. If the named person's address is unknown, ask for it.",
            "include_booking_link": False,
            "action": "DRAFT_FOR_APPROVAL",
        }
    if category == "referral_forwarded":
        return {
            "draft": (
                f"Glad they passed it along. Would {slot1} or {slot2} work?\n\n"
                f"Let me know and I'll send an invite over.\n\n{sender}"
            ),
            "times_offered": [slot1, slot2],
            "notes_for_human": "",
            "include_booking_link": False,
            "action": "DRAFT_FOR_APPROVAL",
        }

    # Default interested / qualified
    asked_link = "calendar" in reply.lower() or "booking link" in reply.lower()
    include_link = bool(cfg["booking_link"] and asked_link)
    link_line = f"\n\nIf easier, here is a link: {cfg['booking_link']}" if include_link else ""
    draft = (
        f"Sounds good. Would {slot1} or {slot2} work?{link_line}\n\n"
        f"Let me know and I'll send an invite over.\n\n{sender}"
    )
    notes = ""
    action = "DRAFT_FOR_APPROVAL"
    if verdict == "BORDERLINE_ASK":
        notes = (qualification or {}).get("doubt_for_human") or "Borderline fit. Review before approving."
        action = "DRAFT_FOR_APPROVAL_FLAG_DOUBT"
    return {
        "draft": draft,
        "times_offered": [slot1, slot2],
        "notes_for_human": notes,
        "include_booking_link": include_link,
        "action": action,
    }


def draft_reply(
    payload: dict[str, Any],
    classification: dict[str, Any],
    qualification: dict[str, Any] | None,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    load_env()
    cfg = sender_config()
    category = classification.get("category") or "interested"
    examples = match_examples(category)
    if dry_run:
        drafted = heuristic_draft(payload, classification, qualification)
    else:
        prompt = load_prompt("draft_reply.md")
        playbook = (Path(__file__).resolve().parents[1] / "docs" / "reply-playbook.md").read_text(encoding="utf-8")
        user = {
            "sender": cfg,
            "classification": classification,
            "qualification": qualification,
            "original_cold_email": payload.get("original_cold_email"),
            "prospect_reply": payload.get("prospect_reply"),
            "prospect": {
                "first_name": payload.get("from_name") or payload.get("first_name"),
                "title": payload.get("title"),
                "company": payload.get("company"),
            },
            "thread_context": payload.get("thread_context") or "",
            "few_shot_examples": examples,
        }
        result = chat(
            [
                {"role": "system", "content": prompt + "\n\nPlaybook:\n" + playbook},
                {"role": "user", "content": json.dumps(user, ensure_ascii=True)},
            ],
            json_mode=True,
            temperature=0.3,
        )
        drafted = result["json"] or heuristic_draft(payload, classification, qualification)

    issues = lint_draft(drafted.get("draft") or "", cfg["booking_link"], cfg["overview_link"])
    if issues and drafted.get("draft"):
        drafted["notes_for_human"] = (
            (drafted.get("notes_for_human") or "") + " Lint flags: " + ", ".join(issues)
        ).strip()
        drafted["lint_issues"] = issues
    drafted["matched_examples"] = [ex.get("id") for ex in examples]
    return drafted


def write_review_card(
    payload: dict[str, Any],
    classification: dict[str, Any],
    qualification: dict[str, Any] | None,
    drafted: dict[str, Any],
) -> dict[str, str]:
    ensure_output_dirs()
    company = str(payload.get("company") or "prospect")
    card_id = slug(f"{payload.get('message_id') or payload.get('thread_id') or company}-{classification.get('category')}")
    who_company = (qualification or {}).get("company") or {}
    card = {
        "card_id": card_id,
        "created_at": utc_now(),
        "status": "DRAFT_PENDING_APPROVAL" if drafted.get("draft") else "NO_DRAFT",
        "action": drafted.get("action"),
        "auto_send": False,
        "classification": classification,
        "qualification": qualification,
        "who": {
            "name": payload.get("from_name") or payload.get("first_name"),
            "title": payload.get("title"),
            "company": payload.get("company"),
            "domain": payload.get("domain") or who_company.get("domain"),
            "what_they_do": who_company.get("what_they_sell") or payload.get("website_scrape_summary") or "",
        },
        "original_cold_email": payload.get("original_cold_email"),
        "prospect_reply": payload.get("prospect_reply"),
        "draft": drafted.get("draft") or "",
        "times_offered": drafted.get("times_offered") or [],
        "notes_for_human": drafted.get("notes_for_human") or "",
        "block_recommendation": (qualification or {}).get("block_recommendation")
        or ("email" if classification.get("is_unsubscribe") else "none"),
        "thread_id": payload.get("thread_id"),
        "message_id": payload.get("message_id"),
        "from_email": payload.get("from_email"),
        "inbox": payload.get("inbox"),
        "matched_examples": drafted.get("matched_examples") or [],
        "lint_issues": drafted.get("lint_issues") or [],
        "approved": False,
    }
    json_path = DRAFTS / f"{card_id}.json"
    md_path = DRAFTS / f"{card_id}.md"
    write_json(json_path, card)
    md_path.write_text(render_card(card), encoding="utf-8")
    return {"json": str(json_path), "markdown": str(md_path), "card_id": card_id}


def main() -> int:
    parser = argparse.ArgumentParser(description="Draft a reply and write a review card")
    parser.add_argument("--input", required=True)
    parser.add_argument("--classification", default="")
    parser.add_argument("--qualification", default="")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    classification = json.loads(Path(args.classification).read_text(encoding="utf-8")) if args.classification else {
        "category": payload.get("category") or "interested",
        "is_unsubscribe": False,
        "is_auto_generated": False,
    }
    qualification = json.loads(Path(args.qualification).read_text(encoding="utf-8")) if args.qualification else None
    drafted = draft_reply(payload, classification, qualification, dry_run=args.dry_run)
    paths = write_review_card(payload, classification, qualification, drafted)
    print(json.dumps({"draft": drafted, "paths": paths}, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
