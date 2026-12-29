from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from tc_agent.esign import docusign_auth


def test_jwt_grant_mints_and_caches_token(tmp_path: Path, monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    key_path = tmp_path / "docusign-private.key"
    key_path.write_bytes(pem)
    monkeypatch.setenv("TC_AGENT_ROOT", str(tmp_path))
    monkeypatch.setenv("DOCUSIGN_INTEGRATION_KEY", "integration-key")
    monkeypatch.setenv("DOCUSIGN_USER_ID", "user-guid")
    monkeypatch.setenv("DOCUSIGN_PRIVATE_KEY_PATH", str(key_path))
    monkeypatch.setenv("DOCUSIGN_AUTH_HOST", "account-d.docusign.com")
    monkeypatch.delenv("DOCUSIGN_ACCESS_TOKEN", raising=False)

    posted = {}

    def fake_post(url, fields, headers=None):
        posted["url"] = url
        posted["fields"] = fields
        return {"access_token": "jwt-token", "expires_in": 3600, "token_type": "Bearer"}

    monkeypatch.setattr(docusign_auth, "_post_form", fake_post)
    token = docusign_auth.access_token(tmp_path)
    assert token == "jwt-token"
    assert posted["url"].endswith("/oauth/token")
    assert posted["fields"]["grant_type"] == docusign_auth.JWT_GRANT
    assert posted["fields"]["assertion"].count(".") == 2
    assert (tmp_path / ".docusign-token.json").is_file()
    assert docusign_auth.access_token(tmp_path) == "jwt-token"
