# EmbrAIon in 60 Seconds

!!! tip "In plain English"
    You keep the rules for AI work **with the repository**. Your AI client reads generated host-native instructions, while EmbrAIon keeps project knowledge, safety boundaries, validation, and routing in one reusable project contract.

## Ask your agent

> Install EmbrAIon from https://github.com/GORYNED/EmbrAIon in this project and set it up.

The agent installs EmbrAIon, then studies the project and records its knowledge, policy and real checks ([Project Bootstrap](../configuration/bootstrap.md)). You allow the installation and open a new session: see [what remains for you](installation.md#what-remains-for-you). After that, ask for ordinary engineering work:

> Add retry behavior when the connection drops.

## Commands the agent runs

```bash
pipx install embraion

cd MyProject
embraion update --check   # upgrade an outdated launcher before init
embraion init
embraion update
embraion framework install
embraion install --host codex --destination .   # or copilot, claude-code
```

Then the agent configures the project following the installed `project-bootstrap/SKILL.md`.

## What you get

1. **Project knowledge**: the architecture and source-of-truth documents that matter.
2. **Project policy**: canonical, protected, generated and external paths.
3. **Validation**: real commands that prove a change works.
4. **Host projections**: generated files that deliver these instructions to Codex, Copilot or Claude Code. They are not a second source of truth.
5. **Optional routing**: by default the host keeps choosing the model.
6. **Optional enforcement**: protected-path, validation and review checks at merge time.

## The smallest useful setup

For most repositories, focus on three things first:

| What | File |
| --- | --- |
| What should the AI know? | `.embraion/knowledge.yaml` |
| What should it respect? | `.embraion/policy.yaml` |
| How do we prove the change works? | `.embraion/validation.yaml` |

Everything else can stay at its safe default until you need it.

## Next

[Try it safely in the sandbox](playground.md).
