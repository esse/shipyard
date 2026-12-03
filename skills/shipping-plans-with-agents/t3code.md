# Dispatch inside T3 Code

Use this path when the lead runs inside T3 Code, whatever its provider. The
test is the tool, not an env var: if `orchestrator_capabilities` is listed,
or one direct call to it succeeds, you are in T3 Code. Otherwise use the
native or portable path in `SKILL.md`.

T3 Code's `delegate_task` starts each worker as a child thread: the user sees
every seat, Stop on the parent stops them all, and the lead wakes up when
children finish instead of polling. Every stage, gate, cast member and
worktree rule in `SKILL.md` and `boatyard.md` still applies. Only the
launcher changes.

## Before stage 0: map the seats

Call `orchestrator_capabilities` once and read the `delegate_task` input
schema. Take parameter names from them, not from memory. For each cast member,
decide its launcher:

- **`delegate_task`** only if you can pin the seat's exact provider, model
  and reasoning effort (from `agents/<role>.md`, or the tier for
  `guest-implementer`), set its working directory to the path the stage
  names, **and** confine it at least as tightly as `dispatch.py` does:
  read-only for every reviewer and lister, writes limited to its worktree for
  implementers. A child never exceeds the parent thread's permission mode, so
  that ceiling alone is not confinement.
- **`dispatch.py`** (see `dispatch.md`) for every other seat. Its sandbox
  flags are load-bearing, so a seat T3 cannot confine stays on it.

Never substitute a model to make a seat fit `delegate_task`. Tell the user
once, in one line, which seats run as T3 child threads and which through
`dispatch.py`, then go on without waiting.

## Dispatch

- Briefs are self-contained, exactly as in `SKILL.md`: children do not see
  this thread. For Claude seats, put the role instructions from
  `agents/<role>.md` at the top of the brief; for `astra`, `sol`,
  `simplifier` and `grok`, use the inner prompt and job instructions from
  that file. Supply diffs and test output that read-only seats cannot run.
- Use `role: "review"` for reviewers and listers. Launch with
  `mode: "async"` and a new `clientRequestId` for each dispatch, including
  every delta and retry. Keep the returned `taskId`.
- Launch everything a stage runs in parallel in one turn, then wait for the
  wake-up. Do not poll and do not sit idle while other work is ready.
- Every delta review is a new dispatch with the inputs the stage requires,
  never a message to the old child thread.
- Unavailable-model errors follow the same fallback and warning rules as the
  other paths (`SOL UNAVAILABLE`, `NEON UNAVAILABLE`, Terra, opt-in
  Grok and Mythos). A child that cannot get the model you pinned is
  unavailable, not a reason to accept another model.

## Worktrees

Create and seed each worktree yourself with `git worktree add`, at the path
`SKILL.md` asks for, and pass that path as the child's working directory.
Do not let T3 Code create the worktree for a seat: it picks its own location,
which breaks seeding, project conventions and the implementer's write
confinement, for the same reason `SKILL.md` rules out
`isolation: "worktree"`.

After every implementer child, run the main-checkout `git status --short`
check from `SKILL.md`. Child-thread confinement is T3's, not the CLI's, and
it has not been probed by `/shipyard:doctor`.

## Collecting and committing

Read each child's final answer when its result arrives and check it against
the expected output format before treating a gate as passed. Implementers
leave or make commits exactly as their seat does on the other paths; if a
child leaves edits unstaged, the lead checks and commits as in `dispatch.md`.

## The PR

Once the final gate in `SKILL.md` is clear, you may open the PR with T3
Code's built-in PR tool and let the parent thread watch checks and reviews.
Child threads cannot watch PRs. Below Full access, T3 prompts before a push
that runs git hooks; that prompt is the user's, so never try to route around
it.
