# Daily Workflow

EmbrAIon should make AI-assisted engineering more disciplined, **not more ceremonial**.

!!! tip "In plain English"
    Most days you should talk about the product, not the framework.

## Ask your agent

> Fix the retry flow and add regression coverage.

That should normally be enough.

## A normal day

| Step | What happens | What EmbrAIon contributes |
| --- | --- | --- |
| 1 | You ask for the outcome | Knowledge, policy, roles and optional routing already belong to the repo |
| 2 | The agent implements it | The host does the reasoning and uses the tools |
| 3 | The agent reviews its diff and runs required tests and CI | The candidate is ready for review |
| 4 | A separate read-only Reviewer checks it | Project routing supplies the reviewer |
| 5 | Merge or delivery | Optional enforcement makes selected gates deterministic |

You are asked about protected files, hard-to-undo decisions and the merge.

## Behind the scenes

![Daily AI-First workflow](../assets/diagrams/en/05-daily-workflow.svg){ loading=lazy }

The project contract can supply architecture knowledge, protected/private path rules, project-specific specialists, optional model/deployment routing, validation profiles, and review requirements.

## Configuration changes are different from product work

This changes the AI-engineering setup:

> Configure routing so complex architecture uses our reviewed deployment.

This does not:

> Fix the reconnect bug.

For product work the agent uses the existing contract and does not rewrite it casually.

## Review and finish

Before merging, check that the behavior is right, the relevant checks passed, protected paths were respected, the residual risk is stated, and an independent Reviewer confirmed the exact final PR-head SHA. See the [review lifecycle](runs-review.md#host-native-independent-review); no Copilot Review service is required. Every later commit needs a new confirmation, and merge or release permission stays separate.

## After an upgrade

Ask "Update EmbrAIon in this project." See [Updating Safely](../getting-started/updating.md).

## Commands the agent runs

Before substantial work, after an update, or when behavior looks wrong:

```bash
embraion doctor
embraion status
```

To check a change:

```bash
embraion validation run affected
embraion check
embraion enforcement check --local
```

`skipped` is not `passed`: configure an empty profile first. `check` prints `NOT RUN  validation` when project tests are not part of it.
