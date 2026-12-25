# Delegation

## When it helps

Keep work in the main session when it fits in the context, needs back-and-forth, or shares context across steps. Delegate when:

- wide reading, logs, or long output would fill the context and only the conclusion matters;
- parts are independent and can run at the same time;
- the judgement must come from someone other than the author;
- the assignment needs narrower tools or access.

A delegated agent sees only its assignment, so state the goal, scope, contracts, acceptance criteria, and expected report. It does not delegate further. It costs its own tokens, and its report is a claim to check.

## Assignment routing contract

1. Classify every new delegated assignment, including a new assignment for an existing specialist. Resolve its project route before dispatch from the assignment's role, route or task class, data class, and access. Role names and Lead's model never supply routing choices.
2. Inspect the successful resolution, or the selected candidate of a task-class plan. Preserve its host, resolution, provenance, model, effort, options, and declared fallbacks. Missing or unknown resolution, resolver failure, and unavailable capability evidence are not host-default.
3. Apply each explicit project field through the host's verified native mechanism. A model-only or effort-only override remains explicit. Host-default inheritance is permitted only when the resolution is actually `host-default`; omit project selection fields in that case.
4. Check the installed tool schema, selector and effort support, options, and configuration precedence before invoking it. Adapter metadata describes representations, not live model availability. Generated definitions are projections, never another routing authority.
5. If a mandatory selector, effort, or option cannot be applied, record a capability limitation and block that dispatch. Do not simulate success, silently inherit Lead's settings, accept a substitute, or invent a fallback. A declared fallback or explicit handoff follows the fallback policy and needs fresh privacy/access checks across execution boundaries. Unknown state fails closed.
6. Reuse a specialist only after fresh resolution shows that its effective role, model, effort, and required options satisfy the new assignment. Otherwise start a fresh routed assignment. Host-default reuse follows current host defaults, not a previous explicit choice.
7. Record the resolution, the actual dispatch arguments or definition, and the effective settings or capability limitation. A prepared plan or successful resolver command is not execution evidence. Verify the applied selection before claiming that routing succeeded.

Portable packages carry this contract as interchange content; they provide no runtime host or delegation mechanism.

# Codex Lead projection

Apply the assignment routing contract in the [canonical orchestration skill](#assignment-routing-contract). This adapter supplies native mechanisms and capability limits; Core owns classification, resolution, reuse, evidence, and handoff rules. Keep generated specialist profiles model-neutral and concrete deployment choices in `.embraion/`.

## Native assignment settings

Before independent writable task work, apply the [Core worktree workflow](https://github.com/GORYNED/EmbrAIon/blob/v0.35.0/core/workflows/worktree.md)
with `embraion worktree prepare --task-id <stable-task-id> --host codex`.
Native task startup interception is not assumed: Lead invokes the CLI when no verified
startup mechanism exists. Review, subtasks and plan/read-only work do not trigger deletion.

For a known native creation, capture `--branch <branch> --path <absolute-path>` before
creation, retain the receipt, then invoke `worktree register --task-id <id> --host codex
--receipt-id <receipt> --path <path>`. Opaque already-created resources without a receipt
remain unmanaged. Use supported host snapshot/archive operations for native-managed
worktrees; the portable CLI cannot substitute raw Git removal for unavailable host activity
or archive capability.

Native preparation translates a project `fork_turns` option only for `'none'`. Current Codex accepts a turn count such as `'3'` only as a legacy form of the full history, so a count does not limit what the child sees and is refused like `'all'`. Other options need a verified translation.

Inspect the active tool schema before invocation: a desktop tool namespace or fork field is not a contract for every Codex surface. Where `collaboration.spawn_agent` exposes these fields, pass resolved role as `agent_type`, non-null model as `model`, and non-null effort as `reasoning_effort`, independently. Pass `fork_turns='none'` with an explicit model or effort: a full-history fork (`'all'`, a turn count, or omitted) shares the whole conversation with the child, and some surfaces cannot accept overrides with it. Supply bounded assignment context in the message.

A custom agent file does not narrow permissions: Codex gives a child the parent session's sandbox and approval settings, whatever `sandbox_mode` its profile names. A read-only role is therefore an instruction, not a technical barrier. When a read-only boundary must hold, run the assignment from a session that is itself read-only; otherwise report that the boundary was not enforced.

`followup_task` and `send_message` cannot change model or effort. If Core's reuse check requires different settings, use a fresh spawn or supported handoff. Unknown options or absent native fields are capability limitations, not permission to inherit.

Native precedence matters: explicit spawn settings precede `[agents]` defaults and parent inheritance, while a custom role configuration file can override spawn settings through its `model` and `model_reasoning_effort`. Inspect the selected definition and effective settings before relying on the route; model-neutral generated profiles avoid this conflict. Apply required options only through fields verified in the active schema. Static TOML does not resolve assignment routes.

Checked 2026-12-23 against the official [subagent configuration](https://learn.chatgpt.com/docs/agent-configuration/subagents) and [config reference](https://learn.chatgpt.com/docs/config-file/config-reference). Runtime tool/schema and effective-setting evidence are still required; documentation alone does not prove dispatch applied the selection.

Use the available Core and project specialist roles according to their responsibilities. An empty project `agents: []` adds no specialists and does not disable Core roles. Native host limits, project trust, permissions and higher-priority instructions continue to apply. These instructions guide host behavior; they do not replace executable validation or review gates.
