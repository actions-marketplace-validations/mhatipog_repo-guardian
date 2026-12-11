import unittest
from repoguardian.secret_provision import SecretRefused, validate, status, provision

REQ = {"version":1,"action":"secret_status","repo":"owner/example","expected_repo_id":42,"name":"DEPLOY_TOKEN"}

class Fake:
    def __init__(self):
        self.private = True
        self.id = 42
        self.present = False
        self.calls = []
        self.fail_list = False
    def __call__(self, method, path, data=None):
        self.calls.append((method,path,data))
        if path == "/repos/owner/example":
            return {"id":self.id,"full_name":"owner/example","owner":{"login":"owner"},
                    "private":self.private,"visibility":"private" if self.private else "public",
                    "fork":False,"archived":False}
        if "per_page=" in path:
            if self.fail_list:
                raise SecretRefused("Permission failure")
            return {"total_count":int(self.present),"secrets":[{"name":"DEPLOY_TOKEN"}] if self.present else []}
        if path.endswith("/public-key"):
            return {"key":"public-fixture","key_id":"key-fixture"}
        if method=="PUT":
            self.present=True
            return {}
        raise AssertionError(path)

class SecretTests(unittest.TestCase):
    def test_metadata_only(self):
        f=Fake()
        self.assertFalse(status(REQ,f,"owner"))
        f.present=True
        self.assertTrue(status(REQ,f,"owner"))
        self.assertTrue(all(m=="GET" for m,_,_ in f.calls))
    def test_owner_identity_and_private(self):
        for req in ({**REQ,"repo":"other/example"},{**REQ,"expected_repo_id":99},
                    {**REQ,"name":"../foo"},{**REQ,"name":"GITHUB_TOKEN"}):
            with self.assertRaises(SecretRefused):
                status(req,Fake(),"owner")
        f=Fake();f.private=False
        with self.assertRaises(SecretRefused):
            status(REQ,f,"owner")
    def test_provision_and_verify(self):
        f=Fake()
        result=provision(REQ,b"synthetic-value",f,"owner",encrypt=lambda v,k:"ciphertext-fixture")
        self.assertTrue(result["present"])
        writes=[x for x in f.calls if x[0]=="PUT"]
        self.assertEqual(len(writes),1)
        self.assertEqual(writes[0][2],{"encrypted_value":"ciphertext-fixture","key_id":"key-fixture"})
        self.assertNotIn("synthetic-value",repr(f.calls))
    def test_no_overwrite_and_permissions(self):
        for existing, denied in [(True,False),(False,True)]:
            f=Fake();f.present=existing;f.fail_list=denied
            with self.assertRaises(SecretRefused):
                provision(REQ,b"fixture",f,"owner",encrypt=lambda v,k:"fake")
            self.assertFalse(any(m=="PUT" for m,_,_ in f.calls))

if __name__=="__main__":
    unittest.main()
