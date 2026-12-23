# Independent Review

Every pull request and every substantial code or configuration change needs an independent review. Trivial work outside a pull request does not, unless a stricter project rule applies.

- First the author finishes the change, gets the required checks passing on the current commit, including CI, and reads the full diff and related code. Pending, missing, failing, or stale required evidence blocks the review. A check outside the change's impact may be marked not required; a required check is never waived.
- The Reviewer is a different agent from anyone who wrote or fixed the change, read-only, in the same authorized host, and routed through the project's configuration. When no such Reviewer is available, readiness is blocked; Lead's own review does not replace it.
- The first review covers the full change and confirms the exact head commit, the base, and the evidence.
- Every later commit or base change needs a new confirmation of the exact final head commit. That review covers only what changed since the confirmed commit and what the change affects; it does not repeat the whole review. Review the full change again only when the difference cannot be determined or the change alters the design.
- Reviewer confirmation does not authorize merge or release. A hosted bot review and a reviewer on another host are not required by default.
