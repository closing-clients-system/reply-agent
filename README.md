# CCS Reply Agent

Closing Clients System (CCS) plug-and-play Reply Agent for B2B cold email. Drop in an API key, connect your sequencer, and turn inbound replies into human-approval drafts.

## 1. What this agent does

On every inbound cold-email reply the agent:

1. Classifies the reply (interested, pricing, referral, unsubscribe, out of office, and the rest of the playbook).
2. Scrapes the prospect website when the reply could lead to a call.
3. Qualifies B2B fit, estimated ACV, buyer path, hard excludes, and offer match.
4. Drafts a high-converting reply using the 16 few-shot examples in `training/`.
5. Writes a human-approval card to `output/drafts/`.

Draft-first is the hard default. `AUTO_SEND=false` everywhere. Nothing is sent until you review the card and run a send with `--confirm-send`. Unsubscribes and DNCs never get a pitch or argument reply. They are routed to blocklist only, after you approve the block.

Default model path is OpenRouter (`deepseek/deepseek-v4-flash`, reasoning off, JSON mode). OpenAI (`gpt-4o-mini` or `gpt-4.1-mini`) is a one-line switch.

## 2. Five-minute setup

```bash
cp .env.example .env
python3 -m pip install -r requirements.txt
```

Edit `.env`:

1. Set `OPENROUTER_API_KEY` **or** set `LLM_PROVIDER=openai` and `OPENAI_API_KEY`.
2. Set `SENDER_FIRST_NAME`, `SENDER_COMPANY`, `HOME_TIME_ZONE`, `DEFAULT_SLOT_1`, and `DEFAULT_SLOT_2`.
3. Optionally set Smartlead, PlusVibe, or Instantly keys and `SEQUENCER`.
4. Leave `AUTO_SEND=false`.
5. Leave `BOOKING_LINK` blank unless you want a link used, and only when the prospect asks for one.

`--dry-run` works without keys so you can smoke-test the pipeline first.

## 3. Hand this repo to an AI agent

Paste this one line into Cursor, Claude Code, or Grok Bot:

```text
Read AGENTS.md and follow it exactly. You are the CCS Reply Agent: classify the inbound reply, scrape and qualify when needed, draft from the playbook and training examples, write the approval card to output/drafts/, keep AUTO_SEND=false, never reply to unsubscribes, and never send without --confirm-send.
```

`AGENTS.md` and `CLAUDE.md` are the same runbook.

## 4. Quickstart

```bash
python3 scripts/process_reply.py --input samples/interested-qualified.json --dry-run
```

Other samples:

```bash
python3 scripts/process_reply.py --input samples/pricing-question.json --dry-run
python3 scripts/process_reply.py --input samples/unsubscribe.json --dry-run
```

Review the Markdown card in `output/drafts/`. After you approve a draft:

```bash
python3 scripts/sequencer_client.py send --draft output/drafts/<card>.json --confirm-send
```

Webhook receiver (draft-only, never auto-sends):

```bash
python3 scripts/webhook_server.py
```

Set `WEBHOOK_SECRET` first. Point your sequencer webhook at `http://127.0.0.1:8787/webhook` and send the secret in `X-Webhook-Secret` or `Authorization: Bearer`.

## Repo map

| Path | Role |
| :---- | :---- |
| `docs/qualification-sop.md` | Fit rules, hard excludes, verdict JSON |
| `docs/reply-playbook.md` | Category handling, tone, times, draft-first |
| `docs/llm-and-sequencer-setup.md` | OpenRouter, OpenAI, PlusVibe, Smartlead, Instantly |
| `training/` | 16 verified anonymized examples |
| `prompts/` | Classify, qualify, draft |
| `scripts/process_reply.py` | End-to-end entrypoint |
| `scripts/sequencer_client.py` | Fetch, block, send with confirm flags |
| `output/drafts/` | Human-reviewable cards |

## Safety

- Unqualified leads are skipped by default. A polite pass is optional and human-approved only (`--polite-pass`).
- Specific time slots by default. No unsolicited calendar link.
- Instantly field names should be verified against current Instantly API v2 docs before going live.
- Never commit `.env` or paste keys into chat.
