# 既存の worktree を使ったあとの片付け

`issue-work` スキルの手順 1-b で既存の worktree を使ったときに、手順 12-c から参照する。

issue-work は、自分で作っていない worktree とローカルブランチを消さない。
worktree は作成元のツール（手作業で作ったなら `git worktree remove`）で消してもらう。

## 残ったローカルブランチを消す

squash merge は元のコミットとは別のコミットを作るため、git からは元のブランチが未マージに見える。
そのため、ツールが worktree だけを消してローカルブランチを残すことがある。

worktree が消えたあとに、メインのチェックアウトで次を調べる。

```bash
git worktree list
gh pr view <PR番号> --json state,headRefName,headRefOid
git rev-parse "refs/heads/<ブランチ名>"
```

MCP 経路では、PR の状態と head の SHA を `pull_request_read`（method: `get`）で読む。

次をすべて満たせば、**確認を挟まずに消してよい。**

- `git worktree list` に、そのブランチの worktree が無い
- PR の `state` が `MERGED` で、`headRefName` がそのブランチ名と同じ
- `git rev-parse` の結果が PR の `headRefOid` と同じ（PR に入っていないコミットが無い）

```bash
git branch -D <ブランチ名>
```

1 つでも満たさなければ、消さずにユーザーに聞く。MCP 経路の `push_files` で push したブランチは、
内容が同じでも SHA が一致しないので、ここに当たる。
