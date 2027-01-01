# Support and compatibility

## Supported systems

- Windows, macOS and Linux.
- Python 3.11 through 3.15. CI tests the oldest and the newest version on every system and the versions between them on Linux.

## Compatibility

From 1.0.0 the version follows [semantic versioning](https://semver.org/). A changed default or other difference that a user can notice is named in the [changelog](CHANGELOG.md).

### Stable

Changed incompatibly only in a new major version:

- the commands `init`, `bootstrap`, `install`, `projection`, `policy`, `report`, `update`, `framework`, `sync`, `doctor`, `status`, `validate`, `check`, `cache`, `deployment`, `route`, `dispatch`, `context`, `run`, `session`, `validation`, `enforcement`, `security`, `mcp`, `harness`, `sources`, `organization`, `decisions`, `adr`, `pr-template`, `checkpoint`, `knowledge` and `worktree`, with their options, exit codes and JSON fields;
- the `.embraion/` files these commands read, their keys and schemas;
- the catalog ids of roles, skills, workflows and rules;
- the GitHub actions `actions/setup` and `actions/check` with their inputs.

A minor version may add commands, keys and JSON fields. A check that starts to report a real problem it missed before is a fix, not an incompatible change, even when a project that passed now fails.

### Not promised

The wording of human-readable output, the wording of rules and skills, the exact generated host files (they are regenerated on update), files in `.embraion/state/`, and internal Python modules.

### Experimental

May change in any release, with a changelog entry:

- the commands `execute`, `execution`, `pricing` (with `execution.yaml` and `pricing.yaml`), `learning` and `eval`;
- `claude-native` (with `claude-native.yaml` and the `scoped-agents` and `hooks` components);
- `capabilities` (with `external-capabilities.yaml`).

### Versions and pins

Versions before 1.0.0 get no migration support: a project on 0.x runs the update and fixes what the check reports.

A project may pin its framework version in `.embraion/project.yaml`. The global launcher may be newer: EmbrAIon then uses the exact published version the project names, so an upgrade stays a deliberate step.

## Get help

Open an issue for a bug you can reproduce, a problem on a supported system, a feature request or a documentation problem. Report a vulnerability privately, as [SECURITY.md](SECURITY.md) says. No response time is promised.

## Not covered

- other operating systems or Python versions;
- modified or repackaged copies of EmbrAIon;
- outages and faults of third-party tools and services;
- an unreleased checkout used as if it were a release.
