# Brokerage rules

The TC agent reads this file on every run, together with `config/brokerage.yaml` and `config/packages.yaml`.

Setup is not complete. On first run, the agent must complete the setup interview in `SKILL.md`, then write the answers here and into the config files.

Until setup is complete:

- Ask which state and brokerage this install is for.
- Do not assume which forms go out with an offer. Read `config/packages.yaml`.
- Confirm every conditional form with the real estate agent before filling.
- Do not send anything for signature until the agent explicitly approves the checklist.

## Hard rules

- Never send a document for signature until the agent has reviewed the checklist and explicitly approved.
- Never commit blank state or brokerage form PDFs.
- Only signatures, initials, and dates are collected in the e-sign platform. Everything else is pre-filled.
- Dotloop is compliance storage only. It cannot place signature fields.
- Brokerage-private forms live in `templates/brokerage/` and are registered in `config/brokerage-forms.yaml`.
