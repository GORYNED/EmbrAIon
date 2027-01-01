# Changelog

## Unreleased

## 1.2.0 - 2027-01-01

Hand edits of generated host files no longer pass unnoticed.

### Changed

- `embraion check` fails when a host file that EmbrAIon generated was changed by hand, also for hosts and components that `.embraion/policy.yaml` does not declare under `projection`, and names the files and the commands that compare and restore them. `embraion doctor` warns about the same files. Before, such an edit passed unnoticed unless the component was declared. With the local installation record every recorded file is compared. Without it, as in a fresh CI checkout, a component counts as installed when at least one of its files is identical to the generated one, so a project's own files are not reported for their names alone, and a deleted file or a component whose files were all changed is not noticed there; declare the components to verify them in full. Line-ending differences alone are not edits. Without the record, the portable bundle and installations outside the project root are not compared. `doctor --json` does not list these files. A generated file replaced by a link is not followed, so it is not noticed without the record.

## 1.1.1 - 2026-12-31

Findings of a live check of 1.1.0 in Claude Code on Windows and macOS, and three minor findings of the last review before 1.1.0.

### Fixed

- `embraion doctor` and `embraion validate` no longer stop with "No such file or directory" on Python 3.11 when a file or folder is removed while they are checking the framework files.
- `embraion check` names the setting to change when it fails on a Codex config that it can tell was merged with the project's own settings while `.embraion/policy.yaml` does not set `projection.codex.config-mode: merge`.
- `embraion check` warns about a host whose files could not be compared because of a component the policy does not declare, as `status` and `doctor` already did.
- `embraion status`, `doctor` and `check` warn about Claude Code scoped agents and hooks that stay installed after `.embraion/claude-native.yaml` is removed, and name what to delete. The warning is in the text output only. Exit codes do not change.
- `embraion check`, `status` and `doctor` name a `.claude/settings.json` that is not valid JSON while EmbrAIon rules or hooks belong in it, and `check` fails. Claude Code applies nothing from such a file, so protected paths were not guarded, and all three commands reported no problem.
- `embraion status`, `doctor` and `check` warn when the installation record still points to another folder, as after a project is copied or moved. Before, outdated host files were silently not noticed there. `status --json` then gives `null` for `outdated-host-files`, because they were not compared.
- The shell guard also asks about `git checkout` of a path without `--`, `curl -o` and `wget -O`, `Get-ChildItem` piped into `Remove-Item` or `Move-Item`, and writes passed to `powershell -Command` or `cmd /c`, and a path piped into `Remove-Item`, also through a simple `Where-Object { ... }` block.
- The shell guard follows symbolic links, so a write through a link into a protected folder is asked about. Removing the link itself is not.
- The shell guard asks about `git restore .` and `git checkout -- .`, and other folders that hold protected paths.
- `embraion check` and `route --audit-authority` say what to do when the shared `.claude/settings.json` sets a model or effort, and `doctor` warns about it and other routing-authority findings.
- A failed `projection-<host>` step of `embraion check` for edited files says which files differ and which commands to run, instead of printing its whole report.
- `embraion install --force` also counts the files it replaced.
- `embraion doctor` warns about edited files of components the policy declares, on which `check` fails.
- The shell guard asks about `git restore :/`, `git checkout -f` and `git switch --discard-changes`.
- A broken `.embraion/agents.yaml` no longer stops `embraion check` without a report when the host files were installed on this machine.

## 1.1.0 - 2026-12-25

Findings of a live check of 1.0.0 in Claude Code.

### Added

- With protected paths, the Claude Code installation also adds a `PreToolUse` hook, `embraion policy guard-shell`. It asks before a Bash or PowerShell command that plainly writes into a protected path; before, only the editing tools were asked about. It does not see what scripts do. Reinstall the host files to get it.
- `embraion update --check` says which tool installed the running launcher, gives the command that upgrades it, and lists other launchers on `PATH` (`launcher` in JSON).
- `embraion bootstrap plan` takes literal check commands from code blocks in `README.md`, `CONTRIBUTING.md` and `AGENTS.md` for profiles that nothing else filled.

### Changed

- The warning about outdated host files names the files (`paths` in JSON).
- The setup instructions check the launcher before `embraion init`.

## 1.0.0 - 2026-12-25

The first stable release. The commands, project files, exit codes and JSON fields listed as stable in [SUPPORT.md](SUPPORT.md#compatibility) now change incompatibly only in a new major version. The commands `execute`, `execution`, `pricing`, `learning`, `eval`, `claude-native` and `capabilities` are marked experimental and may change in any release.

This release was not checked live in Codex and GitHub Copilot. Earlier versions worked there, because EmbrAIon was originally developed with them; automated tests cover the generated files.

### Added

- EmbrAIon says when the installed host files are out of date: after an update, and after a change of protected paths, project specialists or other project settings. `embraion update` ends with the `embraion install` commands to run, `status` and `doctor` show a warning, and `check` fails with the command. Before, a project kept the old instructions without notice.
- The documentation starts with what to ask the agent. The commands follow as reference, because the agent runs them.

### Changed

- `embraion check` reports `NOT RUN  validation` when the project's own commands are not part of the check, and its last line names every check that did not run. The JSON report has `not-run`. Before, a pass did not say that the project's tests had not run.
- `embraion doctor` reports a `.embraion` file that is not valid YAML as an error and exits 1. It also lists the declared project documents, and diagnoses declared capabilities for every installed host instead of Codex only.
- A project file that is not valid YAML stops any command with one message that names the file, line and column, instead of a Python traceback.
- `embraion route --audit-authority` says that a generated host file is out of date or edited, once for each file, instead of calling its lines duplicate routing facts.
- `embraion enforcement check --local` says when it could compare only uncommitted changes, because the repository has no remote.
- `embraion update` says when the version is unchanged.
- The published package no longer contains the raw evaluation reports, which were most of its size. They stay in the repository.

### Removed

Breaking for projects on 0.x:

- The `builtin:unity` capability entry (`kind: managed-bundle`) and the `selected-skills` key in `.embraion/external-capabilities.yaml`.
- Version pins that end in `-dev`.
- Projection records without a destination, `.embraion/state/projections/<host>.json`.
- Null `proposed-target.id` values in learning records.
- The `status` field of `framework.yaml`.
- In the JSON report of `embraion doctor`, `project-controls.knowledge` is now `project-controls.knowledge-maintenance`, and `project-controls.capabilities.host` is replaced by `hosts` and a `host` in each entry.

### Upgrade notes

- Upgrade the launcher, run `embraion update`, and then run the `embraion install` commands it prints. Open a new session of the AI client afterwards.
- `embraion check` can fail after this upgrade in a project whose host files were already out of date. Run the command it prints.
- To run the project's tests as part of `embraion check`, list the profiles under `check.validation-profiles` in `.embraion/policy.yaml`.

## 0.35.0 - 2026-12-23

### Changed

- The instructions that every session loads are shorter: the startup rules shrink by about 40 percent, and the Codex `developer_instructions` by about 70 percent. Repetition is removed; prohibitions and approval requirements stay. The rules on artifact authority, security, integrations, learning, and Spec Kit are listed at startup with the condition for reading them, and their text is in `references/rules/` of the `orchestration` skill.
- The `orchestration` skill is a short entry point. The assignment routing contract and the native guidance of the host moved to its `references/delegation.md`, which Lead reads before dispatching an assignment.
- Lead does work that fits in one context itself. It delegates when a separate context, parallel work, or independent judgement helps. A read-only Architect analysis is still required before an unrecorded decision about architecture, ownership, or dependency direction across packages; a separate Worker is not.
- A later commit still needs a new Reviewer confirmation of the exact head, but that review covers only what changed since the confirmed commit and what the change affects. Before, the whole change was reviewed again.
- `embraion enforcement check --local` runs the `fast` validation profile instead of the profile configured for the gate. The gate used by CI is unchanged.

### Fixed

- The LiteLLM adapter accepts answers from Anthropic models. LiteLLM does not name the provider in those answers, so the adapter rejected each of them; it now also uses the provider that LiteLLM reports when it makes the call. An answer whose provider is unknown or different is still rejected.

### Upgrade notes

- Run `embraion install` for each host. In Codex, install the `skills` component together with `config`: the startup instructions now point to the `orchestration` skill instead of repeating it.
- Put the short checks you want before every push into the `fast` profile of `.embraion/validation.yaml`. When it is empty, the local check reports validation as not run. To run the gate's profile locally, use `embraion validation run <profile>`.

## 0.34.1 - 2026-12-23

### Fixed

- The LiteLLM adapter returns the answer of a completed call. On Windows its child process crashed while exiting, so the adapter reported every call, also a successful one, as a `transport` failure.
- The optional `litellm` extra and the LiteLLM execution adapter move from the exact version 1.88.6 to 1.114.2, which fixes GHSA-g5ff-637f-6q2m. That defect is in the LiteLLM proxy server, which EmbrAIon does not start.

### Upgrade notes

- The adapter accepts only the exact LiteLLM version, so reinstall `embraion[litellm]` after upgrading. A usage-evidence file that names `adapterVersion` 1.88.6 no longer matches: snapshot-derived cost stays unknown until the evidence is re-recorded for 1.114.2. Execution is not blocked by stale evidence.

## 0.34.0 - 2026-12-23

### Added

- `embraion enforcement check --local` checks the author's own changes, committed or not, against protected paths and the validation profile without enabling the enforcement gate or adding a file to the repository. A missing validation profile is reported as not run, and a protected entry that matches no file is listed. The gate used by CI is unchanged.
- Claude Code projection component `permissions`: with declared protected paths, `embraion install --host claude-code` merges `permissions.ask` rules into `.claude/settings.json`, so Claude Code asks before editing them. Other settings are preserved, and rules are removed when a path is no longer protected.

### Fixed

- Protected paths reach every host. They were stored only in `.embraion/policy.yaml`, so a new session could edit them without asking. They are now part of the startup rules for Claude Code, Codex, and Copilot, and of the writable Codex agent profiles. The `protect-paths` recipe reinstalls the host projections.
- The Claude Code guidance matches current host behavior: `AGENTS.md` loads by itself when no `CLAUDE.md` applies, and `Agent` can accept a per-call `effort`. Routing and `dispatch` are unchanged.
- One setup request now covers the whole setup. The README and the getting-started pages describe configuration as the second part of setup, and `embraion install` and `embraion doctor` report the setup as not finished until the project is configured. Before, `doctor` said that everything looked good.
- A standing limit in ordinary words, such as "do not change this folder without asking me", is recorded as a protected path at once. Before, the agent only promised it in the chat, and the next session did not know.
- Codex dispatch refuses a turn count in the project option `fork_turns`. Current Codex treats a count such as `"3"` as the full history, so the child received the whole conversation instead of a bounded part.
- The Codex documentation no longer says that a read-only role stays read-only. Codex gives a spawned agent the parent session's permissions; a boundary that must hold needs a read-only session.
- Claude Code subagents are no longer told to read the Lead contract, and only Lead is pointed at the `routing-configuration` skill.
- The setup skill and the update recipe name the required `--host` of `embraion projection verify`, and the orchestration skill no longer refers to a workflow file that is not installed into projects.
- Statements about Claude Code, Codex, and Copilot match their current documentation. The generated enforcement workflow uses `actions/checkout@v7`, and `regex` releases of 2027 are accepted.
- CI runs in one workflow, `ci`, which also builds the documentation, covers Python 3.11 to 3.15, and ends with one summary check, `ci passed`. Actions, including those inside the reusable `actions/setup` and `actions/check`, are pinned to commits, and Dependabot proposes updates monthly.
- The contribution, support, security, governance and brand documents, the pull request template and the issue forms are shorter and follow one common form, and the license names the copyright holder. A privacy check looks for real names, addresses and user folders in what a change adds: locally, before an agent pushes, and on pull requests, issues and comments.
- The list of Project Contract Slots in the Project Bootstrap skill and the documentation includes `decisions`.

### Upgrade notes

- A project that already declares `sources.protected` gets the new rules on its next `embraion install`. Claude Code then asks before editing those paths, `.embraion/policy.yaml`, and `.claude/settings.json`; non-interactive runs without a permission handler have such edits refused. Projects without protected paths get no new permission rules or protected-path text.
- A project route with a Codex `fork_turns` turn count is now blocked by `embraion dispatch`. Set `fork_turns: none` and pass the needed context in the assignment.
- `embraion install` and `embraion projection verify` stop with an error when `.embraion/policy.yaml` is empty, contains only comments, or is not a mapping. Before, they ignored such a file. Restore its content, or delete the file if the project has no policy.

## 0.33.4 - 2026-10-08

### Fixed

- Upstream `embraion check` distinguishes canonical routing violations from examples and test evidence without weakening checks in consuming projects.
- Managed runtime installation on Windows diagnoses long cache paths before replacing an existing runtime, and cached runtime markers must resolve inside the installed wheel.

## 0.33.3 - 2026-10-08

### Fixed

- Push checks compare against the verified previous commit, while pull requests compare against their target branch. Required comparison checks fail closed when the base is unavailable.
- API execution envelopes detect common literal absolute POSIX and Windows paths, including Unicode path segments, before external routing.
- First-project guidance now documents official artifact locking, SHA-256 verified runtime installation, host projections and final strict validation. Host activation is reported separately from installed files.
- The GitHub token test fixture matches the unchanged secret scanner contract, and Windows parallel unit scheduling avoids a worktree-housekeeping cleanup race.

## 0.33.2 - 2026-10-08

### Fixed

- First-project setup now directs agents to verify the current official release and record its exact artifact lock after initialization. Existing project pins remain unchanged during routine setup; partial installations fail closed when their pinned release or launcher cannot be verified.

## 0.33.1 - 2026-10-08

### Fixed

- Routing-authority audit enumerates tracked and non-ignored untracked files in Git projects, so an ignored host worktree cannot create a false duplicate-route finding. Git repository probes fail closed when their state cannot be established.
- The Windows descendant-supervision test fixture waits for confirmed terminated child handles before temporary-directory cleanup, avoiding a cleanup race without changing production supervision.

## 0.33.0 - 2026-10-07

### Fixed

- Security and organization scans apply declared roots and ignored/generated file boundaries before reading content or applying scan limits. Scans keep reporting findings in retained evidence rather than changing policy or limits to obtain a pass.
- Validation fails closed when a command's process container or output drain cannot be confirmed or when a root exits with live contained processes. An enabled clean-tree guard also fails when its baseline or exact HEAD cannot be established. Windows commands enter a kill-on-close Job Object before release; POSIX commands are supervised within their process group. POSIX children that deliberately create a new session remain outside that group.
- LFS preflight checks the direct per-worktree index-lock path, including a dangling symbolic link, and keeps the remote, filter, exact-HEAD and clean-tree gates when HEAD has no LFS pointers.

### Added

- `embraion worktree lfs-preflight --path ... --expected-head ...` verifies a registered feature worktree's exact commit, clean and unlocked state, installed LFS filter, committed LFS attributes, hydrated file hashes, and unchanged state before and after hydration. It accepts an optional remote.
- `embraion policy show --ref ... --json` reads a strictly validated project policy from one resolved Git commit, allowing consumers to inspect historical policy without their own YAML parser.
- `embraion validation command` accepts one exact executable and argument vector as bounded JSON on stdin, reuses contained process supervision, and returns lifecycle JSON. Optional logs redact inherited environment and argument values, and omit child text when capture truncates.
- `embraion worktree lfs-preflight --allow-unmanaged` permits an existing Git-registered worktree without claiming EmbrAIon lifecycle ownership; `--primary-branch` verifies the stable primary checkout when required by a project.

### Changed

- Project bootstrap instructions cover first installation, stale launcher upgrade, partial installation repair, and no-op repeat requests through agent-owned steps, including fresh host activation checks.

## 0.32.0 - 2026-10-07

### Fixed

- Stored validation plans must match the complete recomputed selection and provenance. Deduplicated area commands retain their documented absence of profile timeouts and parameters; every selected or escalated profile still contributes its clean-tree and output-limit safeguards.
- Implicit protected-source mode selection rejects schema-invalid merge-base enforcement blocks. Validation rejects dangling source-registry symlinks, and Codex working-directory drift findings omit local path values.

### Added

- `embraion check` and `actions/check` can run project validation profiles: the new `check.validation-profiles` list in `.embraion/policy.yaml` adds a `validation-<profile>` step per profile. Each step runs the profile as `embraion validation run` does and keeps its evidence. A profile that is not `passed`, is empty, is unknown, or needs a missing required parameter fails the step. The action gains an optional `upload-evidence` input (default `false`) that uploads `.embraion/state/validation/` as an artifact.
- `.embraion/decisions.yaml` accepts `extra-triggers`, appended to `triggers` or to the default trigger. Trigger ids must be unique across the lists.
- The security scan compares the optional `cwd` and `required` of a Codex MCP declaration in `.embraion/integrations.yaml` with the observed server and reports a mismatch as `integration-mismatch`; values are redacted and the keys are valid only for `host: codex`.
- `embraion pr-template` writes the shipped, project-neutral `.github/pull_request_template.md` and never overwrites an existing one. `embraion init` does not create it.
- The `compatibility-migration` skill states four general compatibility rules: do not reuse retired identifiers, deprecate before removal with a stated period, readers tolerate unknown fields, a failed migration leaves source data recoverable.
- Validation runner: command entries may be mappings with `required: false` and `requires` (executables, env, platforms); unmet prerequisites report `blocked` and optional failures become warnings. Profiles gain an optional `clean-tree` guard (Git status before and after, a dirty baseline is tolerated, blocked outside Git) and an opt-in `output-limit-bytes` that keeps head and tail of long output with a truncation marker. Timeouts record `termination: confirmed|unconfirmed`; an unconfirmed termination fails the profile and stops later commands.
- Optional declarative validation plan in `.embraion/validation.yaml` (`areas`, `impact`, `full-reasons`, `default-area`) with `embraion validation plan` and `validation explain`, and `validation run --base-ref/--head-ref/--include-worktree/--plan/--full-justification`. The plan is stored with the run evidence as `plan.json`. Projects without the new keys are unchanged.
- Opt-in `enforcement.protected-sources: base-tree` (and `embraion enforcement check --protected-sources`) reads the protected list from the policy at the merge base, rejects removed or narrowed entries, compares protected paths by Git object ID, and allows only a complete byte-identical directory relocation to another protected location. It fails closed on a missing policy, merge base or shallow history. The default `name` mode is unchanged.
- Optional project source registry `.embraion/sources.yaml` (role, write policy, doc and raised data class per source id) with `embraion sources list|status|set`; machine-local availability stays in ignored state and is never printed. `embraion validate` checks the registry, a `workspace-write` execution request that names a source without write permission is refused, and the security scan reports a tracked file that contains a recorded local source path.
- Opt-in `worktree.lfs: hydrate` in `.embraion/project.yaml` (default `none`): `embraion worktree create` and `worktree register` fetch the exact HEAD's Git LFS content from the repository's own LFS remote, check it out and verify every LFS file by size and SHA-256; failure exits 1 and keeps the worktree.
- Every `.embraion/` file and key, including `sources.yaml`, validation areas and guards, `worktree.lfs`, `check.validation-profiles`, `enforcement.protected-sources`, `extra-triggers` and `embraion pr-template`, can be filled from a plain request in any language. The project-bootstrap, routing-configuration and architecture-decision skills ship a configuration matrix and recipes. New page "Configure by asking" (en/ru). A unit test fails when a new file or key has no matrix entry.
- `python tools/source.py test unit|integration` accepts `--jobs N|auto` to run test modules in parallel processes with isolated temporary directories, combined totals and a discovery-count check; the default is unchanged and the repository's own CI uses `--jobs auto` with the same job names.

### Changed

- Git is a stated prerequisite and GitHub the supported delivery surface (ADR 0001, issue #86). The Git and GitHub mechanics of the worktree and delivery workflows now live in `core/workflows/git.md`; the workflows keep the universal rules. The installation requirements state the Git prerequisite. The decision itself changes no command behavior.
- Compatibility: `project.yaml` now validates a top-level `worktree` object (`lfs: none|hydrate`, unknown keys rejected), so a project that already keeps its own top-level `worktree` key there must rename it; every command that reads the project overlay reports the error. Evidence records written by the validation runner can gain keys without any new option: `termination` on a timed-out command, `stdout-head`/`stderr-head` and `output` when a stream exceeds the 8000-character tail, and an unconfirmed termination now stops later commands even without `--fail-fast`.

### Fixed

- Cross-platform tests construct quoted Git paths in the index without changing repository configuration, and tolerate Git maintenance removing a lock during test cleanup on Python 3.11.
- Protected-source mode selection fails closed when the merge base cannot be proven or its existing policy is unreadable or malformed, preventing a policy downgrade to `name`. A proven legacy base without a policy or mode keeps the default; the explicit CLI override remains supported. Implicit mode selection now requires full Git history even for `name`.

## 0.31.0 - 2026-10-07

### Changed

- The optional `litellm` extra and the LiteLLM execution adapter move from the exact version 1.77.7 to 1.88.6, which fixes CVE-2026-84377. The adapter still accepts only the exact reviewed version, so a usage-evidence file that names `adapterVersion` 1.77.7 no longer matches: usage semantics become unknown and snapshot-derived cost stays unknown until the evidence is re-recorded for 1.88.6. Execution is not blocked by stale evidence, but the host child rejects any installed LiteLLM other than 1.88.6, so reinstall `embraion[litellm]` after upgrading. The adapter's mocked tests pass; a live provider call with 1.88.6 was not run.

## 0.30.0 - 2026-10-07

### Added

- Optional `check` section in `.embraion/policy.yaml` declares the `embraion check` options: `organization` (`full`, `compare` or both, reported as `organization-full` and `organization-compare`; `compare` is `NOT RUN` without `--base-ref`), `fail-on` and `all-files`. `--fail-on` overrides `fail-on` and `--all-files` turns the full scan on; without the section behavior is unchanged.
- Reusable composite action `GORYNED/EmbrAIon/actions/check` runs `embraion framework install` for a locked pin and `embraion check` after the setup action, defaulting the base ref to the pull request base branch, so consumer CI needs no project flags.

## 0.29.0 - 2026-10-07

### Added

- Architecture decision records are part of the workflow. A `decisions` project contract slot binds the folder of records (`docs/architecture/decisions/` when unbound); unlike the other slots it names a folder, and `embraion validate` and `embraion context slots` accept it as one.
- Optional `.embraion/decisions.yaml` declares which changes are architectural, through `triggers` with `paths`, `changes` and `patterns`, plus the `index` and `template` file names. The default trigger is an added or deleted package manifest; an empty file enables the check with it. `embraion decisions check --base-ref <ref>` fails a change that fires a trigger without adding or modifying a record in the folder or carrying a `Decision-Waiver: <reason>` commit trailer or `--waiver` text, and reports `no-trigger`, `recorded`, `waived`, or `missing-record`. Without the file the check is skipped and nothing changes.
- `embraion check --base-ref <ref>` runs the decisions check when `.embraion/decisions.yaml` exists. Without `--base-ref` it prints `NOT RUN  decisions` and does not fail, and the JSON entry has `passed: null`.
- `embraion adr new "<title>"` creates the next numbered record from the project template, adds the index row to the existing table's columns, and creates localized copies with `--locale`. It never reuses a number found in the folder, the index, or the folder's history on any ref, and creates the folder, template, and index in a project that has none.
- The `architecture-decision` skill finds the folder through the `decisions` slot and describes the scaffold and the check. The planning and orchestration skills ask whether a task makes an architecture-level decision, and the review skill checks that it is recorded or waived with an acceptable reason.

## 0.28.0 - 2026-10-07

### Added

- `embraion check` runs, from the project root, every check the project configuration selects and exits 1 when any fails: `validate --strict`, `route --validate`, `route --audit-authority`, `security scan` (with `--fail-on` and `--all-files` passed through), `projection verify` for each host whose components `.embraion/policy.yaml` declares, `claude-native status --require` for declared Claude Code `scoped-agents` and `hooks`, and `organization check --require-config` when `.embraion/organization.yaml` exists (compared against `--base-ref` when given). Consumer CI needs one step instead of a list of internal commands.
- Optional `projection.<host>.components` in `.embraion/policy.yaml` for `codex`, `copilot` and `claude-code`, plus `projection.codex.config-mode`, declare the projections `embraion check` verifies.
- Optional `privacy.sources` in `.embraion/policy.yaml` gives each stable source ID its data class. When declared, an execution request may name only listed sources, and its data class must be at least the highest class of those sources. Execution and preflight now read the whole `.embraion/policy.yaml` to find it, so a policy that fails its schema also fails those requests.

## 0.27.0 - 2026-10-06

### Added

- Project-owned skills under `.embraion/skills/<name>/SKILL.md` are projected by the `skills` component next to the Core skills for Codex, Copilot and Claude Code, recorded in the projection ledger, and checked by `projection diff` and `projection verify`, including removed skills as obsolete. A name that matches a Core skill, an unsafe name, a symbolic link, or `SKILL.md` front matter without a matching `name` and a `description` stops projection before anything is written.
- Project specialist profiles for Claude Code, Codex and Copilot list the specialist's `triggers` and `outputs`, and the projected `orchestration` skill gets a `Project specialists` section with each specialist's ID, purpose, and declared triggers and outputs. Nothing is added when `.embraion/agents.yaml` declares no specialists.
- Optional `.embraion/integrations.yaml` declares expected MCP servers per host (`id`, `host`, `command`, `args`, `transport`, `access`, environment-variable names in `env-vars`, and `portable`). When it exists, `embraion security scan` and `doctor` report missing, unexpected, and mismatched servers (command, arguments, transport, environment-variable names), non-portable declarations with machine-absolute paths, invalid declarations, and unreadable host configuration as high-severity `integration-drift` findings. A `portable: false` server that is not configured is not reported as missing, and a Codex entry with `enabled = false`, which only switches a server off, is not compared. Without the file nothing is compared.
- Validation profiles accept an optional `timeout-seconds`: one value for every command or a list with one value per command. `--timeout` overrides it.
- `embraion validation run` writes each command's full redacted output to `.embraion/state/validation/<evidence-id>/command-<index>.log` and records the log path and effective timeout per command. With `--run-id`, commands receive the run ID as `EMBRAION_RUN_ID`.
- Core rules: preserve observable runtime behavior unless the task authorizes a change and default new options to the previous behavior; unverified compatibility impact is treated as breaking; report reusable upstream candidates, landing the upstream pull request before the consumer pin update; remove a duplicated instruction only after its canonical replacement reaches every host the project uses.
- `deferred-tasks` project contract slot for the project's list of deferred tasks; the owner-interaction rule reads the configured slot.
- Optional `merge.mode` in `.embraion/policy.yaml`: `human-only` (the default, as before) or `owner-permission`, under which an agent may merge a pull request only with the owner's explicit permission for it, after required checks pass on its final head and the independent reviewer confirms that head. Auto-merge is never enabled; any other value fails validation and projection. The projected Core rules state the selected mode in one line for Claude Code, Copilot, and the managed Codex block, and `embraion policy show` prints it.
- Claude Code `hooks` projection component (`embraion install --host claude-code --component hooks`, opt-in): merges EmbrAIon's guard and observer hook entries into `.claude/settings.json`, preserves every other setting and hook, records the managed entries in the projection ledger, and makes `projection verify --host claude-code --component hooks` report a missing entry (update) or a changed one (conflict). An unchanged entry recorded by an earlier installation is replaced. `embraion claude-native install-hooks` now installs this component.
- `embraion validate` warns (`projection-ignored`) when Git ignores a file recorded in a projection ledger, because new projected files at such paths would stay untracked.
- `embraion claude-native status --require installed,hooks` exits 1 when the scoped projection is missing or stale or the guard and observer hooks are absent, and reports a `gate` object. Model, effort, execution and callbacks cannot be required because the observer cannot verify them. Without `--require` the status is unchanged and exits 0.
- `embraion validate` checks a project's `.embraion/*.yaml` for keys the schemas do not declare, knowledge paths and organization roots that do not exist, knowledge roles that match no Core role or declared agent, and empty or unread files and sections. Findings are warnings; `embraion validate --strict` reports them as errors.
- `embraion framework pin` prints the project's exact `framework.version` and, when locked, the artifact digest as `key=value` lines, and fails on a missing or inexact pin such as `latest`, `>=1` or extra text.
- Reusable composite action `GORYNED/EmbrAIon/actions/setup`: sets up Python, reads the consumer pin, and installs exactly that release, verifying the artifact digest when the pin is locked.

### Changed

- Projected orchestration guidance and the Codex managed block link to the Core worktree workflow at the release tag of the projected framework version instead of a source-relative `../../core/` path that does not exist in a consuming project. A link to a missing Core file stops projection.
- With Claude Code `scoped-agents` selected, `projection diff` and `projection verify` report every `.claude/agents/embraion--*.md` file the current projection would not produce as `obsolete-modified`, even without a local ownership ledger. `--prune` keeps such files because their ownership is unproven.
- `embraion validation run` starts each command in its own process group (new session on POSIX, `CREATE_NEW_PROCESS_GROUP` on Windows) and terminates the whole process tree on a timeout or interrupt instead of only the direct child.
- Files recorded in projection ledgers under `.embraion/state/projections` count as `sources.generated` in the effective policy, including bootstrap knowledge binding and `embraion policy show` (`derived-sources.generated` in JSON). `security scan --all-files` reads only explicit entries, so its result does not depend on local ledgers. Explicit entries stay supported; merged files (`.claude/settings.json`, `.codex/config.toml` in merge mode) are not added.
- The `human-merge` Core rule and the delivery workflow describe both merge modes.
- `embraion enforcement install` generates a workflow that installs EmbrAIon through the setup action instead of a literal `embraion==X`, so pin updates need no workflow edit, and refuses an inexact pin before writing.
- `embraion security scan --all-files` waives only the `machine-path` check for paths under the project's `.embraion/policy.yaml` `sources.external` and `sources.generated` (configuration and documentation files only under `external`), never for `canonical` or `protected` paths, and reports how many files that affected. Private keys, access tokens and other secrets are still reported there. The default scan is unchanged.

## 0.26.0 - 2026-10-06

### Added

- Core rules reach every host at startup: `.claude/rules/embraion-core.md` for Claude Code, `.github/instructions/embraion-core.instructions.md` with `applyTo: "**"` for Copilot (both owned by the `skills` component), and the managed Codex `developer_instructions` block. Previously only the portable bundle carried the rule texts. Experiment snapshots for Copilot include the instruction file. Whether a surface applies the files is checked on that surface.
- Core rules for progress checklists and stage updates, reminders of a project's deferred tasks, compatibility that stays unresolved until verified with source and persisted-data compatibility reported separately, and no real user, customer, or device data in pull requests, issues, commits, shared chat channels, or reports that leave the owner's workspace.
- Organization `filenames` checks: files under `roots` (`.` for the whole repository) with a listed extension need lowercase kebab-case stems with an optional numeric version (`filename_style`, `filename_extension_case`), and case-only path collisions are reported (`filename_collision`). Ecosystem and host basenames, host-native suffixes in their folders, reserved scoped Claude profiles, and dot-prefixed names are exempt; `allow` and `suffixes` extend them.
- Organization `unity_meta.require_for_all` requires an adjacent `.meta` for every file under its roots, and `unity_meta.check_orphans` reports `.meta` files without an asset file or folder (`meta_orphan`). `embraion organization check --require-config` fails instead of skipping when the configuration is missing.
- `embraion security scan` reports provider-prefixed access tokens as `access-token` (high) and home-directory machine paths as `machine-path` (medium); `security redact` and evidence redaction replace bare prefixed tokens with `<REDACTED:access-token>`.
- `embraion security scan --all-files` also checks every other tracked or unignored text file up to 2 MiB, such as source code, for private keys, access tokens, and machine paths.
- Report contract `workers.summary: true` requires a compact summary after the Workers table, and `embraion report validate --pull-request-not-created` requires a compare URL when a needed pull request was not created.
- `core/routing/complexity.yaml` lists `critical` examples and what is `not-critical`.
- `embraion execution envelope` builds `payload.inputsByDeployment` for every adapter-bound candidate from committed blobs at an explicit commit, bound to each binding `contextBoundary`, with per-file digests. It fails closed on paths outside the repository, protected or withheld paths, symlinks, LFS pointers, binary files, credential material, machine-local paths, data classes above the request, and byte bounds, including an optional binding `maxContextBytes`.
- `embraion execution health` shows per-deployment health from the local attempt ledger.
- `embraion execution preflight` checks adapter-bound candidates (or `--deployment` bindings) for binding completeness, request ceilings, credential presence, and adapter preflight with the built payload, without a provider call or credential output.
- `embraion pricing verify --fixtures <yaml>` compares offline costs for reviewed usage fixtures with expected amounts as exact decimals.

### Changed

- The release workflow accepts `Co-authored-by` trailers after the exact `release: vX.Y.Z` subject, so a squash merge that includes another author's commit can still release; any other body text still stops it before the tag.
- Policy ceilings also check host overrides (`overrides.<host>` in `.embraion/routing.yaml`): every request an override matches must stay within the ceiling, so a `routes` override is `ceiling-unbounded` under a role ceiling, a `roles` or `route-roles` override is checked against the role ceiling, either is `ceiling-unbounded` under a data-class ceiling unless the selected deployment's `capabilities.data-classes` stay within it (routing refuses other data classes), and `task-classes` overrides are checked like routing task classes.
- Tests and examples no longer use consuming-project paths.
- Core review guidance names a hosted bot review generically instead of a specific vendor's review product.
- `embraion execute` now persists each validated, redacted attempt to the bounded local ledger `.embraion/state/execution-attempts.jsonl` (one rotation, truncated-line recovery). When a request supplies no `healthObservations`, it orders candidates and skips unavailable ones by ledger health.

## 0.25.0 - 2026-10-06

Includes the 0.24.0 changes below: the 0.24.0 release run was cancelled before it was tagged, so 0.24.0 was not published.

### Added

- `eval skills run` supports `--host claude-code` (Claude Code CLI with project skills under `.claude/skills`) and `--host portable` (any agent CLI given with `--host-command`, skills under `--skill-dir`), in addition to `codex`. The report's `evidence-kind` names the host.
- Optional `architecture-decision` skill: records a durable architecture decision in the project's own decision-record location, template and numbering, supersedes instead of rewriting accepted records, and updates the index in the same change. Live suite `evals/skills/architecture-decision.json`.
- Core agent-behavior rules moved from project handbooks: `authorization` and `owner-interaction` rules, honest-check reporting in the `evidence` rule, and a `handling-review-findings` skill. Catalog version 9.
- The `authorization` rule limits roles other than Lead: they change external or shared state or act on the owner's behalf only when the assignment explicitly grants it, and owner-facing communication goes through Lead.
- The `instructions` rule states that each fact has one canonical owner that other documents link to instead of restating.

### Removed

- The repository's CodeRabbit configuration; CodeRabbit is no longer used for review.

## 0.24.0 - 2026-10-06

### Added

- `projection verify --config-mode merge` reports `root-findings` for Codex content outside managed ownership: root model/effort or `agents.default_subagent_*` overrides, keys outside an optional `allowed-root-keys` list, and root instructions outside the managed orchestration block. `--strict-root` or `policy.yaml` `projection.codex.strict-root` makes them fail verification.
- Policy `ceilings` declare the most a project allows per provider, data class, execution source, and pinned task class. `embraion policy check` and `embraion validate` fail when deployments, execution bindings, or routing widen them, and `critical.justifications` makes critical-route reasons a closed set at routing and execution time.
- Completion report contract: `.embraion/report.yaml` declares the final report sections, the Workers table columns, the `Task status` values, and the pull request link rule. `embraion report template` renders it, the orchestration skill projection embeds it, and `embraion report validate` checks final and intermediate report text.
- Read-only `embraion update --check [--json]` compares the launcher and project pin with the latest stable GitHub Release, validates that release's expected wheel and SHA-256 digest metadata, and lists the next upgrade steps without writing project files.

### Changed

- The release workflow proposes the self-host pin, artifact lock and Codex, Copilot, Claude Code and Portable projection upgrade as a `chore/self-host-vX.Y.Z` pull request after the GitHub Release is published, and dispatches `validate` and `docs` for it. Merging remains a human decision.

### Fixed

- Experiment tree inventories skip a local `.venv`, so the virtual environment recommended in CONTRIBUTING no longer fails experiment tests on its internal symlinks.

## 0.23.0 - 2026-10-05

### Added

- Conditional, vendor-neutral `security-assessment`: reachable threat flows, effective controls, evidence-based mitigations, residual risk, and exclusions for unrelated changes.
- Eval v2 manifests and named variants, contamination checks, mandatory oracle coverage, registered trusted checks, independent regression budgets, and promotion blocking for mandatory inconclusive evidence.
- Privacy-safe failure corpus with reviewed active, superseded, and retired lifecycle states, plus protection scenarios and trusted checker calibration.

### Changed

- Strengthen twelve existing Core skills for current intent and authority, completion evidence through wiring and consumers, compact two-axis review, bounded repository-first research, causal debugging, independent test expectations, fresh checkpoints, and accurate documentation.
- Add pre-change behavioral characterization and post-change comparisons to existing code-organization, compatibility-migration, and test-design procedures.

### Compatibility and evidence

- Preserve eight agent roles, eval v1 semantics, historical experiment outcomes, and existing learning promotion gates. No standalone refactoring skill or automatic consumer upgrade is introduced.
- Generate Codex, Claude Code, Copilot, and portable instructions from the same Core. Deterministic checks and independent instruction review do not establish measured live model-quality or cross-host behavior improvements.

## 0.22.0 - 2026-10-04

### Removed

- Remove the shipped optional Unity skill bundle and its navigation. Unity reference projects and project-configured organization checks remain available.

### Compatibility and migration

- Schema v1 retains `builtin:unity` only to read legacy inventories and report the entry unavailable. Install rejects it for a selected host, and update rejects it, before writes; no automatic conversion or version bump occurs.
- Install a desired replacement independently through the host, explicitly remove the legacy inventory entry, and then run an owned-file prune for old projections. Modified or unowned files are preserved.

## 0.21.0 - 2026-10-04

### Added

- Opt-in housekeeping before independent writable tasks, with one cleanup attempt per task ID and preservation of user, unknown, active and protected resources in the current repository.
- A shared Git-common-dir registry records verified creation identity, host provenance and linked task lifecycle without inferring ownership from branch prefixes, commit authors or PR authors.
- Extend `worktree gc` with JSON reports and add `prepare`, `register`, `publish` and local `restore`. Retain verified commit bundles and necessary local state before deletion, repeat eligibility checks, serialize operations and report partial failures with recovery identifiers.
- Verify exact-head merged PR evidence for ordinary and squash merges. Managed remote creation and subsequent fast-forward publications retain a receipt chain and use exact Git SHA leases; cleanup also removes only the matching cached origin ref.

### Safety and compatibility

- Automatic and remote cleanup default to off. Legacy markers retain worktree-only cleanup rights; unsupported native activity/archive operations and unproven remote-only resources remain preserved.
- Reject symbolic or aliased refs and credential-bearing remote URLs. Local compare-and-delete never dereferences refs, and empty subprocess errors omit command arguments.
- Codex and Claude guidance invokes the common preflight without assuming native startup interception or changing observer hooks. Consumer upgrades and first cleanup of existing resources remain explicit follow-up work.

## 0.20.0 - 2026-10-03

### Added

- Five conditional Core procedures: skill authoring, compatibility migration, test design, performance investigation, and dependency upgrades; an original MIT Unity bundle selects serialization, lifecycle, player validation, and asset audit skills without importing external plugin frameworks.
- Optional external capability inventory, bounded diagnostics, and ownership-aware projection of selected built-in skills to all four hosts. Declarations, installation, host discovery, instruction reading, tool readiness, and execution remain separate evidence stages.
- Configurable C# namespace, Unity assembly boundary/platform/cycle, and asset metadata/GUID checks, including incremental comparisons that expose existing debt and reject new findings.
- Local metadata-only task checkpoints and read-only freshness checks, plus explicit documentation/source baselines and advisory knowledge drift audits.
- A live Codex skill evaluation runner with isolated baseline/candidate/previous sessions, repeated cases, declarative grading, source digests, privacy-minimal reports, and separate skill-read evidence. An English/Russian sample suite and unit tests verify the runner; live behavior requires an available authenticated host.

### Documentation

- Add paired English/Russian configuration and task guides, CLI references and navigation. Distinguish live UI evidence from static inspection and semantic evaluation from deterministic harness tests.
- Existing overlays without the optional files keep their current behavior. External host-managed plugins remain independently installed and are never copied or downloaded by these commands.

## 0.19.2 - 2026-10-03

### Added

- Add the portable `code-organization` skill for responsibility-based placement and scoped migration of files and types, guided by project coding standards, ownership, dependency boundaries, and compatibility contracts. Implementation and orchestration load it before structural changes; internal review checks placement, namespaces, and dependencies.
- Project bootstrap discovers authoritative coding standards through existing project knowledge entries. Host projections deliver the same organization procedure without imposing a product-specific folder tree.

### Documentation

- Record anonymized maintainer-reported Claude Code Desktop 0.19.1 checks on Windows, distinguishing worktree callback observations and host transcript model fields from unverified effective effort. Fix the Russian daily-workflow review link.

## 0.19.1 - 2026-10-03

### Fixed

- Claude guard and observer use the hook event working directory to select policy and evidence storage, so desktop commands launched from the main checkout correctly target the active worktree. Relative tool paths use the event working directory while protected policy remains rooted in its worktree. Invalid event context or a different worktree runtime version or artifact identity fails closed instead of falling back to main. Legacy events without a working directory retain their existing behavior.

## 0.19.0 - 2026-10-03

- Make host-native independent review a reusable Core lifecycle for every PR: completed author self-review and required checks before dispatch, author remediation, and exact final PR-head confirmation by a different read-only Reviewer. Copilot Review is not a prerequisite; merge/release authorization stays separate.

### Added

- Opt-in Claude startup scoped-agent projection derives complete native definitions from explicit project assignments, preserving model-neutral reusable roles and existing projection ownership protections.
- Claude native hook setup preserves unrelated host settings, guards configured Agent/Task calls, and records only bounded native identity and optional reported effort metadata. Command-input evidence is advisory; effective model, effort and unsupported host surfaces remain explicitly unverified.
- Policy path matching includes zero-depth `**/` segments while preserving legacy wildcard matches; excessive recursive-pattern complexity fails closed.

### Fixed

- Route validation checks direct host, role, route-role and task-class override references as well as configured task candidates without recording fake execution selections.
- Routing authority audits accept byte-identical canonical projections in fresh checkouts without a local ownership ledger while continuing to flag modified copies.
- Claude guidance distinguishes the active worktree pin, loaded scoped definitions, native tool-context effort and standalone CLI sessions.

## 0.18.2 - 2026-10-03

### Fixed

- Generate Claude and Copilot agent profiles with LF on every platform. Windows projection verification now accepts unchanged LF checkouts while preserving conflict protection for actual local edits.

## 0.18.1 - 2026-10-03

### Fixed

- Installed Codex, Copilot, and Claude orchestration skills, plus Codex root instructions, link to their embedded assignment routing contract instead of a source-only relative path. Regenerate the orchestration skill and Codex config when upgrading.

## 0.18.0 - 2026-10-03

### Fixed

- Claude skills install an owned, unconditional orchestration entry rule without replacing user `CLAUDE.md` imports or unrelated skills.
- Claude native plans preserve full model IDs and effort in complete scoped definitions, retain specialist permissions, and separate project routing roles from native agent identities. Loading and effective settings still require host evidence.
- Claude native names use bounded machine IDs rather than display titles containing spaces or slashes; regenerate profiles and use the emitted identity when upgrading.
- Harness readiness checks required projection files and reports missing paths; it explicitly leaves instruction loading, runtime settings, and execution unverified.

### Changed

- Every selected critical route now requires a nonblank justification, including direct route, dispatch, run start, and execution requests. Existing critical callers must provide their reason. Optional escalation inspection and configuration validation do not count as selected execution routes.

### Added

- An opt-in Claude Mods capability probe registers one reviewed scoped definition on request and observes native routing evidence. It is never installed automatically; mock tests do not establish live host support.

## 0.17.1 - 2026-09-30

### Fixed

- Preserve Unicode, quoted and newline Git paths in enforcement and worktree discovery; normalize platform path separators in regression checks.
- Preserve user-owned, active, ambiguous or unfinished worktrees during garbage collection.
- Allow enforcement after run completion without attaching evidence to closed runs; bind passed reviews to the reviewed Git state and reject stale or validation-time changes.
- Reject unsupported LiteLLM effort/options before provider calls and retain safe actionable diagnostics in public execution results.
- Include every Portable catalog capability and align bundle metadata with the generated contents.
- Prevent projection writes through nested aliases, predictable temporary symlinks and hardlinks; preserve files modified before pruning.
- Count independent learning evidence idempotently across run/eval associations, recheck promotion thresholds and align learning evidence with its schema.

## 0.17.0 - 2026-09-29

### Added

- Canonical Project Bootstrap skill: ordinary-language repository onboarding discovers authoritative knowledge, ownership and real validation, preserves existing decisions, keeps project agents minimal and routing optional, and verifies the resulting contract.
- Evidence-bound `embraion bootstrap plan` and `apply` operations for conservative project configuration. Plans execute no commands; stale, modified, unsafe or invalid plans fail before mutation. Existing populated settings, project routing, agents and artifact locks are preserved.
- Cross-host Bootstrap projection, generic minimal/mature/partial repository regression coverage and a behavioral grading case with explicit evidence limitations.

### Changed

- English and Russian onboarding, README, configuration, FAQ and host/routing documentation follow `init` -> host projection -> "Configure EmbrAIon for this project" -> ordinary engineering requests. Advanced tuning uses only confirmed host capabilities and project-owned choices.

## 0.16.3 - 2026-09-29

### Fixed

- Delegated assignments follow one host-neutral Core routing contract: resolve each assignment before dispatch, apply explicit project fields through verified native capabilities, and permit host-default inheritance only for actual host-default resolution. Unsupported settings and conflicting native precedence require a capability limitation or supported handoff.
- Task-class candidates retain their routing resolution so missing models and partial project overrides cannot be mistaken for host-default. Writable dispatch ownership and branch checks also cover the workspace-write access spelling.

### Added

- Native delegation guidance for Codex, Copilot CLI/VS Code/cloud, and Claude Code, with distinct model, effort, definition, and precedence behavior. All executable host skills receive their adapter guidance; Portable carries the canonical contract without runtime claims.
- Optional native preparation on the existing dispatch command, producing reviewable arguments or scoped definition overrides with explicit capability limitations and handoff requirements. Prepared plans never claim execution.
- Capability-aware cross-host regression coverage and a canonical assignment-routing behavioral eval in validation and both release gates.

## 0.16.2 - 2026-09-28

### Changed

- Host-native Lead orchestration dispatches architecture, ownership, dependency-direction, and cross-package work to matching Core specialists before writable implementation, regardless of final diff size; Lead integrates the results and retains final acceptance authority.

### Added

- Generic cross-package orchestration regression coverage for specialist dispatch, analysis-before-write ordering, scope preservation, result integration, and Lead final authority.

## 0.16.1 - 2026-09-28

### Fixed

- Independent child processes no longer inherit interpreter-scoped runtime resolution state. Cached runtime imports remain isolated from source `PYTHONPATH` during installation, probing, delegation, and prior-projection generation.
- Self-hosted framework validation and CI explicitly select source code and data while preserving the published stable project pin, artifact lock, project routing, and generated Codex Core agents.
- Framework-default routing and CLI-version tests use isolated project roots. Regression coverage exercises a newer source checkout under an older locked runtime environment.
- Generated Codex TOML and skill entry points use canonical LF bytes so clean clones preserve projection ownership across platforms; recorded legacy CRLF projections upgrade without forced replacement.

## 0.16.0 - 2026-09-28

### Added

- Canonical proportional Lead orchestration for ordinary-language engineering requests, assignment routing, safe parallelism, fresh validation, independent review, and final integration.
- Codex root `developer_instructions` derived from Core Lead semantics and native adapter guidance, alongside the existing model-neutral specialists.
- An orchestration skill carrying the derived Lead contract across Codex, Copilot, Claude Code, and Portable projections.

### Changed

- Codex merge mode preserves user instructions and unrelated TOML using syntax-aware ownership, updates only the managed orchestration subsection and required agent settings, and rejects ambiguous state even with `--force`.
- Delegated assignments resolve project routing before supported native spawn selection; static configuration is documented as guidance rather than deterministic per-spawn routing enforcement.

### Fixed

- Regression coverage explicitly preserves Core specialists and root Lead orchestration when project agents are empty.

## 0.15.3 - 2026-09-28

### Fixed

- Projection ownership and recovery evidence are now scoped by host and canonical destination, preserving root provenance during alternate destination installs with automatic compatibility for matching legacy ledgers.

## 0.15.2 - 2026-09-28

### Fixed

- Mixed API/native execution routes now require LiteLLM inputs only for candidates bound to that adapter on the current execution host, preserving provenance validation, fail-closed external fallback inputs, and native host handoff.

## 0.15.1 - 2026-09-27

### Fixed

- Routing-authority audit now distinguishes active concrete routing mappings from schema and telemetry field names, generic code, unrelated comments, and historical prose.
- Explicit audit paths are canonicalized before project-root comparison, fixing Windows/macOS path-alias false negatives while preserving fail-closed generated-projection ownership checks.

## 0.15.0 - 2026-09-27

### Added

- Project-defined task classes that map semantic work to Core route classes, optional roles and minimum data classes, and ordered host candidates.
- Task-class routing with availability fallback, explicit quality or critical escalation, candidate groups, and provenance in route results.
- An authority audit for duplicate project routing, deployment, execution, and pricing facts outside `.embraion/**`.

### Changed

- Task-class overrides take precedence over route-role, role, and route overrides while preserving Core access and privacy limits.
- Re-review assignments are classified from their current delta; unavailable deployments do not increase task complexity.

## 0.14.0 - 2026-09-27

### Added

- Framework-owned release artifact locking in `.embraion/project.yaml`, binding the project framework version to the canonical GitHub release tag, exact Python wheel identity, and verified server-side SHA-256 digest.
- `embraion framework verify` to re-download and verify the exact locked release artifact without installing it.
- `embraion framework install` to verify the locked wheel before installing it into the isolated project-runtime cache.
- A post-publication release smoke that exercises a real consumer `init → update → framework verify → framework install` flow using only the project pin/lock.

### Changed

- `embraion update` now resolves published release metadata before mutation and atomically writes `framework.version` together with `framework.artifact`.
- Existing version-only project overlays can upgrade without manual migration; missing compatible modular configuration files are materialized from framework defaults.
- Project runtime resolution uses the locked GitHub release wheel when a lock is present and binds reusable cache markers to the same artifact identity and digest.
- YAML configuration writes use atomic replacement, with `.embraion/project.yaml` written last as the update commit point.

### Security

- Artifact resolution and installation fail closed for missing release assets, malformed locks, invalid or mismatched digests, and version/release/asset mismatches.
- Consumer CI no longer needs a separately hardcoded EmbrAIon wheel SHA-256 or custom release-download/checksum parsing.


## 0.13.3 - 2026-09-27

### Added

- Complete English/Russian documentation parity with a site language switcher, beginner-first onboarding, and diagrams for host-native/provider execution, deployment-routing-execution-pricing, and guidance/enforcement.

### Changed

- English is the canonical documentation language and Russian is the only maintained translation; legacy Spanish, Hindi, Simplified Chinese, and legacy localization-tree content are removed.
- Framework localization validation now requires a Russian translation for every canonical English documentation page and rejects the legacy `localization/` tree.
- Packaged framework distributions now include `README.ru.md` and `TRADEMARKS.ru.md`, with installed-package regression coverage.
- Documentation metadata now points to `https://embraion.goryned.com/`.
- Routing, execution, provider, schema, and project-runtime behavior are unchanged from 0.13.2.

## 0.13.2 - 2026-09-26

### Fixed

- Security scanning no longer treats .NET `PublicKeyToken` assembly metadata as an API credential while preserving detection of standalone API-key, secret, token, and password assignments.
- Security scanning now honors explicit project `CONFIDENTIAL` aliases declared in `.embraion/execution.yaml`, so intentional project vocabulary is not reported as legacy data-class drift.

## 0.13.1 - 2026-09-26

### Fixed

- Provider-origin HTTP 402 now maps to quota exhaustion so consuming projects can retain non-operational billing health semantics.
- Provider-origin HTTP 404 now maps to provider unavailability for correct bounded fallback and availability observations.

## 0.13.0 - 2026-09-26

### Added

- Provider-neutral execution request/result, failure, health, bounded-attempt, fallback, and adapter contracts that preserve the original privacy, access, role, task, source/trust, and ownership ceilings.
- An optional LiteLLM loopback execution adapter with scoped credential resolution, signed context provenance, no internal retry or model substitution, provider/model and correlation evidence, bounded output, and child-process cleanup.
- Project-owned pricing configuration with approved official-source refresh, validated atomic snapshots, offline status, stale/diff reporting, and deterministic cost calculation without execution-time network dependency.
- Version-tied provider/adapter usage-overlap evidence for snapshot-derived token costing; ambiguous usage remains unknown instead of being guessed or treated as zero.

### Changed

- Execution and pricing remain opt-in project capabilities, so existing 0.12 projects retain their routing behavior unless they explicitly adopt the new contracts.
- Concrete provider/model selectors, pricing sources, SKU mappings, rates, and freshness policy remain project-owned; EmbrAIon Core remains model-, provider-, and project-agnostic.
- Pricing parser dependencies are required only for explicit refresh; offline pricing status and calculation use the last validated local snapshot.

## 0.12.0 - 2026-09-26

### Added

- Project-owned deployment/provider registries in `.embraion/deployments.yaml`, keeping EmbrAIon Core model-agnostic while giving consuming projects a canonical place for reusable host/model selections, supported effort, billing metadata, capabilities, and non-secret metadata.
- Deployment-aware routing and ordered fallback plans: `.embraion/routing.yaml` can reference deployment IDs, and `embraion route` fails closed on unknown, disabled, host-mismatched, effort-incompatible, or capability-ineligible deployments.
- `embraion deployment list/show` for human- and machine-readable inspection of the project deployment registry.

### Changed

- Compatible projects created before `deployments.yaml` existed are upgraded safely by creating only the new empty registry; missing older canonical modular configuration files still fail closed.
- Route/dispatch host names are now project-extensible rather than limited by CLI parser choices, while host projection installation remains limited to supported EmbrAIon adapters.

## 0.11.0 - 2026-09-26

### Added

- Parameterized project validation profiles: structured `.embraion/validation.yaml` entries can declare required/default runtime parameters projected as safely quoted command arguments or child-process environment variables and supplied with repeatable `embraion validation run --param NAME=VALUE`.
- Safe partial ownership for Codex `.codex/config.toml` through `--config-mode merge`, allowing EmbrAIon to manage its required `[agents]` settings while preserving project-owned agent settings and other Codex tables.
- `embraion projection verify` as a fail-closed CI gate that exits non-zero for missing, stale, conflicting, or obsolete managed projection output.


## 0.10.2 - 2026-09-25

### Fixed

- All non-Lead Core agents now explicitly prohibit recursive delegation. Project agents receive the same canonical guard whether they extend a Core role or are standalone, so generated Codex, GitHub Copilot, and Claude Code profiles preserve the Lead-only delegation boundary consistently across hosts.
- Projection contract tests now verify the recursive-delegation guard across all seven non-Lead Core profiles, inherited project agents, and standalone project agents.

## 0.10.1 - 2026-09-25

### Fixed

- Framework updates can now recover host-projection ownership in fresh worktrees when gitignored projection state is absent. Recovery is accepted only for files that are byte-identical to the exact previous pinned-version projection; locally modified or unproven files still fail closed as conflicts.
- Successful projection installation promotes recovered ownership into ordinary local projection state and removes the temporary recovery evidence.

## 0.10.0 - 2026-09-25

### Breaking

- The top-level `slots` key in `.embraion/knowledge.yaml` is now reserved for Project Contract Slots. EmbrAIon is still pre-1.0 and this change intentionally establishes the clean contract instead of carrying a compatibility shim for arbitrary legacy entries named `slots`.

### Added

- Canonical Project Contract Slots in `.embraion/knowledge.yaml` for constitution, architecture, source authority, compatibility, persistence, project engineering workflow, and specification bindings.
- `embraion context slots` for inspecting configured project bindings, plus repeatable `context build --slot` requests for explicit semantic context selection.

### Changed

- New project configuration seeds the canonical slot catalog with unbound values while preserving arbitrary project knowledge entries.
- Core context selection applies framework-owned default task triggers to bound contract slots and keeps project-owned metadata overrides authoritative.

## 0.9.4 - 2026-09-25

### Changed

- Generated GitHub Copilot agents now opt into repository custom instructions when invoked as subagents, closing the default delivery gap for repository governance such as `AGENTS.md`.
- Copilot adapter documentation now distinguishes requested tool aliases from effective host capabilities and documents skills as root/session-owned unless explicit per-subagent delivery is supported.
- Core skill documentation no longer assumes automatic root-to-subagent skill inheritance across hosts.

### Fixed

- Copilot custom-agent projections now emit `include-custom-instructions: true`, with contract tests covering Core agents and inherited project agents.

## 0.9.3 - 2026-09-25

### Changed

- Core agent access is now a host-agnostic contract projected into enforceable host-native controls for Codex, GitHub Copilot, and Claude Code; host and organization policy may tighten access but EmbrAIon never widens it.

### Fixed

- Claude Code agent projections now include explicit `tools` allowlists derived from Core `read-only` / `workspace-write` access instead of relying only on textual restrictions.
- Host access projection now fails closed when a supported execution host lacks a mapping for an agent access class.

## 0.9.2 - 2026-09-25

### Added

- Core Artifact Authority rule: project-specific naming, layout, schema, and formatting conventions apply to project-owned surfaces, while host-, framework-, tool-, package-, external-, and vendor-owned artifacts preserve their authoritative contracts.

### Fixed

- GitHub Copilot projections now map Core agent access to explicit host tool permissions, keeping read-only agents limited to read/search capabilities and writable agents explicitly scoped to read/search/edit/execute.
- Copilot projection contract tests now verify all seven projected Core agents, all eight Core skills, Lead exclusion, model-agnostic frontmatter, and inherited project-agent permissions.

## 0.9.1 - 2026-09-24

### Fixed

- Protected-source enforcement now covers deletions, rename sources, and dot-prefixed paths instead of allowing those changes to escape path checks.
- Runtime project configuration readers now validate canonical `.embraion/*.yaml` files against their schemas and fail closed on malformed user configuration.
- `embraion update` now refuses a target version that differs from the installed launcher and rejects non-mapping configuration instead of silently normalizing it.
- Generated Copilot and Claude Code agent frontmatter now safely quotes custom agent titles containing YAML-significant characters.

## 0.9.0 - 2026-09-24

### Added

- Explicit opt-in enforcement with `embraion enforcement status/check/install`, combining protected-source policy, executable validation evidence, and optional review gates.
- A conflict-safe GitHub Actions enforcement surface generated only on explicit request, with pinned EmbrAIon version, pull-request validation, protected-path checks, and optional approval enforcement.
- Harness audit visibility for the explicit GitHub Actions enforcement surface while native host hooks remain audit-only and are never installed silently.
- First-class executable project validation profiles through `embraion validation list` and `embraion validation run <profile>`.
- Redacted per-command validation evidence persisted under `.embraion/state/validation/`, with optional `--run-id` attachment to active execution evidence.
- Explicit skipped, failed, timeout, fail-fast, and machine-readable JSON behavior for project validation runs.
- Project-specific agent definitions in `.embraion/agents.yaml` with optional inheritance from non-Lead Core roles and native Codex, GitHub Copilot, and Claude Code projection.
- Project-agent safety checks that prevent Core agent ID shadowing, Lead inheritance, and access widening across inherited roles.

### Changed

- `embraion update` now safely normalizes compatible modular project configuration by adding only missing defaults, validating every candidate before writing, and leaving generated host projections/state untouched.
- Incompatible user-owned configuration and incomplete legacy layouts now fail closed instead of being rewritten heuristically.

## 0.8.1 - 2026-09-24

### Added

- A semantic model-agnostic validation invariant that rejects legacy model-tier route names, Lead-owned concrete model selection wording, obsolete `routing.overrides` paths, and model-routing overrides incorrectly documented under `.embraion/project.yaml`.

### Fixed

- Remaining Core and localized architecture wording now consistently keeps task/host routing with Lead, concrete model selection with the execution host, and project model overrides in `.embraion/routing.yaml`.

## 0.8.0 - 2026-09-24

### Added

- A dedicated Configuration documentation section with a full `.embraion/` template, file-by-file customization reference, and practical Codex, GitHub Copilot, and Claude Code setup examples.
- Dedicated `.embraion/routing.yaml` project configuration with its own schema, keeping model/effort/options overrides separate from project identity and policy.
- Dedicated `.embraion/policy.yaml` project configuration with its own schema for source classes, substantial-review policy, and default privacy.
- Dedicated `.embraion/knowledge.yaml` project configuration with its own schema for knowledge paths and context-selection metadata.
- Dedicated `.embraion/validation.yaml` project configuration with its own schema for project validation profiles.
- Dedicated `.embraion/agents.yaml` project configuration with its own schema for project-specific agent declarations, while `capabilities` remains in `project.yaml`.
- Model-agnostic project routing overrides by host, route class, and role. Overrides accept opaque host-owned model selectors, effort strings, and options without requiring an EmbrAIon model catalog.
- A projected `routing-configuration` skill that teaches AI clients to write optional model overrides only to `.embraion/routing.yaml` while preserving host-default behavior and Core safety policy.
- A validation invariant that rejects framework-owned model catalogs and adapter route-to-model maps if they are reintroduced.

### Changed

- Routing now resolves to the host's own default/automatic model policy unless a consuming project explicitly overrides it.
- Core route classes are now task-oriented (`bounded-read`, `bounded-write`, `ordinary`, `substantial`, `complex`, `critical`) instead of implying model strength or cost tiers.
- Lead and fallback policy no longer own concrete model selection or model-to-model fallback; those remain host-owned unless a project explicitly overrides them.
- Canonical and localized documentation now describe the same model-agnostic ownership model.
- Generated Codex configuration no longer pins a framework-chosen default model or reasoning effort.

### Removed

- Built-in host/provider model catalogs and hardcoded route-to-model mappings. Model availability is owned by the execution host or consuming project rather than EmbrAIon Core.

## 0.7.0 - 2026-09-24

### Added

- Selective host projection adoption through repeatable `--component` flags on `install` and `projection diff`, allowing mature repositories to adopt skills or agents without replacing existing host-owned configuration.
- Project initialization now creates `.embraion/.gitignore` so local runtime state and cache data stay untracked by default.

## 0.6.1 - 2026-09-24

### Added

- Minimal child-process safety helpers for environment allowlisting and stdout/stderr redaction in future execution adapters.

### Fixed

- Projection ownership state now retains obsolete generated entries until clean files are explicitly pruned, so later diff/prune operations remain deterministic even after an install without `--prune`.

## 0.6.0 - 2026-09-24

### Added

- Host-native project Skills projection for Codex, GitHub Copilot, and Claude Code using reusable `SKILL.md` directories.
- Project Overlay v2 contracts for canonical/protected/generated/external source classes, validation profiles, substantial-review policy, and default privacy classification.
- Ownership-aware projection planning with dry-run/diff, generated-file hashes, conflict detection, safe updates, and conservative obsolete-file pruning.
- Selective project-context records with data classification, role/task eligibility, trust/provenance, content hashes, and explicit character budgets without duplicating knowledge contents into state.
- Structured execution evidence records for route choice, access, owned paths, context identity, changed paths, validation, review, outcomes, and residual risk.
- Runtime credential redaction across persisted telemetry and execution state.
- Harness capability audit for generated agents/skills and native hook/enforcement surfaces.

### Changed

- Project initialization now creates Project Overlay v2 safety defaults.
- Re-installing an unchanged generated host projection is idempotent; locally modified or unowned conflicts are refused unless replacement is explicitly forced.


## 0.5.0 - 2026-09-24

### Added

- A full MkDocs Material documentation site with branded navigation, search, dark/light modes, and GitHub Pages deployment.
- Getting Started guides for installation, first-project bootstrap, and intentional project updates.
- Concept guides for agents, skills, knowledge, routing, and project overlays.
- Host guides for Codex, GitHub Copilot, Claude Code, and Portable projections.
- A consolidated CLI reference and walkthroughs for Minimal, Python, and Unity usage examples.
- Open-source documentation pages for contribution, support, security reporting, and governance.
- Deterministic documentation tests covering nav targets, internal links, site assets, CLI command coverage, and the published documentation URL.
- A dedicated documentation workflow that performs strict MkDocs builds on pushes and pull requests and deploys the built site to GitHub Pages from `main`.
- Strict documentation builds in the release preparation and tagged-release gates.

### Changed

- Package metadata and the repository README now point to the public documentation site while preserving Markdown sources in `docs/`.
- Framework, package, template, and reference-project pins are aligned at `0.5.0`.


## 0.4.3 - 2026-09-24

### Fixed

- The Unity reference project now explicitly enables the built-in `com.unity.modules.imgui` module required by `CounterSampleView`.
- Reference-project E2E now verifies that the IMGUI module dependency is present, preventing the sample UI from compiling against a disabled Unity module.

### Changed

- Unity reference documentation now states that IMGUI is a built-in Unity module rather than describing the sample as dependency-free.

## 0.4.2 - 2026-09-24

### Added

- A runnable Unity reference `SampleScene.unity` with a live value display and Increment / Reset controls.
- Stable Unity `.meta` GUIDs and build settings that link the sample scene to its controller and view scripts.
- Structural E2E checks for Unity scene/script/build-settings linkage.

### Changed

- The Unity reference keeps presentation in `CounterSampleView`, lifecycle/state coordination in `CounterController`, and deterministic state in pure C# `CounterState`.
- The sample UI uses built-in Unity IMGUI to stay dependency-free.

## 0.4.1 - 2026-09-23

### Changed

- The Unity reference project now uses the conventional `Assets/Scripts/` layout.
- Reference-project privacy checks no longer encode project-specific identifiers in the public repository; validation stays generic and structural.

## 0.4.0 - 2026-09-23

### Added

- Complete Minimal, Python, and Unity/C# reference projects under `examples/`.
- Deterministic consuming-project lifecycle E2E covering project status, diagnostics, all host projections, overwrite protection, forced regeneration, and clean `init` bootstrap.
- A dedicated wheel-backed Reference Projects E2E CI job that runs outside the source checkout.
- Validation for project-overlay schema, canonical repository/version alignment, and reference-project knowledge paths.

### Changed

- The canonical project-overlay template now tracks the active EmbrAIon framework version.
- Reference project manifests are version-locked to the active EmbrAIon framework and release validation fails on drift.

## 0.3.2 - 2026-09-23

### Changed

- Help now renders the EmbrAIon version and product name on one line: `EmbrAIon X.Y.Z — AI-First Engineering System`.

## 0.3.1 - 2026-09-23

### Added

- `embraion help` as a launcher-owned alias for the top-level command catalog.
- `embraion help <command>` and nested forms such as `embraion help cache prune` for command-specific help.

### Changed

- Top-level help is now organized into Project & setup, Health & runtime, AI execution, Engineering controls, Help, Examples, and More sections.
- Every top-level command and nested command now exposes a concise description of what it does and what it provides.
- Top-level `-h` / `--help` is launcher-owned, so the latest help catalog remains available inside projects pinned to older EmbrAIon runtimes.

## 0.3.0 - 2026-09-23

### Added

- Cross-platform compatibility CI across Linux, Windows, and macOS on Python 3.11 and 3.14.
- Network-backed end-to-end validation that a newer global launcher installs, delegates to, and reuses an exact older project-pinned EmbrAIon release.
- `embraion status` with both human-readable and `--json` output for launcher version, project pin, resolved runtime, runtime cache, and detected host projections.
- `embraion cache list` and conservative `embraion cache prune` commands for inspecting and cleaning invalid, stale, or explicitly old cached runtimes.

### Changed

- Release tag creation now waits for the cross-platform compatibility matrix before publishing a release.
- Runtime cache markers are touched when reused so optional age-based pruning can use last-use time.
- First-use pinned-runtime installation keeps pip output out of command stdout so delegated CLI output remains machine-safe and predictable.
- Human-readable diagnostic status markers use ASCII labels (`[OK]`, `[WARN]`, `[ERROR]`) for reliable Windows code-page and redirected-output compatibility.

## 0.2.2 - 2026-09-23

### Changed

- `embraion doctor` now prints a concise human-readable diagnostic report by default.
- Machine-readable structured output remains available through `embraion doctor --json`.
- The doctor exit-code contract is unchanged, so CI and automation can continue to use it safely.

## 0.2.1 - 2026-09-23

### Fixed

- `embraion doctor` no longer treats an arbitrary non-project working directory as a project root.
- Running `doctor` from a home directory or other ordinary folder now performs framework/installation diagnostics only and skips recursive security scanning, MCP inventory writes, and worktree inspection.
- Project-level diagnostics still run when the current directory is inside a Git repository or an explicit EmbrAIon project containing `.embraion/project.yaml`.

## 0.2.0 - 2026-09-23

### Added

- Project-aware CLI runtime resolver that reads the nearest `.embraion/project.yaml`, caches exact pinned releases in isolated virtual environments, and delegates ordinary commands to the pinned EmbrAIon version.
- Automatic compatibility handling for legacy `0.1.0-dev` project pins by resolving them to the published `0.1.0` distribution.
- Release preparation from a validated `release: vX.Y.Z` commit while preserving tag-only PyPI Trusted Publishing.

### Changed

- Package, framework, and CLI version declarations are aligned at `0.2.0`.
- `embraion init` and `embraion update` write the active global CLI distribution version into the project overlay.
- Installation documentation now explains one global launcher per machine plus isolated per-project pinned runtimes.
- Core concept names in localized README files link to canonical directories, and external products link to official sources.

## 0.1.0 - 2026-09-23

### Added

- First public EmbrAIon release.
- PyPI Trusted Publishing through GitHub Actions and the protected `pypi` environment.
- Standalone wheel and source distributions for installation without cloning the repository.
- Codex, GitHub Copilot, Claude Code, Portable, and source release archives.
- English, Russian, Simplified Chinese, Spanish, and Hindi README/documentation coverage.
- MIT licensing plus separate trademark and brand-assets policy.

### Changed

- Public installation uses the PyPI package through `pipx install embraion`.
