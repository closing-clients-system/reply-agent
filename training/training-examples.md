# CCS Reply Agent: Training Examples

**Closing Clients System (CCS).** 16 end-to-end examples of how the reply agent handles real B2B cold email replies. Every example is synthetic: company names, domains, people and wording are invented or rewritten, but the situations, reply patterns and response shapes come from real cold email threads.

The sender throughout is **Alex at Northbeam Partners**, a B2B agency that builds and runs a cold email client acquisition system for other B2B companies. Times are illustrative; in production every slot is checked against real availability.

Each example shows: the original cold email, the prospect's reply, the website scrape summary, the qualification verdict, the drafted reply, and why the draft works. The same records are in `training-examples.jsonl` (one JSON object per line).

| # | Category | Verdict | Action |
| :---- | :---- | :---- | :---- |
| ex01 | interested_qualified | QUALIFIED | DRAFT_FOR_APPROVAL |
| ex02 | interested_unqualified | UNQUALIFIED | NO_DRAFT_SKIP |
| ex03 | send_more_info | QUALIFIED | DRAFT_FOR_APPROVAL |
| ex04 | how_does_this_work_busy | QUALIFIED | DRAFT_FOR_APPROVAL |
| ex05 | pricing_question | QUALIFIED | DRAFT_FOR_APPROVAL |
| ex06 | pricing_commission_only | UNQUALIFIED | NO_DRAFT_SKIP |
| ex07 | timing_later_window | QUALIFIED | DRAFT_FOR_APPROVAL |
| ex08 | not_now_circle_back | QUALIFIED | DRAFT_FOR_APPROVAL_AND_SET_REMINDER |
| ex09 | referral | QUALIFIED | DRAFT_FOR_APPROVAL_COPY_JASON_IF_ADDRESS_KNOWN |
| ex10 | referral_forwarded | QUALIFIED | DRAFT_FOR_APPROVAL |
| ex11 | skeptical_whats_the_catch | QUALIFIED | DRAFT_FOR_APPROVAL |
| ex12 | skeptical_ai_or_domain | QUALIFIED | DRAFT_FOR_APPROVAL |
| ex13 | unsubscribe | UNQUALIFIED | NO_REPLY_DO_NOT_CONTACT_AND_BLOCK_EMAIL |
| ex14 | out_of_office | NOT_APPLICABLE | NO_REPLY_NOTE_RETURN_DATE |
| ex15 | picked_a_time | QUALIFIED | DRAFT_FOR_APPROVAL_THEN_BOOK_AND_CONFIRM |
| ex16 | borderline_conditional | BORDERLINE_ASK | DRAFT_FOR_APPROVAL_FLAG_DOUBT |

---

## ex01: interested_qualified

**Prospect:** Daniel, Owner, Apex Industrial Coatings (apexindustrial.example)

**Original cold email**

```text
Subject: Daniel

Daniel,

If we could help you start conversations with plant managers at manufacturers planning facility upgrades through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> Sure

**Website scrape summary**

apexindustrial.example: industrial floor and protective coating contractor serving manufacturing plants, warehouses and food-processing facilities across three states. Lists multi-phase plant projects and repeat maintenance contracts with facility managers. B2B, project values look well above $30K (estimate from project descriptions and case studies).

**Qualification**

```json
{
  "verdict": "QUALIFIED",
  "reason": "B2B contractor selling large facility projects to plant and facility managers, no excludes.",
  "next_move": "PUSH_FOR_CALL",
  "block_recommendation": "none"
}
```

**Drafted reply**

```text
Sounds good. Would Tuesday at 12pm or Wednesday at 3:30pm ET work?

Let me know and I'll send an invite over.

Alex
```

**Why it works:** A one-word yes needs no re-pitch. Two specific times with a time zone make the next step a simple pick, and the invite line tells them what happens after they choose.

## ex02: interested_unqualified

**Prospect:** Lauren, Owner, Brightpath Staffing Group (brightpathstaffing.example)

**Original cold email**

```text
Subject: Lauren

Lauren,

If we could help you start conversations with operations leaders at distribution centers hiring seasonal staff through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> Yes, I'd be open to hearing more.

**Website scrape summary**

brightpathstaffing.example: staffing agency placing temporary warehouse, light industrial and administrative workers. Sells staffing services to employers.

**Qualification**

```json
{
  "verdict": "UNQUALIFIED",
  "reason": "Staffing agency, a hard exclude.",
  "next_move": "SKIP_NO_REPLY",
  "block_recommendation": "domain"
}
```

**Drafted reply**

_No draft. Action: NO_DRAFT_SKIP._

**Why it works:** A polite yes does not make a bad fit worth a call. The agent skips, logs the reason and recommends a domain block for the human to approve.

## ex03: send_more_info

**Prospect:** Priya, VP of Sales, Harborline Logistics (harborlinelogistics.example)

**Original cold email**

```text
Subject: Priya

Priya,

If we could help you start conversations with shippers importing consumer goods who are launching new product lines through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> Can you please send me more information about what you do?

**Website scrape summary**

harborlinelogistics.example: third-party logistics provider offering warehousing, fulfillment and freight for importers and consumer brands. B2B, recurring fulfillment contracts likely above $30K a year per client (estimate).

**Qualification**

```json
{
  "verdict": "QUALIFIED",
  "reason": "B2B 3PL with recurring contracts and a VP of Sales replying.",
  "next_move": "PUSH_FOR_CALL",
  "block_recommendation": "none"
}
```

**Drafted reply**

```text
Sure. We build and run cold email outreach for B2B companies: we research the shippers most likely to need a new logistics partner, write the outreach, run it from dedicated sending domains, and pass the interested replies to your team.

Would Thursday at 1pm or Friday at 11:30am ET work to walk through how that would look for you?

Let me know and I'll send an invite over.

Alex
```

**Why it works:** It answers the question in plain words and in their market's language, then still offers times so the thread moves toward a call instead of an email back-and-forth.

## ex04: how_does_this_work_busy

**Prospect:** Marcus, President, Ironwood CNC Solutions (ironwoodcnc.example)

**Original cold email**

```text
Subject: Marcus

Marcus,

If we could help you start conversations with owners of machine shops adding capacity through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> Yes it's exactly what we need... what's the plan / process. A bit busy for a meeting without context on the process, costs, etc.

**Website scrape summary**

ironwoodcnc.example: sells CNC machine monitoring software and installation to machine shops and contract manufacturers. B2B, annual software plus install deals plausibly $20K to $50K (estimate).

**Qualification**

```json
{
  "verdict": "QUALIFIED",
  "reason": "B2B software seller with a real buying question about process and cost.",
  "next_move": "PUSH_FOR_CALL",
  "block_recommendation": "none"
}
```

**Drafted reply**

```text
Sure. We start by mapping the machine shops that show signs of adding capacity, like new equipment, hiring on the floor or a plant expansion. Then we write and run cold email to the owners of those shops and pass you the ones who reply interested.

Cost depends on the scope and how many new clients you're looking to take on, which we'd size together.

Would Tuesday at 2pm or Wednesday at 11am ET work for a brief intro?

Let me know and I'll send an invite over.

Alex
```

**Why it works:** They said they won't meet without context, so the reply gives the process and explains what cost depends on, without dodging or quoting unapproved numbers, and still offers times.

## ex05: pricing_question

**Prospect:** Owen, Managing Partner, Keystone Fabrication (keystonefab.example)

**Original cold email**

```text
Subject: Owen

Owen,

If we could help you start conversations with purchasing managers at equipment makers sourcing custom metal parts through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> What's the cost would be the #1 question for me.

**Website scrape summary**

keystonefab.example: contract metal fabrication shop producing custom parts, frames and assemblies for equipment makers. B2B, repeat production orders likely above $30K per customer a year (estimate).

**Qualification**

```json
{
  "verdict": "QUALIFIED",
  "reason": "B2B fabricator with repeat orders, asking a direct pricing question.",
  "next_move": "PUSH_FOR_CALL",
  "block_recommendation": "none"
}
```

**Drafted reply**

```text
Fair question. Cost depends on the scope and how many new accounts you're looking to take on, so we'd size it on a short call.

Would Wednesday at 11:30am or Thursday at 1pm ET work?

Let me know and I'll send an invite over.

Alex
```

**Why it works:** It answers the pricing question directly instead of dodging it, says what the price depends on, leaves exact numbers for the call, and offers two times.

## ex06: pricing_commission_only

**Prospect:** Grant, CEO, Redstone Valve Supply (redstonevalve.example)

**Original cold email**

```text
Subject: Grant

Grant,

If we could help you start conversations with maintenance managers at processing plants buying industrial valves through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> I would pay for results, not for the effort to get them. No money up front.

**Website scrape summary**

redstonevalve.example: distributor of industrial valves and actuators to processing plants and utilities.

**Qualification**

```json
{
  "verdict": "UNQUALIFIED",
  "reason": "Demands results-only pricing with nothing upfront, which is not the engagement we sell.",
  "next_move": "SKIP_NO_REPLY",
  "block_recommendation": "email"
}
```

**Drafted reply**

_No draft. Action: NO_DRAFT_SKIP._

**Why it works:** Never negotiate a different offer in a reply. The agent skips, recommends an email-level block and tells the human why.

## ex07: timing_later_window

**Prospect:** Hannah, Director of Business Development, Bluecrest Automation (bluecrestautomation.example)

**Original cold email**

```text
Subject: Hannah

Hannah,

If we could help you start conversations with plant engineers at food and beverage manufacturers upgrading production lines through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> I'm traveling this week, next week would be better.

**Website scrape summary**

bluecrestautomation.example: industrial automation integrator delivering controls, robotics and line upgrades for food, beverage and packaging plants. B2B, capital projects well above $30K (estimate).

**Qualification**

```json
{
  "verdict": "QUALIFIED",
  "reason": "B2B integrator with large capital projects, still interested but traveling.",
  "next_move": "PUSH_FOR_CALL",
  "block_recommendation": "none"
}
```

**Drafted reply**

```text
No problem, next week works. Would Monday at 1pm or Tuesday at 11:30am ET work?

Let me know and I'll send an invite over.

Alex
```

**Why it works:** It respects the window they gave and offers times only inside it, with no pressure and no apology paragraph.

## ex08: not_now_circle_back

**Prospect:** Victor, Owner, Stonebridge Commercial Roofing (stonebridgecommercial.example)

**Original cold email**

```text
Subject: Victor

Victor,

If we could help you start conversations with property managers at commercial buildings planning roof replacement through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> Answer = YES. Follow up next year.

**Website scrape summary**

stonebridgecommercial.example: commercial roofing contractor for offices, retail centers and industrial buildings. B2B, replacement projects well above $30K (estimate).

**Qualification**

```json
{
  "verdict": "QUALIFIED",
  "reason": "B2B commercial contractor, positive but asked to reconnect next year.",
  "next_move": "PUSH_FOR_CALL",
  "block_recommendation": "none"
}
```

**Drafted reply**

```text
Sounds good, Victor. I'll check back in early January.

Alex
```

**Why it works:** They gave a clear later date, so the reply confirms it briefly instead of pushing for a call now, and the agent sets a dated reconnect reminder.

## ex09: referral

**Prospect:** Brandon, VP of Supply Chain, Clearwater Beverage Co-Packing (clearwatercopacking.example)

**Original cold email**

```text
Subject: Brandon

Brandon,

If we could help you start conversations with brand owners launching new canned or bottled drinks through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> Jason is over our Business Development. I assist, but this isn't really in my wheelhouse.

**Website scrape summary**

clearwatercopacking.example: beverage co-manufacturer and co-packer for drink brands and private label. B2B, production contracts well above $30K (estimate). Team page lists a VP of Sales and Business Development named Jason.

**Qualification**

```json
{
  "verdict": "QUALIFIED",
  "reason": "B2B co-packer with large contracts; the reply points to the business development owner.",
  "next_move": "PUSH_FOR_CALL",
  "block_recommendation": "none"
}
```

**Drafted reply**

```text
Thanks for letting me know, Brandon.

Jason, Brandon mentioned you lead business development. Would Tuesday at 2pm or Wednesday at 12pm ET work for a brief intro?

Let me know and I'll send an invite over.

Alex
```

**Why it works:** It thanks the referrer without pushing them, speaks directly to the right person, and offers times. If Jason's address is not known, the draft asks Brandon for the best contact instead.

## ex10: referral_forwarded

**Prospect:** Nina, Marketing and Partnerships Lead, Windy Ridge Cold Storage (windyridgecold.example)

**Original cold email**

```text
Subject: George

George,

If we could help you start conversations with food producers needing frozen storage capacity through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> Hi Alex, George passed your information along to me; I'd be happy to set up a call to learn more. Please let me know your availability.

**Website scrape summary**

windyridgecold.example: cold storage and frozen warehousing provider for food producers and distributors. B2B, recurring storage contracts likely above $30K a year (estimate).

**Qualification**

```json
{
  "verdict": "QUALIFIED",
  "reason": "B2B cold storage provider; the forwarded contact wants a call.",
  "next_move": "PUSH_FOR_CALL",
  "block_recommendation": "none"
}
```

**Drafted reply**

```text
Glad George passed it along. Would Tuesday at 1pm or Wednesday at 2pm ET work?

Let me know and I'll send an invite over.

Alex
```

**Why it works:** The forwarded contact is treated as the lead. A short nod to the referrer, no recap of the offer since they already have context, and two specific times.

## ex11: skeptical_whats_the_catch

**Prospect:** Ben, Producer, Lakeshore Commercial Insurance (lakeshorecommercial.example)

**Original cold email**

```text
Subject: Ben

Ben,

If we could help you start conversations with operators of multi-unit restaurant groups opening new locations through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> I'm always open to new business. If you can put me in front of an operator that's great, but what's the catch?

**Website scrape summary**

lakeshorecommercial.example: commercial insurance agency writing property, liability and workers' compensation coverage for restaurants and hospitality groups. B2B, multi-unit accounts plausibly worth $20K+ a year (estimate).

**Qualification**

```json
{
  "verdict": "QUALIFIED",
  "reason": "B2B commercial insurance for multi-unit operators, interested with a trust question.",
  "next_move": "PUSH_FOR_CALL",
  "block_recommendation": "none"
}
```

**Drafted reply**

```text
No catch. We're a paid service. We find multi-unit restaurant groups opening new locations, run cold email outreach to the operators, and pass you the ones who reply interested.

Terms are usually a set engagement built around a number of qualified opportunities, and we'd go through the details together.

Would Friday at 12pm or Monday at 2:30pm ET work?

Let me know and I'll send an invite over.

Alex
```

**Why it works:** It answers the trust question head on and honestly, explains what we do in their terms, gives the structure without quoting numbers, and offers times.

## ex12: skeptical_ai_or_domain

**Prospect:** Drew, Principal, Sogn Capital Advisors (sogncapital.example)

**Original cold email**

```text
Subject: Drew

Drew,

If we could help you start conversations with founders of profitable B2B companies considering a sale through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> Not sure why your email is coming from a different domain if the company is Northbeam Partners, but I'm assuming it's some kind of AI blast. Feel free to send over information on how you work, what you charge and any case studies.

**Website scrape summary**

sogncapital.example: boutique M&A advisory firm representing owners of lower middle-market B2B companies in sales and recapitalizations. B2B, fees on closed deals well above $30K (estimate).

**Qualification**

```json
{
  "verdict": "QUALIFIED",
  "reason": "B2B advisory firm with high-value mandates; skeptical but asking real questions.",
  "next_move": "PUSH_FOR_CALL",
  "block_recommendation": "none"
}
```

**Drafted reply**

```text
Fair point, Drew. The first email went out from one of our outreach domains, which we use to protect our main domain. A real person reads and answers every reply.

We build and run cold email outreach: we research the business owners most likely to be considering a sale, write the outreach, and pass you the owners who reply interested. Pricing depends on scope and how many new mandates you're looking to take on. Happy to share relevant examples on a call.

Would Wednesday at 1pm or Thursday at 11:30am ET work to go through it?

Alex
```

**Why it works:** It addresses the suspicion directly and honestly, answers the questions they asked without inventing case studies, and offers times without getting defensive.

## ex13: unsubscribe

**Prospect:** Travis, Operations Director, Decker Global Supply (deckerglobal.example)

**Original cold email**

```text
Subject: Travis

Travis,

If we could help you start conversations with procurement leads at manufacturers through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> We don't have a need for this. No need for further emails please.

**Website scrape summary**

Not needed for unsubscribe replies.

**Qualification**

```json
{
  "verdict": "UNQUALIFIED",
  "reason": "Asked for no further emails.",
  "next_move": "SKIP_NO_REPLY",
  "block_recommendation": "email"
}
```

**Drafted reply**

_No draft. Action: NO_REPLY_DO_NOT_CONTACT_AND_BLOCK_EMAIL._

**Why it works:** Removal requests get no reply at all. The address goes on the do-not-contact list and the sequencer blocklist, and the lead is marked unsubscribed.

## ex14: out_of_office

**Prospect:** Heather, Partner, Ridgeline CPA Group (ridgelinecpa.example)

**Original cold email**

```text
Subject: Heather

Heather,

If we could help you start conversations with owners of growing professional services firms through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> Automatic reply: I am out of the office through the 16th with limited access to email.

**Website scrape summary**

Not needed for auto-generated replies.

**Qualification**

```json
{
  "verdict": "NOT_APPLICABLE",
  "reason": "Auto-generated out-of-office message, not a human reply; qualification is skipped.",
  "next_move": "SKIP_NO_REPLY",
  "block_recommendation": "none"
}
```

**Drafted reply**

_No draft. Action: NO_REPLY_NOTE_RETURN_DATE._

**Why it works:** Out-of-office messages are not interest. The agent notes the return date and takes no action.

## ex15: picked_a_time

**Prospect:** Monica, VP of Sales, Atlas Tubular Products (atlastubular.example)

**Thread context:** Monica first replied "Absolutely". We offered Friday at 11am or Monday at 12pm ET. This is her answer.

**Original cold email**

```text
Subject: Monica

Monica,

If we could help you start conversations with project managers at energy and construction firms buying steel pipe through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> Monday works

**Website scrape summary**

atlastubular.example: distributor of steel pipe and tubular products to energy, construction and industrial projects. B2B, project orders well above $30K (estimate).

**Qualification**

```json
{
  "verdict": "QUALIFIED",
  "reason": "B2B distributor with large project orders; she accepted an offered time.",
  "next_move": "PUSH_FOR_CALL",
  "block_recommendation": "none"
}
```

**Drafted reply**

```text
Sounds good, sending the invite over for Monday at 12pm ET now.

Look forward to speaking.

Alex
```

**Why it works:** Once a time is picked, the reply only confirms the day, time and zone and says the invite is coming. No re-pitch.

## ex16: borderline_conditional

**Prospect:** Colin, Owner, Northgate Lab Services (northgatelab.example)

**Original cold email**

```text
Subject: Colin

Colin,

If we could help you start conversations with quality managers at food manufacturers needing third-party lab testing through cold email, would it be worth a brief intro?

Alex
Northbeam Partners
```

**Prospect reply**

> Perhaps, it depends on the arrangements.

**Website scrape summary**

northgatelab.example: accredited testing laboratory serving food, beverage and supplement manufacturers. B2B, recurring testing programs likely $20K+ per client a year (estimate, unclear from site).

**Qualification**

```json
{
  "verdict": "BORDERLINE_ASK",
  "reason": "Plausible B2B fit, but deal size is unclear and the reply is conditional on terms.",
  "next_move": "ASK_CLARIFYING",
  "block_recommendation": "none",
  "doubt_for_human": "Deal size unclear from the site; 'depends on the arrangements' may mean commission-only."
}
```

**Drafted reply**

```text
Understood. What kind of arrangements did you have in mind?

Alex
```

**Why it works:** The uncertainty is about what they want, so one clarifying question surfaces it before any times or pricing are discussed. If they come back with commission-only, it becomes an offer mismatch and a skip.
