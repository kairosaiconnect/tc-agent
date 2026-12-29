"""DocuSign OAuth for the agent's own account.

Two grants are supported:
- JWT, using an integration key, user id, and RSA private key.
- Authorization code, using an integration key, secret, and a one-time code.

Tokens are cached in .docusign-token.json, which is gitignored. A short-lived
DOCUSIGN_ACCESS_TOKEN still works for a manual sandbox test.
"""

from __future__ import annotations

import base64
import json
import os
import time
from pathlib import Path
from typing import Any
from urllib import parse, request

from tc_agent.paths import repo_root

JWT_GRANT = "urn:ietf:params:oauth:grant-type:jwt-bearer"


def _auth_host() -> str:
    explicit = os.environ.get("DOCUSIGN_AUTH_HOST", "").strip()
    if explicit:
        return explicit.replace("https://", "").replace("http://", "").rstrip("/")
    base = os.environ.get("DOCUSIGN_BASE_URL", "https://demo.docusign.net/restapi")
    if "demo.docusign.net" in base or "account-d.docusign.com" in base:
        return "account-d.docusign.com"
    return "account.docusign.com"


def token_cache_path(root: Path | None = None) -> Path:
    return (root or repo_root()) / ".docusign-token.json"


def consent_url(*, redirect_uri: str, integration_key: str | None = None) -> str:
    client_id = integration_key or os.environ.get("DOCUSIGN_INTEGRATION_KEY", "").strip()
    if not client_id:
        raise RuntimeError("DOCUSIGN_INTEGRATION_KEY is not set")
    query = parse.urlencode(
        {
            "response_type": "code",
            "scope": "signature impersonation",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
        }
    )
    return f"https://{_auth_host()}/oauth/auth?{query}"


def _post_form(url: str, fields: dict[str, str], headers: dict[str, str] | None = None) -> dict[str, Any]:
    data = parse.urlencode(fields).encode("utf-8")
    req = request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/x-www-form-urlencoded")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
    with request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _save_token(payload: dict[str, Any], root: Path | None = None) -> dict[str, Any]:
    record = {
        "access_token": payload.get("access_token"),
        "refresh_token": payload.get("refresh_token"),
        "expires_at": int(time.time()) + int(payload.get("expires_in") or 3600) - 60,
        "token_type": payload.get("token_type") or "Bearer",
    }
    path = token_cache_path(root)
    path.write_text(json.dumps(record, indent=2))
    return record


def _load_cached(root: Path | None = None) -> dict[str, Any]:
    path = token_cache_path(root)
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError:
        return {}


def exchange_authorization_code(code: str, redirect_uri: str, root: Path | None = None) -> dict[str, Any]:
    client_id = os.environ.get("DOCUSIGN_INTEGRATION_KEY", "").strip()
    secret = os.environ.get("DOCUSIGN_CLIENT_SECRET", "").strip()
    if not client_id or not secret:
        raise RuntimeError("DOCUSIGN_INTEGRATION_KEY and DOCUSIGN_CLIENT_SECRET are required for the authorization-code grant")
    basic = base64.b64encode(f"{client_id}:{secret}".encode("utf-8")).decode("ascii")
    payload = _post_form(
        f"https://{_auth_host()}/oauth/token",
        {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri},
        {"Authorization": f"Basic {basic}"},
    )
    return _save_token(payload, root)


def _jwt_assertion() -> str:
    import jwt

    integration_key = os.environ.get("DOCUSIGN_INTEGRATION_KEY", "").strip()
    user_id = os.environ.get("DOCUSIGN_USER_ID", "").strip()
    key_path = os.environ.get("DOCUSIGN_PRIVATE_KEY_PATH", "").strip()
    if not integration_key or not user_id or not key_path:
        raise RuntimeError("JWT auth needs DOCUSIGN_INTEGRATION_KEY, DOCUSIGN_USER_ID, and DOCUSIGN_PRIVATE_KEY_PATH")
    private_key = Path(key_path).read_text()
    now = int(time.time())
    return jwt.encode(
        {
            "iss": integration_key,
            "sub": user_id,
            "aud": _auth_host(),
            "iat": now,
            "exp": now + 3600,
            "scope": "signature impersonation",
        },
        private_key,
        algorithm="RS256",
    )


def request_jwt_token(root: Path | None = None) -> dict[str, Any]:
    payload = _post_form(
        f"https://{_auth_host()}/oauth/token",
        {"grant_type": JWT_GRANT, "assertion": _jwt_assertion()},
    )
    return _save_token(payload, root)


def refresh_access_token(root: Path | None = None) -> dict[str, Any]:
    cached = _load_cached(root)
    refresh = cached.get("refresh_token")
    client_id = os.environ.get("DOCUSIGN_INTEGRATION_KEY", "").strip()
    secret = os.environ.get("DOCUSIGN_CLIENT_SECRET", "").strip()
    if not refresh or not client_id or not secret:
        raise RuntimeError("No DocuSign refresh token is available")
    basic = base64.b64encode(f"{client_id}:{secret}".encode("utf-8")).decode("ascii")
    payload = _post_form(
        f"https://{_auth_host()}/oauth/token",
        {"grant_type": "refresh_token", "refresh_token": refresh},
        {"Authorization": f"Basic {basic}"},
    )
    return _save_token(payload, root)


def jwt_configured() -> bool:
    return bool(
        os.environ.get("DOCUSIGN_INTEGRATION_KEY", "").strip()
        and os.environ.get("DOCUSIGN_USER_ID", "").strip()
        and os.environ.get("DOCUSIGN_PRIVATE_KEY_PATH", "").strip()
    )


def access_token(root: Path | None = None) -> str:
    """Return a bearer token, refreshing or minting one when needed."""
    manual = os.environ.get("DOCUSIGN_ACCESS_TOKEN", "").strip()
    if manual:
        return manual
    cached = _load_cached(root)
    if cached.get("access_token") and int(cached.get("expires_at") or 0) > int(time.time()):
        return str(cached["access_token"])
    if cached.get("refresh_token") and os.environ.get("DOCUSIGN_CLIENT_SECRET", "").strip():
        return str(refresh_access_token(root)["access_token"])
    if jwt_configured():
        return str(request_jwt_token(root)["access_token"])
    return ""
