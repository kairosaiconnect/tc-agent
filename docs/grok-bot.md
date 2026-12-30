# Grok Bot

Grok Bot can run commands on a computer, so it can install this pack and walk a realtor through setup.

Grok Bot does not read `SKILL.md` from the repo on its own. Give it the instructions in the chat.

1. Give Grok Bot the repo link, for example `https://github.com/kairosaiconnect/tc-agent` or the link to your brokerage fork. The README start prompt is enough.
2. Ask it to install the repo, create the virtual environment, copy `.env.example` to `.env`, and follow the first-run setup in `SKILL.md`.
3. Ask it to save `SKILL.md` as a skill, or to follow `SKILL.md` in that chat.
4. Hand over your blank forms when it asks. Answer the setup questions. Create or approve accounts only when it walks you through that step.
5. Do not paste passwords, API keys, or tokens into the chat. Grok Bot runs on a remote computer you cannot open, so do not edit `.env` by hand. Use Grok Bot's secure secret entry. Grok Bot should wire those values up without showing them.
6. After setup, give it a plain-language instruction, for example: prepare an initial offer for 123 Sample Street. It must confirm conditional forms with you, fill the drafts, and show the checklist.
7. On a voice call, follow `docs/voice.md`. Ask one question at a time, read the key terms back, and wait for an explicit yes before sending.
8. Approve only after you have read the PDFs. A scheduled routine may run `poll` and `check-inbox`, but it must not send the listing-agent email.

Cursor and other agents that load `AGENTS.md` from a checkout will see a pointer to `SKILL.md`. Keep both files in the repo.
