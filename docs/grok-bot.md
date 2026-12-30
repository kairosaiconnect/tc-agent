# Grok Bot

About 10 minutes, after you have the repository link.

Grok Bot does not read `SKILL.md` from the repo on its own. Give it the instructions in the chat.

1. Give Grok Bot the repo link, for example `https://github.com/kairosaiconnect/tc-agent` or the link to your brokerage fork.
2. Ask it to install the repo on its computer following the README.
3. Ask it to save `SKILL.md` as a skill, or to follow `SKILL.md` in that chat.
4. Ask it to read `BROKERAGE_RULES.md`, `config/brokerage.yaml`, `config/packages.yaml`, and `config/brokerage-forms.yaml` before filling forms.
5. On the first conversation, it should see `setup_complete: false` and run the setup interview in `SKILL.md`. `prepare-offer` stops until setup is complete.
6. After setup, give it a plain-language instruction, for example: prepare an initial offer for 123 Sample Street. It must confirm conditional forms with you, fill the drafts, and show the checklist.
7. On a voice call, follow `docs/voice.md`. Ask one question at a time, read the key terms back, and wait for an explicit yes before sending.
8. Approve only after you have read the PDFs. A scheduled routine may run `poll` and `check-inbox`, but it must not send the listing-agent email.

Cursor and other agents that load `AGENTS.md` from a checkout will see a pointer to `SKILL.md`. Keep both files in the repo.
