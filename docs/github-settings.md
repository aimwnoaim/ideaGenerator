# Protected `main` settings

Apply in **Repository Settings → Rules → Rulesets** (or **Branches → Branch protection rules**):

1. Target branch `main`; enforce for administrators as well as contributors.
2. Require a pull request before merging; require one approving review from the other group member. Dismiss stale approvals after a new commit.
3. Require status checks: `Python checks`, `UI checks`, `retrieval-quality`, `container-build-and-scan`, and `manifest-validation` (use the exact check names shown by the first successful Actions run).
4. Require branches to be up to date before merging; block force pushes and branch deletion; require conversation resolution.
5. Do not allow direct pushes to `main`.

The repository owner must select the second member's GitHub identity for the review rule. The local GitHub CLI token is invalid in this session, so these settings are a HUMAN STEP unless valid repository administration access is restored.
