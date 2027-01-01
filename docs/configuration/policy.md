# Policy & Protected Paths

`.embraion/policy.yaml` contains project-owned safety policy.

![Source ownership and protection model](../assets/diagrams/en/13-source-ownership-protection.svg){ loading=lazy }

A typical configuration:

```yaml
sources:
  canonical:
    - src/**
    - knowledge/**
  protected:
    - vendor/**
  generated:
    - build/**
  external:
    - external/**

review:
  substantial-required: true

privacy:
  default-class: PRIVATE

enforcement:
  enabled: false
  validation-profile: affected
  require-review: false
```

## Source classes

### `canonical`

Project-owned source of truth. These are normal authored files.

### `protected`

Paths that ordinary writable work must not mutate. Use this for material that requires a separate approval or ownership path.

After you change this list, run `embraion install` for each host you use. It writes the paths into the agent's startup rules, and for Claude Code also adds rules that make it ask you before editing them, and a hook that asks before a plain shell command writes into them. See [what each layer covers](../guides/enforcement.md#what-protects-a-path-right-after-setup).

Protected-path checks cover modifications, additions where relevant, deletions, rename sources, and dot-prefixed paths such as `.github/**`.

### `generated`

Build output or other derived files that should not be mistaken for canonical authored source.

Files that `embraion install` recorded in a projection ledger under `.embraion/state/projections` also count as generated, so installed host projections need no hand-maintained entries. Explicit entries stay supported and come first. Files that a projection merges into user-owned content, `.claude/settings.json` and `.codex/config.toml` in merge mode, are not added. The ledgers are local state: a fresh checkout without them uses only the explicit entries, and `security scan --all-files` always uses only the explicit entries. `embraion policy show --json` lists the derived entries under `derived-sources.generated`, and `embraion validate` warns when Git ignores a ledger file.

### `external`

Material sourced from outside the project and governed separately from project-owned source.

## Review policy

```yaml
review:
  substantial-required: true
```

This expresses the project rule that substantial work requires review evidence where the execution contract calls for it.

## Privacy default

```yaml
privacy:
  default-class: PRIVATE
```

Valid classes are `PUBLIC`, `PRIVATE`, and `CONFIDENTIAL`.

Optional `sources` gives each stable source ID its data class:

```yaml
privacy:
  default-class: PRIVATE
  sources:
    PublicDocs: PUBLIC
    App: PRIVATE
    VendorSdk: CONFIDENTIAL
```

When `sources` is declared, an execution request may name only listed source IDs, and its data class must be at least the highest class of the sources it names; otherwise the request fails before any provider is selected. Without `sources` requests are checked as before.

An optional [source registry](sources.md) adds a role and a write policy for each ID, and a `data-class` that can only raise the class declared here.

Model choice cannot widen these boundaries.

## Enforcement policy

Enforcement is disabled by default:

```yaml
enforcement:
  enabled: false
  validation-profile: affected
  require-review: false
```

The optional `protected-sources` key selects how protected paths are checked:

```yaml
enforcement:
  protected-sources: base-tree
```

- `name` (the default when the key is omitted): match the names of changed files against the protected list of the checked-out policy.
- `base-tree`: read the protected list from the merge base and compare protected paths by Git object ID. Any other value fails validation. The stricter mode of the head policy and the merge-base policy wins, so a change cannot turn `base-tree` off once the base has it; the first pull request that enables it relies on the head policy. See [Protect sources by Git object identity](../guides/enforcement.md#protect-sources-by-git-object-identity).

Do not manually flip this block and assume CI is installed. Use the explicit command when you are ready to add the GitHub Actions surface:

```bash
embraion enforcement install \
  --surface github-actions \
  --validation-profile affected
```

See [Enforcement](../guides/enforcement.md) for the complete workflow.

## Merge mode

```yaml
merge:
  mode: human-only
```

The optional `merge.mode` selects who may merge a pull request under the [human merge rule](https://github.com/GORYNED/EmbrAIon/blob/main/core/rules/human-merge.md):

- `human-only` (the default when `merge` is omitted): agents stop at a reviewable pull request and a human merges.
- `owner-permission`: an agent may merge a pull request only with the owner's explicit permission for that pull request, after the required checks pass on its final head and the independent reviewer confirms that exact head.

Auto-merge is never enabled in either mode. Any other value fails validation and projection. Host installation states the selected mode in one line of the projected Core rules (`.claude/rules/embraion-core.md`, `.github/instructions/embraion-core.instructions.md`, and the managed Codex block); run `embraion install` again after changing it, and `projection verify` reports the stale line until then.

## Policy ceilings

`ceilings` declares the most a project allows. Deployments, execution bindings, and routing may narrow these limits but never widen them, so a routine YAML edit cannot silently grant a provider more data, access, or sources:

```yaml
ceilings:
  providers:
    deepseek:
      data-classes: [PUBLIC]
      access-modes: [read-only]
      roles: [research]
      sources: [PublicOfficialUpstream]
    anthropic:
      data-classes: [PUBLIC, PRIVATE]
      access-modes: [read-only]
      roles: [independent-review]
      binding-required-billing-modes: [api]
  data-classes:
    CONFIDENTIAL: {providers: [openai]}
  sources:
    VendorSdk: {providers: [openai]}
  task-classes:
    protected-decision: {route-class: critical}
  critical:
    justifications: [security-critical, migration-data-loss, recovery-integrity, exceptional-systemic-risk]
```

- `providers.<provider>` limits every enabled deployment of that provider. A listed dimension that the deployment leaves out counts as unrestricted and fails. `sources` limits the deployment's execution binding `sourceIds`. When `data-classes` or `roles` are limited, the binding must list `taskClasses`, and every task class that the binding or routing sends to the deployment must stay within the limit. `binding-required-billing-modes` requires an execution binding for those billing modes.
- Host overrides under `overrides.<host>` in `.embraion/routing.yaml` are checked with their fallbacks. Every request an override matches must stay within the ceiling. Routing refuses a data class that the selected deployment's `capabilities.data-classes` does not list, so a deployment whose data classes are within the ceiling bounds the data class of every request. A `routes` override also matches requests with any role or none, so selecting a ceilinged deployment is `ceiling-unbounded` when that provider limits `roles`, or limits `data-classes` beyond what the deployment's capabilities bound. A `roles` or `route-roles` override must name a role within the `roles` ceiling (`ceiling-role`), and it is `ceiling-unbounded` when the provider limits `data-classes` and the deployment's capabilities do not keep them within it. `task-classes` overrides are checked like routing task classes.
- `data-classes.<class>.providers` allows that data class only for these providers. A deployment without a `data-classes` list counts as allowing every class.
- `sources.<sourceId>.providers` allows an execution source only for these providers.
- `task-classes.<id>` pins the route class, role, or data class of a routing task class so it cannot be lowered.
- `critical.justifications` turns critical-route justification into a closed set. `embraion route`, `dispatch`, and `execute` then accept only `<reason>` or `<reason>: details` with a listed reason.

Check the ceilings explicitly or as part of `embraion validate` inside the project:

```bash
embraion policy check
embraion policy check --json
embraion validate
```

Each finding names the file location and the ceiling it exceeds. Projects without `ceilings` keep the previous behavior.

## Projection root checks

Codex merge mode keeps user-owned content in `.codex/config.toml`. The optional `projection` section decides how `embraion projection verify --config-mode merge` treats that content:

```yaml
projection:
  codex:
    strict-root: true
    forbidden-root-keys:
      - profiles.*.model
    allowed-root-keys:
      - mcp_servers
```

- `forbidden-root-keys` adds dotted key patterns to the Core defaults `model`, `model_reasoning_effort`, and `agents.default_subagent_*`. A project can extend the defaults but cannot remove them.
- `allowed-root-keys` is an optional allowlist of top-level keys. `developer_instructions` and `agents` are always allowed because EmbrAIon manages blocks inside them.
- Root `developer_instructions` text outside the managed orchestration block is always reported.
- `strict-root: true` turns these findings into verification failures, the same as `--strict-root`. Without it they are warnings and verification still depends only on projection drift.

`components` declares which installed projection components [`embraion check`](../reference/cli.md#embraion-check) verifies for each host; a host without `components` is verified there when the local installation record shows that its files are out of date.

Hand edits fail `check` without any declaration, and `doctor` warns about them; both name the files and the command that restores them. With the local installation record, every recorded file is compared. Without it, as in a fresh CI checkout, a component counts as installed when at least one of its files is identical to the generated one. That keeps a project's own files from being reported for their names, but it does not notice a deleted file, or a component whose files were all changed. Declare `components` to verify them in full. Line-ending differences alone are not edits. Without the record, the portable bundle and installations outside the project root are not compared. `doctor --json` does not list hand edits. A generated file replaced by a link is not followed, so it is not noticed without the record. Codex also takes `config-mode` (`replace`, the default, or `merge`) for its `config` component:

```yaml
projection:
  codex:
    components: [config, agents, skills]
    config-mode: merge
  copilot:
    components: [agents, skills]
  claude-code:
    components: [agents, skills, scoped-agents, hooks]
```

Claude Code also supports the `permissions` component; with protected paths, declare it here to have `embraion check` verify the generated rules. Declared Claude Code `scoped-agents` and `hooks` also make `embraion check` require them through `claude-native status --require`.

A Codex config that holds your own settings next to the EmbrAIon block needs `config-mode: merge`; otherwise `check` fails, and when it can tell that the file was merged it names this setting.

## Check options

The optional `check` section chooses what [`embraion check`](../reference/cli.md#embraion-check) runs, so CI carries no project flags:

```yaml
check:
  organization: [full, compare]
  fail-on: medium
  all-files: true
  validation-profiles: [affected]
```

- `organization` lists the organization-check modes. `full` audits the whole structure. `compare` compares against `--base-ref`, so only new findings, moves and GUID changes fail, and it is reported as `NOT RUN` without a base ref. Omitted, `embraion check` runs `full` without `--base-ref` and `compare` with it. Declared modes appear as `organization-full` and `organization-compare` and apply only when `.embraion/organization.yaml` exists.
- `fail-on` is the lowest security finding severity that fails the check (`info`, `low`, `medium`, `high` or `critical`); the default is `high`.
- `all-files` also scans every other text file for private keys, tokens and machine paths, as `--all-files` does in [`security scan`](../security.md#scan-findings); the default is `false`.
- `validation-profiles` lists project [validation profiles](../reference/cli.md#embraion-validation) from `.embraion/validation.yaml`. `embraion check` runs each one after all other checks, as the step `validation-<profile>`, the same way `embraion validation run <profile>` does, and records the same evidence under `.embraion/state/validation/`. A step passes only when the profile result is `passed`. Failed and timed-out profiles fail it. A declared profile must prove something, so an unknown profile, an empty profile (`skipped`), and a profile with a required parameter that has no default also fail it. Omitted, no profile runs.

The `--fail-on` flag overrides `fail-on`, and `--all-files` turns the full scan on; the other values have no flag. A project without the section behaves as before. Pass a `base-ref` (or declare `full`) for runs without a pull request base, such as a push, where `compare` is not run. Only a release that contains the section accepts it, so move the project pin to such a release first.

## Inspect the effective policy

```bash
embraion policy show
embraion policy show --json
```

For a committed policy, `embraion policy show --ref <git-ref> --json` returns the resolved
commit and its schema-checked `policy` object. It reads Git objects, so uncommitted edits and
local projection ledgers cannot change the result. Missing or ambiguous committed policy
fails closed. A consumer can use `--path <project-root>` to inspect another checkout.

Invalid project configuration fails closed instead of being interpreted heuristically.
