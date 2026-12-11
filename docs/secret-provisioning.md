# Actions secret provisioning

GitHub Actions secrets are write-only. The GitHub REST API returns secret metadata,
not values or decryptable ciphertext. Repo Guardian does not extract existing
repository secrets, modify donor workflows to export credentials, or accept
credential values in controller issues.

## Check metadata

Private, owned, non-fork, active repositories only. The numeric repository ID
must match a fresh inspection. In the private controller (after deploying a
reviewed engine revision):

```json
{"version":1,"action":"secret_status","repo":"owner/example","expected_repo_id":123,"name":"DEPLOY_TOKEN"}
```

The result says present or missing, never lists unrelated names or values.
Permission errors are not interpreted as absence. This operation is read-only.

## Provision a missing value from an authorized source

On a trusted local shell, install the optional encryption dependency:
```sh
pip install '.[secret-write]'
repo-guardian secret-status owner/example DEPLOY_TOKEN --expected-repo-id 123
repo-guardian secret-provision owner/example DEPLOY_TOKEN --expected-repo-id 123
```

Authenticate using an appropriately scoped GitHub credential with Actions
Secrets read/write for that target, supplied via the existing CLI token mechanism.
Enter the credential to be stored at the hidden prompt (not on the command line).
Alternatively, explicitly pipe exact bytes from a trusted secret manager via
`--stdin`. Do not pass credentials through logs, issues or workflow artifacts.
PyNaCl sealed-box encryption uses the target repository's public key; the only
credential payload sent to GitHub is ciphertext. Verification checks existence,
not validity or deployment permissions. An existing name is refused, not
overwritten intentionally. GitHub PUT is an upsert; do not run concurrent
provisioning or rotation operations.

For organization-owned repositories use GitHub's native selected-repository
organization secrets where supported. For personal repositories, prefer a new
least-privilege provider credential per project. If an old credential only
exists as a GitHub Actions secret, obtain a fresh one from its issuer.

Reference: https://docs.github.com/en/rest/actions/secrets
