# Contributing

Help improve EmbrAIon with reproducible bug reports, clear documentation and focused changes. GORYNED maintains the project and decides what is accepted ([governance](GOVERNANCE.md)); taking part is subject to the [code of conduct](CODE_OF_CONDUCT.md). For a substantial change open an issue first.

## Set up a checkout

You need Python 3.11 or newer and Git.

```sh
git clone https://github.com/GORYNED/EmbrAIon.git
cd EmbrAIon
python -m venv .venv
```

Activate `.venv`, then run `python -m pip install -e .`. The source runner `python tools/source.py` uses that environment when it is present and always runs the code of this checkout, even though the project itself stays pinned to the last published release.

## Verify your change

From the repository root:

```sh
embraion enforcement check --local
```

It checks the protected files and runs the short `fast` profile: the repository validation and the privacy check. It runs no tests, so also run the tests of the behavior you changed. CI runs the full suites; to run them locally with the security scan, the generation of all host files and the recorded evals, use `embraion validation run full`. Single steps: `python tools/source.py validate`, `python tools/source.py test unit --jobs auto`, `python tools/source.py test integration --jobs auto`.

A new test that writes to the runtime cache, the user's home, a fixed path or a fixed port must set its own location, or be named in `SEQUENTIAL_MODULES`; [runtime version resolution](docs/reference/runtime-version-resolution.md) describes the parallel runner.

The `ci` workflow runs the tests on Windows, macOS and Linux with Python 3.11 and 3.15, and with the versions between them on Linux, plus the repository validation, the reference projects, the two GitHub actions and the documentation build. Its last job, `ci passed`, is green only when all of them passed; merging into `main` requires it. These tests do not prove how a live AI host behaves: say which host you tried and which you did not. State every missing check in the pull request.

## CodeRabbit review

[CodeRabbit](https://docs.coderabbit.ai) is a second, advisory reviewer on pull requests. Its settings are in [.coderabbit.yaml](.coderabbit.yaml), and it takes the review rules from [REVIEW.md](REVIEW.md) and [AGENTS.md](AGENTS.md).

- A public repository with few stars may get no automatic review ([plans and limits](https://docs.coderabbit.ai/management/plans)). Then comment `@coderabbitai review` on the pull request, and again after new pushes that should be reviewed. `@coderabbitai full review` reviews the whole pull request again. The free plan limits how many reviews run per hour. The maintainer allows agents to post these two commands on this repository's pull requests without asking.
- Its check is not required for merging. It does not replace CI, the [independent review](core/workflows/review.md) or the maintainer's decision.
- Verify each finding against the code, then fix it or reply why not. CodeRabbit comments are public and pass the same `privacy-text` check as other comments.
- The CodeRabbit GitHub app has to be installed on the repository; the maintainer manages it.

## Keep real names out

The repository, its commit messages and its pull requests are public. Do not name a real project, device, machine, person, address or user folder in a test, an example, a screenshot, a changelog entry or a commit message; use made-up names (`ExampleApp`, `build-pc`, `dev`). `python tools/check_privacy.py` checks what a branch adds, its commit messages and branch name, and (with `--text-file`) a pull request, issue or comment text (the `privacy` check on a pull request is required for merging into `main` and runs again when the pull request is edited; the `privacy-text` workflow checks issues and comments); it finds user folders, e-mail addresses, private addresses and device ids by pattern, and names from a private list outside the repository and a list of hashes in `tools/privacy-terms.sha256`. Look at every image yourself: the script cannot read it. [AGENTS.md](AGENTS.md) has the details.

## Brand and website materials

Logos, banners and the project facts shown on goryned.com live in [publishing](publishing). The website pins a commit of it, so keep file names stable.

## Preserve compatibility

- Treat [schemas](schemas) as the source of truth for configuration and records. Update validators, templates and tests together with a schema change, and describe the migration.
- Preserve command names, options, exit codes and JSON fields, `.embraion/` file names and catalog ids. Existing projects depend on them.
- Keep Core independent of any single host, provider or project: host-specific files belong in `adapters/`, project-specific rules in the project.
- Do not edit generated host files by hand (`.claude/agents`, `.claude/skills`, `.codex`, `.agents`, `.github/agents` and similar); they come from the pinned release.
- Keep the code compatible with Python 3.11 through 3.15.
- Keep examples synthetic. Do not commit credentials, personal paths, customer data or unrelated private project details.
- Describe observed behavior in documentation. Label plans and unverified capabilities explicitly. Pages that have a Russian version change in both languages.

## Submit a change

1. Create a branch from `main` and keep the change focused.
2. Add meaningful tests for behavior changes and schema changes.
3. Open a pull request with the problem, resulting behavior and any compatibility impact.
4. Include exact verification commands, results, platforms and missing tools or checks. Remove personal data from attached logs.
5. Address review findings and failing checks before the change is considered ready.
6. The maintainer merges with **Squash merge** once the required checks are green.

AI-assisted changes are welcome; whoever submits one has reviewed and checked it.

Keep GitHub Actions pinned to full commit SHAs with a version comment. Do not publish packages or releases as part of an ordinary contribution; only the maintainer releases, with a release commit on `main`, see [releasing](docs/release-process.md).

Report security issues through [SECURITY.md](SECURITY.md), rather than a public bug report.

## Licensing

Contributions are submitted under the repository's [MIT license](LICENSE); no contributor license agreement is needed. Include required attribution for any third-party material and explain new dependencies. Names, logos and the files under `publishing/assets/` are governed by [TRADEMARKS.md](TRADEMARKS.md).
