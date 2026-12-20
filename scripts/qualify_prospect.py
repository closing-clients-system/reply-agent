#!/usr/bin/env python3
"""Scrape a prospect website and return a structured qualification verdict."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import load_env, load_prompt, prospect_domain, sender_config
from llm_client import LLMError, chat
from scrape_prospect import scrape_prospect

HARD_EXCLUDES = [
    ("staffing_agency", r"\b(staffing|recruiting|recruitment|talent agency|rpo|crew placement)\b", "domain"),
    ("marketing_agency", r"\b(marketing agency|lead[- ]gen(?:eration)? agency|advertising agency|ad agency)\b", "domain"),
    ("msp", r"\b(msp|mssp|managed service provider|managed security|it consulting)\b", "domain"),
    ("outsourced_dev", r"\b(offshore|nearshore).{0,40}(software|development|engineering)\b", "domain"),
    ("government", r"\b(government buyer|public bid|procurement[- ]driven|rfp[- ]driven)\b", "domain"),
    ("defense", r"\b(defense contractor|aerospace contractor|selling into government)\b", "domain"),
    ("capital_provider", r"\b(merchant cash advance|unsecured lend|private equity firm|venture capital firm)\b", "domain"),
    ("b2c", r"\b(patient-facing|residential services|consumer franchise|direct[- ]to[- ]consumer|b2c)\b", "domain"),
    ("too_small", r"\b(solo operator|one[- ]person shop|freelancer)\b", "domain"),
    ("commodity_install", r"\b(office vending|breakroom services)\b", "domain"),
]

OFFER_MISMATCH = re.compile(
    r"\b(commission[- ]only|success[- ]fee[- ]only|pay[- ]per[- ]lead|rev(?:enue)? share|affiliate|"
    r"no money up front|pay for results,? not|only if outcome based)\b",
    flags=re.I,
)


def _empty_verdict(**overrides: Any) -> dict[str, Any]:
    base = {
        "verdict": "BORDERLINE_ASK",
        "reason": "Not enough public information to score fit.",
        "next_move": "ASK_CLARIFYING",
        "company": {
            "name": "",
            "domain": "",
            "website_status": "missing",
            "what_they_sell": "unknown",
            "who_they_sell_to": "unknown",
            "b2b": None,
            "est_acv": "unknown",
        },
        "person": {"name": "", "title": "", "decision_maker": "unknown"},
        "checks": {
            "b2b_fit": "unknown",
            "deal_size": "unknown",
            "who_can_pay": "unknown",
            "deal_breakers": "none",
            "offer_match": "unknown",
        },
        "hard_exclude": None,
        "block_recommendation": "none",
        "personalization_mismatch": False,
        "doubt_for_human": "Website or offer details are incomplete.",
    }
    base.update(overrides)
    return base


def heuristic_qualify(payload: dict[str, Any], scrape: dict[str, Any]) -> dict[str, Any]:
    cfg = sender_config()
    reply = str(payload.get("prospect_reply") or "")
    website = str(scrape.get("websiteContent") or payload.get("website_content") or payload.get("website_scrape_summary") or "")
    blob = f"{website}\n{payload.get('company') or ''}\n{payload.get('title') or ''}"
    domain = scrape.get("domain") or prospect_domain(payload)
    name = str(payload.get("from_name") or payload.get("first_name") or "")
    company = str(payload.get("company") or "")
    title = str(payload.get("title") or "")

    result = _empty_verdict()
    result["company"]["name"] = company
    result["company"]["domain"] = domain
    result["company"]["website_status"] = scrape.get("website_status") or ("ok" if website else "missing")
    result["person"]["name"] = name
    result["person"]["title"] = title
    result["person"]["decision_maker"] = "likely" if title else "unknown"

    if OFFER_MISMATCH.search(reply):
        result.update(
            {
                "verdict": "UNQUALIFIED",
                "reason": "Demands results-only or commission-style pricing, which is not the engagement we sell.",
                "next_move": "SKIP_NO_REPLY",
                "hard_exclude": "offer_mismatch",
                "block_recommendation": "email",
                "doubt_for_human": None,
            }
        )
        result["checks"]["offer_match"] = "fail"
        result["checks"]["deal_breakers"] = "offer_mismatch"
        return result

    for exclude_name, pattern, block in HARD_EXCLUDES:
        if re.search(pattern, blob, flags=re.I):
            result.update(
                {
                    "verdict": "UNQUALIFIED",
                    "reason": f"Hard exclude matched: {exclude_name.replace('_', ' ')}.",
                    "next_move": "SKIP_NO_REPLY",
                    "hard_exclude": exclude_name,
                    "block_recommendation": block,
                    "doubt_for_human": None,
                }
            )
            result["checks"]["deal_breakers"] = exclude_name
            result["company"]["b2b"] = exclude_name != "b2c"
            result["checks"]["b2b_fit"] = "fail" if exclude_name == "b2c" else "pass"
            return result

    if website:
        summary = website.strip().split("\n")[0][:280]
        result["company"]["what_they_sell"] = summary
        result["company"]["who_they_sell_to"] = "Business buyers named on the site" if re.search(r"\bB2B\b|manufactur|plant|facility|wholesale|distributor", website, flags=re.I) else "unknown"
        b2b = bool(re.search(r"\bB2B\b|businesses|manufactur|industrial|commercial|wholesale|plants?\b", website, flags=re.I))
        result["company"]["b2b"] = b2b
        result["checks"]["b2b_fit"] = "pass" if b2b else "unknown"
        acv_hit = re.search(r"\$?\s?(\d{2,3})\s?K", website, flags=re.I)
        if acv_hit or re.search(r"well above \$30K|above \$30K|\$20K", website, flags=re.I):
            result["company"]["est_acv"] = "Estimate from site evidence: plausibly at or above the minimum ACV."
            result["checks"]["deal_size"] = "pass"
        else:
            result["company"]["est_acv"] = "unknown"
            result["checks"]["deal_size"] = "unknown"
        result["checks"]["who_can_pay"] = "pass" if title else "unknown"
        result["checks"]["offer_match"] = "pass"

        conditional = bool(re.search(r"\b(maybe|perhaps|depends on the arrangements|as long as)\b", reply, flags=re.I))
        thin = result["company"]["website_status"] in {"thin", "dead", "missing"}
        if conditional:
            result.update(
                {
                    "verdict": "BORDERLINE_ASK",
                    "reason": "Plausible fit, but the reply is conditional on terms.",
                    "next_move": "ASK_CLARIFYING",
                    "doubt_for_human": "Reply is conditional; confirm they want the engagement we sell.",
                }
            )
            return result
        if thin or not b2b or result["checks"]["deal_size"] == "unknown":
            result.update(
                {
                    "verdict": "BORDERLINE_ASK",
                    "reason": "Fit is plausible but one or more checks are unknown from public information.",
                    "next_move": "PUSH_FOR_CALL" if cfg["borderline_rule"] == "book_and_size" else "ASK_CLARIFYING",
                    "doubt_for_human": "Website is thin or ACV / B2B fit is not fully evidenced.",
                }
            )
            return result
        result.update(
            {
                "verdict": "QUALIFIED",
                "reason": "B2B seller with evidenced deal size at or above the minimum, no hard excludes.",
                "next_move": "PUSH_FOR_CALL",
                "doubt_for_human": None,
            }
        )
        return result

    result.update(
        {
            "verdict": "BORDERLINE_ASK",
            "reason": "Website text is missing, so fit cannot be confirmed.",
            "next_move": "ASK_CLARIFYING",
            "doubt_for_human": "No website content was available. Do not invent what the company does.",
        }
    )
    result["company"]["website_status"] = scrape.get("website_status") or "missing"
    return result


def qualify_prospect(payload: dict[str, Any], *, dry_run: bool = False, skip_scrape: bool = False) -> dict[str, Any]:
    load_env()
    domain = prospect_domain(payload)
    provided = str(
        payload.get("website_content")
        or payload.get("websiteContent")
        or payload.get("website_scrape_summary")
        or ""
    )
    if skip_scrape:
        scrape = {
            "domain": domain,
            "website_status": "ok" if provided else "missing",
            "websiteContent": provided,
            "pages": [],
            "source": "provided" if provided else "skipped",
        }
    else:
        scrape = scrape_prospect(domain or str(payload.get("website") or ""), provided_text=provided, dry_run=dry_run)

    if dry_run:
        verdict = heuristic_qualify(payload, scrape)
        verdict["scrape"] = {
            "website_status": scrape.get("website_status"),
            "source": scrape.get("source"),
            "chars": len(scrape.get("websiteContent") or ""),
        }
        return verdict

    prompt = load_prompt("qualify.md")
    sop_path = Path(__file__).resolve().parents[1] / "docs" / "qualification-sop.md"
    sop = sop_path.read_text(encoding="utf-8") if sop_path.exists() else ""
    user = {
        "original_cold_email": payload.get("original_cold_email") or "",
        "prospect_reply": payload.get("prospect_reply") or "",
        "company": payload.get("company") or "",
        "person": {
            "name": payload.get("from_name") or payload.get("first_name") or "",
            "title": payload.get("title") or "",
            "email_domain": domain,
        },
        "websiteContent": (scrape.get("websiteContent") or "")[:12000],
        "website_status": scrape.get("website_status"),
        "min_acv_usd": sender_config()["min_acv_usd"],
        "offer": f"{sender_config()['company']} builds and runs a cold email client acquisition system for B2B companies.",
    }
    try:
        result = chat(
            [
                {"role": "system", "content": prompt + "\n\n" + sop},
                {"role": "user", "content": json.dumps(user, ensure_ascii=True)},
            ],
            json_mode=True,
            temperature=0.2,
        )
    except LLMError:
        raise
    verdict = result["json"] or {}
    if "verdict" not in verdict:
        verdict = heuristic_qualify(payload, scrape)
        verdict["doubt_for_human"] = "Model JSON was incomplete; heuristic fallback used. Review before acting."
    verdict["scrape"] = {
        "website_status": scrape.get("website_status"),
        "source": scrape.get("source"),
        "chars": len(scrape.get("websiteContent") or ""),
    }
    return verdict


def main() -> int:
    parser = argparse.ArgumentParser(description="Qualify a prospect from an inbound reply JSON")
    parser.add_argument("--input", required=True, help="Path to inbound reply JSON")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-scrape", action="store_true")
    args = parser.parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    verdict = qualify_prospect(payload, dry_run=args.dry_run, skip_scrape=args.skip_scrape)
    print(json.dumps(verdict, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
