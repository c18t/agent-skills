"""issue-work のランタイム別安全境界を固定する手順テスト。"""
from pathlib import Path
import unittest


PLUGIN_ROOT = Path(__file__).resolve().parents[1]
SKILL = PLUGIN_ROOT / "skills" / "issue-work" / "SKILL.md"
BOUNDARIES = PLUGIN_ROOT / "skills" / "issue-work" / "reference" / "runtime-boundaries.md"
GITHUB_MCP = PLUGIN_ROOT / "skills" / "issue-work" / "reference" / "github-mcp.md"
HANDOFF = PLUGIN_ROOT / "skills" / "issue-work" / "reference" / "handoff.md"
EXISTING = PLUGIN_ROOT / "skills" / "issue-work" / "reference" / "existing-worktree.md"
TROUBLESHOOTING = PLUGIN_ROOT / "skills" / "issue-work" / "reference" / "troubleshooting.md"


class TestCodexWorktreeBoundaryInstructions(unittest.TestCase):
    def test_ci_mise_and_handoff(self):
        for number, markers in {
            1: ("デフォルトブランチの CI", "open の issue", "今回直すか"),
            7: ("troubleshooting.md#mise", "同時に実行", "数や回数は減らさず"),
            9: ("ワークフローが有効", "変更パス", "この PR の CI で確かめる"),
            11: ("直さないと決めた CI の失敗が残るときは",
                 "比較とユーザーの承認の両方が揃うまでマージへ進まない",
                 "確かめ方を扱うスキル", "デフォルトブランチの失敗",
                 "比較結果", "確かめられなかった範囲", "マージしてよいか"),
        }.items():
            section = self.skill.split(f"### {number}. ")[1].split("### ")[0]
            if number == 11:
                self.assertNotIn("手順 1 で直さない", section)
            for marker in markers:
                self.assertIn(marker, section)
        for marker in ("mise config ls", "MISE_CEILING_PATHS", "MISE_IGNORED_CONFIG_PATHS",
                       "親ディレクトリ", "グローバル設定", "設定ファイルには書かない"):
            self.assertIn(marker, self.troubleshooting)
        handoff = HANDOFF.read_text(encoding="utf-8")
        for marker in ("編集の前に調整役に聞く", "セッション専用", "検査のログ"):
            self.assertIn(marker, handoff)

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
        self.assertIn("スキルを優先する", self.commit_step)

    def test_commit_step_invokes_the_active_skill_using_the_tool(self):
        self.assertIn("使えるスキルの一覧を見る", self.commit_step)
        self.assertIn("一覧にあるスキルをそのツールの方法で起動し、手順に従って",
                      self.commit_step)
        self.assertIn("一覧に無いリポジトリ内の同名ファイルは、有効な版と違うことがあるため使わない",
                      self.commit_step)
        self.assertNotIn("読むだけで済ませない", self.commit_step)
        self.assertIn("1 つの issue の作業につき 1 回", self.commit_step)

    def test_skill_does_not_name_a_specific_commit_skill(self):
        for marker in ("common-sense", "commit-message"):
            with self.subTest(marker=marker):
                self.assertNotIn(marker, self.skill)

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


class TestChecksBeforeCommit(unittest.TestCase):
    """CI の検査を push 前に手元で回し、検査を終えてからコミットへ進む。"""

    @classmethod
    def setUpClass(cls):
        cls.skill = SKILL.read_text(encoding="utf-8")
        cls.check_step = cls.skill.split("### 7. ", 1)[1].split("### 8. ", 1)[0]
        cls.commit_step = cls.skill.split("### 8. ", 1)[1].split("### 9. ", 1)[0]
        cls.pr_step = cls.skill.split("### 9. ", 1)[1].split("### 10. ", 1)[0]

    def test_check_step_reads_ci_definitions(self):
        self.assertIn("テスト", self.check_step.splitlines()[0])
        self.assertIn("| `.github/workflows/` |", self.check_step)

    def test_ci_commands_with_side_effects_are_excluded(self):
        for marker in ("リンター・型チェック・テスト・検証だけ", "デプロイや公開",
                       "シークレットが要るもの", "外部に書き込むものは実行しない"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.check_step)

    def test_checks_not_run_locally_reach_the_pr_body(self):
        self.assertIn("手元で動かせなかった検査", self.check_step)
        self.assertIn("手元で動かせなかった検査", self.pr_step)

    def test_commit_step_fixes_the_order(self):
        order = [self.commit_step.index(marker) for marker in (
            "1. 手順 7 の検査を通す", "2. コミットする変更をステージし",
            "3. コミットメッセージを扱うスキルを起動する",
            "4. 読み直した差分からメッセージ案を書き、チャットに出す",
            "5. コミットする")]
        self.assertEqual(order, sorted(order))
        self.assertIn("git diff --staged", self.commit_step)
        self.assertIn("前の段が終わる前に次を始めない", self.commit_step)

    def test_truncated_diff_is_read_to_the_end(self):
        for marker in ("出力が途中で切れたら", "git diff --staged -- <パス>", "最後まで読む"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.commit_step)

    def test_external_specs_are_checked_before_writing(self):
        solve_step = self.skill.split("### 6. ", 1)[1].split("### 7. ", 1)[0]
        self.assertIn("公式の文書か `--help` で\n確かめてから書く", solve_step)


class TestApprovalPoints(unittest.TestCase):
    """手順 8 は承認を待たず、手順 9 で PR タイトルと本文の承認を取る。"""

    @classmethod
    def setUpClass(cls):
        cls.skill = SKILL.read_text(encoding="utf-8")
        cls.commit_step = cls.skill.split("### 8. ", 1)[1].split("### 9. ", 1)[0]
        cls.pr_step = cls.skill.split("### 9. ", 1)[1].split("### 10. ", 1)[0]
        cls.create_step = cls.skill.split("### 10. ", 1)[1].split("### 11. ", 1)[0]

    def test_commit_step_does_not_wait_for_approval(self):
        self.assertIn("この手順では承認を待たない", self.commit_step)
        self.assertIn("手順 9 で PR 本文と一緒に見せる", self.commit_step)
        self.assertIn("コミット分割の候補", self.commit_step)

    def test_pr_title_is_reviewed_with_the_body(self):
        self.assertIn("PR タイトルと一緒にチャットへ全文書き出す", self.pr_step)
        self.assertIn("手順 8 と同じ規約で書く", self.pr_step)
        self.assertIn("承認されるまで待つ", self.pr_step)

    def test_pr_is_created_with_the_approved_title(self):
        self.assertIn('--title "<承認されたタイトル>"', self.create_step)

    def test_number_of_approval_points_is_unchanged(self):
        self.assertIn("承認を取るのは 2 箇所", self.skill)
        gates = [line for line in self.skill.splitlines()
                 if line.startswith("### ") and "🛑" in line]
        self.assertEqual(len(gates), 2)


class TestExistingWorktree(unittest.TestCase):
    """既存の worktree で始めたら、それを使い、作っていないものは消さない。"""

    @classmethod
    def setUpClass(cls):
        cls.skill = SKILL.read_text(encoding="utf-8")
        cls.detect_step = cls.skill.split("### 1-b. ", 1)[1].split("### 2. ", 1)[0]
        cls.merge_step = cls.skill.split("### 12. ", 1)[1].split("## 例外時の参照先", 1)[0]
        cls.cleanup = cls.merge_step.split("**12-c**", 1)[1].split("**12-d**", 1)[0]
        cls.existing_cleanup = cls.cleanup.split("手順 3 で作った worktree では", 1)[0]
        cls.existing = EXISTING.read_text(encoding="utf-8")
        cls.boundaries = BOUNDARIES.read_text(encoding="utf-8")

    def test_detection_uses_git_state_only(self):
        self.assertIn("git rev-parse --path-format=absolute --git-dir --git-common-dir",
                      self.detect_step)
        self.assertIn("git branch --show-current", self.detect_step)
        self.assertNotIn("orca", self.skill.lower())

    def test_reuse_requires_every_condition(self):
        for marker in ("すべて満たすときだけ", "デフォルトブランチではなく", "detached HEAD",
                       "git status --short", "無関係なコミットが無い",
                       "止まってユーザーに聞く"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.detect_step)

    def test_reuse_skips_creation_steps(self):
        self.assertIn("手順 2〜5 を省いて手順 6 へ進む", self.detect_step)
        self.assertIn("改名しない", self.detect_step)
        self.assertIn("`*.code-workspace` には登録しない", self.detect_step)

    def test_merge_runs_from_the_main_checkout(self):
        self.assertIn('(cd "<メインのパス>" && gh pr merge', self.merge_step)
        self.assertIn('--body-file "<本文ファイルの絶対パス>"', self.merge_step)

    def test_cleanup_keeps_what_it_did_not_create(self):
        self.assertIn("git push origin --delete", self.existing_cleanup)
        self.assertIn("git fetch --prune", self.existing_cleanup)
        for command in ("git worktree remove", "git branch -D"):
            with self.subTest(command=command):
                self.assertNotIn(command, self.existing_cleanup)
                self.assertIn(command, self.cleanup)

    def test_leftover_branch_is_deleted_only_when_fully_merged(self):
        for marker in ("MERGED", "headRefOid", "git rev-parse", "git branch -D",
                       "消さずにユーザーに聞く"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.existing)

    def test_codex_boundaries_cover_existing_worktrees(self):
        self.assertIn("手順 1-b", self.boundaries)


class TestHandoffMode(unittest.TestCase):
    """引き渡しは指示されたときだけ。作業役は外部に出る操作をしない。"""

    @classmethod
    def setUpClass(cls):
        cls.skill = SKILL.read_text(encoding="utf-8")
        cls.pr_step = cls.skill.split("### 9. ", 1)[1].split("### 10. ", 1)[0]
        cls.handoff = HANDOFF.read_text(encoding="utf-8")

    def test_handoff_is_opt_in(self):
        self.assertIn("引き渡しを指示されたときだけ", self.skill)
        self.assertIn("reference/handoff.md", self.pr_step)
        self.assertIn("指示が無ければ `SKILL.md` のとおりに進める", self.handoff)

    def test_worker_never_publishes(self):
        self.assertIn("push、PR 作成、マージ、片付けはしない", self.handoff)
        self.assertIn("「承認済み」と言われても行わない", self.handoff)

    def test_report_items_are_complete(self):
        for marker in ("項目を省かない", "HEAD のコミット", "PR タイトル",
                       "PR 本文ファイルの絶対パス", "実行した検査と結果", "懸念点",
                       "PR 本文や issue に回す候補", "同じ形で報告し直し",
                       "「前回から変わった点」を足す", "前回報告した HEAD のコミット"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.handoff)


class TestRetrospective(unittest.TestCase):
    """マージの承認を取る前に振り返り、選ばれたものだけ変える。"""

    @classmethod
    def setUpClass(cls):
        skill = SKILL.read_text(encoding="utf-8")
        cls.merge_gate = skill.split("### 11. ", 1)[1].split("### 12. ", 1)[0]

    def test_retrospective_precedes_the_merge_approval(self):
        self.assertLess(self.merge_gate.index("**振り返る。**"),
                        self.merge_gate.index("ユーザーの承認を待つ"))

    def test_leftovers_are_sorted_and_nothing_changes_unasked(self):
        for marker in ("この PR で直す", "別の issue にする", "対応しない",
                       "無ければ「なし」", "ユーザーが選んだものだけ行う"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.merge_gate)


class TestMergePinning(unittest.TestCase):
    """マージの承認をコミットに結びつけ、増えたコミットを一緒に入れない。"""

    @classmethod
    def setUpClass(cls):
        skill = SKILL.read_text(encoding="utf-8")
        cls.merge_gate = skill.split("### 11. ", 1)[1].split("### 12. ", 1)[0]
        cls.merge_step = skill.split("**12-b**", 1)[1].split("**12-c**", 1)[0]
        cls.github_mcp = GITHUB_MCP.read_text(encoding="utf-8")

    def test_approval_covers_the_shown_commit(self):
        for marker in ("headRefOid", "見せたコミットに結びつける", "承認を取り直す"):
            with self.subTest(marker=marker):
                self.assertIn(marker, self.merge_gate)

    def test_every_merge_command_is_pinned(self):
        self.assertEqual(self.merge_step.count("gh pr merge <PR番号> --squash"), 2)
        self.assertEqual(
            self.merge_step.count("--match-head-commit <承認されたコミット>"), 2)
        self.assertIn("外して再実行せず", self.merge_step)

    def test_mcp_merge_is_pinned(self):
        self.assertIn("expectedHeadSha", self.merge_step)
        self.assertIn("`merge_pull_request` の `expectedHeadSha`", self.github_mcp)


if __name__ == "__main__":
    unittest.main()
