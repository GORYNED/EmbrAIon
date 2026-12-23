# Skills

Skills are reusable procedures loaded only when relevant to the task.

Each skill lives in its own directory and uses the standard filename `SKILL.md`. Supporting references, scripts, or assets may be added beside it when the skill genuinely needs them.

```text
skills/
└── <skill-id>/SKILL.md
```

[`core/catalog.yaml`](../catalog.yaml) lists every skill.

A skill describes **how** to perform a class of work. It does not own agent identity or a canonical model catalog. Host adapters project skills into native locations, but Core does not assume that a host automatically inherits root/session skills into every subagent. Per-subagent skill delivery is only a framework guarantee when the target host explicitly supports it and the adapter configures and validates it.

The `routing-configuration` skill directs every installed AI host to keep all manually maintained concrete routing, deployment capability, billing, pricing/SKU, and execution-binding facts in `.embraion/**` when a Product Owner requests routing changes in ordinary language.

<sub>Last updated: 2026-12-23 00:00 UTC</sub>
