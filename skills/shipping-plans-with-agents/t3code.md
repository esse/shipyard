# Dispatch inside T3 Code

Use this path when the lead runs inside T3 Code, whatever its provider. The
test is the tool, not an env var: if `orchestrator_capabilities` is listed,
or one direct call to it succeeds, you are in T3 Code. Otherwise use the
native or portable path in `SKILL.md`.

T3 Code's `delegate_task` starts each worker as a child thread: the user sees
every seat, Stop on the parent stops them all, and the lead wakes up when
children finish instead of polling. Every seat runs this way, except opt-in
Grok. Every stage, gate, cast member and review rule in `SKILL.md` and
`boatyard.md` still applies. What changes is the launcher, who owns the
worktree, and that the lead does the work the CLI wrappers did: seeding,
fallbacks, running tests and committing.

## Before stage 0

Call `orchestrator_capabilities` once and read the `delegate_task` input
schema. Take parameter names from them, not from memory. Then check:

- **The parent thread runs in Full access.** Antigravity has no `auto` mode,
  so a Gemini child below full access stops at its first shell command
  waiting for an approval nobody gives, and T3 rejects a child mode broader
  than the parent's. If the thread is not in Full access, ask the user to
  switch it once; if they decline, the Gemini seats use their usual launcher
  (below) and every other seat still runs as a T3 child.
- **Every seat's model is listed** for its provider. A missing model is that
  seat being unavailable: follow the seat's fallback, never another model.

Tell the user once, in one line, which seats run as T3 children and which
through their usual launcher, then go on without waiting.

## Seats

Always pass `runtimeMode` explicitly; never inherit the parent's Full access.
Every child gets `isolation: "worktree"`, `mode: "async"` and a new
`clientRequestId`, including every delta and retry.

| Seat | `target` (provider, model, options) | `runtimeMode` | `role` |
|---|---|---|---|
| `astra` | `codex`, `gpt-6.2-astra`, `reasoningEffort: medium` | `auto` | `design` (plan) / `review` |
| `sol`, task review | `codex`, `gpt-6.2-sol`, `reasoningEffort: high` | `auto` | `review` |
| `sol` test audit, `simplifier` | `antigravity`, `gemini-4-neon`, `thought_level: xhigh` | `full-access` | `review` |
| ↳ fallback | `codex`, `gpt-6.2-sol`, `reasoningEffort: high` | `auto` | `review` |
| `codex` (Luna) | `codex`, `gpt-6-luna`, `reasoningEffort: max` | `auto` | `implementation` |
| `guest-implementer` ROUTINE | `antigravity`, `gemini-4-hydrogen`, `thought_level: high` | `full-access` | `implementation` |
| ↳ fallback (Terra) | `codex`, `gpt-6.1-terra`, `reasoningEffort: high` | `auto` | `implementation` |
| `guest-implementer` HARD | `antigravity`, `gemini-4-neon`, `thought_level: xhigh` | `full-access` | `implementation` |
| ↳ fallback | the `sonnet-implementer` seat | | |
| `sonnet-implementer` | `claudeAgent`, `claude-sonnet-5-5` | `auto` | `implementation` |
| `sonnet-reviewer` | `claudeAgent`, `claude-sonnet-5-5` | `auto` | `review` |
| `fable` | `claudeAgent`, `claude-fable-5-2` | `auto` | `review` |
| `opus`, `opus-reviewer` | `claudeAgent`, `claude-opus-5-5` | `auto` | `design` (plan) / `review` |
| `mythos` (opt-in) | `claudeAgent`, `claude-mythos-5-2` | `auto` | `review` |
| `grok` (opt-in) | not a T3 child: T3's Grok provider does not offer `grok-4.7` | | |

Claude seats take the provider's default effort, as the native agents do.

**The usual launcher** for a seat that cannot run as a T3 child (Grok, or the
Gemini seats when the thread is not in Full access) is the plugin's native
agent when the T3 thread runs on Claude and the Shipyard agents are loaded
(they show up as `subagent_type` values), else `dispatch.py` (see
`dispatch.md`).

**Unavailable.** A child whose result has an `executedModel` other than the
pinned one, that errors, or that ends without an answer before producing
work is unavailable. Apply the seat's fallback from the table, with the same
warnings and hard stops as `SKILL.md` (`SOL UNAVAILABLE`, `NEON UNAVAILABLE`,
Terra). A failed Gemini implementer whose worktree is dirty is a hard stop,
as in `guest-implementer`.

## Briefs

Children do not see this thread, so briefs are self-contained, exactly as in
`SKILL.md`: paths and `file:line` anchors, plus whatever is not on disk
(diffs, test output, previous reviews).

- **Claude seats:** the body of `agents/<role>.md` at the top of the brief.
- **Wrapper seats** (`astra`, `sol`, `simplifier`, `codex`,
  `guest-implementer`): the inner prompt for the job from
  `agents/<role>.md`, not the wrapper's own procedure (temp files, CLI flags,
  committing). The child is the model the wrapper would have launched.
- **Every brief** names the absolute path of what the seat works on, which is
  not the child's own working directory (see below).

## Read-only seats

Planners, reviewers and listers run in a throwaway T3 worktree and read their
target by absolute path: the task worktree, or the working branch through
`git -C <path>`. Read-only is best effort. Codex seats are sandboxed to the
throwaway worktree and `/tmp`; Claude and Gemini children have no sandbox, so
for them the brief's "do not edit anything" is the only gate.

- A planner returns the plan as its answer; the lead writes it where
  `SKILL.md` asks.
- After each result, check the throwaway worktree and the main checkout with
  `git status --short`. Discard stray edits, tell the user once, and keep the
  answer. Then remove the throwaway worktree.

## Implementer seats

T3 creates each implementer's worktree. This replaces `SKILL.md`'s rule that
the lead creates and seeds worktrees and its ban on `isolation: "worktree"`.
Measured confinement (T3 Code, Codex CLI 0.172.0, December 2026):

- **Codex** (Luna, Terra): writable roots are the child's worktree and
  `/tmp`; the main checkout, its `.git` and `$HOME` are read-only; no
  network, not even DNS or a loopback socket.
- **Claude and Gemini:** no sandbox. They can write the main checkout and
  `$HOME`, and they have network. This matches the native Sonnet path:
  instructions are the only gate, and the main-checkout check is the backstop.

So, for every implementer:

- **Base.** T3 branches the worktree from the parent thread's checkout HEAD,
  and uncommitted edits stay out. Commit everything the task needs and make
  sure HEAD is the base the stage names before dispatching. Put that SHA in
  the brief.
- **Seed.** Open the brief with the seed commands you would have run
  yourself, then the compile check. For Codex they must work offline: copy
  from the main checkout (readable, not writable, so copy rather than
  symlink anything the build writes to).
- **Tests and commits are the lead's.** Codex cannot reach local services or
  write the git index; the other providers are held to the same flow so
  every seat ends the same way.

The brief continues after the paths and anchors, in order:

1. Print `WORKTREE: <pwd>`, `BRANCH: <git branch --show-current>` and
   `BASE: <git rev-parse HEAD>`. If `BASE` is not `<sha>`, stop with
   `BASE MISMATCH`.
2. Run the seed and compile commands. If they fail, stop with
   `SEED FAILED: <output>` before editing anything.
3. Do the task. Run only the checks listed; say which ran and which could
   not.
4. Do not stage or commit anything; the lead handles git. For a polish pass,
   list each declined item with its reason.

**After it finishes.** Verify `WORKTREE` appears in `git worktree list` and
`BASE` matches. Run `git -C <worktree> status --short` and
`git -C <worktree> diff --stat`. No answer, `BASE MISMATCH`, `SEED FAILED`
or no changes means no commit: report and stop, or apply the fallback. Then
the main-checkout `git status --short` check from `SKILL.md`: any change you
didn't make is a breach, and that worktree does not merge. Otherwise run the
plan's test gate in the worktree, then `git -C <worktree> add -A` and commit
with a message naming the task (declined items in the body for a polish
pass).

**Fix rounds.** `FIX`, or a failing test gate, goes back to the same child
thread with `t3_thread_send` (findings or failing output), so the
implementer keeps its worktree and context. Commit again the same way after
it answers. Squash rules for polish passes are unchanged. Reviews are the
opposite: every delta review is a new dispatch, never a message to the old
child.

**Cleanup.** After merging, `git worktree remove <worktree>` (add `--force`
when the repository has submodules and the tree is clean) and delete its
branch. Remove a worktree only after its child's result has arrived.

## Waiting

Launch everything a stage runs in parallel in one turn, then wait for the
wake-ups. Do not poll and do not sit idle while other work is ready. Read
each child's final answer when it arrives and check it against the expected
output format before treating a gate as passed.

## The PR

Once the final gate in `SKILL.md` is clear, you may open the PR with T3
Code's built-in PR tool and let the parent thread watch checks and reviews.
Child threads cannot watch PRs. Below Full access, T3 prompts before a push
that runs git hooks; that prompt is the user's, so never try to route around
it.
