#!/usr/bin/env python3
"""End-to-end CCS Reply Agent: classify, qualify, draft, write an approval card."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import (
    append_skip_log,
    load_env,
    load_json,
    load_prompt,
    prospect_domain,
    utc_now,
)
from draft_reply import draft_reply, write_review_card
from llm_client import LLMError, chat, provider_config
from qualify_prospect import qualify_prospect

NO_QUALIFY = {
    "unsubscribe",
    "not_interested",
    "out_of_office",
    "auto_responder",
    "bounce",
}


def heuristic_classify(payload: dict[str, Any]) -> dict[str, Any]:
    text = str(payload.get("prospect_reply") or payload.get("body") or "").strip()
    lowered = text.lower()
    subject = str(payload.get("subject") or "").lower()
    blob = f"{subject}\n{lowered}"

    def result(category: str, action: str, urgency: str, reason: str, **flags: Any) -> dict[str, Any]:
        data = {
            "category": category,
            "urgency": urgency,
            "action_needed": action,
            "needs_qualification": action in {"QUALIFY_THEN_DRAFT", "DRAFT_CONFIRMATION"},
            "is_auto_generated": False,
            "is_unsubscribe": False,
            "reason": reason,
        }
        data.update(flags)
        return data

    if re.search(r"\b(undeliverable|delivery failure|mail delivery failed|returned mail|bounce)\b", blob):
        return result("bounce", "NO_REPLY_MARK", "low", "Delivery failure notice.", is_auto_generated=True, needs_qualification=False)
    if re.search(r"\b(out of (the )?office|automatic reply|auto[- ]reply|away until|returning on)\b", blob):
        return result("out_of_office", "NO_REPLY_NOTE", "low", "Out of office auto-reply.", is_auto_generated=True, needs_qualification=False)
    if re.search(r"\b(no longer with|challenge[- ]response|verify you are human|inbox is no longer monitored)\b", blob):
        return result("auto_responder", "NO_REPLY_NOTE", "low", "Auto-responder or left-company notice.", is_auto_generated=True, needs_qualification=False)
    if re.search(
        r"\b(unsubscribe|take me off|remove me|stop emailing|do not contact|don't contact|no need for further emails|no further emails|leave me alone)\b",
        blob,
    ) or re.search(r"\b(fuck|scam|harass)\b", blob):
        return result(
            "unsubscribe",
            "NO_REPLY_BLOCK",
            "high",
            "Removal request or hostile reply. No pitch, no argument.",
            is_unsubscribe=True,
            needs_qualification=False,
        )
    if re.search(r"\b(not interested|no thanks|no thank you)\b", blob) and "further email" not in blob:
        return result("not_interested", "NO_REPLY_MARK", "low", "Polite not interested.", needs_qualification=False)
    if re.search(r"\b(commission[- ]only|no money up front|pay for results|success[- ]fee|pay[- ]per[- ]lead|outcome based)\b", blob):
        return result("pricing_commission_only", "QUALIFY_THEN_DRAFT", "medium", "Offer mismatch language.")
    if re.search(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday).{0,12}works\b", blob) or re.search(
        r"\b(either works|that works|works for me)\b", blob
    ):
        return result("picked_a_time", "DRAFT_CONFIRMATION", "high", "Prospect picked a time.")
    if re.search(r"\b(follow up next year|circle back|next quarter|reach out in)\b", blob):
        return result("not_now_circle_back", "QUALIFY_THEN_DRAFT", "low", "Asked to reconnect later.")
    if re.search(r"\b(next week|traveling|two weeks|2 weeks|later this month)\b", blob):
        return result("timing_later_window", "QUALIFY_THEN_DRAFT", "medium", "Named a later window.")
    if re.search(r"\b(passed (your|this)|forwarded|george passed)\b", blob) or "passed your information" in blob:
        return result("referral_forwarded", "QUALIFY_THEN_DRAFT", "medium", "Forwarded contact replied.")
    if re.search(r"\b(wheelhouse|talk to|connect with|not the right person|over our)\b", blob):
        return result("referral", "QUALIFY_THEN_DRAFT", "medium", "Referral or wrong person.")
    if re.search(r"\b(what's the catch|whats the catch|case studies|is this ai|ai blast|different domain|how did you get)\b", blob):
        return result("skeptical", "QUALIFY_THEN_DRAFT", "medium", "Skeptical or trust question.")
    if re.search(r"\b(cost|price|pricing|fee structure|how much|what do you charge)\b", blob):
        return result("pricing_question", "QUALIFY_THEN_DRAFT", "medium", "Pricing question.")
    if re.search(r"\b(more information|more info|how does this work|what's the plan|whats the plan|process|send over information)\b", blob):
        category = "how_does_this_work_busy" if "busy" in blob or "process" in blob else "send_more_info"
        return result(category, "QUALIFY_THEN_DRAFT", "medium", "Asked for information or process.")
    if re.search(r"\b(maybe|perhaps|depends on the arrangements)\b", blob):
        return result("borderline_conditional", "QUALIFY_THEN_DRAFT", "medium", "Conditional interest.")
    if re.search(r"\b(sure|yes|interested|intrigued|absolutely|definitely|happy to|love to|open to)\b", blob) or len(text.split()) <= 4:
        return result("interested", "QUALIFY_THEN_DRAFT", "medium", "Positive or short yes.")
    return result("unusual", "FLAG_HUMAN", "medium", "Could not classify confidently.", needs_qualification=False)


def classify_reply(payload: dict[str, Any], *, dry_run: bool = False) -> dict[str, Any]:
    if dry_run:
        return heuristic_classify(payload)
    prompt = load_prompt("classify.md")
    user = {
        "subject": payload.get("subject"),
        "original_cold_email": payload.get("original_cold_email"),
        "prospect_reply": payload.get("prospect_reply") or payload.get("body"),
        "thread_context": payload.get("thread_context") or "",
        "sequencer_label": payload.get("sequencer_label") or "",
    }
    try:
        result = chat(
            [
                {"role": "system", "content": prompt},
                {"role": "user", "content": json.dumps(user, ensure_ascii=True)},
            ],
            json_mode=True,
        )
        classified = result["json"] or {}
        if classified.get("category"):
            return classified
    except LLMError:
        raise
    return heuristic_classify(payload)


def process_payload(
    payload: dict[str, Any],
    *,
    dry_run: bool = False,
    skip_scrape: bool = False,
    polite_pass: bool = False,
) -> dict[str, Any]:
    load_env()
    if not dry_run:
        try:
            if not provider_config().get("api_key"):
                dry_run = True
        except LLMError:
            dry_run = True
    classification = classify_reply(payload, dry_run=dry_run)
    qualification = None
    category = classification.get("category")

    if classification.get("needs_qualification") and category not in NO_QUALIFY:
        qualification = qualify_prospect(payload, dry_run=dry_run, skip_scrape=skip_scrape or dry_run)
        if category == "interested" and qualification.get("verdict") == "QUALIFIED":
            classification["category"] = "interested_qualified"
        elif category == "interested" and qualification.get("verdict") == "UNQUALIFIED":
            classification["category"] = "interested_unqualified"
        elif category == "pricing_commission_only" or qualification.get("hard_exclude") == "offer_mismatch":
            qualification["verdict"] = "UNQUALIFIED"
            qualification["next_move"] = "SKIP_NO_REPLY"
            qualification["block_recommendation"] = qualification.get("block_recommendation") or "email"

    drafted = draft_reply(payload, classification, qualification, dry_run=dry_run)

    if (
        polite_pass
        and qualification
        and qualification.get("verdict") == "UNQUALIFIED"
        and not classification.get("is_unsubscribe")
    ):
        sender = payload.get("sender_first_name")
        from common import sender_config

        first = sender_config()["first_name"]
        drafted = {
            "draft": f"Thanks for the reply. This is not a fit on our side.\n\n{first}",
            "times_offered": [],
            "notes_for_human": "Optional polite pass. Human-approved only. No pitch.",
            "action": "DRAFT_POLITE_PASS",
            "matched_examples": [],
        }

    paths = write_review_card(payload, classification, qualification, drafted)

    if (qualification and qualification.get("verdict") == "UNQUALIFIED") or classification.get("is_unsubscribe") or not drafted.get("draft"):
        append_skip_log(
            " | ".join(
                [
                    utc_now(),
                    str(payload.get("company") or ""),
                    prospect_domain(payload),
                    str((qualification or {}).get("verdict") or classification.get("category")),
                    str((qualification or {}).get("reason") or classification.get("reason") or ""),
                    "blocked: pending_human",
                ]
            )
        )

    return {
        "classification": classification,
        "qualification": qualification,
        "draft": drafted,
        "paths": paths,
        "auto_send": False,
        "sent": False,
    }


def load_input(path: Path) -> dict[str, Any]:
    data = load_json(path)
    if "prospect_reply" not in data and "body" in data:
        data["prospect_reply"] = data["body"]
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description="Process one inbound cold-email reply into a draft card")
    parser.add_argument("--input", required=True, help="Inbound reply JSON")
    parser.add_argument("--dry-run", action="store_true", help="Skip live LLM and live scrape; never send")
    parser.add_argument("--skip-scrape", action="store_true")
    parser.add_argument("--polite-pass", action="store_true", help="Optional human-requested polite pass for unqualified leads")
    parser.add_argument("--confirm-send", action="store_true", help="Rejected here. Use sequencer_client.py after approval.")
    args = parser.parse_args()

    if args.confirm_send:
        print("process_reply.py never sends. Approve the card, then run sequencer_client.py with --confirm-send.", file=sys.stderr)
        return 2

    payload = load_input(Path(args.input))
    result = process_payload(
        payload,
        dry_run=args.dry_run,
        skip_scrape=args.skip_scrape,
        polite_pass=args.polite_pass,
    )
    summary = {
        "card_id": result["paths"]["card_id"],
        "markdown": result["paths"]["markdown"],
        "json": result["paths"]["json"],
        "category": result["classification"].get("category"),
        "action": result["draft"].get("action"),
        "verdict": (result["qualification"] or {}).get("verdict"),
        "has_draft": bool(result["draft"].get("draft")),
        "sent": False,
        "auto_send": False,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
