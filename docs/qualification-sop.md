# CCS Reply Agent: Prospect Qualification SOP

**Closing Clients System (CCS).** Run this the moment a positive or Interested cold email reply lands, **before** writing any draft. A positive reply tells you the person is curious. Whether their company can buy what you sell is a separate question, and plenty of Interested tags turn out to be the wrong buyer or someone asking for an offer you do not sell.

The sender in this repo is a B2B agency that builds and runs a cold email client acquisition system for other B2B companies. Every fit rule below is written for that offer. If you sell something different, rewrite `qualify-rules.md` and keep the same process.

---

## 1. What qualification decides

For each positive reply, qualification answers four questions and one match check:

| Question | What you want | Where the evidence comes from |
| :---- | :---- | :---- |
| **B2B fit** | The company sells to businesses, not consumers | Homepage, About page, case studies, "who we serve" sections |
| **Deal size / ACV** | One customer is plausibly worth at least $20K to $30K a year to them (many agencies set the bar at $30K to $40K) | Pricing pages, case studies, project descriptions, industry norms. Always labeled as an estimate |
| **Who can pay** | The company buys what you sell, and the person replying is a decision-maker or a credible path to one | Their title, who they copy or refer to, company size |
| **Deal-breakers** | Nothing on the hard-exclude list applies | Website, the reply itself |
| **Offer match** | They are asking for what you sell, not a different commercial arrangement | Their reply |

Sales-cycle length is **not** scored at the reply stage. Long cycles and procurement-heavy buyers are caught through the hard excludes (government buyers, bid-driven sellers).

---

## 2. Step by step

1. **Identify the offer that was actually emailed.** Read the campaign and the original email in the thread. If the offer is unknown, say UNKNOWN and return `BORDERLINE_ASK`. Never guess the offer.
2. **Classify the reply first** (see `reply-playbook.md`). Unsubscribe, hostile, out-of-office, bounce and auto-responder messages do not need qualification; they follow their own rules.
3. **Check the hard excludes** (section 3) against the reply and the company. If one matches, stop: `UNQUALIFIED`, one-sentence reason, block recommendation per the rule. No draft.
4. **Find the company domain.** Use the lead's website field if present. Otherwise use the domain of their email address, unless it is a personal mailbox (gmail, outlook, yahoo and similar), in which case run one web search for `[company] [person]` and use the official site. One search, not a research project.
5. **Scrape the website.**
   - Fetch the homepage. If it is empty or a script shell, try `/about`, `/about-us`, `/services` or `/what-we-do`.
   - Strip navigation, cookie banners, scripts and footers. Keep the visible text.
   - Save the text as `websiteContent` (cap it around 12,000 characters). Record the URL, HTTP status and whether the page was thin.
   - If the site is dead, parked or unreachable, do not invent what the company does. Mark `website_status: "dead"` or `"thin"` and lean `BORDERLINE_ASK`.
6. **Summarize what they sell and who they sell it to**, in one or two sentences, quoting or paraphrasing only what the site says. Estimate ACV from evidence and label the estimate.
7. **Check the personalization line** in the original email against what the site says. If the email pitched them as a type of business they are not, or named a buyer they do not sell to, flag `personalization_mismatch: true`. That flag is how targeting and copy problems get caught upstream.
8. **Check offer match.** If they asked for a commercial arrangement you do not offer (pay-per-lead, commission-only, success-fee-only, affiliate or rev share when you sell an engagement), that is `UNQUALIFIED`. Do not negotiate a different offer in the draft.
9. **Score** with exactly one of `QUALIFIED`, `BORDERLINE_ASK`, `UNQUALIFIED`, plus a one-sentence reason. No fake 1 to 100 scores.
10. **Decide the next move**: push for a call, ask a clarifying question, or politely pass / skip (section 5).

---

## 3. Hard excludes (UNQUALIFIED)

Treat these as `UNQUALIFIED` immediately. Default action is **skip with no reply**, and log the reason. Blocks are **recommendations** for the human to approve while the agent is supervised.

| Exclude | Notes | Block recommendation |
| :---- | :---- | :---- |
| Marketing, lead-gen or advertising agencies | Under-capitalized, heavily prospected, rarely a fit | Domain |
| Staffing, recruiting, talent agencies, RPO, crew placement | Commoditized, hard to differentiate | Domain |
| IT consulting, MSPs, MSSPs, managed security | Also competes with agencies selling outbound systems | Domain |
| Offshore / nearshore outsourced software development shops | A company whose product is outsourced engineering capacity | Domain |
| Government buyers, and sellers whose work comes mainly through public bids or procurement | Slow cycles, low spend, procurement-heavy | Domain |
| Defense and aerospace contractors selling into government programs | Procurement-driven | Domain |
| Lenders that are not asset-backed (unsecured lending, merchant cash advance), investors, PE / VC firms replying as capital providers | Wrong buyer | Domain |
| B2C / consumer-facing businesses (patient-facing clinics, residential services, local consumer franchises) | Not B2B | Domain |
| Clearly too small: solo operators, one-person shops, companies whose typical sale is clearly under the minimum ACV | Cannot fund an engagement | Domain |
| Thin per-location or commodity install models (office vending, breakroom services and similar) | Deal sizes too small | Domain |
| Success-fee-only, commission-only, pay-per-lead, rev share or affiliate demands | Offer mismatch | Email only |
| Prospect assumes you are an investor or PE firm with portfolio companies | Misread of the offer | None unless another rule applies |
| Abusive threads | Never argue | Email only |

**Buyer vs seller nuance.** Judge what the company *is*, not what it *buys*. A manufacturer that hires through staffing firms is fine; a staffing firm is the exclude. A company that buys IT services is fine; an MSP is the exclude. A title like "Head of Marketing" at an operating company does not make them an agency.

**Specialist nuance.** A specialized consulting or professional services firm with large deal sizes can be a fit. Generic, commoditized consulting is a weaker fit but is not an automatic exclude; if unsure, return `BORDERLINE_ASK` and say so.

**Shared domains.** Block a domain only when it belongs to one company. Franchise networks, umbrella brands and shared mail hosts get an address-level block.

---

## 4. Verdicts

| Verdict | When | Default next move |
| :---- | :---- | :---- |
| `QUALIFIED` | B2B, ACV plausibly at or above the minimum, a nameable buyer, no excludes, offer match | **Push for a call**: draft a short reply with specific times |
| `BORDERLINE_ASK` | One or more questions cannot be answered from public information, the site is thin, the offer match is fuzzy, or the reply is conditional ("maybe", "depends on the arrangements") without a hard exclude | Follow your BORDERLINE rule (below) |
| `UNQUALIFIED` | Any hard exclude, clearly too small, B2C, or a demand for an offer you do not sell | **Skip / politely pass**. No draft by default; tell the human why |

**BORDERLINE rule.** Pick one and write it in `qualify-rules.md`:

- **Book and size it on the call** (default). Calendars usually have room, and deal size, margin and capacity are easier to size live. Draft the reply, and put the doubt in the note beside the draft so the human can decide.
- **Ask one clarifying question.** Use this when the uncertainty is about what *they* want rather than who they are, for example "maybe, depends on the arrangements" or "sure, as long as it's not advertising". Ask one question, and do not add times yet.
- **Hold for me.** Use this when calls are expensive or the calendar is tight.

---

## 5. Next-move decision

| Situation | Next move |
| :---- | :---- |
| `QUALIFIED`, reply is a yes, "sure", "interested", asks for availability | Push for a call: offer specific times |
| `QUALIFIED`, asks how it works, pricing, references, process | Answer briefly and honestly, then push for a call |
| `QUALIFIED`, wants info by email only and says no time for a call | Answer in the email, add the optional overview link if configured, and offer times anyway in a low-pressure way |
| `BORDERLINE_ASK`, fit unclear but plausible | Draft anyway with the doubt flagged, per the BORDERLINE rule |
| `BORDERLINE_ASK`, unclear what they want | Ask one clarifying question |
| `UNQUALIFIED`, hard exclude | Skip, no reply, recommend block, log |
| `UNQUALIFIED`, offer mismatch (commission-only etc.) | Skip, no reply, recommend email-level block, log. Never counter-offer a different deal |
| `UNQUALIFIED`, but they asked a direct question and the human wants to close the loop | Optional polite pass, human-approved only: one or two lines, thank them, say it is not a fit, no pitch |

---

## 6. Output: structured JSON verdict

The qualification step returns JSON only (JSON mode on). Schema:

```json
{
  "verdict": "QUALIFIED | BORDERLINE_ASK | UNQUALIFIED",
  "reason": "One sentence why.",
  "next_move": "PUSH_FOR_CALL | ASK_CLARIFYING | POLITE_PASS | SKIP_NO_REPLY",
  "company": {
    "name": "Synthetic company name",
    "domain": "example-domain.example",
    "website_status": "ok | thin | dead | missing",
    "what_they_sell": "Short summary from the site, never invented.",
    "who_they_sell_to": "Buyer type from the site.",
    "b2b": true,
    "est_acv": "Estimate with the evidence behind it, or 'unknown'."
  },
  "person": {
    "name": "First name as in the thread",
    "title": "Title if known",
    "decision_maker": "yes | likely | no | unknown"
  },
  "checks": {
    "b2b_fit": "pass | fail | unknown",
    "deal_size": "pass | fail | unknown",
    "who_can_pay": "pass | fail | unknown",
    "deal_breakers": "none | <exclude name>",
    "offer_match": "pass | fail | unknown"
  },
  "hard_exclude": null,
  "block_recommendation": "none | email | domain",
  "personalization_mismatch": false,
  "doubt_for_human": null
}
```

Rules for the JSON:

- `reason` is one sentence grounded in evidence from the site or the reply.
- Estimates are labeled as estimates. If the site does not say, write `"unknown"`.
- `doubt_for_human` is filled for every `BORDERLINE_ASK`.
- `block_recommendation` is a recommendation. Nothing is blocked without human approval while supervised.

---

## 7. Qualification prompt (drop-in)

```text
You qualify positive replies to B2B cold email for an agency that builds and runs a cold email client acquisition system.

Inputs: the original email we sent, the prospect's reply, the company website text (websiteContent), and the fit rules in qualify-rules.md.

Steps:
1. Work out what the company sells and who it sells to, using only the website text and the reply. Never invent facts. If the site is dead or thin, say so.
2. Check the hard excludes. If one applies, verdict UNQUALIFIED.
3. Check B2B fit, estimated ACV against the minimum, whether the person can buy or reach the buyer, and whether they are asking for the offer we sell.
4. Choose exactly one verdict: QUALIFIED, BORDERLINE_ASK, UNQUALIFIED. Give a one-sentence reason.
5. Choose next_move: PUSH_FOR_CALL, ASK_CLARIFYING, POLITE_PASS or SKIP_NO_REPLY.
6. Flag personalization_mismatch if our original email described them wrongly.

Return JSON only, matching the verdict schema.
```

---

## 8. After qualification

- `QUALIFIED`: draft the reply using `reply-playbook.md`.
- `BORDERLINE_ASK`: draft (or ask the clarifying question), and put the doubt in the same note as the draft.
- `UNQUALIFIED`: do not draft. Tell the human "skip" plus the one-sentence reason and any block recommendation.

Show every result as a decision card in this order: **who they are and what they do**, **fit verdict with reason**, **what we sent**, **what they said**, **suggested reply with times**. Options: Approve, Edit, Skip, Skip and block.

Still never send without explicit human approval while draft-first mode is on.

---

## 9. Feedback loop

- Record every skip in a skip log: `date | company | domain | UNQUALIFIED | one-sentence reason | blocked: yes/no`.
- When a bad fit slips through, label it a **scoring miss** (facts were visible, rules were vague) or a **copy/targeting miss** (the company should not have been emailed, or the personalization line misdescribed them).
- Two or three misses of the same kind become a written rule in `qualify-rules.md`. The reply agent and any list-building prompts should read the same fit definition.
