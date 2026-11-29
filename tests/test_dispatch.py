"""Exercise portable dispatch with Git worktrees and fake provider CLIs."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

DISPATCH = Path(__file__).resolve().parents[1] / "skills/shipping-plans-with-agents/dispatch.py"
FAKE_CLI = """\
import json, os, sys
from pathlib import Path

cli = Path(sys.argv[0]).name
args = sys.argv[1:]
if args == ["models"]:
    print("grok-4.7")
    sys.exit(0)
prompt = (Path(args[args.index("--prompt-file") + 1]).read_text()
          if cli == "grok" else sys.stdin.read())
with open(os.environ["SHIPYARD_TEST_CALLS"], "a") as log:
    log.write(json.dumps([cli, str(Path.cwd()), args, prompt]) + "\\n")

if cli == "grok":
    profile = args[args.index("--sandbox") + 1]
    mode = os.environ.get("SHIPYARD_TEST_GROK", "ok")
    if mode not in ("unavailable", "missing-event"):
        event = {"event_type": "ProfileApplied", "profile": profile,
                 "enforced": mode != "unenforced", "workspace": str(Path.cwd())}
        with open(os.environ["SHIPYARD_TEST_EVENTS"], "a") as log:
            log.write(json.dumps(event) + "\\n")
    if mode == "partial":
        Path("partial").touch()
    if mode in ("unavailable", "partial"):
        sys.exit("Grok unavailable")
elif cli == "codex" and os.environ.get("SHIPYARD_TEST_CODEX") == "unavailable":
    sys.exit("Codex unavailable")
elif cli == "claude-local":
    print(json.dumps({"is_error": False, "result": "Bonsai answer"}))
    sys.exit(0)
print("blockers:")
"""


class DispatchTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.repo = self.root / "project"
        self.repo.mkdir()
        self.worktree = self.root / "task with spaces"
        self.git("init", "-q")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.com",
                 "commit", "-q", "--allow-empty", "-m", "Base")
        self.git("worktree", "add", "-qb", "task", str(self.worktree))
        self.brief = self.root / "brief"
        self.brief.write_text('Input "$(touch marker)" stays literal.\n')
        self.log = self.root / "calls"
        self.events = self.root / ".grok/sessions/sandbox-events.jsonl"
        self.events.parent.mkdir(parents=True)
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        for name in ("claude-local", "claude", "codex", "grok"):
            executable = bin_dir / name
            executable.write_text(f"#!{sys.executable}\n{FAKE_CLI}")
            executable.chmod(0o700)
        self.environment = {
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "SHIPYARD_TEST_CALLS": str(self.log),
            "SHIPYARD_TEST_EVENTS": str(self.events),
        }
        # Invoke the real CLI entry point in another process. Redirect only the
        # Grok sandbox log so the test never reads a user's provider state.
        self.launcher = (
            "import pathlib, runpy, sys; "
            "path, test_root = sys.argv[1:3]; sys.argv = [path, *sys.argv[3:]]; "
            "pathlib.Path.home = classmethod(lambda cls: cls(test_root)); "
            "runpy.run_path(path, run_name='__main__')"
        )

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True)

    def dispatch(self, role, cwd, *args, **env):
        return subprocess.run(
            [sys.executable, "-c", self.launcher, str(DISPATCH), str(self.root),
             role, str(cwd), str(self.brief), *args],
            env={**self.environment, **env}, text=True, capture_output=True,
        )

    def calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def test_read_only_routes_deliver_literal_prompt_and_restrict_tools(self):
        for role in ("astra", "fable", "simplifier", "grok-reviewer"):
            result = self.dispatch(role, self.repo)
            self.assertEqual(result.returncode, 0, result.stderr)
        astra, fable, simplifier, grok = self.calls()
        self.assertTrue(all(call[3] == self.brief.read_text() for call in self.calls()))
        self.assertIn("read-only", astra[2])
        self.assertIn("gpt-6.2-astra", astra[2])
        self.assertIn("mcp_servers={}", astra[2])
        for feature in ("plugins", "apps", "browser_use", "computer_use", "skill_search"):
            self.assertIn(feature, astra[2])
        self.assertIn("Read,Glob,Grep", fable[2])
        self.assertIn("fable", fable[2])
        self.assertIn("opus", simplifier[2])
        self.assertIn("MCPTool", grok[2])

    def test_sol_task_review_and_unavailability(self):
        result = self.dispatch("sol", self.worktree, "--task-review")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("gpt-6.2-sol (high)", result.stdout)
        (_, checkout, args, _), = self.calls()
        self.assertEqual(checkout, str(self.worktree))
        self.assertIn("read-only", args)
        for flags, expected in ((("--task-review",), True), ((), False)):
            result = self.dispatch("sol", self.worktree, *flags,
                                   SHIPYARD_TEST_CODEX="unavailable")
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual("SOL UNAVAILABLE:" in result.stderr, expected)

    def test_implementers_use_linked_worktree_with_unstaged_handoff(self):
        for role in ("codex", "grok-implementer", "sonnet-implementer", "bonsai-implementer"):
            result = self.dispatch(role, self.worktree)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Bonsai answer", result.stdout)
        luna, grok, sonnet, bonsai = self.calls()
        for _, checkout, _, prompt in (luna, grok, sonnet, bonsai):
            self.assertEqual(checkout, str(self.worktree))
            self.assertIn("Leave edits unstaged. The caller commits.", prompt)
        self.assertIn("workspace-write", luna[2])
        self.assertIn("workspace", grok[2])
        self.assertIn("MCPTool", grok[2])
        self.assertIn("Read,Glob,Grep,Edit,Write", sonnet[2])
        self.assertIn("Bash,WebFetch,WebSearch", bonsai[2])

    def test_grok_unavailability_falls_back_with_same_access_and_prompt(self):
        routes = (("grok-reviewer", self.repo, "read-only"),
                  ("grok-implementer", self.worktree, "workspace-write"))
        for role, checkout, access in routes:
            with self.subTest(role=role):
                result = self.dispatch(role, checkout, SHIPYARD_TEST_GROK="unavailable")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("gpt-6.1-terra (high)", result.stdout)
                grok, terra = self.calls()[-2:]
                self.assertIn(access, terra[2])
                self.assertEqual(terra[3], grok[3])

    def test_stale_or_unenforced_grok_sandbox_stops_dispatch(self):
        for mode in ("ok", "missing-event", "unenforced"):
            result = self.dispatch("grok-reviewer", self.repo, SHIPYARD_TEST_GROK=mode)
            if mode == "ok":
                self.assertEqual(result.returncode, 0, result.stderr)
            else:
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Missing or unenforced Grok read-only", result.stderr)
        self.assertEqual([call[0] for call in self.calls()], ["grok"] * 3)

    def test_failed_grok_with_partial_edits_stops_dispatch(self):
        result = self.dispatch("grok-implementer", self.worktree, SHIPYARD_TEST_GROK="partial")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("after changing the worktree", result.stderr)
        self.assertEqual([call[0] for call in self.calls()], ["grok"])
        self.assertTrue((self.worktree / "partial").exists())

    def test_implementation_refuses_main_checkout(self):
        result = self.dispatch("codex", self.repo)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("require a linked task worktree", result.stderr)
        self.assertFalse(self.log.exists())


if __name__ == "__main__":
    unittest.main()
