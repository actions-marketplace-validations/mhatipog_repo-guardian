"""Fail-closed tests for activation of a reviewed workflow."""
import copy
import json
import unittest

from repoguardian.controller import Control, Refused, parse_intent
from repoguardian.workflow_enable import WorkflowEnableRefused, enable, validate


INTENT = {
    "version": 1, "action": "enable_fork_workflow",
    "repo": "mhatipog/example", "expected_repo_id": 42,
    "expected_parent": "upstream/example", "expected_default_sha": "a" * 40,
    "workflow_path": ".github/workflows/test.yml",
    "expected_workflow_sha": "b" * 40, "acknowledge_workflow_execution": True,
}
ENDPOINT = "/repos/mhatipog/example"
WORKFLOW = ENDPOINT + "/actions/workflows/17"


class Backend:
    def __init__(self):
        self.repo = {
            "id": 42, "full_name": "mhatipog/example",
            "owner": {"login": "mhatipog"}, "fork": True,
            "private": False, "archived": False, "default_branch": "develop",
            "parent": {"full_name": "upstream/example"},
        }
        self.head = {"commit": {"sha": "a" * 40}}
        self.blob = {"type": "file", "path": INTENT["workflow_path"], "sha": "b" * 40}
        self.workflow = {"id": 17, "path": INTENT["workflow_path"], "state": "disabled_fork"}
        self.login = "mhatipog"
        self.writes = []
        self.after_put_state = "active"

    def __call__(self, method, path, payload=None):
        if method == "PUT":
            self.writes.append((path, payload))
            if path != WORKFLOW + "/enable" or payload is not None:
                raise AssertionError("Unexpected write")
            self.workflow["state"] = self.after_put_state
            return {}
        if method != "GET":
            raise AssertionError("Unexpected method")
        values = {
            "/user": {"login": self.login},
            ENDPOINT: self.repo,
            ENDPOINT + "/branches/develop": self.head,
            ENDPOINT + "/contents/" + INTENT["workflow_path"] + "?ref=" + "a" * 40: self.blob,
            ENDPOINT + "/actions/workflows/test.yml": self.workflow,
            WORKFLOW: self.workflow,
        }
        return copy.deepcopy(values[path])


class WorkflowEnableTests(unittest.TestCase):
    def setUp(self):
        self.intent = copy.deepcopy(INTENT)
        self.api = Backend()

    def test_controller_parses_and_routes(self):
        value = parse_intent(json.dumps(self.intent))
        control = Control("issue", "admin")
        control.admin = self.api
        self.assertIn("enabled and verified", control.execute(value))
        self.assertEqual(self.api.writes, [(WORKFLOW + "/enable", None)])

    def test_already_active_is_idempotent(self):
        self.api.workflow["state"] = "active"
        self.assertIn("already active", enable(self.intent, self.api, "mhatipog"))
        self.assertEqual(self.api.writes, [])

    def test_reject_invalid_intents(self):
        for key, value in [
            ("acknowledge_workflow_execution", False), ("repo", "other/example"),
            ("expected_parent", "mhatipog/example"), ("expected_repo_id", True),
            ("workflow_path", "../deploy.yml"), ("expected_workflow_sha", "abc"),
            ("repo", "mhatipog/.."), ("extra", True), ("version", True),
        ]:
            with self.subTest(key=key, value=value):
                intent = dict(self.intent, **{key: value})
                with self.assertRaises(WorkflowEnableRefused):
                    validate(intent, "mhatipog")
        self.assertEqual(self.api.writes, [])

    def test_reject_changed_repository(self):
        for change in [
            {"id": 43}, {"fork": False}, {"private": True}, {"archived": True},
            {"parent": {"full_name": "other/example"}},
            {"owner": {"login": "other"}},
        ]:
            with self.subTest(change=change):
                api = Backend()
                api.repo.update(change)
                with self.assertRaises(WorkflowEnableRefused):
                    enable(self.intent, api, "mhatipog")
                self.assertEqual(api.writes, [])

    def test_reject_changed_source_or_identity(self):
        for change in [
            ("head", {"commit": {"sha": "c" * 40}}),
            ("blob", {"sha": "c" * 40}),
            ("workflow", {"path": ".github/workflows/deploy.yml"}),
            ("workflow", {"state": "disabled_inactivity"}),
            ("workflow", {"id": True}),
        ]:
            with self.subTest(change=change):
                api = Backend()
                getattr(api, change[0]).update(change[1])
                with self.assertRaises(WorkflowEnableRefused):
                    enable(self.intent, api, "mhatipog")
                self.assertEqual(api.writes, [])

    def test_reject_nonowner_token(self):
        self.api.login = "other"
        with self.assertRaises(WorkflowEnableRefused):
            enable(self.intent, self.api, "mhatipog")
        self.assertEqual(self.api.writes, [])

    def test_head_changes_before_write(self):
        count = 0

        def drift(method, path, payload=None):
            nonlocal count
            if path.endswith("/branches/develop"):
                count += 1
                if count == 2:
                    self.api.head["commit"]["sha"] = "c" * 40
            return self.api(method, path, payload)

        with self.assertRaises(WorkflowEnableRefused):
            enable(self.intent, drift, "mhatipog")
        self.assertEqual(self.api.writes, [])

    def test_requires_verified_active_state(self):
        self.api.after_put_state = "disabled_fork"
        with self.assertRaisesRegex(WorkflowEnableRefused, "not verified"):
            enable(self.intent, self.api, "mhatipog")
        self.assertEqual(self.api.writes, [(WORKFLOW + "/enable", None)])

    def test_manually_disabled_requires_explicit_ack(self):
        self.api.workflow["state"] = "disabled_manually"
        self.assertIn("enabled and verified", enable(self.intent, self.api, "mhatipog"))


if __name__ == "__main__":
    unittest.main()
