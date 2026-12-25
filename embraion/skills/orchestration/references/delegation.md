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
