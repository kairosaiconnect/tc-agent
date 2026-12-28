"""Command-line entry point for the TC agent pack."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tc_agent.counteroffer import run_counter
from tc_agent.grid import render_grid, render_page
from tc_agent.paths import repo_root
from tc_agent.review import approve_checklist
from tc_agent.send import send_for_signature
from tc_agent.setup_interview import QUESTIONS, apply_answers, setup_complete
from tc_agent.signed_docs import poll_all, poll_folder, serve
from tc_agent.workflow import PrepareError, prepare_package


def _print(data: object) -> None:
    if isinstance(data, (dict, list)):
        print(json.dumps(data, indent=2))
    else:
        print(data)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tc-agent", description="Transaction Coordinator agent tools")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("prepare-offer", help="Fill the package for a JSON offer instruction")
    p.add_argument("offer_json")
    p.add_argument("--step", default=None)

    p = sub.add_parser("approve", help="Record the agent's explicit approval")
    p.add_argument("folder")
    p.add_argument("--by", required=True)

    p = sub.add_parser("send", help="Send an approved package for signature")
    p.add_argument("folder")
    p.add_argument("--provider", default=None)
    p.add_argument("--signer", action="append", default=[], help="role,name,email")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("grid", help="Render a page with a coordinate grid")
    p.add_argument("pdf")
    p.add_argument("--page", type=int, default=1)
    p.add_argument("--out", required=True)
    p.add_argument("--step", type=int, default=36)

    p = sub.add_parser("render", help="Render a filled page to PNG for visual check")
    p.add_argument("pdf")
    p.add_argument("--page", type=int, default=1)
    p.add_argument("--out", required=True)

    p = sub.add_parser("counter", help="Summarize an incoming counter")
    p.add_argument("folder")
    p.add_argument("source")

    sub.add_parser("setup-status", help="Show whether first-run setup is complete")
    sub.add_parser("interview-questions", help="Print the setup interview questions")

    p = sub.add_parser("apply-setup", help="Write setup interview answers into config")
    p.add_argument("answers_json")

    p = sub.add_parser("poll", help="Poll signature status and download completed PDFs")
    p.add_argument("--folder", default=None)

    p = sub.add_parser("serve-webhooks", help="Listen for DocuSeal and DocuSign callbacks")
    p.add_argument("--port", type=int, default=8787)

    args = parser.parse_args(argv)
    root = repo_root()

    try:
        if args.cmd == "prepare-offer":
            offer = json.loads(Path(args.offer_json).read_text())
            result = prepare_package(offer, root=root, step=args.step)
            _print(result)
            return 0
        if args.cmd == "approve":
            _print(approve_checklist(Path(args.folder), args.by))
            return 0
        if args.cmd == "send":
            signers = []
            for raw in args.signer:
                role, name, email = [part.strip() for part in raw.split(",", 2)]
                signers.append({"role": role, "name": name, "email": email})
            if not signers:
                raise SystemExit("Pass at least one --signer role,name,email")
            _print(
                send_for_signature(
                    Path(args.folder),
                    signers=signers,
                    provider_name=args.provider,
                    dry_run=args.dry_run,
                    root=root,
                )
            )
            return 0
        if args.cmd == "grid":
            path = render_grid(Path(args.pdf), args.page, Path(args.out), step=args.step)
            print(path)
            return 0
        if args.cmd == "render":
            path = render_page(Path(args.pdf), args.page, Path(args.out))
            print(path)
            return 0
        if args.cmd == "counter":
            result = run_counter(transaction_dir=Path(args.folder), source=Path(args.source))
            print(result["summary"])
            print("\n--- buyer draft ---\n")
            print(result["buyer_draft"])
            return 0
        if args.cmd == "setup-status":
            _print({"setup_complete": setup_complete(root)})
            return 0
        if args.cmd == "interview-questions":
            _print(QUESTIONS)
            return 0
        if args.cmd == "apply-setup":
            answers = json.loads(Path(args.answers_json).read_text())
            _print(apply_answers(answers, root))
            return 0
        if args.cmd == "poll":
            if args.folder:
                _print(poll_folder(Path(args.folder)))
            else:
                _print(poll_all(root))
            return 0
        if args.cmd == "serve-webhooks":
            serve(port=args.port, root=root)
            return 0
    except PrepareError as exc:
        _print({"error": str(exc), **exc.payload})
        return 2
    except PermissionError as exc:
        _print({"error": str(exc)})
        return 3
    return 1


if __name__ == "__main__":
    sys.exit(main())
