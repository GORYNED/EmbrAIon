# Evidence

Documentation and reports describe the observable current state.

- Report a check as passed only when you saw it run and pass, and name the command or the CI job. Never infer a pass from reading code, an earlier run, or another tree, and never state numbers or output you did not observe.
- Give each required check one outcome: passed, failed, or not run with the reason. A missing result is never "no issues found".
- Evidence belongs to the commit and environment it came from. Reuse it for a later commit only when the change cannot affect it, and say why.
- Never loosen or delete a test, validator, threshold, or required check to get a pass. When a guard is wrong, say so and change it openly with the owner's agreement.
- Report a failure at once with its output, fix the cause, and say with evidence when it is unrelated to the change. Say how often a flaky check failed.
- When a tool, platform, or device is unavailable, give the exact reason, continue independent work, and leave the missing evidence as an open item.
