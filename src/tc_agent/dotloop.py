"""Optional Dotloop Public API v2 client.

Dotloop can create a loop, fill loop details, add participants, and upload a
PDF. The public API does not place signature or date fields and does not send
a document for signature. When Dotloop is the signing path, the agent opens
the loop and finishes that work in the Dotloop UI.

Without DOTLOOP_ACCESS_TOKEN, every call stays in dry-run.
"""

from __future__ import annotations

import base64
import json
import os
import time
import uuid
from pathlib import Path
from typing import Any
from urllib import parse, request

from tc_agent.paths import repo_root

from tc_agent.esign.base import http_json

API_BASE = "https://api-gateway.dotloop.com/public/v2"
AUTH_AUTHORIZE = "https://auth.dotloop.com/oauth/authorize"
AUTH_TOKEN = "https://auth.dotloop.com/oauth/token"


def authorize_url(*, redirect_uri: str, state: str = "tc-agent") -> str:
    client_id = os.environ.get("DOTLOOP_CLIENT_ID", "").strip()
    if not client_id:
        raise RuntimeError("DOTLOOP_CLIENT_ID is not set. Request API access at https://www.dotloop.com/developers/")
    query = parse.urlencode(
        {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "state": state,
        }
    )
    return f"{AUTH_AUTHORIZE}?{query}"


def token_cache_path(root: Path | None = None) -> Path:
    return (root or repo_root()) / ".dotloop-token.json"


def exchange_authorization_code(code: str, redirect_uri: str, root: Path | None = None) -> dict[str, Any]:
    client_id = os.environ.get("DOTLOOP_CLIENT_ID", "").strip()
    secret = os.environ.get("DOTLOOP_CLIENT_SECRET", "").strip()
    if not client_id or not secret:
        raise RuntimeError("DOTLOOP_CLIENT_ID and DOTLOOP_CLIENT_SECRET are required")
    basic = base64.b64encode(f"{client_id}:{secret}".encode("utf-8")).decode("ascii")
    data = parse.urlencode(
        {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri}
    ).encode("utf-8")
    req = request.Request(AUTH_TOKEN, data=data, method="POST")
    req.add_header("Authorization", f"Basic {basic}")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    with request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    record = {
        "access_token": payload.get("access_token"),
        "refresh_token": payload.get("refresh_token"),
        "expires_at": int(time.time()) + int(payload.get("expires_in") or 43200) - 60,
    }
    token_cache_path(root).write_text(json.dumps(record, indent=2))
    return record


def cached_access_token(root: Path | None = None) -> str:
    path = token_cache_path(root)
    if not path.is_file():
        return ""
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return ""
    if data.get("access_token") and int(data.get("expires_at") or 0) > int(time.time()):
        return str(data["access_token"])
    return ""


class DotloopClient:
    def __init__(self) -> None:
        self.access_token = os.environ.get("DOTLOOP_ACCESS_TOKEN", "").strip() or cached_access_token()
        self.profile_id = os.environ.get("DOTLOOP_PROFILE_ID", "").strip()
        self.base_url = os.environ.get("DOTLOOP_BASE_URL", API_BASE).rstrip("/")

    def configured(self) -> bool:
        return bool(self.access_token and self.profile_id)

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.access_token}", "Accept": "application/json"}

    def _dry(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {"dry_run": True, "reason": "DOTLOOP_ACCESS_TOKEN or DOTLOOP_PROFILE_ID is not set", "action": action, "request": payload}

    def create_loop(self, body: dict[str, Any], *, use_loop_it: bool = True, dry_run: bool = False) -> dict[str, Any]:
        if dry_run or not self.configured():
            path = "/loop-it" if use_loop_it else f"/profile/{self.profile_id or '<profile>'}/loop"
            return self._dry("create_loop", {"method": "POST", "path": path, "body": body})
        if use_loop_it:
            url = f"{self.base_url}/loop-it?profile_id={self.profile_id}"
        else:
            url = f"{self.base_url}/profile/{self.profile_id}/loop"
        result = http_json("POST", url, headers=self._headers(), payload=body)
        return {"dry_run": False, "response": result}

    def update_details(self, loop_id: str, details: dict[str, Any], *, dry_run: bool = False) -> dict[str, Any]:
        if dry_run or not self.configured():
            return self._dry("update_details", {"loop_id": loop_id, "details": details})
        url = f"{self.base_url}/profile/{self.profile_id}/loop/{loop_id}/detail"
        result = http_json("PATCH", url, headers=self._headers(), payload=details)
        return {"dry_run": False, "response": result}

    def add_participant(self, loop_id: str, participant: dict[str, Any], *, dry_run: bool = False) -> dict[str, Any]:
        if dry_run or not self.configured():
            return self._dry("add_participant", {"loop_id": loop_id, "participant": participant})
        url = f"{self.base_url}/profile/{self.profile_id}/loop/{loop_id}/participant"
        result = http_json("POST", url, headers=self._headers(), payload=participant)
        return {"dry_run": False, "response": result}

    def create_folder(self, loop_id: str, name: str, *, dry_run: bool = False) -> dict[str, Any]:
        if dry_run or not self.configured():
            return self._dry("create_folder", {"loop_id": loop_id, "name": name})
        url = f"{self.base_url}/profile/{self.profile_id}/loop/{loop_id}/folder/"
        result = http_json("POST", url, headers=self._headers(), payload={"name": name})
        return {"dry_run": False, "response": result}

    def upload_document(self, loop_id: str, folder_id: str, pdf: Path, *, dry_run: bool = False) -> dict[str, Any]:
        if dry_run or not self.configured():
            return self._dry(
                "upload_document",
                {"loop_id": loop_id, "folder_id": folder_id, "file": pdf.name, "bytes": pdf.stat().st_size if pdf.is_file() else 0},
            )
        boundary = uuid.uuid4().hex
        filename = pdf.name
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            "Content-Type: application/pdf\r\n\r\n"
        ).encode("utf-8") + pdf.read_bytes() + f"\r\n--{boundary}--\r\n".encode("utf-8")
        url = f"{self.base_url}/profile/{self.profile_id}/loop/{loop_id}/folder/{folder_id}/document/"
        req = request.Request(url, data=body, method="POST")
        req.add_header("Authorization", f"Bearer {self.access_token}")
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        req.add_header("Accept", "application/json")
        with request.urlopen(req, timeout=60) as resp:
            return {"dry_run": False, "response": json.loads(resp.read().decode("utf-8"))}

    def list_folders(self, loop_id: str, *, dry_run: bool = False) -> dict[str, Any]:
        if dry_run or not self.configured():
            return self._dry("list_folders", {"loop_id": loop_id})
        url = f"{self.base_url}/profile/{self.profile_id}/loop/{loop_id}/folder?include_documents=true"
        result = http_json("GET", url, headers=self._headers())
        return {"dry_run": False, "response": result}

    def download_document(self, loop_id: str, folder_id: str, document_id: str, dest: Path) -> Path:
        if not self.configured():
            raise RuntimeError("Dotloop is not configured")
        url = (
            f"{self.base_url}/profile/{self.profile_id}/loop/{loop_id}/folder/"
            f"{folder_id}/document/{document_id}"
        )
        req = request.Request(url, method="GET")
        req.add_header("Authorization", f"Bearer {self.access_token}")
        req.add_header("Accept", "application/pdf")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with request.urlopen(req, timeout=60) as resp:
            dest.write_bytes(resp.read())
        return dest

    def subscribe_loop_updates(self, webhook_url: str, signing_key: str, *, dry_run: bool = False) -> dict[str, Any]:
        body = {
            "targetType": "PROFILE",
            "targetId": int(self.profile_id) if self.profile_id.isdigit() else self.profile_id,
            "eventTypes": ["LOOP_UPDATED"],
            "url": webhook_url,
            "signingKey": signing_key,
        }
        if dry_run or not self.configured():
            return self._dry("subscribe", body)
        result = http_json("POST", f"{self.base_url}/subscription", headers=self._headers(), payload=body)
        return {"dry_run": False, "response": result}
