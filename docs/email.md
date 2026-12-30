# Inbox checks and the listing-agent email

Nothing is emailed without the realtor's explicit approval.

## Completion and handoff

When DocuSign completes, the webhook listener or `poll`:

1. Saves the combined signed PDF and the certificate of completion in `transactions/<address>/signed/`.
2. Sets the deal Status to `Signed` when a CRM deal exists for that address.
3. Writes a draft email to the listing agent in `transactions/<address>/handoff/draft.json`, with the signed PDFs listed as attachments.

The draft is not sent. The realtor reviews it, then:

```bash
python -m tc_agent approve-handoff transactions/<address> --by "Agent Name"
python -m tc_agent send-handoff transactions/<address>
```

`send-handoff` refuses to run unless the draft status is `approved`. After a live send, the deal Status becomes `Sent to Listing Agent`. Without email keys, or with `--dry-run`, the command writes the draft and does not send.

The configured provider is the one that sends. AgentMail is used only when `email.provider` in `config/brokerage.yaml` is `agentmail`, or when `EMAIL_PROVIDER=agentmail`. Setting `AGENTMAIL_API_KEY` and `AGENTMAIL_INBOX_ID` does not override dry-run, Gmail, or IMAP. When AgentMail is the chosen provider, `send-handoff` posts the approved email and its PDF attachments to `https://api.agentmail.to/v0/inboxes/{inbox_id}/messages/send`. The approval check still runs first.

## Which email option to use

Leave the provider on `dry-run` until you are ready to send.

For a typical agent who wants ongoing inbox checks and listing-agent email, IMAP and SMTP are the practical supported option. This pack reads `IMAP_HOST`, `IMAP_USER`, and `IMAP_PASSWORD`, and sends with `SMTP_HOST`, `SMTP_USER`, and `SMTP_PASSWORD`. For Gmail, turn on 2-Step Verification, create an App Password, and use:

- IMAP: `imap.gmail.com`, user = your Gmail address, password = the App Password
- SMTP: `smtp.gmail.com`, port `587`, same user and App Password
- Set `email.provider` to `imap` (sending then uses SMTP). The everyday interview answer `use my Gmail` chooses this path.

Google documents App Passwords at https://support.google.com/mail/answer/185833 and the Gmail IMAP/SMTP hosts at https://developers.google.com/workspace/gmail/imap/imap-smtp. Some Workspace accounts disable App Passwords. If yours does, use AgentMail or ask your admin.

AgentMail is optional. Choose it when the host blocks SMTP, or when you already have an AgentMail inbox. Set the provider to `agentmail` and fill `AGENTMAIL_API_KEY` and `AGENTMAIL_INBOX_ID`. With that provider, `send-handoff` uses the AgentMail API. `check-inbox` reads IMAP when `IMAP_HOST`, `IMAP_USER`, and `IMAP_PASSWORD` are set. If those IMAP settings are missing, `check-inbox` reads the AgentMail API. An explicit `dry-run` provider never sends, even when AgentMail keys are present.

The Gmail API path in this pack accepts only a raw `GMAIL_ACCESS_TOKEN`. It does not store a refresh token and it does not renew the access token. Google access tokens expire, usually after about one hour. Use Gmail API only for a short manual test.

## Getting a Gmail access token for a short test

1. Open https://console.cloud.google.com and create or select a project.
2. Enable the Gmail API for that project.
3. Configure the OAuth consent screen. For a personal Gmail account, choose External and add your own address as a test user.
4. Create an OAuth client ID of type **Web application**. Under **Authorized redirect URIs**, add `https://developers.google.com/oauthplayground`. The Playground does not work with a Desktop app client.
5. Open the OAuth 2.0 Playground at https://developers.google.com/oauthplayground.
6. Click the gear icon, check **Use your own OAuth credentials**, and paste the client ID and client secret from that Web application.
7. In Step 1, enter these scopes, then click **Authorize APIs** and sign in with the Gmail account the agent will use:
   - `https://www.googleapis.com/auth/gmail.readonly`
   - `https://www.googleapis.com/auth/gmail.send`
8. In Step 2, click **Exchange authorization code for tokens**.
9. Put the `access_token` value in `GMAIL_ACCESS_TOKEN` in `.env`. Do not commit that file. Do not paste the token into chat.
10. Set `email.provider` to `gmail` or set `EMAIL_PROVIDER=gmail`.

When the token expires, Gmail calls fail until you paste a new access token. The Playground can mint another token from the refresh token, but this pack never reads that refresh token. For day-to-day use, switch to IMAP/SMTP or AgentMail.

## Inbox monitoring

`check-inbox` reads recent messages, matches a deal by property address in the subject or body, downloads attachments, and:

- treats a DocuSign completion notice as a completion event
- treats a counter message as a counter, saves the source, and runs the existing counter summary

```bash
python -m tc_agent check-inbox
```

Providers:

- `dry-run`: default. Returns no messages. Send stays a local draft.
- `gmail`: Gmail API with `GMAIL_ACCESS_TOKEN`. The token expires. See the steps above.
- `imap`: `IMAP_HOST`, `IMAP_USER`, and `IMAP_PASSWORD` to read mail. `IMAP_MAILBOX` defaults to `INBOX`. If that mailbox cannot be selected, the check stops with an error instead of searching an unopened folder. Sending uses `SMTP_HOST`, `SMTP_USER`, and `SMTP_PASSWORD`.
- `agentmail`: send through the AgentMail API when `AGENTMAIL_API_KEY` and `AGENTMAIL_INBOX_ID` are set. `check-inbox` reads IMAP if IMAP settings are present, otherwise it reads the same AgentMail inbox through the API.

Set `email.provider` in `config/brokerage.yaml`. The setup interview writes that value. Leave `EMAIL_PROVIDER` blank in `.env` so that choice takes effect. If `EMAIL_PROVIDER` is set to a non-empty value, the environment overrides `config/brokerage.yaml`.

## Host email routines

A host AI can run the same commands on a schedule. A Grok Bot routine, or a similar scheduled task in another host, can:

1. Run `python -m tc_agent poll` to catch completed DocuSign envelopes.
2. Run `python -m tc_agent check-inbox` to catch completion notices and counters that arrived by email.
3. Tell the realtor what arrived.
4. Wait for explicit approval before `send-handoff` or any other outbound message.

The routine must not approve or send on its own. Tests mock HTTP and email. They do not use a live inbox.
