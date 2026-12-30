# ChatGPT setup

ChatGPT does not load `SKILL.md` on its own.

Many ChatGPT sessions can talk about the deal but cannot run commands or keep a working copy of this repo on a computer. If that is the session you have, ChatGPT cannot install tc-agent. It should say so plainly. Use an assistant that can run commands, or run the advanced commands in the README yourself.

If the ChatGPT session can run commands and keep files:

1. Clone this repository, or make a brokerage copy if you asked for one, and keep it in a folder ChatGPT can read.
2. Create a Project or a custom GPT for your brokerage.
3. Paste the contents of `SKILL.md` into the Project instructions or the custom GPT instructions.
4. Upload or attach `BROKERAGE_RULES.md`, `config/brokerage.yaml`, `config/packages.yaml`, and `config/brokerage-forms.yaml`.
5. Tell it to walk the full first-run setup in `SKILL.md`: install check, forms, interview, chosen connections, readiness check, and practice run.
6. Filling PDFs needs the Python tools in this repo. A session that can run commands can do that work. A session that cannot should stop and say so.

Keep API keys out of the chat. Put them in `.env` on the machine that runs the send command.

Nothing is sent until you approve the checklist.
