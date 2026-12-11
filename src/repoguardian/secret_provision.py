"""Metadata-only Actions secret checks and explicit local provisioning.

Never read a credential from a repository or an issue. The only write path
takes a value supplied by the operator on a trusted local shell.
"""
import base64
import re

FIELDS = {"version", "action", "repo", "expected_repo_id", "name"}
SECRET_NAME = re.compile(r"[A-Z_][A-Z0-9_]{0,99}\Z")
REPO_PART = re.compile(r"[A-Za-z0-9_.-]{1,100}\Z")


class SecretRefused(Exception):
    pass


def validate(value, owner):
    repo = value.get("repo")
    name = value.get("name")
    if (not isinstance(repo, str) or repo.count("/") != 1
            or any(not REPO_PART.fullmatch(x) or x in {".", ".."} for x in repo.split("/"))
            or repo.split("/")[0].lower() != owner.lower()):
        raise SecretRefused("Only owned repositories are supported")
    if (not isinstance(name, str) or not SECRET_NAME.fullmatch(name)
            or name.startswith("GITHUB_")):
        raise SecretRefused("Invalid Actions secret name")
    if type(value.get("expected_repo_id")) is not int or value["expected_repo_id"] <= 0:
        raise SecretRefused("Supply numeric expected_repo_id from live inspection")


def verify_repo(value, admin, owner):
    validate(value, owner)
    data = admin("GET", "/repos/" + value["repo"])
    if (data.get("id") != value["expected_repo_id"]
            or data.get("full_name", "").lower() != value["repo"].lower()
            or data.get("owner", {}).get("login", "").lower() != owner.lower()
            or data.get("visibility") != "private"
            or data.get("private") is not True
            or data.get("fork") or data.get("archived")):
        raise SecretRefused("Expected owned private standalone active repository")
    return "/repos/" + value["repo"] + "/actions/secrets"


def status(value, admin, owner):
    endpoint = verify_repo(value, admin, owner)
    # A successful LIST response distinguishes missing from a 404 caused by
    # insufficient permissions. Return only the requested name and presence.
    for page in range(1, 21):
        data = admin("GET", endpoint + "?per_page=100&page=" + str(page))
        rows = data.get("secrets")
        if not isinstance(rows, list) or type(data.get("total_count")) is not int:
            raise SecretRefused("Unexpected secret metadata response")
        if any(isinstance(row, dict) and row.get("name") == value["name"] for row in rows):
            return True
        if len(rows) < 100:
            return False
    raise SecretRefused("Secret inventory pagination limit exceeded")


def seal(value, public_key):
    try:
        from nacl.public import PublicKey, SealedBox
    except ImportError:
        raise SecretRefused("Install the optional secret-write extra: pip install 'repo-guardian[secret-write]'") from None
    try:
        key = PublicKey(base64.b64decode(public_key, validate=True))
        return base64.b64encode(SealedBox(key).encrypt(value)).decode("ascii")
    except Exception:
        raise SecretRefused("Could not encrypt credential with repository public key") from None


def provision(value, credential, admin, owner, *, encrypt=seal):
    """Local only. No secret values in requests, results, errors or command-line args."""
    if not isinstance(credential, bytes) or not 1 <= len(credential) <= 48 * 1024:
        raise SecretRefused("Credential must contain 1–49152 bytes")
    if status(value, admin, owner):
        raise SecretRefused("Secret already exists; use GitHub settings to rotate it explicitly")
    endpoint = verify_repo(value, admin, owner)
    key = admin("GET", endpoint + "/public-key")
    if not isinstance(key.get("key"), str) or not isinstance(key.get("key_id"), str):
        raise SecretRefused("Invalid repository public key response")
    encrypted = encrypt(credential, key["key"])
    # GitHub's PUT is an upsert, not an atomic create-if-absent. Recheck
    # immediately before writing; operators must avoid concurrent writers.
    if status(value, admin, owner):
        raise SecretRefused("Secret appeared during preparation; no write performed")
    try:
        admin("PUT", endpoint + "/" + value["name"],
              {"encrypted_value": encrypted, "key_id": key["key_id"]})
    except Exception:
        raise SecretRefused("GitHub secret write did not return success; check target metadata before retry") from None
    if not status(value, admin, owner):
        raise SecretRefused("Write accepted but secret presence could not be verified")
    return {"repo": value["repo"], "name": value["name"], "present": True}
