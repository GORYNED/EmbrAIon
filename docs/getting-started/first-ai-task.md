# Your First AI Task

## Ask your agent

If EmbrAIon is not set up in the project yet, ask first:

> Install EmbrAIon from https://github.com/GORYNED/EmbrAIon in this project and set it up.

Then open a new session and ask for the outcome:

> Add a retry action when the connection fails and add regression coverage.

You do not need to name EmbrAIon, agents, models or checks: that setup belongs to the repository.

## What the agent does

The Lead reads the project rules, does small work itself or picks only the roles that add value, classifies each delegated task and applies project routing, runs the checks, obtains an independent read-only review when Core or project policy requires it, and reports what was not run. See [Codex](../hosts/codex.md) for how hosts receive this guidance. It is guidance, not a guarantee: checks and review still need real evidence.

![A code change checked before it is reported done](../assets/screenshots/code-task.png){ loading=lazy }

*A card drawn from the log of a real new session with EmbrAIon 1.0.0 (a selection of commands and an excerpt of the answer).*

## What you are asked

Decisions that change the goal or are hard to undo, edits of protected files, and whether to merge. You review the change.

## Commands the agent runs

```bash
embraion doctor
embraion status
embraion validation list
embraion validation run affected
```

!!! warning
    `skipped` is not a pass. It means the profile has no commands.

If host files were changed on purpose:

```bash
embraion projection diff --host codex --destination .
```

![Your first AI task](../assets/diagrams/en/08-first-ai-task.svg){ loading=lazy }

Next: [Daily Workflow](../guides/daily-workflow.md).
