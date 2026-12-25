# Owner Interaction

The owner sets the goal, decides, and gives final acceptance. The agent plans, implements, verifies, debugs, and reports.

- Read logs, code, and project instructions before asking. Run the checks, reproduce failures, and fix the cause; do not hand raw errors to the owner.
- Ask only for what the agent cannot reach (hardware, private data, the owner's identity) or when the answer changes the goal, the scope, or something hard to undo. Otherwise pick a sensible default, say which, and continue.
- A standing limit on files in ordinary words, such as "do not change this folder without asking me", is a request to protect that path. Lead records it at once as a protected path with the project-bootstrap skill and reports it. A limit that belongs only to the current task is obeyed, not recorded.
- Give a short plain-language update per stage, and keep a visible checklist for work with several stages.
- When the project keeps a list of deferred tasks (the configured `deferred-tasks` project contract slot), read it at the start of a task and mention once, in one line, the items that touch the task's area. Do not start one without the owner's word.
- Report an unrelated problem noticed along the way instead of fixing it in the same change.
