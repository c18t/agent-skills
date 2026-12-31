"""issue-work のランタイム別安全境界を固定する手順テスト。"""
from pathlib import Path
import unittest


PLUGIN_ROOT = Path(__file__).resolve().parents[1]
SKILL = PLUGIN_ROOT / "skills" / "issue-work" / "SKILL.md"
BOUNDARIES = PLUGIN_ROOT / "skills" / "issue-work" / "reference" / "runtime-boundaries.md"
GITHUB_MCP = PLUGIN_ROOT / "skills" / "issue-work" / "reference" / "github-mcp.md"
TROUBLESHOOTING = PLUGIN_ROOT / "skills" / "issue-work" / "reference" / "troubleshooting.md"


class TestCodexWorktreeBoundaryInstructions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = SKILL.read_text(encoding="utf-8")
        cls.boundaries = BOUNDARIES.read_text(encoding="utf-8")
        cls.github_mcp = GITHUB_MCP.read_text(encoding="utf-8")
        cls.troubleshooting = TROUBLESHOOTING.read_text(encoding="utf-8")

    def test_skill_routes_codex_to_boundary_reference(self):
        self.assertIn("reference/runtime-boundaries.md", self.skill)
        self.assertIn(".claude/worktrees/", self.skill)

    def test_preflight_checks_root_and_branch(self):
        for command in ("pwd", "git rev-parse --show-toplevel",
                        "git branch --show-current"):
            with self.subTest(command=command):
                self.assertIn(command, self.boundaries)
        self.assertIn("絶対 `workdir`", self.boundaries)

    def test_codex_escalates_initial_worktree_creation(self):
        for marker in ("最初から sandbox の権限昇格付き", "git worktree add -b",
                       "ブランチ名", "worktree の絶対パス"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.skill)
                self.assertIn(marker, self.boundaries)

    def test_worktree_failure_diagnosis_distinguishes_sandbox_from_ref_conflict(self):
        for marker in ("Read-only file system", ".git/refs", ".git/worktrees",
                       "git show-ref --verify", "同じ"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.troubleshooting)

    def test_cleanup_protects_user_files(self):
        self.assertIn("git status --short", self.boundaries)
        self.assertIn("git worktree remove --force", self.boundaries)
        self.assertIn("ユーザー所有", self.boundaries)

    def test_temporary_files_are_scoped_to_the_thread(self):
        self.assertIn("scripts/session_tmp.py", self.boundaries)
        self.assertIn("CODEX_THREAD_ID", self.boundaries)
        self.assertIn("CODEX_SESSION_ID", self.boundaries)
        self.assertIn(".codex/tmp/<ID>/", self.skill)

    def test_hook_verification_is_runtime_aware(self):
        for marker in ("Source / Matcher / Trust", "updatedInput",
                       "systemMessage", "今回送った一意な"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.github_mcp)


class TestCommitMessageDelegation(unittest.TestCase):
    """形式はリポジトリ側の規約に委ね、issue-flow が要る機構だけを持つ。"""

    @classmethod
    def setUpClass(cls):
        cls.skill = SKILL.read_text(encoding="utf-8")
        cls.commit_step = cls.skill.split("### 8. ", 1)[1].split("### 9. ", 1)[0]

    def test_commit_step_delegates_to_repository_and_user(self):
        self.assertIn("リポジトリとユーザーの指示に従う", self.commit_step)
        self.assertIn("一度だけ見る", self.commit_step)
        self.assertIn("スキルを優先する", self.commit_step)

    def test_skill_does_not_define_its_own_format(self):
        for marker in ("type(scope): description", "日本語の箇条書き",
                       "Conventional Commits に従う"):
            with self.subTest(marker=marker):
                self.assertNotIn(marker, self.skill)

    def test_squash_body_follows_the_same_conventions(self):
        self.assertIn("手順 8 と同じ規約で書く", self.skill)

    def test_required_mechanisms_are_kept(self):
        self.assertIn("`resolves: #<番号>` を忘れない", self.skill)
        self.assertIn(
            '--subject "<承認されたタイトル> (#<PR番号>)"', self.skill
        )


if __name__ == "__main__":
    unittest.main()
