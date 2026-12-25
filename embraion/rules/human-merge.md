# Human Merge

The project's merge mode decides who merges a pull request. Without a declaration it is `human-only`.

- `human-only`: agents stop at a reviewable pull request with evidence. A human merges.
- `owner-permission`: an agent may merge only when the owner explicitly permitted merging that pull request, the required checks passed on its final head, and the independent Reviewer confirmed that exact head. Otherwise it stops as in `human-only`.

In every mode, automation never enables auto-merge and never bypasses the merge decision.
