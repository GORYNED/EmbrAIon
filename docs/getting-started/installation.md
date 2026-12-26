# Installation

EmbrAIon uses one global launcher per machine. Each project pins the exact framework version it expects.

!!! tip "In plain English"
    Install the `embraion` command once. Individual repositories keep their own version pin, so one computer can work with projects on different EmbrAIon releases.

## Requirements

- Windows, macOS, or Linux
- Python 3.11 or newer
- `pipx` for the recommended isolated CLI installation
- Git on your `PATH`

### Git and GitHub

Git is a stated prerequisite of EmbrAIon. Project checks, worktrees, and the decision records read and change Git state. The worktree commands need Git 2.36 or newer, because they read `git worktree list --porcelain -z`. The CLI does not check the Git version for you.

GitHub is the supported hosting and delivery surface. The GitHub CLI `gh`, signed in, is needed only when `embraion worktree gc` verifies merged pull requests. Without it, cleanup keeps the resources it cannot prove.

The universal rules stay in the [worktree](https://github.com/GORYNED/EmbrAIon/blob/main/core/workflows/worktree.md) and [delivery](https://github.com/GORYNED/EmbrAIon/blob/main/core/workflows/delivery.md) workflows. Their Git and GitHub mechanics are in [one place](https://github.com/GORYNED/EmbrAIon/blob/main/core/workflows/git.md). The decision is recorded in [ADR 0001](../architecture/decisions/0001-git-is-a-prerequisite-git-mechanics-live-in-one-place.md).

## Ask your agent

Open the project in your AI client and ask:

> Install EmbrAIon from https://github.com/GORYNED/EmbrAIon in this project and set it up.

The agent checks Python, Git and the repository, installs the launcher, pins the release, installs the files for your AI client, and configures the project: it records its documents, checks and protected paths, following the installed `project-bootstrap/SKILL.md` (`.claude/skills/` for Claude Code, `.agents/skills/` for Codex, `.github/skills/` for Copilot). "Set up EmbrAIon" means both installing and configuring. Until both are done, `embraion doctor` reports the setup as not finished. If the host has not loaded the skill yet, the agent reads the official installation instructions first.

## What remains for you {#what-remains-for-you}

- allow installing the launcher;
- open a new session of the AI client, because it loads the new rules at its start;
- confirm edits of protected files when the client asks;
- if you want the check to be required, turn that on in the GitHub repository settings.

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

Then the agent configures the project ([Project Bootstrap](../configuration/bootstrap.md)).

The order matters: an old launcher that runs `init` first configures the project its old way. If `update --check` reports an outdated launcher, the agent upgrades it before `init` ([which command](updating.md#upgrade-the-launcher-that-runs)). A failed release or runtime check leaves setup incomplete and is reported.

If `pipx` is missing, install the launcher into a virtual environment (`python -m venv`, then `pip install embraion`) and put `embraion` on `PATH` so that later sessions find it.

Confirm the launcher:

```bash
embraion --version
embraion help
```

## One launcher, many project versions

Installing the launcher changes no repository. Each project records its version in `.embraion/project.yaml`. If it differs from the launcher, EmbrAIon runs that exact published release from `~/.embraion/versions/<version>/`.

## Platform notes

- **Windows:** after `pipx ensurepath`, reopen PowerShell so `PATH` is refreshed.
- **macOS:** `pipx` from Homebrew works well.
- **Linux:** install Python 3.11+ and `pipx` with your distribution's packages.

## Next

- Want zero risk? [Try the Five-Minute Sandbox](playground.md).
- Ready for a repository? [Add EmbrAIon to a Project](first-project.md).
