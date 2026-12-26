# Updating Safely

There are two versions: the launcher on the machine and the release each project pins. Updating the launcher migrates no project.

![Safe update flow](../assets/diagrams/en/11-safe-update.svg){ loading=lazy }

## Ask your agent

> Update EmbrAIon in this project.

The agent upgrades the launcher, moves the project pin, refreshes the host files, runs the checks and fixes what they report. You allow the upgrade and open a new session of the AI client. See [what remains for you](installation.md#what-remains-for-you).

## Commands the agent runs

```bash
pipx upgrade embraion       # or the command update --check names

cd MyProject
embraion update --check
embraion update             # ends with the install command for each installed host
embraion framework install
embraion install ...        # run each command that update printed
embraion doctor
embraion status
embraion check
```

`update --check` is read-only: it compares the launcher and the pin with the latest stable release and verifies its wheel and SHA-256 digest (`--json` for scripts).

`embraion update` ends by listing the `embraion install --host ...` command for every installed host whose files are out of date; run each one as printed, because it keeps the components and the Codex config mode that the project installed. `status`, `doctor` and `check` report outdated host files too, also after a change of protected paths.

## Upgrade the launcher that runs {#upgrade-the-launcher-that-runs}

A machine can hold several launchers, for example one from `pipx` and one from `uv tool`. A plain `embraion` starts the first one on `PATH`, so upgrading another one changes nothing. `update --check` names the tool that installed the running launcher, the command that upgrades it, and every other `embraion` on `PATH` (`launcher` in JSON):

| Installed with | Upgrade command |
| --- | --- |
| `pipx` | `pipx install --force embraion==<version>` |
| `uv tool` | `uv tool install --force embraion==<version>` |
| `pip` in a virtual environment | `<that python> -m pip install --upgrade embraion==<version>` |

The agent uses the same tool and does not ask you to delete files. After the upgrade it runs `embraion --version` outside the project: inside one, the pinned version answers. It asks you first when the command would replace a launcher installed from a local file, a folder or a URL, when it would install an older version, or when it would remove a launcher. A launcher older than this advice does not print it, so the agent also checks the `PATH` order itself.

## What update changes

`update` targets the installed launcher version, so install another launcher version first if you need another release. It moves the pin, adds missing compatible defaults and keeps project values. It validates the new configuration before writing and fails without changes if it is incompatible. It does not guess a migration for an incomplete layout, and it does not rewrite host files itself.

A project can stay on an older release; see [Runtime & Version Resolution](../reference/runtime-version-resolution.md). What stays stable between versions is in [compatibility](https://github.com/GORYNED/EmbrAIon/blob/main/SUPPORT.md#compatibility).
