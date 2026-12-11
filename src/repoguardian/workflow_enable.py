"""Enable a single reviewed workflow on an owned public fork."""
import re
from urllib.parse import quote

from .workflow_approval import SHA, WORKFLOW, REPO_NAME


class WorkflowEnableRefused(Exception):
    pass


FIELDS = {
    "version", "action", "repo", "expected_repo_id", "expected_parent",
    "expected_default_sha", "workflow_path", "expected_workflow_sha",
    "acknowledge_workflow_execution",
}


def validate(value, owner):
    if (not isinstance(value, dict) or set(value) != FIELDS
            or type(value["version"]) is not int or value["version"] != 1
            or value["action"] != "enable_fork_workflow"):
        raise WorkflowEnableRefused("Supply the exact workflow enable intent")
    for field in ("repo", "expected_parent"):
        name = value[field]
        if (not isinstance(name, str) or not REPO_NAME.fullmatch(name)
                or any(part in {".", ".."} for part in name.split("/"))):
            raise WorkflowEnableRefused("Invalid repository identity")
    if (value["repo"].split("/")[0].lower() != owner.lower()
            or value["expected_parent"].split("/")[0].lower() == owner.lower()):
        raise WorkflowEnableRefused("Only owned public forks of external repositories are supported")
    if type(value["expected_repo_id"]) is not int or value["expected_repo_id"] <= 0:
        raise WorkflowEnableRefused("Inspected numeric repository ID required")
    for field in ("expected_default_sha", "expected_workflow_sha"):
        if not isinstance(value[field], str) or not SHA.fullmatch(value[field]):
            raise WorkflowEnableRefused("Exact lowercase 40-character SHA required")
    path = value["workflow_path"]
    if not isinstance(path, str) or not WORKFLOW.fullmatch(path):
        raise WorkflowEnableRefused("Supply one exact workflow file path")
    if value["acknowledge_workflow_execution"] is not True:
        raise WorkflowEnableRefused("Acknowledge that the reviewed workflow can execute")
    return value


def enable(value, admin, owner):
    """Check identity and content before enabling one workflow, then verify state."""
    validate(value, owner)
    endpoint = "/repos/" + value["repo"]
    if admin("GET", "/user").get("login", "").lower() != owner.lower():
        raise WorkflowEnableRefused("Owner's personal token required")

    def verify_source():
        repo = admin("GET", endpoint)
        if (repo.get("id") != value["expected_repo_id"]
                or repo.get("full_name", "").lower() != value["repo"].lower()
                or repo.get("owner", {}).get("login", "").lower() != owner.lower()
                or repo.get("fork") is not True or repo.get("private") is not False
                or repo.get("archived") is not False
                or repo.get("parent", {}).get("full_name", "").lower()
                != value["expected_parent"].lower()):
            raise WorkflowEnableRefused("Fork identity or state changed")
        branch = repo.get("default_branch")
        if not isinstance(branch, str) or not branch:
            raise WorkflowEnableRefused("Missing default branch")
        head = admin("GET", endpoint + "/branches/" + quote(branch, safe=""))
        if head.get("commit", {}).get("sha") != value["expected_default_sha"]:
            raise WorkflowEnableRefused("Default branch head changed")
        blob = admin("GET", endpoint + "/contents/" + value["workflow_path"]
                     + "?ref=" + value["expected_default_sha"])
        if (blob.get("type") != "file" or blob.get("path") != value["workflow_path"]
                or blob.get("sha") != value["expected_workflow_sha"]):
            raise WorkflowEnableRefused("Reviewed workflow content changed")

    verify_source()
    filename = value["workflow_path"].rsplit("/", 1)[1]
    workflow = admin("GET", endpoint + "/actions/workflows/" + filename)
    workflow_id = workflow.get("id")
    if (type(workflow_id) is not int or workflow_id <= 0
            or workflow.get("path") != value["workflow_path"]):
        raise WorkflowEnableRefused("Workflow identity mismatch")
    workflow_endpoint = endpoint + "/actions/workflows/" + str(workflow_id)
    if workflow.get("state") == "active":
        return "Reviewed workflow already active; no change made. Check CI separately."
    if workflow.get("state") not in {"disabled_fork", "disabled_manually"}:
        raise WorkflowEnableRefused("Unexpected workflow state; inspect manually")

    verify_source()
    current = admin("GET", workflow_endpoint)
    if (current.get("id") != workflow_id
            or current.get("path") != value["workflow_path"]
            or current.get("state") != workflow["state"]):
        raise WorkflowEnableRefused("Workflow changed during inspection")
    admin("PUT", workflow_endpoint + "/enable")
    after = admin("GET", workflow_endpoint)
    if (after.get("id") != workflow_id
            or after.get("path") != value["workflow_path"]
            or after.get("state") != "active"):
        raise WorkflowEnableRefused("Enable request sent but active state not verified")
    return ("Reviewed workflow enabled and verified: " + value["workflow_path"]
            + ". No run or successful CI result is implied.")
