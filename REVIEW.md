# Review instructions

How a review runs, who does it and what it confirms is in the [review workflow](core/workflows/review.md). Failure in this repository means one of these; each is always Important:

- A check is reported as passed although it failed, was skipped or never ran, or a guard is loosened to get a pass.
- A protected or generated file can be changed where EmbrAIon says it stops or asks, or the documentation promises a stop that does not happen.
- Private data or a secret reaches a provider, a log, a record or the public repository against its data class ([AGENTS.md](AGENTS.md)).
- User files, uncommitted work or another session's worktree is deleted or overwritten.
- An existing project breaks: command names, options, exit codes, JSON fields, `.embraion/` files, schemas or a pinned version.

How to report:

- A claim about behavior needs a file and a line as evidence.
- If a bug is part of a pattern, name every place.
- Code that starts processes or handles paths must hold on Windows, macOS and Linux and on Python 3.11 and newer. Say which of them you only read.
- When a default or an output changes, check that `docs/` (English and Russian), `examples/`, `templates/` and the skills still say the truth.
- A new runtime dependency, or behavior in `core/` tied to one AI host, needs the owner's decision.
- Skip what `embraion validation run full` already checks. Style and naming are a Nit; report five at most.
