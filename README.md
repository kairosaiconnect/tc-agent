# TC Agent

A portable Transaction Coordinator assistant for real estate agents. You tell it the deal in plain language. It picks the forms for that step from your brokerage config, fills the blanks, and stops for your review. Nothing is sent for signature until you approve.

**Fork this repository and customize it for your brokerage.** The Mississippi files are a starter pack, not a universal form list. Brokerages differ on which forms are required, and many brokerages have private forms of their own.

## What it does

- Keeps blank forms in `templates/buyer/`, `templates/listing/`, and `templates/brokerage/`.
- Keeps each deal in `transactions/<property-address>/` with `drafts/`, `sent/`, and `signed/`.
- Reads `config/packages.yaml` to decide which forms belong to buyer agency signup, an initial offer, a counter, an amendment, earnest money, or a buyer-agency amendment.
- Treats each form as required, conditional, or optional. Conditional forms wait until you confirm the condition, such as dual agency, third-party escrow, or a property built before 1978.
- Fills flat PDFs from a coordinate field map. If a PDF already has fillable fields, it fills those instead.
- Writes a completeness checklist of required fields and every signature, initial, and date spot.
- Sends only signatures, initials, and dates to DocuSign, and only after you approve.
- Can upload a package to Dotloop when the brokerage requires Dotloop. Dotloop's API cannot place signature fields or send for signature.
- Saves signed PDFs back into the transaction folder.
- Summarizes an incoming counter and drafts a buyer note for your approval.

The starter Mississippi maps cover the commonly used buyer-side forms. They are not all sent with every offer. Listing-side forms are not mapped yet.

## Why DocuSign

- NAR's member benefit page says DocuSign is the National Association of REALTORS official and exclusive provider of electronic signature services under NAR REALTOR Benefits.
- Brokerages and title companies commonly receive DocuSign envelopes. Recipients do not need a DocuSign account to sign.
- NAR members can use DocuSign for REALTORS. As listed by DocuSign in October 2026, that plan is $20 per user per month billed annually, or $35 per user per month, with unlimited envelopes subject to DocuSign's Reasonable Use Policy.
- The REALTORS plan includes a developer account and API access, so this pack can place the tabs and send the envelope after you approve. Real Estate Starter does not include the API.
- Association forms are available in DocuSign after membership identification, in the United States, and not in every state.

Confirm current pricing and plan features on DocuSign's real estate page before you subscribe. Setup steps are in `docs/docusign.md`.

## 10-minute setup

1. Fork this repository for your brokerage.
2. Install Python 3.10 or newer, then:

```bash
python3 -m pip install -r requirements.txt
python3 -m pip install -e .
```

3. Download your own blank forms from your association or broker. Do not commit those PDFs. See `templates/buyer/GET-YOUR-STATE-FORMS.md`.
4. Open the repo in ChatGPT, Claude, or a Grok Bot / Cursor-style agent and paste or attach `SKILL.md`. Platform notes:
   - ChatGPT: `docs/chatgpt.md`
   - Claude: `docs/claude.md`
   - Grok Bot / Cursor: `docs/grok-bot.md`
5. On first run, the assistant runs the setup interview in `SKILL.md`. It asks about your state, brokerage, required forms for each step, signing path, compliance destination, and preferences. It writes `config/brokerage.yaml`, updates `config/packages.yaml`, and writes `BROKERAGE_RULES.md`. You can rerun the interview or edit those files anytime.
6. Optional: copy `.env.example` to `.env` and add DocuSign credentials from your own account. See `docs/docusign.md`. Without keys, signature send stays in dry-run. Add Dotloop credentials only if the brokerage requires Dotloop. See `docs/dotloop.md`.

## One command to draft an offer package

After the blank PDFs are in `templates/buyer/`:

```bash
python3 -m tc_agent prepare-offer examples/sample-offer.json
```

That writes filled drafts and a checklist under `transactions/123-sample-street/`. The sample JSON already confirms the demo conditions. On a real file, the assistant must confirm conditional forms with you before filling.

Review the checklist, then approve only if the drafts are right:

```bash
python3 -m tc_agent approve transactions/123-sample-street --by "Your Name"
python3 -m tc_agent send transactions/123-sample-street --signer "Buyer,Alex Buyer,alex.buyer@example.com" --signer "Buyer2,Jordan Buyer,jordan.buyer@example.com" --dry-run
```

## Customize packages and brokerage forms

- Edit `config/packages.yaml` to change which forms go out at each step.
- Reset to the starter list from `config/packages.mississippi.default.yaml` if you want.
- Drop a private form in `templates/brokerage/`, map it with the grid helper, register it in `config/brokerage-forms.yaml`, and add it to the right package. See `docs/customization.md` and `docs/brokerage-forms.md`.
- Set `signing_path` to `docusign`, `dotloop`, or `docusign + dotloop compliance upload`.

## Other commands

```bash
python3 -m tc_agent setup-status
python3 -m tc_agent interview-questions
python3 -m tc_agent apply-setup examples/sample-setup.json
python3 -m tc_agent grid templates/buyer/f1-contract.pdf --page 1 --out /tmp/f1-grid.png
python3 -m tc_agent counter transactions/123-sample-street path/to/counter.pdf
python3 -m tc_agent poll
python3 -m tc_agent serve-webhooks --port 8787
```

## Tests

```bash
python3 -m pytest
```

Tests use synthetic PDFs and mocked DocuSign and Dotloop calls. They do not need API keys or the copyrighted blank forms.

## What you still provide

- Your licensed blank PDFs.
- Your brokerage's required-form list, confirmed in the setup interview.
- DocuSign credentials on the agent's own account if you want live signature requests.
- Dotloop API credentials if the brokerage requires Dotloop.
- A public URL for webhooks if you want automatic download of signed files. Polling works without that.

This pack does not replace your broker, your forms provider, or a lawyer.
