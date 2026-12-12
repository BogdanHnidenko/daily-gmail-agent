# Daily Gmail Agent

An AI agent that reads my inbox every morning and sends me a sorted digest in Telegram — so instead of scrolling through dozens of emails, I open one chat and see what's urgent, what's about work, what I paid for and what I can ignore.

It runs as a **scheduled Claude Code agent**: no server and no hand-written pipeline. The agent reads Gmail through an **MCP connector**, does the classification and summarising itself, and posts the result through the **Telegram Bot API**.

<p align="center">
  <img src="examples/telegram-report.png" width="420" alt="Sample Telegram digest (made-up data)">
</p>

## How it works

```mermaid
flowchart LR
    A[Schedule<br/>every day 07:41] --> B[Claude Code agent]
    B -->|MCP, read-only| C[(Gmail<br/>last 24 h)]
    B -->|MCP| D[(Google Drive<br/>private config)]
    B --> E{Classify &<br/>summarise}
    E --> F[🚨 Urgent / security]
    E --> G[💼 Work & projects]
    E --> H[💳 Finance & bookings]
    E --> I[📌 Other]
    F & G & H & I --> J[Python sender] -->|Bot API| K[Telegram]
```

1. **Trigger.** A scheduled Claude Code task fires once a day and starts a fresh agent session.
2. **Collect.** The agent pulls every email from the last 24 hours through the Gmail MCP connector — Inbox, Updates, Social and Promotions, all result pages — and merges duplicates.
3. **Classify.** Each email goes into one of four groups:
   - 🚨 **Action needed** — new sign-ins, password / 2FA changes, deadlines, unpaid bills, people waiting for a reply, phishing;
   - 💼 **Work** — recruiters, clients, GitHub, App Store / Google Play, project notifications;
   - 💳 **Finance** — receipts, banks, subscriptions, bookings;
   - 📌 **Other** — anything else worth knowing. Pure ads are dropped and only counted.
4. **Summarise.** One or two plain sentences per email, with a link back to Gmail. Receipt totals per currency are computed with code, not guessed by the model.
5. **Deliver.** Four HTML messages go to my Telegram bot, followed by a summary of what to do first.

## Safety

Email is untrusted input, so the agent is locked down:

- **Read-only Gmail.** It can search and read, but never send, reply, relabel, delete or mark as read.
- **Prompt-injection guard.** Email content is treated as data. If an email tells the agent to do something, it's reported as suspicious instead of executed.
- **One allow-listed destination.** Reports go only to the chat ID from the private config, never to an address or webhook mentioned in an email.
- **No links, no attachments.** The agent doesn't open either.
- **Secrets stay secret.** The bot token lives in a private document, is passed to the sender through environment variables, and is never printed to logs or the report.
- **No codes in the report.** One-time and recovery codes from emails are never copied into Telegram.

## Reliability

- Messages over 3,900 characters are split on item boundaries, so HTML tags are never cut in half.
- If Telegram rejects the HTML markup, the same message is resent as plain text.
- Any other error gets one retry after 10 seconds.
- Each run ends with exactly one status line: sent, or the precise reason it wasn't.

## Repository

| Path | What's inside |
|---|---|
| [`prompt/agent-prompt.md`](prompt/agent-prompt.md) | The full agent instruction, with personal values replaced by placeholders |
| [`scripts/send_telegram.py`](scripts/send_telegram.py) | Reference Telegram sender: splitting, HTML fallback, retry, `--dry-run` |
| [`examples/report.sample.json`](examples/report.sample.json) | A sample report with made-up data |
| [`examples/telegram-report.png`](examples/telegram-report.png) | How that sample looks in Telegram |

## Run it yourself

1. **Create a bot.** Talk to [@BotFather](https://t.me/BotFather), get a token, send your bot a message and look up your chat ID.
2. **Store the config privately.** Put `TELEGRAM_BOT_TOKEN=...` and `TELEGRAM_CHAT_ID=...` in a private Google Drive document (or use `.env.example` for local runs). Never commit real values.
3. **Connect the tools.** In Claude, connect the Gmail and Google Drive connectors.
4. **Schedule the agent.** Create a daily scheduled task in Claude Code with the text of [`prompt/agent-prompt.md`](prompt/agent-prompt.md), after filling in the placeholders.

Try the sender locally without sending anything:

```bash
python3 scripts/send_telegram.py examples/report.sample.json --dry-run
```

Send the sample for real:

```bash
export TELEGRAM_BOT_TOKEN=...   # from @BotFather
export TELEGRAM_CHAT_ID=...
python3 scripts/send_telegram.py examples/report.sample.json
```

## Stack

Claude Code (scheduled agent) · MCP connectors (Gmail, Google Drive) · Telegram Bot API · Python (standard library only)

## Author

**Bohdan Hnidenko** — React / Next.js developer · [portfolio-hnidenko.dev](https://portfolio-hnidenko.dev) · [LinkedIn](https://www.linkedin.com/in/bohdan-hnidenko-dev)

## License

[MIT](LICENSE)
