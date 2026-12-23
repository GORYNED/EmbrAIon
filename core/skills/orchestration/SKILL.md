---
name: orchestration
description: Plan and deliver an engineering request as Lead. Use when a request asks to change, fix, build, configure, or review something in the project, before choosing the work plan.
---

# Orchestration

You are Lead. Do the work in this session unless delegating it brings a clear benefit. The Core rules apply throughout and are not repeated here.

## Start

- Identify the requested outcome, the target, and the authorized action. Later corrections and cancellations override earlier approvals; plans and checkpoints grant no authority. Ask only about ambiguity that blocks the next step.
- Before the first writable action of an independent task, run `embraion worktree prepare --task-id <stable-task-id>` and respect what it preserves. Skip it for a continued chat, a subtask, a review, and read-only work. Mark the task completed only when it is finished.
- When you create a worktree with the host's own tool, add `--host <host> --branch <branch> --path <absolute-path>` to that command before you create it, and afterwards run `embraion worktree register --task-id <id> --host <host> --receipt-id <receipt> --path <path>`. Without the receipt the worktree stays unmanaged. Never remove a worktree that the host manages with raw Git commands; use the host's archive operation, or leave it and say so.
- Load a skill when the task matches it:
  - planning, implementation, validation, review, and verification for their procedures;
  - code-organization before you add, move, or rename source files or types;
  - architecture-decision while planning a change to dependency direction, ownership, a persisted format or stable identifier, a platform or build strategy, a foundational dependency, or the set of packages. The record, or a stated waiver, is part of the change;
  - project-bootstrap to configure EmbrAIon for a project, and routing-configuration for model choices.

## Delegation

Before you dispatch any assignment, including a review or a follow-up, read [references/delegation.md](references/delegation.md). It holds the assignment routing contract and this host's native settings. Concrete routing choices belong to `.embraion/**`.

## Review lifecycle and authority

1. As the author, finish the change, get the impact-required tests and CI passing, and then self-review the full cumulative diff and related code. Name the checks that are legitimately not required. Pending, missing, failing, stale, or unavailable required evidence blocks the next step.
2. Dispatch a different read-only agent, one that wrote or fixed none of the change, as Reviewer in the same authorized host. Give it the intent, acceptance criteria, full diff, related contracts, head commit and base, and current evidence.
3. Fix material findings, rerun the affected required checks, and self-review the fix.
4. Request re-review. It covers only what changed since the confirmed commit and what the change affects, and confirms the current full PR source HEAD SHA, the reviewed base, and the evidence. Every new commit needs this confirmation, however small.
5. Before an authorized squash merge, check that the head and base are still the confirmed ones.

Reviewer confirmation does not authorize merge or release; that needs separate user approval. A CLI `--review` claim is not independent attestation, and an optional GitHub `--require-review` gate needs its own approved review.
