# CCS Reply Agent: LLM Providers and Sequencer Integrations

**Closing Clients System (CCS).** Integration specs for the reply agent: which language model provider to use, and how to read threads and send approved replies in Smartlead, PlusVibe and Instantly.

Two rules apply everywhere:

- **Draft first.** The agent writes drafts for human approval. It never calls a send endpoint until a human approves that specific draft. `AUTO_SEND=false` is the default.
- **No hardcoded secrets.** Every key, workspace ID and webhook URL comes from environment variables or a secret store. Never print, log or commit them.

---

## 1. LLM providers (dual support)

Set `LLM_PROVIDER` to `openrouter` (default) or `openai`.

| Setting | OpenRouter (default) | OpenAI |
| :---- | :---- | :---- |
| `LLM_PROVIDER` | `openrouter` | `openai` |
| API key env var | `OPENROUTER_API_KEY` | `OPENAI_API_KEY` |
| Base URL | `https://openrouter.ai/api/v1` | `https://api.openai.com/v1` |
| Model env var | `OPENROUTER_MODEL` | `OPENAI_MODEL` |
| Default model | `deepseek/deepseek-v4-flash` | `gpt-4o-mini` (or `gpt-4.1-mini`) |
| Endpoint | `POST /chat/completions` | `POST /chat/completions` |
| Auth header | `Authorization: Bearer $OPENROUTER_API_KEY` | `Authorization: Bearer $OPENAI_API_KEY` |
| JSON output | `response_format: {"type": "json_object"}` | `response_format: {"type": "json_object"}` |
| Reasoning | Off | Not applicable |

Both providers speak the OpenAI chat-completions format, so one client can serve both by switching base URL, key and model.

OpenRouter chat completions URL used by `scripts/llm_client.py`:

`https://openrouter.ai/api/v1/chat/completions`

### Example `.env.example` (placeholders only)

```dotenv
# LLM
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=
OPENROUTER_MODEL=deepseek/deepseek-v4-flash
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini

# Safety
AUTO_SEND=false

# Sequencer (set the ones you use)
SEQUENCER=plusvibe            # plusvibe | smartlead | instantly
PLUSVIBE_API_KEY=
PLUSVIBE_WORKSPACE_ID=
SMARTLEAD_API_KEY=
INSTANTLY_API_KEY=

# Optional
BOOKING_LINK=
OVERVIEW_LINK=
HOME_TIME_ZONE=America/New_York
```

### Request shape

OpenRouter, qualification step (JSON mode, reasoning off):

```json
{
  "model": "deepseek/deepseek-v4-flash",
  "messages": [
    {"role": "system", "content": "<qualification prompt from qualification-sop.md>"},
    {"role": "user", "content": "<original email, prospect reply, websiteContent, fit rules>"}
  ],
  "response_format": {"type": "json_object"},
  "reasoning": {"enabled": false},
  "temperature": 0.2
}
```

OpenAI, same call:

```json
{
  "model": "gpt-4o-mini",
  "messages": [
    {"role": "system", "content": "<qualification prompt>"},
    {"role": "user", "content": "<inputs>"}
  ],
  "response_format": {"type": "json_object"},
  "temperature": 0.2
}
```

Notes:

- The drafting step can return JSON too, for example `{"draft": "...", "times_offered": [...], "notes_for_human": "..."}`, so the card renderer gets structured fields.
- Validate every JSON response against the schema in `qualification-sop.md`. On invalid JSON, retry once with a "return valid JSON only" reminder, then flag for the human.
- Run a lint pass on every draft before showing it: reject em dashes, "quick call", "Hey/Hi/Hello" openers, more than one question, leftover template variables, and any link not configured in settings.
- Keep website text capped (about 12,000 characters) to control cost. A low-cost model keeps each reply to a few cents.
- If the chosen provider returns an auth or quota error, stop and report it. Do not silently switch providers unless `LLM_FALLBACK=true` is set.
- `--dry-run` skips live LLM calls and uses the local classifier, qualifier and few-shot draft templates so you can smoke-test without keys.

---

## 2. Common integration flow

1. **Trigger.** A sequencer webhook for replies (or positive / interested category updates), or the backstop scan of the sequencer inbox every 30 to 60 minutes in business hours.
2. **Dedupe.** Ignore events already handled (store message IDs). Ignore test events.
3. **Fetch thread.** Pull the full conversation, oldest first, from the same inbox.
4. **Classify and qualify.** Auto-generated messages follow their own rules. Human replies get the website scrape and qualification.
5. **Draft.** Write the reply and check real availability for times.
6. **Card.** Show who they are, verdict, what we sent, what they said, and the draft. Wait for Approve, Edit, Skip, or Skip and block.
7. **Send after approval.** Recheck the live thread first, then send in the same thread from the same inbox. Sending requires `--confirm-send`.
8. **Update.** Mark handled, update labels, store held slots, log skips and blocks.

Webhook receivers should return a 2xx quickly and process asynchronously. Never log webhook URLs or signing secrets.

`scripts/webhook_server.py` validates `WEBHOOK_SECRET`, saves the payload to `output/inbox/`, and invokes `process_reply.py` in draft-only mode. It never auto-sends.

---

## 3. PlusVibe

| Item | Value |
| :---- | :---- |
| Base URL | `https://api.plusvibe.ai/api/v1` |
| Auth | Header `x-api-key: $PLUSVIBE_API_KEY` |
| Workspace | `workspace_id=$PLUSVIBE_WORKSPACE_ID` on every call (query parameter) |
| User agent | PlusVibe sits behind Cloudflare, which can block non-browser clients. Send a normal browser `User-Agent` header |

**Read threads**

- `GET /unibox/threads?workspace_id=...`: conversations in the inbox. `latest_message_type=received` lists threads where the lead spoke last. Filter by `label` (for example Interested) to narrow.
- `GET /unibox/emails?workspace_id=...&thread_id=...`: full messages in one thread.
- Use the latest message `id` as `reply_to_id`.

**Send an approved reply**

`POST /unibox/emails/reply?workspace_id=$PLUSVIBE_WORKSPACE_ID`

```json
{
  "reply_to_id": "<id of the latest message in the thread>",
  "subject": "Re: <original subject>",
  "from": "<sending inbox address>",
  "to": "<prospect address>",
  "cc": "<optional, comma-separated>",
  "body": "Sounds good. Would Tuesday at 12pm or Wednesday at 3:30pm ET work?<br><br>Let me know and I'll send an invite over.<br><br>Alex"
}
```

- `body` is HTML. The unibox collapses default paragraph margins, so separate paragraphs with `<br><br>`. Bare `<p>` tags render as one block.
- Keep `Re: ` in the subject so the reply stays in the same thread.
- Optional scheduling: `scheduled_at` (`YYYY-MM-DDTHH:mm`) and `schedule_tz` (default UTC). Scheduled replies can be cancelled with `POST /unibox/emails/cancel-scheduled` before they send. One scheduled reply per conversation at a time.
- Success returns `{status, id}` for an immediate send.

**Triggers and blocks**

- PlusVibe webhooks can fire on `ALL_POSITIVE_REPLIES`, including delivery to a Slack channel, with options to ignore out-of-office and automatic replies. PlusVibe rejects a second hook in the same workspace with the same destination URL, and hooks have no update API, so recreate a hook to change its campaign list.
- Add unsubscribes and hard excludes to the workspace blocklist (email or domain) after human approval.

---

## 4. Smartlead

| Item | Value |
| :---- | :---- |
| Base URL | `https://server.smartlead.ai/api/v1` |
| Auth | `api_key=$SMARTLEAD_API_KEY` query parameter (some setups also accept an `X-API-Key` header) |
| Workspaces | No workspaces; agencies separate clients with `client_id` sub-accounts |

**Read threads**

- `POST /master-inbox/inbox-replies`: main reply feed, `limit` 1 to 20. Add `fetch_message_history=true` to include bodies. Rows carry `email_lead_map_id`, `email_lead_id`, `email_campaign_id`, `lead_category_id`.
- `GET /campaigns/{campaign_id}/leads/{lead_id}/message-history`: full thread. Take `email_stats_id` from the history (or inbox row); it is required to reply.

**Send an approved reply**

`POST /campaigns/{campaign_id}/reply-email-thread`

```json
{
  "email_stats_id": "<stats id of the message being replied to>",
  "email_body": "<p>Sounds good. Would Tuesday at 12pm or Wednesday at 3:30pm ET work?</p><p>Let me know and I'll send an invite over.</p><p>Alex</p>",
  "cc": "<optional>"
}
```

- Required: `email_stats_id`, `email_body`. Optional: `to_email`, `cc`, `bcc`, `scheduled_time`, `add_signature`, `attachments`.
- Success message: "Email added to the queue, will be sent out soon!" Treat it as queued, then confirm it appears in the thread.

**Triggers, labels and blocks**

- Webhooks: `POST /webhook/create` with `event_type_map`. Useful events: `EMAIL_REPLY`, `LEAD_CATEGORY_UPDATED` (with `category_id_map` for Interested / Meeting Request), `LEAD_UNSUBSCRIBED`, `EMAIL_BOUNCE`. Test events include `"is_test": true`; ignore them. Signing secrets are supported for verification.
- Labels: `PATCH /master-inbox/update-category` with `email_lead_map_id` and `category_id`.
- Unsubscribe: `POST /leads/{lead_id}/unsubscribe` (global) or `POST /campaigns/{id}/leads/{lead_id}/unsubscribe`.
- Block list: `POST /leads/add-domain-block-list` with `domain_block_list` (accepts domains or emails), after human approval.

---

## 5. Instantly

| Item | Value |
| :---- | :---- |
| Base URL | `https://api.instantly.ai/api/v2` |
| Auth | Header `Authorization: Bearer $INSTANTLY_API_KEY` |
| Keys | Usually one API key per client workspace; label each key by client |

**Read threads**

- `GET /emails?limit=50&email_type=received&sort_order=desc`: recent received emails. Each item carries `id`, `thread_id`, `eaccount` (the receiving inbox), `lead`, `subject`, `from_address_email`, `i_status` (interest status) and a body.
- `GET /emails?thread_id=...` or filter by `lead` to pull the full conversation.

**Send an approved reply**

`POST /emails/reply`

```json
{
  "reply_to_uuid": "<id of the email being replied to>",
  "eaccount": "<receiving inbox address>",
  "subject": "Re: <original subject>",
  "body": {"text": "Sounds good. Would Tuesday at 12pm or Wednesday at 3:30pm ET work?\n\nLet me know and I'll send an invite over.\n\nAlex"}
}
```

- `body` accepts `text` and/or `html`. Add `cc_address_email_list` when others were copied.
- **Verify Instantly endpoints against the current Instantly API v2 docs before going live.** Field names and paths change between API versions. `scripts/sequencer_client.py` implements the shapes above and prints a reminder when Instantly is selected.

**Triggers, labels and blocks**

- Instantly webhooks can fire on reply received and on lead interest status changes (for example Interested). Some plans limit webhooks; the backstop poll of `GET /emails` covers that.
- Update a lead's interest status through the leads endpoints after handling.
- Add unsubscribes to the block list (`POST /block-lists-entries`) after human approval.

---

## 6. Draft-first implementation checklist

- [ ] Drafts are stored with the thread ID, the message ID being replied to, the draft body and the checked times.
- [ ] The send function refuses to run unless `--confirm-send` is passed for that specific draft.
- [ ] `AUTO_SEND` defaults to `false`.
- [ ] Right before sending, refetch the thread and abort if a newer message exists.
- [ ] Handled message IDs are stored so one inbound never gets two replies.
- [ ] Blocks, unsubscribes and cancellations also wait for approval while supervised.
- [ ] Keys are read from environment variables only and never printed.
- [ ] Unsubscribes and DNCs never receive a reply. Route them to the blocklist only after human approval.
