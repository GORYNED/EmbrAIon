# Add EmbrAIon to a Project

## Ask your agent

Open the repository or an empty folder in your AI client and ask:

> Install EmbrAIon from https://github.com/GORYNED/EmbrAIon in this project and set it up.

The agent initializes the project, locks the release, installs the files for your client, then configures the project following the installed `project-bootstrap/SKILL.md`. It binds existing documents, keeps existing settings, records real checks, and reports what it skipped or could not decide. You do not write YAML. See [what remains for you](installation.md#what-remains-for-you).

If the repository already has its own AI-client configuration, use [Adopt an Existing Repository](existing-repository.md).

## Commands the agent runs

```bash
pipx install embraion

cd MyProject
embraion update --check   # upgrade an outdated launcher before init
embraion init
embraion update
embraion framework install
embraion install --host codex --destination .   # or copilot, claude-code
embraion status
embraion doctor
```

`init` writes only a version pin. `update` records the official wheel and its SHA-256 digest, and `framework install` verifies it and prepares the project runtime. If either fails, setup is not finished.

Install only the clients you use; `portable` is a host-neutral bundle:

```bash
embraion install --host codex --destination .
embraion install --host copilot --destination .
embraion install --host claude-code --destination .
embraion install --host portable --destination vendor/embraion
```

After the agent has recorded real checks:

```bash
embraion validate --strict
embraion check
```

`check` prints `NOT RUN  validation` when project tests are not part of it; list profiles under `check.validation-profiles` in `.embraion/policy.yaml` to include them. These commands check files; only a new AI-client session confirms that the client loaded them.

## What gets created

```text
.embraion/
├── .gitignore
├── project.yaml
├── knowledge.yaml
├── policy.yaml
├── deployments.yaml
├── routing.yaml
├── validation.yaml
└── agents.yaml
```

| File | Holds |
| --- | --- |
| `project.yaml` | project identity, framework pin, capability metadata |
| `knowledge.yaml` | references to project knowledge |
| `policy.yaml` | source classes, privacy, review and enforcement policy |
| `deployments.yaml` | project-owned model and provider choices |
| `routing.yaml` | optional model, effort and option overrides per host |
| `validation.yaml` | validation commands |
| `agents.yaml` | project agents; `[]` keeps the Core roles |

`.embraion/state/` and `.embraion/cache/` stay local.

## Next

- [Configure EmbrAIon](../configuration/index.md)
- [Your First AI Task](first-ai-task.md)
