# Rules

Rules define behavior that is required, prohibited, or protected.

A rule listed by name alone applies to every task and is projected in full into each host's startup instructions (`embraion-core` rule files and the managed Codex block). Keep these short: every line is read in every session. A rule listed with a condition is projected into `references/rules/` of the `orchestration` skill, and the startup instructions carry only its name and that condition. The catalog `load` value still selects rule context for delegated assignments:

- `minimum-change.md`
- `evidence.md`
- `ownership.md`
- `compatibility.md`
- `review.md`
- `parallelism.md`
- `human-merge.md`
- `authorization.md`
- `owner-interaction.md`
- `classification.md`
- `instructions.md`
- `artifact-authority.md`: before you edit a generated, host, tool, or vendor file, or apply a naming, layout, or format rule to it
- `security.md`: when you change agent permissions, credentials, integrations, or generated configuration, or run a security scan
- `integrations.md`: when you add or change an MCP server or another external tool
- `learning.md`: when you turn a repeated pattern into a rule, skill, or workflow
- `spec-kit.md`: when you plan a substantial feature or an architecture change

<sub>Last updated: 2026-12-23 16:23 UTC</sub>
