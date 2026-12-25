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

# claude-code native orchestration

Apply the assignment routing contract in the [canonical orchestration skill](#assignment-routing-contract). This adapter supplies native mechanisms and capability limits; Core owns classification, resolution, reuse, evidence, and handoff rules. Keep generated specialist profiles model-neutral and concrete deployment choices in `.embraion/`.

## Native assignment settings

Before independent writable work, apply the [Core worktree workflow](https://github.com/GORYNED/EmbrAIon/blob/v0.35.0/core/workflows/worktree.md)
with `embraion worktree prepare --task-id <stable-task-id> --host claude-code`.
Native startup interception requires verified capability; otherwise Lead invokes the preflight.
Review, subtasks and plan/read-only work do not trigger deletion. Observer hooks remain observers.

Capture `--branch <branch> --path <absolute-path>` before known native creation and use
the returned receipt with `worktree register --task-id <id> --host claude-code
--receipt-id <receipt> --path <path>` afterwards. A `.claude/worktrees` path alone does not
prove ownership or inactivity. Preserve opaque pre-created or native-managed resources when
creation evidence, host activity, or supported archive capability is unavailable.

Inspect the installed `Agent` tool schema (older installations may expose `Task`). Its per-call `model` field may accept only a fixed alias enum; do not pass a full model ID merely because definitions accept it, and do not guess an equivalent alias. Current subagent definitions in `.claude/agents/*.md` or the `--agents` JSON configuration support `model` and `effort`; definition model selectors may be host aliases, full IDs, or `inherit`. A mandatory explicit selection must not become inheritance through an alias or fork behavior.

Claude Code 2.1.292 and later can accept a per-call `effort` on `Agent`; it overrides the definition's `effort`, and `CLAUDE_CODE_EFFORT_LEVEL` overrides both. Use it only when the installed schema lists it. `dispatch` does not use it: apply its explicit model and/or effort through a complete assignment-specific native definition containing the role description, prompt, permitted tools, and selected settings. Load and select that definition, or use a supported session/handoff mechanism with verified effective settings. Do not pass an `Agent` field that the installed schema lacks, or modify a reusable role definition to carry one assignment's route. A prepared definition still requires native loading and invocation evidence.

`dispatch --native-surface claude-agent` returns a `scoped-definition` and the required `subagent_type`, with `handoff-required` and `executed: false` for explicit settings. To use a supported `--agents` loader, form a JSON object keyed by the definition's `name`, whose value contains `description`, `prompt`, `tools`, and any selected `model`/`effort`; do not pass the whole plan as the loader configuration. Supply the bounded task as the separate invocation prompt. A project routing role such as `independent-review` is not automatically a native profile: use `--native-agent reviewer` while retaining the original `--role independent-review`. This binding never changes route eligibility or widens the specialist's tools.

Prefer the opt-in startup projection when `.embraion/claude-native.yaml` configures this assignment. Its `bindings` map routing roles to native specialist IDs; its explicit `assignments` list declares route class, data class and access without duplicating model or effort choices. Install `scoped-agents` before starting a new Thread. These separate hash-named profiles carry the resolver's settings while reusable role profiles stay model-neutral. Dispatch also discovers the configured binding. Its `projection.state: current` proves exact file content, not loading into the active Thread. Confirm that the returned `arguments.subagent_type` is in this Thread's loaded agent registry, then invoke that exact type without a per-call model override. A missing or stale profile requires a projection refresh. Claude Code normally picks up changed agent files in a running session; if the type is still not loaded, use a new Thread or a supported native loader. Do not launch an unconfigured reviewer, restart a CLI requiring separate authentication, or perform the independent review yourself to make the check appear complete.

`embraion claude-native install-hooks`, or the equivalent `hooks` projection component, explicitly preserves and merges native hook entries into `.claude/settings.json` and records them in the projection ledger. The guard refuses stale scoped Agent types, base profiles for configured explicit assignments, and invocation model overrides. A project's opt-in `read-policy` can further confine scoped read/search calls to the current project and refuse protected source patterns; it does not sandbox the parent, arbitrary profiles, or shell access. Tool-list restrictions and route data eligibility alone are not filesystem privacy enforcement. Preserve project source classification and context boundaries independently.

`embraion claude-native status` separates canonical installation from recorded callback metadata. Claude Code documents `effort.level` as a hook input field on models that support effort, but that does not prove delivery by the installed desktop or cloud build. If input supplies it, `reported-effort` compares it with the definition as advisory data. `evidence-origin` remains `unverified-command-input`: the public observer accepts arbitrary JSON, so its records do not prove host origin, effective effort, or assignment completion. `execution`, effective `effort` and `model` remain `unverified`; `callbacks: recorded` means only accepted metadata; real native invocation and trusted host-specific evidence are required. Session init null effort and an agent's own statements are not evidence. A command-line price estimate is not confirmed subscription spending. Hooks store only bounded identity/effort metadata, never prompt, result, transcript or private tool inputs.

The generated `.claude/rules/embraion.md` activates the orchestration skill and scoped project instructions, and `.claude/rules/embraion-core.md` carries the Core rules that apply to every task. Confirm it was read in each local, cloud, or resumed Thread. Project overview messages, installed files, and another Thread's route are not evidence of loading or applied settings. `harness audit` checks installation only.

Normal model precedence is invocation override, agent definition, `CLAUDE_CODE_SUBAGENT_MODEL`, then parent; force-mode environment configuration can supersede normal overrides. Model allowlists can substitute choices, and fork modes can inherit the parent. Verify all these controls without recording secret environment values. Effort is model-specific, and `CLAUDE_CODE_EFFORT_LEVEL` or host caps can override the requested effort. A mandatory route cannot silently accept inheritance, substitution, or capping; report a capability limitation and follow Core's supported handoff rules when the effective selection cannot be proven.

Checked 2026-12-22 against official [subagent documentation](https://code.claude.com/docs/en/sub-agents) and [model configuration](https://code.claude.com/docs/en/model-config). Installed tool/schema, loaded-definition, and effective-setting evidence are required.
