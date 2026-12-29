from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".pytest_cache", "__pycache__", "transactions", "tc_agent.egg-info", ".venv"}


def test_repo_text_has_no_docuseal_mentions():
    hits = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.name == "test_no_docuseal.py":
            continue
        if path.suffix.lower() not in {".py", ".md", ".yaml", ".yml", ".json", ".txt", ".example", ".toml"} and path.name not in {
            ".env.example",
            ".gitignore",
        }:
            continue
        text = path.read_text(errors="ignore")
        if "docuseal" in text.lower():
            hits.append(str(path.relative_to(ROOT)))
    assert hits == []
