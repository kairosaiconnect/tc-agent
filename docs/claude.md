# Claude setup

Assistants do not load `SKILL.md` automatically. Give Claude the instructions as described below.

A Claude Project or a chat that cannot run commands cannot install this pack. If that is the session you have, say so and use Claude Code, or another assistant that can run commands.

## Claude Code

Claude Code can run commands on the computer that has the repo.

1. Open the repo in Claude Code. Make a brokerage copy only if you asked for one.
2. Claude Code reads `CLAUDE.md` from the repo root. That file tells it to follow `SKILL.md`. Claude Code does not load `SKILL.md` on its own. You can also copy `SKILL.md` to `.claude/skills/tc-agent/SKILL.md`.
3. Ask it to walk the full first-run setup in `SKILL.md` if `config/brokerage.yaml` still has `setup_complete: false`. That path includes install, forms, the interview, chosen connections, the readiness check, and a practice run.
4. Hand over blank forms when asked. Do not paste secrets into chat. Put keys in `.env`.

Claude Code can run `python -m tc_agent prepare-offer` directly. It still must stop for your approval before any signature send.

## Claude Project

A Project can hold the instructions, but it cannot finish setup unless that session can also run commands and keep files on a computer.

1. Open this repository. Make a brokerage copy only if you asked for one.
2. Create a Project and paste `SKILL.md` into the project instructions.
3. Add `BROKERAGE_RULES.md`, `config/brokerage.yaml`, `config/packages.yaml`, and `config/brokerage-forms.yaml` to the project knowledge.
4. If the Project cannot run commands, use it only to collect interview answers. Run the install and the practice run with an assistant that can run commands.
