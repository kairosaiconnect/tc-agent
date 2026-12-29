# Inbox checks and the listing-agent email

Nothing is emailed without the realtor's explicit approval.

## Completion and handoff

When DocuSign completes, the webhook listener or `poll`:

1. Saves the combined signed PDF and the certificate of completion in `transactions/<address>/signed/`.
2. Sets the deal Status to `Signed` when a CRM deal exists for that address.
3. Writes a draft email to the listing agent in `transactions/<address>/handoff/draft.json`, with the signed PDFs listed as attachments.

The draft is not sent. The realtor reviews it, then:

```bash
python3 -m tc_agent approve-handoff transactions/<address> --by "Agent Name"
python3 -m tc_agent send-handoff transactions/<address>
```

`send-handoff` refuses to run unless the draft status is `approved`. After a live send, the deal Status becomes `Sent to Listing Agent`. Without email keys, or with `--dry-run`, the command writes the draft and does not send.

## Inbox monitoring

`check-inbox` reads recent messages, matches a deal by property address in the subject or body, downloads attachments, and:

- treats a DocuSign completion notice as a completion event
- treats a counter message as a counter, saves the source, and runs the existing counter summary

```bash
python3 -m tc_agent check-inbox
```

Providers:

- `dry-run` — default. Returns no messages.
- `gmail` — Gmail API with `GMAIL_ACCESS_TOKEN`.
- `imap` — `IMAP_HOST`, `IMAP_USER`, and `IMAP_PASSWORD` to read mail. Sending uses `SMTP_HOST`, `SMTP_USER`, and `SMTP_PASSWORD`.

Set `email.provider` in `config/brokerage.yaml` or `EMAIL_PROVIDER` in the environment.

## Host email routines

A host AI can run the same commands on a schedule. A Grok Bot routine, or a similar scheduled task in another host, can:

1. Run `python3 -m tc_agent poll` to catch completed DocuSign envelopes.
2. Run `python3 -m tc_agent check-inbox` to catch completion notices and counters that arrived by email.
3. Tell the realtor what arrived.
4. Wait for explicit approval before `send-handoff` or any other outbound message.

The routine must not approve or send on its own. Tests mock HTTP and email. They do not use a live inbox.
