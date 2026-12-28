"""Pluggable e-sign provider interface."""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any
from urllib import error, request


class HttpError(Exception):
    def __init__(self, status: int, body: str):
        super().__init__(f"HTTP {status}: {body[:400]}")
        self.status = status
        self.body = body


def http_json(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
    timeout: int = 60,
) -> Any:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = request.Request(url, data=data, method=method)
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    if payload is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            if not body:
                return {}
            ctype = resp.headers.get("Content-Type", "")
            if "json" in ctype or body[:1] in (b"{", b"["):
                return json.loads(body.decode("utf-8"))
            return {"raw": body}
    except error.HTTPError as exc:
        raise HttpError(exc.code, exc.read().decode("utf-8", errors="replace")) from exc


def http_download(url: str, dest: Path, headers: dict[str, str] | None = None) -> Path:
    req = request.Request(url, method="GET")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with request.urlopen(req, timeout=60) as resp:
        dest.write_bytes(resp.read())
    return dest


class ESignProvider(ABC):
    name: str

    @abstractmethod
    def create_submission(
        self,
        *,
        title: str,
        documents: list[dict[str, Any]],
        signers: list[dict[str, Any]],
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Create a signature request. documents contain path, field map spots, and signer roles."""

    @abstractmethod
    def get_status(self, submission_id: str) -> dict[str, Any]:
        ...

    @abstractmethod
    def download_completed(self, submission_id: str, dest_dir: Path) -> list[Path]:
        ...


def env_flag_dry_run(explicit: bool | None = None) -> bool:
    if explicit is True:
        return True
    if explicit is False:
        return False
    return os.environ.get("TC_ESIGN_DRY_RUN", "").lower() in {"1", "true", "yes"}


def get_provider(name: str) -> ESignProvider:
    key = name.strip().lower()
    if key == "docuseal":
        from tc_agent.esign.docuseal import DocuSealProvider

        return DocuSealProvider()
    if key == "docusign":
        from tc_agent.esign.docusign import DocuSignProvider

        return DocuSignProvider()
    raise ValueError(f"Unknown e-sign provider '{name}'. Use docuseal or docusign.")
