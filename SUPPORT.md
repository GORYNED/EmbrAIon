# Support and compatibility

## Supported systems

- Windows, macOS and Linux.
- Python 3.11 through 3.15. CI tests the oldest and the newest version on every system and the versions between them on Linux.

## Compatibility

What must stay stable is listed in [CONTRIBUTING.md](CONTRIBUTING.md#preserve-compatibility). A changed default or other difference that a user can notice is named in the [changelog](CHANGELOG.md).

Before 1.0, a patch release (`0.x.y`) should not require a project migration. A minor release (`0.x.0`) may change the command line, schemas, generated host files, routing metadata and runtime behavior; the changelog describes the migration.

A project may pin its framework version in `.embraion/project.yaml`. The global launcher may be newer: EmbrAIon then uses the exact published version the project names, so an upgrade stays a deliberate step.

## Get help

Open an issue for a bug you can reproduce, a problem on a supported system, a feature request or a documentation problem. Report a vulnerability privately, as [SECURITY.md](SECURITY.md) says. No response time is promised.

## Not covered

- other operating systems or Python versions;
- modified or repackaged copies of EmbrAIon;
- outages and faults of third-party tools and services;
- an unreleased checkout used as if it were a release.
