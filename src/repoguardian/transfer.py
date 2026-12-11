"""Owner-authorized, identity-pinned transfer to an operator-allowlisted organization."""
import json
import os
import re
import time


def validate_transfer(value, owner, Refused):
    repo = value.get("repo")
    org = value.get("target_org")
    if (not isinstance(repo, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}", repo)
            or repo.split("/")[0].lower() != owner.lower()
            or repo.split("/")[1].lower() in (".", "..", "repo-guardian", "repo-guardian-control")):
        raise Refused("Transfer requires a personally owned non-controller repository")
    if not isinstance(org, str) or not re.fullmatch(r"[A-Za-z0-9-]{1,39}", org) or org.lower() == owner.lower():
        raise Refused("Invalid target organization")
    for field in ("expected_repo_id", "expected_org_id"):
        if type(value.get(field)) is not int or value[field] <= 0:
            raise Refused("Transfer requires inspected positive numeric IDs")
    if value.get("expected_visibility") not in ("private", "public"):
        raise Refused("Supply the inspected repository visibility")
    try:
        allowed = json.loads(os.environ.get("RG_TRANSFER_ORGS", "{}"))
    except ValueError:
        raise Refused("Invalid transfer organization allowlist") from None
    if not isinstance(allowed, dict) or type(allowed.get(org.lower())) is not int or allowed[org.lower()] != value["expected_org_id"]:
        raise Refused("Destination organization is not explicitly allowlisted by the controller")


def transfer_repo(value, admin, owner, Refused):
    validate_transfer(value, owner, Refused)
    source = value["repo"]
    org = value["target_org"]
    dest = org + "/" + source.split("/")[1]
    expected_private = value["expected_visibility"] == "private"

    def matches(repo, full_name):
        return (repo.get("id") == value["expected_repo_id"]
                and repo.get("full_name", "").lower() == full_name.lower()
                and repo.get("private") is expected_private
                and not repo.get("fork") and not repo.get("archived"))

    def lookup(name):
        try:
            return admin("GET", "/repos/" + name)
        except Refused as exc:
            if "HTTP 404:" not in str(exc):
                raise
            return None

    user = admin("GET", "/user")
    if user.get("login", "").lower() != owner.lower():
        raise Refused("Transfer token must authenticate as the controller owner")
    target = admin("GET", "/orgs/" + org)
    if target.get("id") != value["expected_org_id"] or target.get("login", "").lower() != org.lower():
        raise Refused("Organization identity mismatch")
    membership = admin("GET", "/user/memberships/orgs/" + org)
    if membership.get("state") != "active" or membership.get("role") != "admin":
        raise Refused("Active destination organization owner membership required")

    existing = lookup(dest)
    if existing is not None:
        if matches(existing, dest) and existing.get("owner", {}).get("id") == value["expected_org_id"]:
            return "Transfer already verified: " + dest
        raise Refused("Destination already exists with different identity or state")
    before = lookup(source)
    if before is None or not matches(before, source) or not before.get("permissions", {}).get("admin"):
        raise Refused("Source identity, visibility, standalone state or admin access mismatch")
    admin("POST", "/repos/" + source + "/transfer", {"new_owner": org})
    for attempt in range(12):
        after = lookup(dest)
        if after is not None:
            if not matches(after, dest) or after.get("owner", {}).get("id") != value["expected_org_id"]:
                raise Refused("Transfer destination state mismatch; inspect manually")
            if after.get("default_branch") != before.get("default_branch"):
                raise Refused("Transferred default branch mismatch; inspect manually")
            return "Transferred and verified same repository ID and visibility: " + source + " -> " + dest
        if attempt != 11:
            time.sleep(3)
    raise Refused("Transfer requested but destination not yet verified; inspect manually before retry")
