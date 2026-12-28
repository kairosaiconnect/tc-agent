# Claude setup

About 10 minutes, after Python and your blank forms are in place.

## Claude Project

1. Fork this repository for your brokerage.
2. Create a Project and paste `SKILL.md` into the project instructions.
3. Add `BROKERAGE_RULES.md`, `config/brokerage.yaml`, `config/packages.yaml`, and `config/brokerage-forms.yaml` to the project knowledge.
4. On first run, ask Claude to complete the setup interview and write the answers into those files.

## Claude Code

1. Open the forked repo in Claude Code.
2. Claude Code reads `SKILL.md` from the repo. You can also copy it to `.claude/skills/tc-agent/SKILL.md`.
3. Install dependencies with `python3 -m pip install -r requirements.txt`.
4. Ask it to run the setup interview if `config/brokerage.yaml` still has `setup_complete: false`.

Claude Code can run `python3 -m tc_agent prepare-offer` directly. It still must stop for your approval before any signature send.
