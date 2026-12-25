# Troubleshooting

Ask your agent first; it runs the commands below.

## Start here

Ask:

> Check the EmbrAIon setup of this project and fix what is wrong.

### Commands the agent runs

```bash
embraion doctor
embraion status
```

## `embraion` is not found

Ask:

> Make the `embraion` command available in new sessions.

The launcher is not on `PATH`, often after an installation into a virtual environment. Open a new session afterwards.

### Commands the agent runs

```bash
embraion --version
pipx ensurepath
```

## `Invalid .embraion/...`

Ask:

> Fix the invalid EmbrAIon configuration.

`embraion doctor` reports a broken `.embraion` file as an error and exits 1. Typical causes: a string instead of a list, a missing field, an unsupported data class or access value, settings in the wrong file. Fix the [canonical file](../configuration/project-files.md), not generated host output.

### Commands the agent runs

```bash
embraion doctor
embraion validate
```

## `Projection conflicts with user-modified or unowned files`

Ask:

> Show me the EmbrAIon file conflicts and install only the parts that do not replace our files.

The agent uses `--force` only after you decide that EmbrAIon should replace the file.

### Commands the agent runs

```bash
embraion projection diff --host codex --destination .
embraion projection diff --host codex --destination . --component skills
embraion install --host codex --destination . --component skills
```

## Host files are outdated

Ask:

> Refresh the EmbrAIon files for our AI client.

`update` does not rewrite host files; it lists the `install` commands to run. `status`, `doctor` and `check` report outdated files, also after a change of protected paths. Open a new session afterwards.

### Commands the agent runs

```bash
embraion status             # names the outdated hosts and the command for each
embraion install ...        # run the command that status printed
```

## Launcher and project versions differ

Ask:

> Move this project to the current EmbrAIon release.

Ordinary commands run the pinned release from the cache, so a difference is fine until you want to [update](../getting-started/updating.md).

### Commands the agent runs

```bash
pipx upgrade embraion   # for a pipx install; `embraion update --check` names the right command
cd MyProject
embraion update
```

## `Validation ... skipped` or `NOT RUN  validation`

Ask:

> Record our real test commands and include them in the EmbrAIon check.

`skipped` means the profile has no commands. `NOT RUN  validation` means `check` does not run project tests; list profiles under `check.validation-profiles` in `.embraion/policy.yaml`.

### Commands the agent runs

```bash
embraion validation list
embraion validation run affected
embraion check
```

## Validation failed

Ask:

> Run the failing check, find the cause and fix it.

The agent fixes the project and does not weaken policy to get a pass.

### Commands the agent runs

```bash
embraion validation run affected
```

## `Unknown validation profile`

Ask:

> Fix the validation profile name.

The request names a profile that `.embraion/validation.yaml` does not declare.

## Enforcement is disabled

Ask:

> Add the EmbrAIon check to CI.

It is off by default. To block merges, you make the check required in the GitHub repository settings. See [Enforcement](enforcement.md).

### Commands the agent runs

```bash
embraion enforcement status
```

## A protected path was changed

Ask:

> Check whether protected files were changed.

Host files are guidance, not a sandbox; validation and enforcement detect the change. Without a remote, `check --local` on the default branch covers uncommitted changes only and says so; add `--base-ref` for earlier commits.

### Commands the agent runs

```bash
embraion enforcement status
embraion enforcement check --local
embraion enforcement check --base-ref origin/main
embraion enforcement check --local --base-ref <commit>
```

## Unexpected `host-default` or the model did not switch

Ask:

> Show how routing resolves for this task.

`host-default` is normal: the AI client chooses its own model. `.embraion/routing.yaml` does not control the model picker of the client. `embraion execute` is a [separate path](../configuration/execution.md).

### Commands the agent runs

```bash
embraion route --host codex --route-class substantial --data PRIVATE
```

## Runtime cache takes space

Ask:

> Show old EmbrAIon runtimes and remove the ones we do not need.

The agent shows the dry run before `--apply`.

### Commands the agent runs

```bash
embraion cache list
embraion cache prune --older-than 90
embraion cache prune --older-than 90 --apply
```

## Still stuck?

See [Support](../oss/support.md), or ask the agent to prepare a GitHub Issue with the EmbrAIon version, operating system, command, error output and a minimal reproduction, without secrets or private project data.
