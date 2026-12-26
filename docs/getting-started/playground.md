# Five-Minute Sandbox

Try EmbrAIon in a new empty repository, without touching existing code.

## Ask your agent

> Create a new Git repository in a folder named embraion-playground, install EmbrAIon there from https://github.com/GORYNED/EmbrAIon and set it up.

The agent creates the folder, installs EmbrAIon, configures the project and shows you the result under `.embraion/`. You allow installing the launcher and open the new folder in a new session.

## What you should see

An empty repository has no tests, so the validation profiles stay empty and report `skipped`, not a false pass. Without overrides, routing resolves to `host-default`: the host still chooses the model. The agent must not invent checks ([Project Bootstrap](../configuration/bootstrap.md)).

```text
init
 ↓
project-owned .embraion/ contract
 ↓
host projection
 ↓
normal AI conversation
 ↓
routing / validation / policy inspection
```

The sandbox does not simulate paid provider calls or application tests.

## Commands the agent runs

```bash
mkdir embraion-playground
cd embraion-playground
git init

pipx install embraion
embraion update --check   # upgrade an outdated launcher before init
embraion init --name EmbrAIonPlayground
embraion update
embraion framework install
embraion install --host codex --destination .   # or copilot, claude-code

embraion doctor
embraion status
embraion policy show
embraion validation list
embraion route --host codex --route-class substantial --data PRIVATE
```

Then the agent configures the project following the installed `project-bootstrap/SKILL.md`. Runtime-only `.embraion/state/` and `.embraion/cache/` stay ignored.

## Next

Look at the reference projects [Minimal](../examples/minimal.md), [Python](../examples/python.md) and [Unity](../examples/unity.md), then [Add EmbrAIon to a Project](first-project.md) or [Adopt an Existing Repository](existing-repository.md).

To clean up, ask the agent to delete the `embraion-playground` folder.
