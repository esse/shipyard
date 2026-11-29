# Dispatch from a shell-capable host

Use this path when the lead session lacks the installed Shipyard Claude Code
agents. Each command starts a fresh worker on the role's pinned model. Follow
the cast, switches, and review gates in [Shipyard](SKILL.md) or
[Boatyard](boatyard.md).

## Run a worker

```sh
python3 /absolute/path/to/shipyard/skills/shipping-plans-with-agents/dispatch.py ROLE /absolute/checkout /absolute/brief.md
```

Use the agent name for `ROLE`. Add `--task-review` when dispatching `sol` for
stage 4 or a repair review. With no flag, `sol` takes a test-audit brief. Give
`simplifier` the relevant job name in its brief. Use the working checkout
for planning, branch review, and polish lists. Use the linked task worktree
for implementation and task review.

Write a separate temporary brief for each launch. For `astra`, `sol`, and
`grok-reviewer`, use the corresponding inner prompt and job instructions in
`agents/*.md`. The launcher supplies the command and loads the role
instructions for native Claude models. Include exact diffs, test output or
git history where needed by workers with read tools only. In particular,
give `simplifier` the changed-file diff and the rubric path for test audits.

Launch independent workers concurrently and collect each result before
advancing its gate. Remove temporary briefs and logs after collecting
results. Check that each review follows its required output format.

## Handle the result

- The launcher prints the model and answer on stdout. Nonzero exits leave
  the gate pending. For `SOL UNAVAILABLE:` on a task review, warn and send
  the same brief to `opus-reviewer`. For an explicit Mythos model
  unavailable error, follow the warning and retry rule in the skill.
- Both Grok roles use Terra if Grok is unavailable or fails before
  producing an answer. Failed sandbox enforcement stops the dispatch.
  A failed Grok implementation with changes in the worktree or a moved
  HEAD also stops for inspection. Terra uses the same prompt and access
  level as the Grok role.
- Start workers in clean linked worktrees. Implementers leave their
  edits unstaged. The lead inspects the task diff and status, checks that
  the main checkout has no unexpected changes, then runs the required
  tests and commits from the task worktree. Portable Sonnet and Bonsai
  only have file tools, so the lead runs their checks. Carry any declined
  polish items into the commit body. Report the exact commit for review.

See [Shipyard doctor](../../commands/doctor.md) for provider probes. To
exercise portable dispatch without provider credentials, run
`python3 -m unittest discover -s tests` from the Shipyard checkout.
