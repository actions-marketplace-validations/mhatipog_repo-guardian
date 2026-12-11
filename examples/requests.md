# Copyable ChatGPT → GitHub controller JSON

Use as the complete body of a private `RG:` issue. No `APPROVE` comments.

Add public GitHub discoverability topics:
```json
{"version":1,"action":"topics","repo":"mhatipog/repo-guardian","names":["chatgpt","github-automation","github-api","github-actions","ai-agents","repository-management","open-source","python"],"mode":"add"}
```

Create private research repo:
```json
{"version":1,"action":"create_repo","name":"research-r82","visibility":"private"}
```

Make a true public fork:
```json
{"version":1,"action":"fork","source":"octocat/Hello-World","name":"hello-world-public-fork"}
```

Rename an existing PUBLIC fork without losing its GitHub fork network or branches (inspect repo ID first):
```json
{"version":1,"action":"rename_fork","repo":"mhatipog/sqlglot","name":"queryport","expected_repo_id":1464458837,"expected_parent":"tobymao/sqlglot","description":"QueryPort: tested SQL parsing, dialect transpilation and semantic validation"}
```

Create a **private standalone copy**, retaining Git history without upstream fork association:
```json
{"version":1,"action":"private_copy","source":"octocat/Hello-World","name":"repo-guardian-smoke-private-copy"}
```

Schedule visibility from private to public (first inspect real repo ID):
```json
{"version":1,"action":"visibility","repo":"mhatipog/research-r82","visibility":"public","expected_repo_id":12345678,"expected_visibility":"private","acknowledge_public_exposure":true,"at":"2026-11-10T09:00:00Z"}
```

Bring back to private (does not undo public exposure):
```json
{"version":1,"action":"visibility","repo":"mhatipog/research-r82","visibility":"private","expected_repo_id":12345678,"expected_visibility":"public","at":"2026-11-11T09:00:00Z"}
```


Open a triage issue in a public upstream repository when the GitHub connector cannot write issues there:

```json
{"version":1,"action":"open_issue","fork":"mhatipog/example-fork","upstream":"upstream/project","head":"fix/example","expected_head_sha":"0123456789abcdef0123456789abcdef01234567","title":"Scoped cleanup removes unrelated folders","body":"Precise reproduction, expected behavior, impact, and test evidence. Provide at least 100 characters so the issue is actionable.","acknowledge_public_exposure":true}
```

The controller requires a personal owner token, verifies the public fork belongs to the upstream and checks the reviewed head SHA, then confirms the issue created or already present. It never claims that opening the issue constitutes maintainer triage or approval.

Open a PR from your reviewed public fork when the installed GitHub connector lacks upstream write permission:

```json
{"version":1,"action":"open_pr","fork":"mhatipog/example-fork","upstream":"upstream/project","head":"fix/example","base":"main","expected_head_sha":"0123456789abcdef0123456789abcdef01234567","title":"Fix a reproducible bug","body":"Describe the problem, tests and upgrade risks.","draft":false,"acknowledge_public_exposure":true}
```

The controller verifies the fork/upstream relationship and the exact head commit before publication, rejects arbitrary upstream repositories and stale branches, and verifies the created PR.


Post a **specific user-approved reply** to a maintainer on your own open PR (not a general-purpose discussion bot). Verify the original comment author, ID, exact body SHA-256, the PR's current head SHA, and the user's approved words before requesting publication. Comments are public and cannot be reliably retracted from notification emails:

```json
{"version":1,"action":"comment_pr","fork":"mhatipog/example-fork","upstream":"upstream/project","pr_number":123,"expected_head_sha":"0123456789abcdef0123456789abcdef01234567","reply_to_comment_id":98765,"expected_comment_author":"maintainer-login","expected_comment_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","body":"Thanks for the suggestion. Would the alternative also handle this case?","acknowledge_public_exposure":true}
```

Only a GitHub Conversation comment is supported, not an inline review, review approval, or draft discussion. Identical owner-authored comments are detected before posting; controller status comments never include upstream URLs. The example hash is a placeholder; compute the real SHA-256 of the original comment body.

Update the description of an existing, owner-authored upstream PR without posting comments. Copy the exact current PR body into `expected_body` so a concurrent edit is refused, and set `body` to the reviewed replacement. Keep the same verified fork and head SHA:

```json
{"version":1,"action":"update_pr_body","fork":"mhatipog/example-fork","upstream":"upstream/project","pr_number":123,"expected_head_sha":"0123456789abcdef0123456789abcdef01234567","expected_body":"Current PR description from GitHub","body":"Reviewed replacement PR description","acknowledge_public_exposure":true}
```

The controller verifies the owner's personal token, upstream/fork relationship, PR author and state, exact head SHA, and exact old body before editing; it re-reads the result and never posts a public comment.

Update an existing repo description/homepage (no visibility change):
```json
{"version":1,"action":"metadata","repo":"mhatipog/umig6-metering-quality","expected_repo_id":1435626896,"description":"PySpark metering data quality, source provenance, quarantine and legacy MIG6 migration readiness for Belgian energy pipelines","homepage":"https://github.com/mhatipog/umig6-metering-quality/tree/main/docs/HANDOFF.md"}
```

Repo Guardian creates upstream PRs **ready for review**. Omit `draft` or supply `"draft":false`; requests with `"draft":true` are rejected. It authenticates the publishing PAT as the account owner, never posts on upstream conversations using the GitHub Actions bot, and avoids linkable public PR URLs in private controller result comments.

## Owner approval of blocked CI on a reviewed first-time fork PR

Approving fork PR workflows is **not** approving the code review or merging the PR.
A fork PR may run untrusted code. Inspect the diff and workflow files first.
Supply exact PR head, author, repository ID and each workflow run ID/path.
The private controller rejects changed refs, unexpected workflows, non-fork PRs
or approvals in repositories not owned by the controller owner.

```json
{"version":1,"action":"approve_fork_workflows","repo":"mhatipog/dbt-chaos","expected_repo_id":1461046133,"pr_number":5,"expected_pr_author":"jarichb","expected_head_sha":"a417977e773407864b84f8b4279bed862aeec2a5","run_ids":[44550384408,44550384329],"expected_workflow_paths":[".github/workflows/framework.yml",".github/workflows/commerce-chaos.yml"],"acknowledge_untrusted_code_execution":true}
```

Use a separate private `RG:` issue for each inspected set of run IDs. A successful
response only confirms GitHub accepted approval, **not** that the tests passed.
Review Actions checks afterward, then separately review the PR.

## Enable one reviewed workflow on an owned public fork

Use an exact current default-branch commit SHA and workflow blob SHA from a
live inspection. Review the workflow and the code it executes, including
third-party actions, before approving activation.

```json
{"version":1,"action":"enable_fork_workflow","repo":"mhatipog/axe-core","expected_repo_id":1479879809,"expected_parent":"dequelabs/axe-core","expected_default_sha":"32d9bd503128d4b52d818ca89140c1debe5d70d5","workflow_path":".github/workflows/test.yml","expected_workflow_sha":"46a5f5009768dfb2e7fb9e1e052782dc971df5cf","acknowledge_workflow_execution":true}
```

The example hashes are historical; inspect again before using. This enables
only the named workflow through GitHub's documented workflow API. It does not
change repository-wide Actions policies, dispatch workflows, expose secrets,
enable deployment or release workflows implicitly, or approve third-party PRs.
An active workflow does not imply a run has been scheduled or tests passed.
If GitHub does not expose the workflow before first-time fork activation, use
the GitHub Actions page manually. Do not retry with broader permissions.
