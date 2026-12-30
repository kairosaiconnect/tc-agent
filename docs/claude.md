# Claude setup

About 10 minutes, after Python and your blank forms are in place.

Assistants do not load `SKILL.md` automatically. Give Claude the instructions as described below.

## Claude Project

1. Fork this repository for your brokerage.
2. Create a Project and paste `SKILL.md` into the project instructions.
3. Add `BROKERAGE_RULES.md`, `config/brokerage.yaml`, `config/packages.yaml`, and `config/brokerage-forms.yaml` to the project knowledge.
4. On first run, ask Claude to complete the setup interview and write the answers into those files.

## Claude Code

1. Open the forked repo in Claude Code.
2. Claude Code reads `CLAUDE.md` from the repo root. That file tells it to follow `SKILL.md`. Claude Code does not load `SKILL.md` on its own. You can also copy `SKILL.md` to `.claude/skills/tc-agent/SKILL.md`.
3. Create a virtual environment and install dependencies as described in the README.
4. Ask it to run the setup interview if `config/brokerage.yaml` still has `setup_complete: false`. `prepare-offer` refuses to fill forms until setup is complete.

Claude Code can run `python -m tc_agent prepare-offer` directly. It still must stop for your approval before any signature send.
