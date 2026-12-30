# ChatGPT setup

About 10 minutes, after Python and your blank forms are in place.

1. Fork this repository, clone it, and keep it in a folder ChatGPT can read if you use a desktop workflow that can run commands. ChatGPT does not load `SKILL.md` on its own.
2. Create a Project or a custom GPT for your brokerage.
3. Paste the contents of `SKILL.md` into the Project instructions or the custom GPT instructions.
4. Upload or attach `BROKERAGE_RULES.md`, `config/brokerage.yaml`, `config/packages.yaml`, and `config/brokerage-forms.yaml`.
5. Tell it: on first run, complete the setup interview in the instructions, then write the answers into those files.
6. Filling PDFs needs the Python tools in this repo. If the ChatGPT session cannot run commands, use it to prepare the offer JSON and the checklist review, and run `python -m tc_agent prepare-offer` yourself after activating the virtual environment. A session that can run commands can do both.

Keep API keys out of the chat. Put them in `.env` on the machine that runs the send command.

Nothing is sent until you approve the checklist.
