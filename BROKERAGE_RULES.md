# Brokerage rules

The TC agent reads this file on every run, together with `config/brokerage.yaml` and `config/packages.yaml`.

Setup is not complete. On first run, the agent must complete the setup interview in `SKILL.md`, then write the answers here and into the config files.

Until setup is complete:

- Ask which state and brokerage this install is for.
- Do not assume which forms go out with an offer. Read `config/packages.yaml`.
- Confirm every conditional form with the real estate agent before filling.
- Do not send anything for signature until the agent explicitly approves the checklist.

## Signing path

Set one path in `config/brokerage.yaml`:

- `docusign` — DocuSign places the tabs and sends after approval.
- `dotloop` — create the loop and upload the package. The agent places signature and date boxes and sends in the Dotloop UI. The Dotloop API cannot do that step.
- `docusign + dotloop compliance upload` — DocuSign collects signatures, then the signed package is uploaded into the brokerage Dotloop loop.

## Hard rules

- Never send a document for signature until the agent has reviewed the checklist and explicitly approved.
- Never email the listing agent until the realtor explicitly approves that email.
- On a voice call, an explicit spoken yes is required after the key terms are read back.
- Never commit blank state or brokerage form PDFs.
- Only signatures, initials, and dates are collected in DocuSign. Everything else is pre-filled.
- Dotloop's Public API cannot place signature or date fields or send for signature.
- Brokerage-private forms live in `templates/brokerage/` and are registered in `config/brokerage-forms.yaml`.
