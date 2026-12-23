# Security policy

Report vulnerabilities privately and keep credentials and personal information out of reports.

## Report a vulnerability

Use this repository's **Security → Report a vulnerability** option. Do not disclose a vulnerability in a public issue or pull request.

If private reporting is unavailable, contact the maintainer through a private channel you already use. If you have no private contact, open an issue asking only for a private security contact; omit the vulnerability details. No response-time commitment is promised.

Include the version (`embraion --version`) or commit, host operating system, expected behavior, observed behavior and the smallest reproduction. Use synthetic identifiers and redact credentials, user names and internal paths from logs.

## Supported versions

Security fixes go to `main` and ship with the next release. They are not backported to older versions: use the latest release. An older version stays installable for projects that pin it, but it gets no fixes.

## Scope and trust boundaries

EmbrAIon installs instructions, agents and hooks into a project, and runs the validation commands that the project configures with the invoking user's permissions. It is not a sandbox for untrusted projects or models. Instructions guide an agent; only the checks described in [enforcement](docs/guides/enforcement.md) stop an action. Read [security](docs/security.md) and [security data flow](docs/security-data-flow.md) before using it with private code.

Report cases where EmbrAIon runs unintended commands, sends or stores data against the declared data class, exposes a secret, reports a failed or missing check as passed, changes a protected file it should refuse, or installs a runtime whose artifact does not match the lock. Deliberately configured project commands are trusted input; document how a report crosses that boundary.

Validation evidence and run records are plain files and may include command output, host names and absolute paths; review and redact them before sharing.

## Research guidelines

Test only systems and data you are authorized to test, do not access or keep other people's data, do not disrupt services, and do not publish a vulnerability before a fix can be evaluated.

## If a secret is committed

Revoke or rotate it immediately. Removing it from the current tree does not remove it from Git history, forks, caches or existing clones. Coordinate any history cleanup with maintainers before rewriting shared history. Do not include the secret value in an issue, pull request or cleanup commit.
