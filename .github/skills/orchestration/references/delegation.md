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

# copilot native orchestration

Apply the assignment routing contract in the [canonical orchestration skill](#assignment-routing-contract). This adapter supplies native mechanisms and capability limits; Core owns classification, resolution, reuse, evidence, and handoff rules. Keep generated specialist profiles model-neutral and concrete deployment choices in `.embraion/`.

## Native assignment settings

CLI native preparation translates project `options.modelPolicy` only as `required`; `preferred` cannot weaken mandatory project selection. For VS Code, `--verified-native-field reasoning-effort` enables definition translation only with retained installed-version/schema evidence. Unknown native option keys remain limitations rather than being discarded.

Identify the surface and inspect its installed schema; Copilot CLI, VS Code, and cloud agents have different controls.

- **CLI:** custom-agent definitions support `model`, ordered `models`, `modelPolicy`, and `reasoningEffort`; `models` takes precedence over `model`. Verified `task` or `session.startSubagent` schemas may expose per-call model/effort settings. Precedence is call overrides, `settings.subagents`, agent definition, then parent. Use `modelPolicy: required` when supported for a mandatory model; `preferred` permits inheritance when the selection is incompatible. Auto mode can force parent inheritance, so verify its behavior before dispatch.
- **VS Code:** subagent invocation can select a model; custom-agent definitions accept a model string or ordered array. A higher-cost model tier than the parent may be refused. The custom agent file reference documents `reasoning-effort` and `model-policy` (`preferred` or `required`), but support must be proven by the installed version/schema; do not assume the CLI's `reasoningEffort` and `modelPolicy` spellings work here. VS Code's Local harness, which provides `runSubagent`, is deprecated and planned for removal in February 2027. Without that proof an explicit effort is a capability limitation.
- **Cloud/general custom agents:** the published configuration supports `model`; CLI-only effort, policy, and ordered-model fields are not established for this surface. Unknown controls require capability proof or a supported handoff.

Prepare assignment-specific definition/settings overrides when the verified surface requires them; do not persist a route choice into a reusable static role profile. Confirm precedence and the effective choice: mandatory route settings cannot silently inherit, substitute another candidate, or be capped. An ordered native model list is usable only when it agrees with the resolved project selection/fallback policy. Scope settings to the assignment instead of changing unrelated session or project defaults.

Checked 2026-12-23 against official [CLI reference](https://docs.github.com/en/copilot/reference/copilot-cli-reference/cli-command-reference), [VS Code subagents](https://code.visualstudio.com/docs/agents/run/subagents), [VS Code custom agent file reference](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference), and [custom-agent configuration](https://docs.github.com/en/copilot/reference/custom-agents-configuration). Runtime schema and effective-setting evidence qualify these capabilities.
