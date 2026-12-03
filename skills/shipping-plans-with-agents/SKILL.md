---
name: shipping-plans-with-agents
description: Use when a spec, design, or implementation plan is ready to build and the work will be split across subagents — triage into shipyard or boatyard, planning, plan review, parallel implementation in worktrees, per-task review, test-audit and simplify polish passes, branch review, a final test run, and PR.
---

# Shipping Plans With Agents

Five stages, in order, with a polish stage (4b) between 4 and 5 and a final test run closing 5. No skipping, no reordering.

## Choose the dispatch path

Inside T3 Code, whatever its provider, read [t3code.md](t3code.md) before
triage: it decides, seat by seat, between T3 child threads and the portable
launcher. Check for it first, since T3's Claude provider loads the plugin's
skills but may not load its agents.

In Claude Code with the Shipyard plugin installed, use its native agents
as described below. In Codex, Antigravity, and other shell-capable hosts,
read [dispatch.md](dispatch.md) before triage and use its portable launcher
for every named agent dispatch, including retries, fallbacks, and audits.
Treat `Agent(subagent_type: ...)` and Claude-specific waiting and commit
instructions below as instructions for the native path. The portable lead
collects worker results and commits in the designated worktrees.

## Stage 0 — triage: shipyard or boatyard

Before anything else, even before stage 1, decide which pipeline the spec gets:

- **Shipyard** (everything below) if the work is **large or hard**: you expect more than five tasks, it crosses more than one module or service, or any part of it leaves open a decision about API shape, data format, security, compatibility, concurrency or migration. Also if the user asked for the strongest models.
- **Boatyard** otherwise. Read `boatyard.md` next to this file; it swaps the cast and keeps every rule here.

When unsure, it is shipyard. An explicit "use shipyard" / "use boatyard" from the user wins. Tell the user the call in one line, with the reason, then go on without waiting.

## Cast

| Name | Agent | Model | Access |
|---|---|---|---|
| Astra | `astra` | gpt-6.2-astra, medium | read-only |
| Sol | `sol` | task review: gpt-6.2-sol, high; test audit: gemini-4-neon-xhigh via Antigravity, Sol fallback | read-only |
| Fable | `fable` | Claude Fable | read-only |
| Luna | `codex` | gpt-6-luna, max | write |
| Opus | `opus-reviewer` | Claude Opus | read-only |
| Simplifier | `simplifier` | gemini-4-neon-xhigh via Antigravity, gpt-6.2-sol fallback | read-only |
| Hydrogen | `guest-implementer`, `ROUTINE` | gemini-4-hydrogen-high, via Antigravity | write |
| Neon | `guest-implementer`, `HARD` | gemini-4-neon-xhigh, via Antigravity | write |
| Terra | `guest-implementer` fallback, ROUTINE only | gpt-6.1-terra, high | write |
| Sonnet | `sonnet-implementer`, HARD fallback | Claude Sonnet 5.5 | write |
| Mythos | `mythos` | Claude Mythos 5.2 (opt-in) | read-only |
| Grok | `grok` | grok-4.7, xhigh (opt-in) | read-only |

Every review in this pipeline is **adversarial** — Fable, Astra, Sol, Opus, Mythos and Grok all hunt for reasons to reject. The gate is blockers, not an empty findings list. `EXECUTE AS-IS` / `MERGE AS-IS` / `APPROVE` mean no blockers, not praise. Astra wrote the plan and reviews it again in stage 2, and the branch in stage 5; the fresh dispatch is what keeps that honest — a new subagent, a new `codex exec`, none of the planning context.

**Gemini implements ROUTINE and HARD, with a fallback per tier.** `guest-implementer` runs `gemini-4-hydrogen-high` (Hydrogen) for `ROUTINE` and `gemini-4-neon-xhigh` (Neon) for `HARD`, through the Antigravity CLI (`agy`); the tag in the brief picks the model. When the assigned Gemini model cannot run before producing work (agy missing, signed out, or out of quota — the Gemini quota is weekly), a ROUTINE task falls back to Terra (`gpt-6.1-terra`, high, via Codex CLI) inside the wrapper, and a HARD task comes back as `NEON UNAVAILABLE: <reason>`; re-dispatch that task to `sonnet-implementer` in the same worktree. Tell the user once when a fallback happened. Only Terra also failing on a ROUTINE task is a hard stop, and `guest-implementer` also stops if the worktree is dirty after a failed Gemini attempt.

**Sol reviews tasks, with Opus as the fallback.** Before stage 2, also run `printenv OPUS_REVIEWS_TASK`. Any non-empty value (use `1`) makes every stage-4 task review an `opus-reviewer` dispatch; say so once, in stage 2. Otherwise the task reviewer is `sol` (task-review job, always gpt-6.2-sol, never Neon). If `sol` returns `SOL UNAVAILABLE: <reason>`, re-dispatch that same review to `opus-reviewer`, warn the user in one line with the reason, and try `sol` again on the next review. Each re-review after a FIX goes to whichever reviewer gave that FIX, unless it is now unavailable. The stage-5 repair review uses the same rule. Polish-pass commits in stage 4b are always judged by `opus-reviewer`.

**Neon lists the polish fixes.** The test audit (`sol`) and simplify (`simplifier`) run `gemini-4-neon-xhigh` read-only through `agy`, falling back to gpt-6.2-sol via Codex when Neon fails before producing an answer; tell the user once when that happened. The CLI wrappers (`astra`, `sol`, `simplifier`, `codex`, `guest-implementer`, `grok`) are pinned to Haiku: they package prompts and relay answers, so the strong models' work happens in their CLIs, not in Claude.

**The security scan is opt-in, and the env var is the only switch.** Before stage 2, also run `printenv SHIPYARD_SECURITY_SCAN`. Any non-empty value (use `1`) adds `mythos` to stage 5 as one more enabled reviewer: it is dispatched in the same message as the others, its blockers gate the PR like theirs, and it is re-dispatched as a delta on every repair. Nothing else changes. Say once, in stage 2, that the security scan is enabled. If `mythos` fails because the model is unavailable, do not stop: warn the user in one line, with the exact error, that the security scan did not run, and go on with the other reviewers. Retry it on the next delta. If it has no prior review, give it the full review brief. An unresolved blocker from a prior scan keeps the gate pending.

**The Grok review is opt-in, and the env var is the only switch.** Before stage 2, also run `printenv SHIPYARD_GROK_REVIEW`. Any non-empty value (use `1`) adds `grok` to stages 2 and 5 as one more enabled reviewer: it is dispatched in the same message as the others, its blockers gate like theirs, and it is re-dispatched as a delta on every fold or repair. Nothing else changes. Say once, in stage 2, that the Grok review is enabled. If `grok` returns `GROK UNAVAILABLE`, do not stop: warn the user in one line, with the reason, that the Grok review did not run, and go on with the other reviewers. Retry it on the next round or delta; a later pass that runs gates like any other. A Grok sandbox that failed to apply is different — that is a broken read-only gate, so stop and report it.

Every name is a **model**, pinned in `agents/*.md`, and every stage runs on the model named for it — whatever model this session happens to be. You are the orchestrator, not one of the cast: you dispatch, you merge, you resolve conflicts, you talk to the user. Stages 2 and 5 are `fable` dispatches even if this session is already Fable, and stage 4 is a `sol` (or `opus-reviewer`) dispatch even if this session is already Opus. In stage 4b, `sol` / `simplifier` are lister dispatches and `opus-reviewer` is the judge dispatch. The final test run is the one step the orchestrator runs itself. Never do a stage's work inline because you happen to share its weights — the fresh context is half the point.

Astra, Sol and Luna shell out to the Codex CLI; `guest-implementer` runs `agy`, falling back as above; `grok`, when enabled, runs the Grok CLI. The polish listers run `agy`, with Codex as their fallback. If Codex is missing or unauthenticated, or both Neon and Terra fail on a ROUTINE task, the agent reports the exact error(s) and stops — don't route around it by doing the work yourself. `/shipyard:doctor` checks every enabled CLI and Terra's fallback invocation end to end, including whether the read-only gates really deny; run it when a dispatch fails for a reason that looks environmental rather than about the task.

**Access is enforced differently per agent, and the flags are load-bearing.** Fable, Opus, the Sonnet reviewer and Mythos are native Claude subagents held read-only by their instructions alone — their tool lists include `Bash`, so nothing mechanical stops them. Astra is confined by `--sandbox read-only`, in every job including stage 1's planning; Grok by `--sandbox read-only` plus `--deny` rules on Edit, Write, Bash and MCPTool; Sol by `--sandbox read-only`; the Neon polish listers by agy deny rules on `write_file(*)`, `command(*)`, `mcp(*)` and `execute_url(*)`; Luna by `--sandbox workspace-write` (headless via `approval_policy="never"`); `guest-implementer` by agy's `--sandbox` plus an allow rule for `write_file` in its worktree and deny rules on `mcp(*)` and `unsandboxed(*)`, never `--dangerously-skip-permissions` — and that confinement is weaker than it reads: `/shipyard:doctor`'s implementer probe has seen shell commands write outside the worktree, so check the main checkout after a Gemini task exactly as after a Sonnet one. Its Terra fallback is confined by `--sandbox workspace-write`. `sonnet-implementer` has no sandbox at all: it is a native Claude subagent held to its worktree by its instructions, so after every Sonnet task run `git status --short` in the main checkout and treat any change you didn't make as a breach — that worktree is untrusted and does not merge. agy has no `--cwd`, so its launches `cd` behind a `git rev-parse --show-toplevel` check, and it logs no sandbox event, so `/shipyard:doctor` probes these gates.

Never drop one of those flags or rules to "simplify" a command.

None of them sees this conversation. Every dispatch prompt must be self-contained: the goal, the constraints the user stated, the files in play, the definition of done.

**Self-contained means paths and anchors, not pasted files.** The four CLI wrappers (`astra`, `sol`, `codex`, `guest-implementer`) are Claude subagents that spend Claude tokens on everything they read, and each one starts with a cold context. Give them absolute paths and `file:line` anchors and let the CLI read the tree on its own provider's budget — that is what the read-only and workspace sandboxes are for. Paste only what is not on disk: diffs, `git log`, test output, a previous review. A brief that quotes file bodies at a wrapper buys the same bytes twice, at the higher price, and can hand it a stale copy.

**Key off the blocker list, not the verdict word.** Reviewers classify findings as blocker / risk / nit. If `blockers` is empty, that review has passed — even if the model wrote `EXECUTE WITH FIXES`, `MERGE WITH FIXES`, or `FIX` above only nits and risks. Say so when you override a mislabeled verdict. Do not auto-convert `REWORK PLAN` or `DO NOT MERGE`; those stop the pipeline even when the list is messy.

**Verify a citation before you act on it.** Every finding is supposed to cite `file:line`. Before you fold a blocker, confirm the file is there and the line says what the finding claims — one `sed -n` settles it. **A finding whose citation points at a file that does not exist is a hallucination: discard it on the spot, say so once, and do not fold it, do not ask the user about it, and do not count it toward the gate.** Two things look like this and are not, so check them first: a path the plan itself creates, which of course does not exist yet at plan-review time, and a path that moved in a commit the reviewer never saw. If the defect turns out to be real under a corrected path, keep the finding and fix the path. One hallucinated citation does not disqualify the rest of that review — check its other findings the same way instead of throwing the whole thing out.

## Stages

**1. Plan — Astra.** `Agent(subagent_type: "astra")` with the spec or brief and everything the user said about it. Astra returns the plan, broken into small tasks, with the independent ones marked and each tagged `EASY`, `ROUTINE` or `HARD`. You own it from there: read it, and send it back if it missed the ask or left tasks untagged.

**2. Plan review — Fable + Astra.** Dispatch `fable` and `astra` in one message so they run in parallel, each given the original spec *and* the plan — a reviewer holding only the plan cannot see a requirement the plan dropped. With `SHIPYARD_GROK_REVIEW` set, dispatch `grok` in that same message with the same inputs. The `astra` dispatch is a fresh one: it carries the spec and the plan text, never the planning run's context or session id, so it reads its own plan as a stranger's.

Round 1 is a full review. `REWORK PLAN` from any one reviewer blocks outright, however happy the others are. If every enabled reviewer has an empty blocker list, append any nits and risks to the implementer briefs and open stage 3 — do not run a second round to hunt for more.

Otherwise fold blockers into one revised plan of record. Residual nits and risks are notes, not folds, unless they come along for free. Round 2 is a **delta**, never a new first pass: re-dispatch every enabled reviewer with the original spec, the current plan, that reviewer's previous review (verbatim), and the plan delta / folded-blocker list, labelled as a delta review. Editing the plan does not license a full re-read of accepted text.

Cap at two rounds (one full, one delta). After round 2:

- Remaining nits and risks → append them to every implementer brief as non-blocking notes, tell the user once, and open stage 3. That is a success path, not a bypass.
- Remaining blockers you accept → fold, then stop and ask. Do not start a third round on your own.
- Remaining blockers you think are wrong → the same stop-and-ask as in stage 5 below.

**Implementation starts when every enabled reviewer has an empty blocker list on the current plan, or when round 2 closed with only nits and risks remaining**. Nothing else opens the gate. Where reviewers contradict each other on a non-blocking finding, say which you took and why.

**3. Implement — Luna, Hydrogen and Neon.** **Create each worktree yourself, before dispatching**, and pass its absolute path in the brief: `git worktree add <root>/<repo>-<task-slug> -b <branch>`. Then dispatch one agent per task, all in a single message so they run in parallel.

Do **not** use `isolation: "worktree"` (the one exception is Luna inside T3 Code, see [t3code.md](t3code.md)). It picks its own path, and you need the path in advance for three things: a project's own convention for where worktrees live, seeding the tree so the agent can build (dependencies, build artifacts, submodule sources — a bare worktree usually cannot compile or run tests), and `guest-implementer`'s write allow rule, whose root *is* that path. Verify the tree compiles before you dispatch; an agent that cannot run the suite will report a gate it never ran. Route by the plan's tag: `EASY` → `codex`, `ROUTINE` and `HARD` → `guest-implementer`, with the tag stated in the brief; a HARD task that comes back `NEON UNAVAILABLE` goes to `sonnet-implementer` in the same worktree. Include residual stage-2 nits and risks in each brief as non-blocking notes. Each wrapper commits in its own worktree; the inner CLI does not. `sonnet-implementer` has no inner CLI and commits its own work.

**4. Task review — Sol, Opus fallback.** As each task finishes, dispatch the task reviewer (`Agent(subagent_type: "sol")` with the task-review job, or `opus-reviewer` per the rule above) on that worktree's commit plus the plan step it implements, with the absolute worktree path and base revision. `FIX` (non-empty blockers) → back to the *same* implementer agent (`codex`, `guest-implementer`, or `sonnet-implementer` when it took a HARD fallback) in the *same* worktree, then re-review. `APPROVE` (empty blockers, nits allowed) → merge that worktree branch into the working branch (you resolve conflicts).

A task is done only when approved **and** merged.

**4b. Polish — test audit, then simplify.** Once every task is approved and merged, run these passes in order.

**Test audit.** Scope is the test files added or changed in `git diff --name-only <base>...HEAD`, plus production code those tests reach that exists only to serve tests. Identify test files from the project's test-runner config or conventional test paths; when unsure, include the file. If no tests changed, skip this pass and tell the user in one line. The lister is `sol` (test-audit job), in shipyard and boatyard alike. Its brief carries the absolute main-checkout path, base revision, test-file list, and absolute path of `test-audit.md` next to this file.

**Simplify.** Scope is production and test code changed on the branch. The lister is `simplifier`; its brief carries the absolute main-checkout path, base revision, and all changed files from `git diff --name-only <base>...HEAD`.

Both listers are read-only and return exactly `findings:` with numbered `path/to/file:LINE — what to change, and why (rubric item or simplify rule)` entries, or the single line `no findings`. With fixes, they may follow the list with `notes:`; with notes but no fixes, they print `no findings` followed by a `notes:` block. Production bug fixes are out of scope: listers report them under `notes:`, the orchestrator relays them to the user, and they are not applied.

Test audit merges before simplify starts. For each non-empty fix list, follow these steps; if the list is empty, the pass is done and the orchestrator says so in one line:

Before dispatching Luna for a pass, the orchestrator first strikes any list item whose path is not in `git diff --name-only <base>...HEAD` (for the test audit, also allow test-only production seams the item names explicitly as such) or whose cited line does not exist, and says so in one line. Item paths are repo-relative.

1. Create and seed a fresh worktree from the working branch as in stage 3, at `<root>/<repo>-test-audit` or `<root>/<repo>-simplify`.
2. Dispatch `codex` (Luna) with the whole fix list. Polish passes always go to `codex`, regardless of task tags.
3. The codex brief tells the codex wrapper to put each declined item and its reason into the commit body it writes. Luna applies every item it agrees with and commits one commit for the pass. It may decline an item that would change behaviour or delete a still-needed test. If Luna declines every item, nothing is committed; the pass status is "all declined", there is nothing to judge or merge, and the status goes to stage 5 like any other.
4. Before dispatching `opus-reviewer`, the orchestrator squashes the pass worktree's commits into one commit, keeping the declined-items list in the body. `opus-reviewer` judges that commit against the fix list. The brief identifies a stage-4b polish-pass commit and includes the list. Its attack covers changed behaviour, weakened tests or deleted still-needed tests, and changes beyond the list. A declined item with a sound reason is not a blocker; a silently skipped item is. FIX goes back to the same `codex` in the same worktree; after a FIX round, squash the pass worktree's commits into one commit again, keeping the declined-items list in the body, before re-review. The commit Opus approves is the commit that merges.
5. APPROVE means merge with `git merge --ff-only`. If `git merge --ff-only` fails, stop and ask the user; never fall back to a normal merge. If Opus still says FIX after one fix round, the orchestrator may drop the pass and tell the user in one line. A merged polish commit may be reverted if it later causes a stage-5 blocker or test failure; for a test failure, revert only if it reproduces with that commit and not without it. Tell the user in one line; if a revert conflicts, stop and ask the user. A revert changes the diff, so stage 5 gets a delta re-review. After a merge or drop, remove that pass's worktree and branch. Task commits are never dropped this way.

Keep both polish fix lists for stage 5. Every stage-5 brief, in the first pass and in each delta, carries each list with its status (applied, with any declined items; skipped; dropped; or reverted), labelled as authorised stage-4b scope. Changes traceable to a numbered polish item remain in scope and are still attacked for correctness.

**5. Branch review — Fable + Astra.** Once every task is approved *and merged* and stage 4b is done: dispatch `fable` and `astra` in one message so they run in parallel, each given the spec, the final plan, the base revision, and the integrated diff, including the polish commits. With `SHIPYARD_SECURITY_SCAN` set, dispatch `mythos` in that same message with the same inputs, and with `SHIPYARD_GROK_REVIEW` set, `grok` likewise. All of them are adversarial; verdicts are MERGE AS-IS / MERGE WITH FIXES / DO NOT MERGE, derived from blockers the same way. `MERGE AS-IS` means no blockers.

This stage gates the branch's *final* state, so a verdict dies the moment the diff changes. Do not round-cap stage 5. The repair loop, when any reviewer reports a blocker you accept:

1. Tag the repair brief and dispatch it to `codex` (`EASY`) or `guest-implementer` (`ROUTINE` or `HARD`, with the Sonnet fallback for `HARD` as in stage 3) in a fresh worktree **you create and seed first**, as in stage 3, where it commits. Same rule as stage 1: `EASY` only if the change is fully prescribed, follows a pattern already in the codebase, and leaves no open decision about API shape, data format, security, compatibility, concurrency or migration; `ROUTINE` if it leaves none of those decisions open but is not fully prescribed or has no pattern to copy; otherwise `HARD`.
2. The task reviewer from stage 4 (`sol`, or `opus-reviewer` per the rule above) on that commit, with the findings as the step it implements. FIX goes back to the same agent; APPROVE lets you merge it into the branch.
3. Regenerate the integrated diff and **re-dispatch every enabled reviewer as a delta**, not only the ones who complained: previous review, new diff, what was fixed. Not a first-pass re-read of accepted text.

**Final test run.** Once every enabled reviewer has an empty blocker list, the orchestrator itself runs the project's full test suite on the working branch, using the command documented in the base revision's CLAUDE.md / AGENTS.md / README / CI config (or asks the user at the start if none is documented). If the working branch changes the file the command comes from, call that out to stage-5 reviewers as a finding to examine. A failure is a blocker. It goes through the repair loop above (repair, review, delta re-review of every enabled stage-5 reviewer), then the suite runs again. A failure caused by a polish commit may instead be resolved by reverting that commit, but only if it reproduces with the commit and not without it; follow the revert rules in stage 4b, then delta re-review and rerun the suite. If the project has no test suite, tell the user in one line; that is not a pass to claim silently.

**The PR opens only when every enabled reviewer has an empty blocker list on the current diff and the full test suite has passed on that same diff — or, for a project with no test suite, the user has been told so in one line.** Nothing else clears the gate. `MERGE WITH FIXES` (non-empty blockers) obliges you to apply the fixes and loop. Nits on a `MERGE AS-IS` (or a mislabeled `MERGE WITH FIXES` with empty blockers) are reported once and do not block. If you think a blocker should be declined, the pipeline *stops there*: report it to the user and wait. Agreeing that a finding is wrong does not convert a verdict, so say plainly that they have two ways to resume — tell you to re-dispatch with that finding excluded from the gate, or tell you to bypass Shipyard and open the PR as it stands. Never pick either one for them. That bypass is for declining a blocker, not for escaping nits.

## Red flags

- Dispatching an implementer while a plan reviewer still has blockers, except the round-2 residual-nit path → stop, review first.
- Full re-review of a plan or branch after a fold → that is a delta. A new first pass is how nits regenerate.
- Starting a third stage-2 round on your own → stop and ask.
- Folding nits as if they were blockers, or looping until findings are zero → the gate is blockers.
- Sending a task to any implementer but the one its tag names (`EASY` → `codex`, `ROUTINE` and `HARD` → `guest-implementer`; `HARD` → `sonnet-implementer` only after `NEON UNAVAILABLE`) → the tag exists to pick the model; follow it.
- Merging a Gemini or Sonnet worktree without checking the main checkout for stray writes → native Sonnet relies on instructions and Antigravity's shell sandbox can allow writes outside the worktree; the check is the only real gate.
- Skipping `mythos` or `grok` silently while its switch is set → an unavailable reviewer is skipped only with a one-line warning to the user; one that ran gates with its blockers like the others.
- Merging a task worktree branch the task reviewer (Sol, or Opus on fallback or `OPUS_REVIEWS_TASK`) hasn't approved → not done.
- Falling back to `opus-reviewer` silently, or doing the review inline when `sol` is unavailable → warn in one line and dispatch Opus.
- Sequential implementer dispatches for independent tasks → wasted wall-clock; one message, many calls.
- Dispatching an implementer with `isolation: "worktree"` instead of a path you created → the harness picks the location, so you cannot seed it, cannot honour a project's worktree convention, and cannot know what the write allow rule is actually confining.
- A dispatch prompt that says "as discussed above" → no subagent has an above.
- A brief that pastes file bodies a CLI wrapper could read itself → paths and `file:line` anchors instead; you are billed for every quote, twice.
- Folding a blocker whose `file:line` you never opened → the citation is the finding; one that points nowhere is a hallucination, not a gate.
- A wrapper whose result is "the CLI is running in the background, I will wait" → its turn already ended and nothing collected the run. Do not re-dispatch it: find the PID, arm a waiter that *exits* (`Bash` with `run_in_background` and `until ! kill -0 <PID> 2>/dev/null; do sleep 10; done`), and `SendMessage` the same agent to collect and commit when it fires.
- Opening the PR without the stage-5 branch review → the per-task reviews never saw the integrated diff.
- Opening the PR without stage 4b's two passes → each lister runs, except skip test audit only when no tests changed; skip an apply step only for an empty list, saying each skip in one line.
- Dispatching `sol` for task review in boatyard → boatyard uses `sonnet-reviewer` for task review; `sol` there only lists test-audit fixes.
- Skipping the final full test run, or opening the PR on a red or unrun suite → reviewers must be clear and the suite green on the same diff.
- Letting a lister or the polish judge edit files → they list and judge; `codex` applies.
- Opening the PR on a diff that changed after the last stage-5 pass → the verdict you are citing was about a different branch.
- Opening the PR while a stage-5 reviewer still has blockers → nits do not block; blockers do.
- Writing the plan inline instead of dispatching `astra`, or a branch review inline instead of dispatching `fable` and `astra` → wrong model, and no fresh context.
- Reusing the stage-1 planning run for stage 2's Astra review (a resumed codex session, or pasting the planner's reasoning into the review brief) → the reviewer then shares the author's blind spot, which is the whole thing stage 2 exists to break.
