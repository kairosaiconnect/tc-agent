# Grok Bot and Cursor-style agents

About 10 minutes, after Python and your blank forms are in place.

1. Fork this repository for your brokerage and open that fork as the workspace.
2. The agent reads `SKILL.md` at the repo root. Keep that file in place.
3. Install dependencies:

```bash
python3 -m pip install -r requirements.txt
```

4. On the first conversation, the agent should see `setup_complete: false` and run the setup interview in `SKILL.md`.
5. After setup, give it a plain-language instruction, for example: prepare an initial offer for 123 Sample Street. It must confirm conditional forms with you, fill the drafts, and show the checklist.
6. On a voice call, follow `docs/voice.md`. Ask one question at a time, read the key terms back, and wait for an explicit yes before sending.
7. Approve only after you have read the PDFs. A scheduled routine may run `poll` and `check-inbox`, but it must not send the listing-agent email.

The same `SKILL.md` is the instruction file for other Cursor-style agents that load a skill from the workspace.
