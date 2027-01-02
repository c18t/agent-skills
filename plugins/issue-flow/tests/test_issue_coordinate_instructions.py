"""issue-coordinate の分担と承認の扱いを固定する手順テスト。"""
from pathlib import Path
import re
import unittest


SKILLS = Path(__file__).resolve().parents[1] / "skills"
SKILL = SKILLS / "issue-coordinate" / "SKILL.md"


def step(text, number):
    body = text.split(f"### {number}. ", 1)[1]
    return re.split(r"^#{2,3} ", body, maxsplit=1, flags=re.MULTILINE)[0]


class TestIssueCoordinate(unittest.TestCase):
    def test_repository_scope_and_worker_instructions(self):
        self.assertIn("単一または複数のリポジトリ", self.skill.splitlines()[2])
        self.assert_markers(self.skill.split("### 1.")[0], (
            "gh repo view <owner>/<repo> --json defaultBranchRef",
            "owner/repo#12", "番号だけ", "リポジトリ外", "リポジトリ名と番号",
            "手順 1〜8", "手順 10〜12", "-R <owner>/<repo>", "GH_REPO",
            "git -C", "デフォルトブランチもリポジトリごと"))
        self.assert_markers(step(self.skill, 2), (
            "チェックアウト", "未コミット", "stash", "ツール", "優先",
            "セッション専用", "検査のログ", "コンテナ", "OS パッケージ",
            "追加したものを報告", "最初の依頼", "親の設定を除外"))
        self.assert_markers(step(self.skill, 3), (
            "確認中なので待つ", "最終回答", "元の質問への返信"))

    @classmethod
    def setUpClass(cls):
        cls.skill = SKILL.read_text(encoding="utf-8")

    def assert_markers(self, text, markers):
        for marker in markers:
            with self.subTest(marker=marker):
                self.assertIn(marker, text)

    def test_coordinator_does_not_implement_or_relay_approvals(self):
        self.assert_markers(self.skill, (
            "自分では実装しない", "承認を作業役へ中継しない"))

    def test_tool_commands_are_left_to_the_tool_skill(self):
        self.assert_markers(self.skill, (
            "そのツールのスキルに従う", "監督付きの委任",
            "`issue-work` を 1 件ずつ使うよう案内する"))
        self.assertNotRegex(
            self.skill, r"orca (orchestration|worktree|terminal|skills)\b")

    def test_tool_skill_is_chosen_from_the_available_ones(self):
        self.assertIn("使えるスキルの一覧から、そのツールを扱うものを選んで起動する",
                      self.skill)
        readme = (SKILLS.parent / "README.md").read_text(encoding="utf-8")
        for name in ("orca-cli", "`orchestration`"):
            with self.subTest(name=name):
                self.assertNotIn(name, self.skill)
                self.assertNotIn(name, readme)

    def test_worker_invokes_issue_work_in_handoff_mode(self):
        request = step(self.skill, 2)
        self.assertNotIn("読むだけで済ませない", request)
        self.assert_markers(request, (
            "有効なプラグインの `issue-work` をそのツールの方法で起動し、手順に従う",
            "引き渡しモード", "リポジトリと worktree の外",
            "手順は書き写さない", "最初のコミットの前に"))

    def test_questions_and_permissions(self):
        self.assert_markers(step(self.skill, 3), (
            "自分で決めずにユーザーに聞く", "調整役が代わりに出さない"))

    def test_whole_diff_is_checked_against_the_issue(self):
        self.assert_markers(step(self.skill, 4), (
            "git diff origin/<デフォルトブランチ>...<ブランチ名>", "最後まで読む",
            "ファイルごとに分けて残りも読む", "issue の要件と\n**1 つずつ照らし合わせる"))

    def test_pr_approval_is_bound_to_what_was_shown(self):
        self.assert_markers(step(self.skill, 5), (
            "要約せず全文", "「issue 番号、コミット、見せたタイトルと本文」に結びつける",
            "取り直す", "どれへの返事か分からなければ聞き返す"))

    def test_push_requires_the_approved_commit(self):
        self.assert_markers(step(self.skill, 6), (
            'git rev-parse "refs/heads/<ブランチ名>"', "違えば push せず",
            "--head <ブランチ名>"))

    def test_every_fix_follows_the_same_flow(self):
        rules, flow = step(self.skill, 7).split("#### 修正の流れ", 1)
        self.assert_markers(rules, (
            "CI の失敗", "レビューの指摘", "起きた衝突", "「この PR で直す」",
            "どれでも、下の「修正の流れ」で進める"))
        order = [flow.index(marker) for marker in (
            "作業役に渡し", "手順 4 で確かめる", "**承認を取り直す。**",
            "「前回から変わった点」を最初に見せる", "**push の直前に**",
            "HEAD が承認された\n   コミットと", "違えば push せず", "push する。",
            "`gh pr edit` で反映し")]
        self.assertEqual(order, sorted(order))

    def test_conflicts_are_resolved_by_merging(self):
        flow = step(self.skill, 7).split("#### 修正の流れ", 1)[1]
        self.assert_markers(flow, (
            "衝突は rebase ではなく", "`origin/<デフォルトブランチ>` を merge して直す",
            "force push が要らず", "承認済みのコミットが残る"))

    def test_pr_body_format_is_checked_before_asking_for_approval(self):
        self.assert_markers(step(self.skill, 4), (
            "決まった書式どおりか", "リポジトリのテンプレート", "署名行",
            "承認を\n求める前に作業役に戻す"))

    def test_worktree_is_inspected_without_moving_into_it(self):
        self.assert_markers(step(self.skill, 4), (
            "worktree に `cd` しない", "git -C <worktree のパス> status --short"))
        self.assertIn("git -C <worktree のパス> status --short", step(self.skill, 8))

    def test_merge_has_its_own_approval_and_pins_the_commit(self):
        self.assertIn("PR の承認をマージの承認と\n見なさない", step(self.skill, 7))
        merge = step(self.skill, 8)
        # フラグの渡し方は issue-work の 12-b にあるので、ここでは繰り返さない
        self.assertNotIn("--match-head-commit <承認されたコミット>", merge)
        self.assert_markers(merge, (
            "`issue-work` の 12-b", "`--match-head-commit` を外して再実行せず",
            "**このスキルの手順 4 に戻る。**"))

    def test_cleanup_checks_commits_before_removing_the_worktree(self):
        cleanup = step(self.skill, 8)
        order = [cleanup.index(marker) for marker in (
            "`headRefOid` と同じことを確かめる", "status --short` を見る",
            "作ったツールで", "確認を挟まずに消す", "一時ファイルを消す")]
        self.assertEqual(order, sorted(order))
        self.assertIn("何も消さずに止まって伝える", cleanup)

    def test_approval_gates(self):
        gates = [line for line in self.skill.splitlines()
                 if line.startswith("### ") and "🛑" in line]
        self.assertEqual(len(gates), 2)

    def test_relative_links_resolve(self):
        links = re.findall(r"\]\((\.\./[^)#]+)\)", self.skill)
        self.assertTrue(links)
        for link in links:
            with self.subTest(link=link):
                self.assertTrue((SKILL.parent / link).is_file())


if __name__ == "__main__":
    unittest.main()
