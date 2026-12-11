# Repository transfer

A private controller can transfer an existing personally owned standalone repository to a trusted organization without recreating it. Set `RG_TRANSFER_ORGS` in the trusted controller environment to a JSON mapping of allowed organization logins to numeric organization IDs. Leave it unset to disable transfers. The operation validates the owner token, active organization owner membership, source repository ID and visibility, destination collision and transferred repository ID. The controller and engine repositories cannot be transferred through this action.

Example owner-authorized private issue body:

```json
{"version":1,"action":"transfer_repo","repo":"mhatipog/example","target_org":"vecture-be","expected_repo_id":123,"expected_org_id":353991402,"expected_visibility":"private"}
```

Use real IDs obtained from inspection. A transfer does not verify external deployment systems, organization Actions policies, runner access, package trusted publishing, or other integration credentials. Check those separately. Do not retry unverified asynchronous transfers blindly.
