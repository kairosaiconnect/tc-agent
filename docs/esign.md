# E-sign

Two providers are included. Both send only signature, initial, and date fields. The rest of the form is already filled.

Keys come from the environment. Never put them in the repo.

## Approval gate

`python3 -m tc_agent send` refuses to run unless `checklist.json` has status `approved`. Approval is recorded only by:

```bash
python3 -m tc_agent approve transactions/<address> --by "Agent Name"
```

## DocuSeal

Set `DOCUSEAL_API_KEY`. Optional: `DOCUSEAL_BASE_URL` (default `https://api.docuseal.com`).

The provider posts the filled PDFs to `/submissions/pdf`. Field-map boxes are in PDF points. DocuSeal areas are fractions of the page from 0 to 1, origin top-left, so the provider converts them.

Without a key, or with `--dry-run`, the command writes the request preview and does not call the API. The preview omits the PDF bytes.

## DocuSign

Set `DOCUSIGN_ACCESS_TOKEN` and `DOCUSIGN_ACCOUNT_ID`. The default base URL is the developer sandbox, `https://demo.docusign.net/restapi`.

The envelope uses `signHere`, `initialHere`, and `dateSigned` tabs. Positions are PDF points from the top-left. A spot may also carry anchor text.

Without those two values, or with `--dry-run`, the command writes the envelope preview and does not call the API.

## After signing

Start the webhook listener:

```bash
python3 -m tc_agent serve-webhooks --port 8787
```

Point DocuSeal at `/webhooks/docuseal` and DocuSign Connect at `/webhooks/docusign`. The listener downloads completed PDFs into `transactions/<address>/signed/` and appends a line to `notifications.log`.

If webhooks are not reachable, poll:

```bash
python3 -m tc_agent poll
```

## Tests

Provider tests mock HTTP. They do not use live keys.
