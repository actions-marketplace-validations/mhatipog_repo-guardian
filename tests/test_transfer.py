import json
import unittest
from unittest.mock import patch

from repoguardian.controller import Control, Refused, parse_intent


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict("os.environ", {"RG_TRANSFER_ORGS": '{"vecture-be":353991402}'})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.value = {"version":1,"action":"transfer_repo","repo":"mhatipog/example",
                      "target_org":"vecture-be","expected_repo_id":123,
                      "expected_org_id":353991402,"expected_visibility":"private"}
        self.control = Control("issue", "admin")
        self.before = {"id":123,"full_name":"mhatipog/example","private":True,
                       "fork":False,"archived":False,"permissions":{"admin":True},"default_branch":"main"}
        self.after = {**self.before,"full_name":"vecture-be/example","owner":{"id":353991402}}
        self.calls = []
        self.transferred = False
        self.existing = None
        self.membership = {"state":"active","role":"admin"}

    def admin(self, method, path, payload=None):
        self.calls.append((method,path,payload))
        if path == "/user":
            return {"login":"mhatipog"}
        if path == "/orgs/vecture-be":
            return {"id":353991402,"login":"vecture-be"}
        if path == "/user/memberships/orgs/vecture-be":
            return self.membership
        if path == "/repos/vecture-be/example":
            if self.existing is not None:
                return self.existing
            if self.transferred:
                return self.after
            raise Refused("GitHub returned HTTP 404: Not Found")
        if path == "/repos/mhatipog/example":
            return self.before
        if path == "/repos/mhatipog/example/transfer" and method == "POST":
            self.transferred = True
            return {}
        raise AssertionError((method,path,payload))

    def test_validate(self):
        self.assertEqual(parse_intent(json.dumps(self.value)), self.value)
        for changes in ({"repo":"other/example"},{"repo":"mhatipog/repo-guardian-control"},
                        {"target_org":"other"},{"expected_org_id":7},{"expected_repo_id":True},
                        {"expected_visibility":"internal"},{"shell":"anything"}):
            with self.subTest(changes=changes), self.assertRaises(Refused):
                parse_intent(json.dumps({**self.value,**changes}))

    def test_transfer(self):
        with patch.object(self.control,"admin",side_effect=self.admin):
            self.assertIn("Transferred and verified", self.control.execute(self.value))
        self.assertIn(("POST","/repos/mhatipog/example/transfer",{"new_owner":"vecture-be"}),self.calls)

    def test_existing_same_id_is_idempotent(self):
        self.existing = self.after
        with patch.object(self.control,"admin",side_effect=self.admin):
            self.assertIn("already verified",self.control.execute(self.value))
        self.assertFalse(self.transferred)

    def test_collision_refused(self):
        self.existing = {**self.after,"id":888}
        with patch.object(self.control,"admin",side_effect=self.admin), self.assertRaises(Refused):
            self.control.execute(self.value)
        self.assertFalse(self.transferred)

    def test_wrong_source_refused(self):
        self.before["id"] = 9
        with patch.object(self.control,"admin",side_effect=self.admin), self.assertRaises(Refused):
            self.control.execute(self.value)
        self.assertFalse(self.transferred)

    def test_non_owner_org_membership_refused(self):
        self.membership["role"] = "member"
        with patch.object(self.control,"admin",side_effect=self.admin), self.assertRaises(Refused):
            self.control.execute(self.value)
        self.assertFalse(self.transferred)

    def test_visibility_change_not_success(self):
        self.after["private"] = False
        with patch.object(self.control,"admin",side_effect=self.admin), self.assertRaises(Refused):
            self.control.execute(self.value)
        self.assertTrue(self.transferred)
