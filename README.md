# TC Agent

TC Agent helps a real estate agent prepare transaction forms. You describe the deal in plain language. It fills the right blanks and stops for your review. Nothing is sent until you approve.

Copy this prompt and give it to your AI assistant:

```
Install tc-agent from https://github.com/kairosaiconnect/tc-agent and walk me through first-time setup. Follow SKILL.md. You do the installing, the virtual environment, the .env file, placing my blank forms, the readiness check, and a practice run. Ask me only for my blank forms, the setup questions, and any account steps I must do myself. Ask one question at a time. Never ask me to paste passwords, API keys, or tokens into this chat. If you cannot run commands on a computer, say so and stop.
```

This only works if that assistant can run commands on a computer and keep files there. Grok Bot, Cursor, Claude Code, and similar coding agents can. A chat window that can only talk, such as many ChatGPT or Claude Project sessions, cannot install this pack. If the assistant cannot run commands, it should say so plainly. Do not treat a chat-only session as a finished install.

The assistant should do the technical work. You only need to answer questions, hand over your blank forms, and create or approve accounts when a live connection needs that. If you want a separate copy of this pack for your brokerage, the assistant can make that copy.

This project is licensed under the MIT License. See [LICENSE](LICENSE).

## What you need before starting

Only Mississippi buyer-side forms are pre-mapped. If you work in another state, you must map your own forms. Listing-side forms are not mapped yet.

Required:

- An AI assistant that can run commands on a computer
- Python 3.10 or newer, which the assistant can check and help install
- Your licensed blank forms from your association or broker
- Your brokerage details: firm name, mailing address, license number, and phone
- Your own name, license number, phone, and email as they should print on forms

Optional, and only if you want that live connection:

- DocuSign, on your own account, if you want live signature requests. Practice runs can stay on this computer without keys.
- Client records in a local file, which needs no extra account, or in Notion, which needs a Notion account and keys
- Email for inbox checks and the listing-agent draft. You can skip email for now. Live email needs Gmail, your email account, or AgentMail.
- Dotloop, only if the brokerage requires Dotloop

You do not need to paste any password or key into chat.

## First-time setup

This is not a 10-minute install. Gathering your blank forms and any DocuSign, Notion, or email accounts takes as long as those accounts take. The assistant should walk the whole path in order:

1. Check that it can run commands. If it cannot, stop and say so.
2. Clone or open the repository, create a virtual environment, and install dependencies. Make a brokerage copy only if you ask for one.
3. Copy `.env.example` to `.env`. Leave `CRM_PROVIDER` and `EMAIL_PROVIDER` blank so the interview choices take effect. If the assistant runs on a remote computer you cannot open, use that host's secure secret entry and let the assistant wire the values up without showing them.
4. Ask which state you are licensed in, before collecting forms.
5. Ask you for your blank forms. For Mississippi, rename and place them. For another state, offer to help map the forms, then check placement in the practice run. Do not commit those PDFs.
6. Finish the setup interview. Collect your details together, and the brokerage details together. Skip questions that do not apply. Use defaults unless you ask to change them.
7. Walk each chosen connection one step at a time: DocuSign, local records or Notion, email, and Dotloop only if needed.
8. Run `python -m tc_agent setup-status` and tell you what is ready and what is missing.
9. Do a practice run with the sample offer. Nothing is sent. Afterward, offer to clean up the sample transaction.

Give the assistant `SKILL.md`. Assistants do not load that file automatically. Platform notes:

- ChatGPT: `docs/chatgpt.md`
- Claude: `docs/claude.md`
- Grok Bot / Cursor: `docs/grok-bot.md`
- Claude Code reads `CLAUDE.md`. Codex-style agents read `AGENTS.md`. Both files tell the assistant to follow the first-run setup in `SKILL.md`.

On first run, `setup_complete` in `config/brokerage.yaml` is false. `prepare-offer` stops until setup is complete. You can rerun the interview or edit the config files later.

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
- Looks up the client, listing agent, and deal in a local JSON store or in Notion, and maps those records onto the offer JSON.
- After DocuSign completes, drafts an email to the listing agent. That email is sent only after the realtor approves it.
- Checks an inbox for DocuSign completion notices and incoming counters, matched by property address.
- Summarizes an incoming counter and drafts a buyer note for your approval.

The starter Mississippi maps cover the commonly used buyer-side forms. They are not all sent with every offer. Listing-side forms are not mapped yet.

The Mississippi files are a starter pack, not a universal form list. Brokerages differ on which forms are required, and many brokerages have private forms of their own.

## Why DocuSign

- NAR's member benefit page says DocuSign is the National Association of REALTORS official and exclusive provider of electronic signature services under NAR REALTOR Benefits.
- Brokerages and title companies commonly receive DocuSign envelopes. Recipients do not need a DocuSign account to sign.
- NAR members can use DocuSign for REALTORS. As listed by DocuSign in October 2026, that plan is $20 per user per month billed annually, or $35 per user per month, with unlimited envelopes subject to DocuSign's Reasonable Use Policy.
- DocuSign's US real estate pricing table lists a developer account and industry-leading APIs for the REALTORS plan. Real Estate Starter does not include those. DocuSign's developer pricing FAQ says developer plans are designed for sending envelopes through API calls, and that eSignature plans are designed for use through the DocuSign web app and built or partner integrations. Confirm with DocuSign that the plan you buy allows this pack to create and send envelopes through the API. The free developer sandbox works for testing. Sandbox envelopes are not legally valid.
- Association forms are available in DocuSign after membership identification, in the United States, and not in every state.

Confirm current pricing and plan features on DocuSign's real estate page before you subscribe. Setup steps are in `docs/docusign.md`.

## Current limits

- A property built before 1978 stops the offer. The starter pack lists the lead-paint disclosure as a conditional form, but that form is marked unavailable. `prepare-offer` will not fill the rest of the package until you add your own blank disclosure and a field map, or your broker tells you a different path.
- Listing-side forms are not mapped. This pack fills buyer-side forms. Add listing blanks and maps yourself if you need them. See `docs/mapping-new-forms.md`.
- The sample offer cannot run until your own blank PDFs are in `templates/buyer/`. This repository does not ship those forms.
- Only Mississippi buyer-side forms are pre-mapped. Other states must map their own forms.

## Practice run

Use this only after the readiness check says the sample offer forms are in place. The sample uses fake names and a fake address. It does not send a live envelope.

For Mississippi, the sample offer needs these buyer blanks in `templates/buyer/`:

- `f1-contract.pdf`
- `f27-buyer-disclosure.pdf`
- `mrec-working-with-broker.pdf`

For another state, map the forms first, then fill a practice package and check that the text sits on the blanks.

```bash
python -m tc_agent prepare-offer examples/sample-offer.json
```

That writes filled drafts and a checklist under `transactions/123-sample-street/`. Review the checklist and the PDFs. Approve only if the drafts look right, then send with `--dry-run` so nothing leaves the computer:

```bash
python -m tc_agent approve transactions/123-sample-street --by "Your Name"
python -m tc_agent send transactions/123-sample-street --signer "Buyer,Alex Buyer,alex.buyer@example.com" --signer "Buyer2,Jordan Buyer,jordan.buyer@example.com" --signer "Licensee,Alex Agent,alex.agent@example.com" --dry-run
```

If you omit `--signer` for Licensee, send fills the agent name and email from `config/brokerage.yaml`. If those values are missing, send stops with an error instead of dropping the agent's signature and date. A single-buyer deal can omit Buyer2. Include Buyer2 only when a co-buyer is on the deal.

A live send still needs your explicit approval, and it needs DocuSign keys in `.env`. The practice run above stays on this computer and sends nothing.

After you have reviewed the practice files, you can remove them:

```bash
python -m tc_agent cleanup-sample
```

## Advanced: manual install and commands

Use this section only if you are installing without an assistant, or if the assistant asks you to run a command yourself.

1. Clone the repository:

```bash
git clone https://github.com/kairosaiconnect/tc-agent.git
cd tc-agent
```

2. Install Python 3.10 or newer. Then create a virtual environment and install into it. A system-wide `pip` is often missing, so do not rely on `python3 -m pip install` outside a venv.

macOS or Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e .
```

On Debian or Ubuntu, if `python3 -m venv` fails, install the venv package first (`sudo apt install python3-venv` or `python3.12-venv`).

Windows (Command Prompt):

```bat
py -3 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m pip install -e .
```

Windows (PowerShell):

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -e .
```

Keep the virtual environment active for the commands below. If you open a new terminal, activate it again.

3. Download your own blank forms from your association or broker and save them in `templates/buyer/` before you run the sample offer. Do not commit those PDFs. See `templates/buyer/GET-YOUR-STATE-FORMS.md`.
4. Copy `.env.example` to `.env`. Leave `CRM_PROVIDER` and `EMAIL_PROVIDER` blank unless you mean to override the interview. Put keys in `.env`. Never commit `.env`.
5. For a local sample, you can apply the demo answers:

```bash
python -m tc_agent apply-setup examples/sample-setup.json
```

## Customize packages and brokerage forms

- Edit `config/packages.yaml` to change which forms go out at each step.
- Reset to the starter list from `config/packages.mississippi.default.yaml` if you want.
- Drop a private form in `templates/brokerage/`, map it with the grid helper, register it in `config/brokerage-forms.yaml`, and add it to the right package. See `docs/customization.md` and `docs/brokerage-forms.md`.
- Set `signing_path` to `docusign`, `dotloop`, or `docusign + dotloop compliance upload`.

## Other commands

```bash
python -m tc_agent setup-status
python -m tc_agent readiness
python -m tc_agent interview-questions
python -m tc_agent apply-setup examples/sample-setup.json
python -m tc_agent cleanup-sample
python -m tc_agent grid templates/buyer/f1-contract.pdf --page 1 --out /tmp/f1-grid.png
python -m tc_agent counter transactions/123-sample-street path/to/counter.pdf
python -m tc_agent poll
python -m tc_agent serve-webhooks --port 8787
python -m tc_agent crm-lookup-client "Alex Buyer"
python -m tc_agent crm-add-client --name "Alex Buyer" --email "alex.buyer@example.com"
python -m tc_agent crm-lookup-agent "Lee Lister"
python -m tc_agent crm-add-agent --name "Lee Lister" --email "lee.lister@example.com"
python -m tc_agent crm-deal examples/sample-deal.json
python -m tc_agent crm-status "123 Sample Street" "Awaiting Review"
python -m tc_agent crm-setup-notion --dry-run
python -m tc_agent check-inbox
python -m tc_agent prepare-handoff transactions/123-sample-street
python -m tc_agent approve-handoff transactions/123-sample-street --by "Your Name"
python -m tc_agent send-handoff transactions/123-sample-street --dry-run
```

`setup-status` and `readiness` report setup answers, expected blank forms, and whether the chosen signing, CRM, and email credentials are present. They never print secret values and they do not send anything.

Local client records start empty. Add a client with `crm-add-client` and a listing agent with `crm-add-agent`. `examples/crm-demo.json` is only for tests. Do not copy those demo clients into a real store.

## Tests

```bash
python -m pytest
```

Tests use synthetic PDFs and mocked DocuSign, Dotloop, Notion, and email calls. They do not need API keys or the copyrighted blank forms.

## What you still provide

- Your licensed blank PDFs.
- Your brokerage's required-form list, confirmed in the setup interview.
- DocuSign credentials on the agent's own account if you want live signature requests.
- Dotloop API credentials if the brokerage requires Dotloop.
- A Notion token and database ids if the CRM provider is Notion.
- Gmail, IMAP/SMTP, or AgentMail credentials if you want live inbox checks and listing-agent email. If you skip email for now, drafts stay on this computer. See `docs/email.md`.
- A public URL for webhooks if you want automatic download of signed files. Polling works without that.

This pack does not replace your broker, your forms provider, or a lawyer.

## License

MIT License. Copyright 2026 Kairos AI Connect. See [LICENSE](LICENSE).
