"""Command-line entry point for the TC agent pack."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from tc_agent.counteroffer import run_counter
from tc_agent.crm.notion import setup_databases
from tc_agent.crm.store import add_agent, add_client, lookup_agent, lookup_client, set_deal_status, start_or_update_deal
from tc_agent.sample_cleanup import cleanup_sample
from tc_agent.dotloop import authorize_url, exchange_authorization_code as exchange_dotloop_code
from tc_agent.dotloop_flow import upload_package
from tc_agent.envfile import load_env
from tc_agent.esign.docusign_auth import consent_url, exchange_authorization_code, request_jwt_token
from tc_agent.grid import render_grid, render_page
from tc_agent.handoff import approve_handoff, prepare_handoff, send_handoff
from tc_agent.inbox_monitor import check_inbox
from tc_agent.paths import repo_root
from tc_agent.review import approve_checklist
from tc_agent.send import send_for_signature
from tc_agent.readiness import readiness_report
from tc_agent.setup_interview import QUESTIONS, apply_answers
from tc_agent.signed_docs import poll_all, poll_folder, serve
from tc_agent.workflow import PrepareError, prepare_package


def _print(data: object) -> None:
    if isinstance(data, (dict, list)):
        print(json.dumps(data, indent=2))
    else:
        print(data)


def _read_json(path_str: str) -> Any:
    path = Path(path_str)
    if not path.is_file():
        raise FileNotFoundError(f"Input file not found: {path}")
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise ValueError(f"Input file is not valid JSON: {path}") from exc


def _signers(raw_signers: list[str]) -> list[dict[str, str]]:
    signers = []
    for raw in raw_signers:
        parts = [part.strip() for part in raw.split(",")]
        if len(parts) < 3:
            raise SystemExit("Pass --signer role,name,email or role,name,email,routing_order")
        signer = {"role": parts[0], "name": parts[1], "email": parts[2]}
        if len(parts) > 3 and parts[3]:
            signer["routing_order"] = parts[3]
        signers.append(signer)
    return signers


def main(argv: list[str] | None = None) -> int:
    load_env()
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
    p.add_argument("--provider", default=None, help="docusign, dotloop, or docusign + dotloop compliance upload")
    p.add_argument("--signer", action="append", default=[], help="role,name,email[,routing_order]")
    p.add_argument("--document-mode", choices=["separate", "merged"], default=None)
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

    sub.add_parser("setup-status", help="Report setup answers, blank forms, and whether chosen credentials are present")
    sub.add_parser("readiness", help="Same readiness report as setup-status. Does not send anything.")
    sub.add_parser("interview-questions", help="Print the setup interview questions")

    p = sub.add_parser("apply-setup", help="Write setup interview answers into config")
    p.add_argument("answers_json")

    p = sub.add_parser("poll", help="Poll signature status and download completed PDFs")
    p.add_argument("--folder", default=None)

    p = sub.add_parser("serve-webhooks", help="Listen for DocuSign and Dotloop callbacks")
    p.add_argument("--port", type=int, default=8787)

    p = sub.add_parser("docusign-consent-url", help="Print the DocuSign consent URL for JWT or OAuth")
    p.add_argument("--redirect-uri", required=True)

    p = sub.add_parser("docusign-exchange", help="Exchange a DocuSign authorization code for tokens")
    p.add_argument("--code", required=True)
    p.add_argument("--redirect-uri", required=True)

    sub.add_parser("docusign-jwt", help="Mint a DocuSign access token with the JWT grant")

    p = sub.add_parser("dotloop-authorize-url", help="Print the Dotloop OAuth authorize URL")
    p.add_argument("--redirect-uri", required=True)

    p = sub.add_parser("dotloop-exchange", help="Exchange a Dotloop authorization code for tokens")
    p.add_argument("--code", required=True)
    p.add_argument("--redirect-uri", required=True)

    p = sub.add_parser("dotloop-upload", help="Upload an approved or signed package to Dotloop")
    p.add_argument("folder")
    p.add_argument("--signer", action="append", default=[])
    p.add_argument("--compliance", action="store_true")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("crm-lookup-client", help="Look up a client by name")
    p.add_argument("name")

    p = sub.add_parser("crm-lookup-agent", help="Look up a listing agent by name")
    p.add_argument("name")

    p = sub.add_parser("crm-add-client", help="Save a client in the local or Notion store")
    p.add_argument("--name", required=True)
    p.add_argument("--email", default="")
    p.add_argument("--phone", default="")
    p.add_argument("--co-buyer-name", default="")
    p.add_argument("--co-buyer-email", default="")
    p.add_argument("--mailing-address", default="")
    p.add_argument("--client-type", default="Buyer")
    p.add_argument("--lender-name", default="")
    p.add_argument("--lender-email", default="")
    p.add_argument("--preapproval", default="")
    p.add_argument("--json", dest="record_json", default="", help="Optional JSON file with client fields")

    p = sub.add_parser("crm-add-agent", help="Save a listing agent in the local or Notion store")
    p.add_argument("--name", required=True)
    p.add_argument("--brokerage", default="")
    p.add_argument("--email", default="")
    p.add_argument("--phone", default="")
    p.add_argument("--license", default="")
    p.add_argument("--json", dest="record_json", default="", help="Optional JSON file with agent fields")

    sub.add_parser("cleanup-sample", help="Remove the sample practice transaction after the realtor agrees")

    p = sub.add_parser("crm-deal", help="Start or update a deal from a JSON file")
    p.add_argument("deal_json")

    p = sub.add_parser("crm-status", help="Update a deal status")
    p.add_argument("address")
    p.add_argument("status")

    p = sub.add_parser("crm-setup-notion", help="Create the Clients, Agents, and Deals databases")
    p.add_argument("--parent-page-id", default="")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("prepare-handoff", help="Draft the listing-agent email with the signed package")
    p.add_argument("folder")

    p = sub.add_parser("approve-handoff", help="Record approval to email the listing agent")
    p.add_argument("folder")
    p.add_argument("--by", required=True)

    p = sub.add_parser("send-handoff", help="Send the approved listing-agent email")
    p.add_argument("folder")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("check-inbox", help="Check the inbox for DocuSign notices and counters")
    p.add_argument("--limit", type=int, default=20)

    args = parser.parse_args(argv)
    root = repo_root()

    try:
        if args.cmd == "prepare-offer":
            offer = _read_json(args.offer_json)
            result = prepare_package(offer, root=root, step=args.step)
            _print(result)
            return 0
        if args.cmd == "approve":
            _print(approve_checklist(Path(args.folder), args.by))
            return 0
        if args.cmd == "send":
            signers = _signers(args.signer)
            if not signers:
                raise SystemExit("Pass at least one --signer role,name,email")
            _print(
                send_for_signature(
                    Path(args.folder),
                    signers=signers,
                    provider_name=args.provider,
                    dry_run=args.dry_run,
                    document_mode=args.document_mode,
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
            print(f"\n{result['notice']}")
            return 0
        if args.cmd in {"setup-status", "readiness"}:
            _print(readiness_report(root))
            return 0
        if args.cmd == "interview-questions":
            _print(QUESTIONS)
            return 0
        if args.cmd == "apply-setup":
            answers = _read_json(args.answers_json)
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
        if args.cmd == "docusign-consent-url":
            print(consent_url(redirect_uri=args.redirect_uri))
            return 0
        if args.cmd == "docusign-exchange":
            token = exchange_authorization_code(args.code, args.redirect_uri, root)
            _print({"saved": True, "expires_at": token.get("expires_at")})
            return 0
        if args.cmd == "docusign-jwt":
            token = request_jwt_token(root)
            _print({"saved": True, "expires_at": token.get("expires_at")})
            return 0
        if args.cmd == "dotloop-authorize-url":
            print(authorize_url(redirect_uri=args.redirect_uri))
            return 0
        if args.cmd == "dotloop-exchange":
            token = exchange_dotloop_code(args.code, args.redirect_uri, root)
            _print({"saved": True, "expires_at": token.get("expires_at")})
            return 0
        if args.cmd == "dotloop-upload":
            signers = _signers(args.signer) if args.signer else []
            _print(
                upload_package(
                    Path(args.folder),
                    signers=signers,
                    dry_run=args.dry_run,
                    compliance=args.compliance,
                    root=root,
                )
            )
            return 0
        if args.cmd == "crm-lookup-client":
            _print(lookup_client(args.name, root))
            return 0
        if args.cmd == "crm-lookup-agent":
            _print(lookup_agent(args.name, root))
            return 0
        if args.cmd == "crm-add-client":
            payload = _read_json(args.record_json) if args.record_json else {}
            payload.update(
                {
                    "Name": args.name,
                    "Email": args.email,
                    "Phone": args.phone,
                    "Co-Buyer Name": args.co_buyer_name,
                    "Co-Buyer Email": args.co_buyer_email,
                    "Mailing Address": args.mailing_address,
                    "Client Type": args.client_type,
                    "Lender Name": args.lender_name,
                    "Lender Email": args.lender_email,
                    "Pre-Approval Amount": args.preapproval,
                }
            )
            _print(add_client(payload, root))
            return 0
        if args.cmd == "crm-add-agent":
            payload = _read_json(args.record_json) if args.record_json else {}
            payload.update(
                {
                    "Name": args.name,
                    "Brokerage": args.brokerage,
                    "Email": args.email,
                    "Phone": args.phone,
                    "License Number": args.license,
                }
            )
            _print(add_agent(payload, root))
            return 0
        if args.cmd == "cleanup-sample":
            _print(cleanup_sample(root))
            return 0
        if args.cmd == "crm-deal":
            _print(start_or_update_deal(_read_json(args.deal_json), root))
            return 0
        if args.cmd == "crm-status":
            _print(set_deal_status(args.address, args.status, root))
            return 0
        if args.cmd == "crm-setup-notion":
            _print(setup_databases(parent_page_id=args.parent_page_id, dry_run=args.dry_run))
            return 0
        if args.cmd == "prepare-handoff":
            _print(prepare_handoff(Path(args.folder), root))
            return 0
        if args.cmd == "approve-handoff":
            _print(approve_handoff(Path(args.folder), args.by))
            return 0
        if args.cmd == "send-handoff":
            _print(send_handoff(Path(args.folder), dry_run=args.dry_run, root=root))
            return 0
        if args.cmd == "check-inbox":
            _print(check_inbox(root, limit=args.limit))
            return 0
    except PrepareError as exc:
        _print({"error": str(exc), **exc.payload})
        return 2
    except PermissionError as exc:
        _print({"error": str(exc)})
        return 3
    except (KeyError, RuntimeError, ValueError, FileNotFoundError, OSError) as exc:
        _print({"error": str(exc)})
        return 4
    return 1


if __name__ == "__main__":
    sys.exit(main())
