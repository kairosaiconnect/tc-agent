# Grok Bot and Cursor-style agents

About 10 minutes, after Python and your blank forms are in place.

Grok Bot does not read `SKILL.md` from the repo on its own. Give it the instructions.

1. Fork this repository for your brokerage, clone it, and open that folder as the workspace.
2. Paste the contents of `SKILL.md` into the Grok Bot instructions, or attach `SKILL.md` at the start of the conversation and tell the bot to follow that file for every transaction.
3. Also tell it to read `BROKERAGE_RULES.md`, `config/brokerage.yaml`, `config/packages.yaml`, and `config/brokerage-forms.yaml` before filling forms.
4. Create a virtual environment and install dependencies as described in the README.
5. On the first conversation, the agent should see `setup_complete: false` and run the setup interview in `SKILL.md`. `prepare-offer` stops until setup is complete.
6. After setup, give it a plain-language instruction, for example: prepare an initial offer for 123 Sample Street. It must confirm conditional forms with you, fill the drafts, and show the checklist.
7. On a voice call, follow `docs/voice.md`. Ask one question at a time, read the key terms back, and wait for an explicit yes before sending.
8. Approve only after you have read the PDFs. A scheduled routine may run `poll` and `check-inbox`, but it must not send the listing-agent email.

Cursor and other agents that load `AGENTS.md` from the workspace will see a pointer to `SKILL.md`. Keep both files in place. Still paste or attach `SKILL.md` when the host does not load workspace instruction files.
