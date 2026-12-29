# E-sign

DocuSign is the only e-signature provider. It sends only signature, initial, and date fields. The rest of the form is already filled.

Keys come from the environment or `.env`. Never put them in the repo. Setup steps are in `docs/docusign.md`.

## Approval gate

`python3 -m tc_agent send` refuses to run unless `checklist.json` has status `approved`. Approval is recorded only by:

```bash
python3 -m tc_agent approve transactions/<address> --by "Agent Name"
```

## Envelope

The provider creates one envelope for the package. `docusign_document_mode` in `config/brokerage.yaml` is `separate` or `merged`.

Tabs are `signHere`, `initialHere`, and `dateSigned`. Positions are PDF points from the top-left. A spot may also carry anchor text.

Buyer routing order defaults to 1. Co-buyer (`Buyer2`) defaults to 2.

Without DocuSign credentials, or with `--dry-run`, the command writes the envelope preview and does not call the API. The preview omits the PDF bytes.

## After signing

Start the webhook listener:

```bash
python3 -m tc_agent serve-webhooks --port 8787
```

Point DocuSign Connect at `/webhooks/docusign`, or set `TC_WEBHOOK_PUBLIC_URL` so each envelope registers its own completed-event notification. The listener downloads the combined signed PDF and the certificate of completion into `transactions/<address>/signed/` and appends a line to `notifications.log`.

If webhooks are not reachable, poll:

```bash
python3 -m tc_agent poll
```

If the signing path is `docusign + dotloop compliance upload`, the completed DocuSign package is then uploaded into the brokerage Dotloop loop. See `docs/dotloop.md`.

## Tests

Provider tests mock HTTP. They do not use live keys.
