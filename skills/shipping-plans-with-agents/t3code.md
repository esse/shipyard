# Dispatch inside T3 Code

Use this path when the lead runs inside T3 Code, whatever its provider. The
test is the tool, not an env var: if `orchestrator_capabilities` is listed,
or one direct call to it succeeds, you are in T3 Code. Otherwise use the
native or portable path in `SKILL.md`.

T3 Code's `delegate_task` starts each worker as a child thread: the user sees
every seat, Stop on the parent stops them all, and the lead wakes up when
children finish instead of polling. Every stage, gate, cast member and
worktree rule in `SKILL.md` and `boatyard.md` still applies, except where
this file says otherwise for Luna. Only the launcher changes.

## Before stage 0: map the seats

Call `orchestrator_capabilities` once and read the `delegate_task` input
schema. Take parameter names from them, not from memory. For each cast member,
decide its launcher:

- **`delegate_task`** only if you can pin the seat's exact provider, model
  and reasoning effort (from `agents/<role>.md`, or the tier for
  `guest-implementer`), and confine it at least as tightly as `dispatch.py`
  does: read-only for every reviewer and lister, writes limited to its
  worktree for implementers. A child never exceeds the parent thread's
  permission mode, so that ceiling alone is not confinement.
- Otherwise the seat's usual launcher: the plugin's native agent when the T3
  thread runs on Claude and the Shipyard agents are loaded (they show up as
  `subagent_type` values), else **`dispatch.py`** (see `dispatch.md`). Their
  sandbox flags are load-bearing, so a seat T3 cannot confine stays on them.

What T3 can confine today:

- **Luna (`codex`)** qualifies, through the recipe below.
- **No read-only seat** (Astra, Sol, the Neon listers, Grok, Fable, Opus,
  the Sonnet reviewer, Mythos) does. `delegate_task` has no read-only mode,
  and its narrower runtime modes add approval prompts, not a sandbox.
- **`guest-implementer` and `sonnet-implementer`** stay on their launchers:
  their confinement checks and fallbacks live in the wrapper.

Never substitute a model to make a seat fit `delegate_task`. Tell the user
once, in one line, which seats run as T3 child threads and which through
their usual launcher, then go on without waiting.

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

## Luna as a T3 child

Use this for every `codex` dispatch: `EASY` tasks, polish passes and `EASY`
repairs.

**Launch.** `target: {providerInstanceId: "codex", model: "gpt-6-luna",
options: {reasoningEffort: "max"}}`, `isolation: "worktree"`,
`role: "implementation"`, `mode: "async"`. When the result arrives, check
its `executedModel` is `gpt-6-luna`; anything else is unavailable, and the
seat goes back to its usual launcher.

**The worktree is T3's.** This is the one exception to the rule below and to
`SKILL.md`'s ban on `isolation: "worktree"`: T3 creates the worktree, and
that worktree is the sandbox. Measured confinement: writable roots are the
child's worktree and `/tmp`; the main checkout, its `.git` and `$HOME` are
read-only; there is no network, not even DNS or a loopback socket. So:

- **Base.** T3 branches the worktree from the parent thread's checkout HEAD,
  and uncommitted edits stay out. Before dispatching, commit everything the
  task needs and make sure HEAD is the base the stage names. Put that SHA in
  the brief.
- **Seed offline.** The child cannot fetch dependencies. Open the brief with
  the seed commands you would have run yourself, as copies from the main
  checkout (it can read there but not write, so copy rather than symlink
  anything the build writes to), followed by the compile check.
- **Tests run in the lead.** The child cannot reach databases or other local
  services. It runs only the offline checks you name, and the lead runs the
  plan's test gate in the worktree after the child finishes.

**Brief.** Paths and anchors as in `agents/codex.md` step 1, then, in order:

1. Print `WORKTREE: <pwd>`, `BRANCH: <git branch --show-current>` and
   `BASE: <git rev-parse HEAD>`. If `BASE` is not `<sha>`, stop with
   `BASE MISMATCH`.
2. Run the seed and compile commands. If they fail, stop with
   `SEED FAILED: <output>` before editing anything.
3. Do the task. Run only the offline checks listed; say which ran and which
   could not.
4. Do not stage or commit anything; the lead handles git. For a polish pass,
   list each declined item with its reason.

**After it finishes.** Verify `WORKTREE` appears in `git worktree list` and
`BASE` matches. Then do what the `codex` wrapper does in its steps 4 to 6:
`git -C <worktree> status --short` and `git -C <worktree> diff --stat`. No
answer, `BASE MISMATCH`, `SEED FAILED` or no changes means no commit: report
and stop. Otherwise run the test gate, then `git -C <worktree> add -A` and
commit with a message naming the task (declined items in the body for a
polish pass). Run the main-checkout `git status --short` check from
`SKILL.md` as well.

**Fix rounds.** `FIX`, or a failing test gate, goes back to the same child
thread with `t3_thread_send` (findings or failing output), so Luna keeps its
worktree and context. Commit again the same way after it answers. Squash
rules for polish passes are unchanged.

**Cleanup.** After merging, `git worktree remove <worktree>` and delete its
branch, as for any other task worktree.

## Worktrees

Except for Luna, create and seed each worktree yourself with
`git worktree add`, at the path `SKILL.md` asks for, and pass that path in the
brief. Do not let T3 Code create the worktree for any other seat: it picks
its own location, which breaks seeding, project conventions and the
implementer's write confinement, for the same reason `SKILL.md` rules out
`isolation: "worktree"`.

After every implementer child, run the main-checkout `git status --short`
check from `SKILL.md`. The Luna measurements above come from one setup
(T3 Code with Codex CLI 0.172.0, December 2026), and `/shipyard:doctor` does
not probe them yet.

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
