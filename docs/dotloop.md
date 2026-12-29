# Dotloop

Dotloop is optional. Use it when the brokerage requires Dotloop.

This pack talks to the Dotloop Public API v2. Client registration is by request: https://www.dotloop.com/developers/ or http://info.dotloop.com/developers. After Dotloop issues a client id and secret, the agent authorizes the app with OAuth2.

## What the API can do

The public API can:

- create a loop with Loop-It (`POST /loop-it`) or `POST /profile/:profile_id/loop`
- start from the brokerage loop template when you set `dotloop.template_id`
- fill loop details: property, purchase price, earnest money, and dates
- add participants
- upload the filled package as one merged PDF into a folder

## What the API cannot do

**The Dotloop Public API cannot place signature or date fields, and it cannot send a document for signature.**

When the signing path is `dotloop`, this pack creates the loop and uploads the PDF. The agent then opens the loop, places the signature and date boxes, and sends from the Dotloop UI.

When the signing path is `docusign + dotloop compliance upload`, DocuSign collects the signatures. After the combined signed PDF is saved, the pack uploads that signed package into the brokerage loop.

## Setup

1. Request developer access and create an OAuth client.
2. Set `DOTLOOP_CLIENT_ID` and `DOTLOOP_CLIENT_SECRET`.
3. Print the authorize URL and sign in:

```bash
python3 -m tc_agent dotloop-authorize-url --redirect-uri "https://localhost/dotloop/callback"
```

4. Exchange the code:

```bash
python3 -m tc_agent dotloop-exchange --code "PASTE_CODE" --redirect-uri "https://localhost/dotloop/callback"
```

5. Set `DOTLOOP_PROFILE_ID` to the individual profile that should own the loop. Loop access is limited to individual profiles.
6. Optional: set `DOTLOOP_ACCESS_TOKEN` instead of the cached token. Access tokens last about 12 hours.

Without a token and profile id, Dotloop calls stay in dry-run.

## Webhooks and polling

Dotloop webhooks are available to API clients by request. Ask Dotloop support to enable them.

Subscribe to `LOOP_UPDATED` on the profile. Point the subscription at `/webhooks/dotloop`. If you set a signing key, put the same value in `DOTLOOP_WEBHOOK_SIGNING_KEY`. The listener checks `X-DOTLOOP-WEBHOOK-SIGNATURE` and `X-DOTLOOP-WEBHOOK-TIMESTAMP`.

A `LOOP_UPDATED` event includes the loop id. The listener then lists the loop documents and downloads new or updated files into `transactions/<address>/signed/dotloop/`.

If webhooks are not enabled, run:

```bash
python3 -m tc_agent poll
```

## Commands

```bash
python3 -m tc_agent send transactions/<address> --provider dotloop --signer "Buyer,Alex Buyer,alex.buyer@example.com" --dry-run
python3 -m tc_agent dotloop-upload transactions/<address> --compliance
```

`send` uses the signing path in `config/brokerage.yaml` unless you override `--provider`.
