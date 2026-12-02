#!/bin/sh
# Protects main: changes only through pull requests, at least one approving review from someone other than
# the author, approvals dismissed when new commits arrive, the "PR checklist" check must pass, all review
# conversations resolved, and the rules apply to admins too. Run once by the repository owner:
#   sh .github/setup_branch_protection.sh
# Works on a public repository with a free account. If the repository is made private again, it needs GitHub Pro
# (free for students with the GitHub Student Developer Pack).
set -e
REPO=${REPO:-donpedro98/mgt-634-final-project}
gh api -X PUT "repos/$REPO/branches/main/protection" -H "Accept: application/vnd.github+json" --input - <<'JSON'
{
  "required_status_checks": {"strict": true, "contexts": ["PR checklist"]},
  "enforce_admins": true,
  "required_pull_request_reviews": {"required_approving_review_count": 1, "dismiss_stale_reviews": true},
  "restrictions": null,
  "required_conversation_resolution": true,
  "allow_force_pushes": false,
  "allow_deletions": false
}
JSON
echo "main is protected."
