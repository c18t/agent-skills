---
name: issue-work
description: "GitHub issue 番号を受け取り、専用 worktree の作業境界を守りながら issue を解決して PR を出し、承認を得てから squash merge と片付けまで行う。issue に着手する・issue の対応を始める・issue 用のブランチを切る・worktree を作って作業する、と言われたときに使う。"
---

# issue から worktree を作って解決する

引数は issue 番号（`123` でも `#123` でも可）。

issue を読み、専用の worktree を作って作業境界を固定し、その中で実装・検証・コミットまで進めて、
PR のタイトルと本文をユーザーにレビューしてもらってから PR を作る。
マージの承認を得たら squash merge し、worktree を片付ける。
すでに専用の worktree の中で始めたときは、それをそのまま使い、片付けは作成元に任せる（手順 1-b）。

ユーザーの承認を取るのは 2 箇所（手順 9 の PR タイトル・本文と手順 11 のマージ）。それ以外は続けて進めてよい。

調整役のセッションから**引き渡しを指示されたときだけ**、着手前に
[reference/handoff.md](reference/handoff.md) を読み、引き渡しモードで進める。担当は手順 9 までで、
push 以降は調整役が行う。指示が無ければ、以下のとおりに進める。

GitHub の読み書きは `gh` CLI か GitHub MCP のどちらかで行う。着手前に
[reference/github-mcp.md](reference/github-mcp.md) の判定順で経路を 1 回だけ決める
（`gh auth status` が通れば gh、通らなければ MCP、どちらも無ければ止まる）。
以降の手順は gh のコマンドで書く。MCP 経路では同ファイルの対応表で読み替える。

うまくいかないときは [reference/troubleshooting.md](reference/troubleshooting.md) を見る。
途中で止めるときの扱いも同じファイルにある。

実行環境に `EnterWorktree` / `ExitWorktree` が無い場合は Codex として扱い、最初に
[reference/runtime-boundaries.md](reference/runtime-boundaries.md) を読む。Codex ではチャットの cwd や
ツール隔離が移動したとは見なさず、同ファイルの preflight と絶対 `workdir` で境界を守る。

## 手順

### 1. issue を読む

取得するもの: issue のタイトル・本文・ラベル・コメント全部。

着手前にデフォルトブランチの CI の結果と関連する open の issue も調べる。
既存の失敗は原因と関連 issue を示し、今回直すか別の issue に分けるかをユーザーと決めておく。

```bash
gh issue view <番号>
gh issue view <番号> --comments
```

MCP 経路は `issue_read`（method: `get` と `get_comments`）。

**ここで読んだ内容が手順 6 の判断材料になる**ので、
番号とタイトルだけ取って先に進まない（`--comments` を付けると本文が出ないので、2 回に分けて読む）。

issue が存在しない・権限が無い等で失敗したら**そこで止まる。**

### 1-b. 専用 worktree の中かを判定する

着手時に 1 回だけ、git の状態で判定する。**ツール名や worktree の置き場所では判定しない**
（どのツールや手作業で作った worktree でも同じに動かすため）。

```bash
git rev-parse --path-format=absolute --git-dir --git-common-dir
git branch --show-current
```

2 つのパスが同じなら、メインのチェックアウトにいる。手順 2 へ進む。

違えば worktree の中にいる。次を調べる。

```bash
gh repo view --json defaultBranchRef --jq .defaultBranchRef.name
git status --short
git fetch origin
git log --oneline origin/<デフォルトブランチ>..HEAD
```

**次をすべて満たすときだけ、今の worktree を使う。**

- 現在のブランチがデフォルトブランチではなく、detached HEAD（ブランチ名が空）でもない
- `git status --short` が空（未追跡ファイルも無い）
- `git log` に、この issue と無関係なコミットが無い（コミットが 1 つも無い場合も満たす）

1 つでも満たさなければ、**止まってユーザーに聞く。** 別の issue の作業に混ざるのを防ぐため。
自分で変更を退避したり、別の worktree を作ったりしない。

今の worktree を使うときは、**手順 2〜5 を省いて手順 6 へ進む。**

- ブランチ名は今のものを使う。規約と違っても改名しない（作成元のツールが名前を覚えている
  可能性があるため）
- `*.code-workspace` には登録しない
- 手順 6 の方針と一緒に、既存の worktree を使うことを 1 行で伝える
- 手順 12 は「既存の worktree」の書き方に従う

### 2. ブランチ名と worktree パスを決める

ブランチ名は [Conventional Branch](https://conventionalbranch.org/) に従う。

- ブランチ名 … `<接頭辞>/<番号>-<英語スラッグ>`（例 `feature/123-add-login-form`）
- worktree パス … `<リポジトリルート>/.claude/worktrees/<ブランチ名のスラッシュをハイフンに置換>`
  （例 `.claude/worktrees/feature-123-add-login-form`）

`.claude/worktrees/` はリポジトリの `.gitignore` に一度だけ登録しておく。未登録なら今回の
ブランチで追加する。worktree ごとの main への一時変更で隠さない。

接頭辞は **issue のラベルを起点に**選ぶ。

| 接頭辞 | 使うとき |
| --- | --- |
| `feature/` | 新機能、および不具合ではない機能改善 |
| `bugfix/` | バグ修正（`fix/` は使わない。「これはバグか」の一問で決まるようにするため） |
| `hotfix/` | 緊急の修正 |
| `release/` | リリース準備 |
| `chore/` | 依存更新・ドキュメントなどコード以外の作業 |

命名の制約は 2 つ。

- 使えるのは**小文字英数字とハイフンのみ**。アンダースコア、ハイフンの連続・先頭・末尾は不可
- issue 番号は `issue-123-` ではなく **`123-` と数字だけ**（パスと VSCode の表示を短く保つため）

ブランチ名の接頭辞とコミットメッセージの type は別物。Conventional Commits を使う
リポジトリなら、`bugfix/` ブランチでもコミットは `fix:` で打つ（手順 8）。あとから名前を変えるときは
[reference/rename-branch.md](reference/rename-branch.md)。

### 3. worktree を作る

```bash
git show-ref --verify --quiet "refs/heads/<ブランチ名>" && echo exists || echo "not exists"
```

| ブランチ | コマンド |
| --- | --- |
| 無い | `git worktree add -b <ブランチ名> <パス>` |
| ある | `git worktree add <パス> <ブランチ名>` |

Codex ではどちらの `git worktree add` も、**最初から sandbox の権限昇格付き**で実行する。
ブランチが無い場合は `.git/refs/heads/` と `.git/worktrees/` の両方、既存の場合も
`.git/worktrees/` へ書き込むため。権限確認の説明には、作成するブランチ名と worktree の絶対パスを
含める。先に `git branch` でブランチだけ作らず、上表の一操作を保つ。詳細と拒否時の診断は
[reference/runtime-boundaries.md](reference/runtime-boundaries.md) を参照する。

`git worktree list` で登録を確認する。

### 4. `*.code-workspace` に worktree を登録する

**ローカル限定**（VSCode に worktree を見せるための手順）。Cowork などエディタが
リポジトリを開いていない環境ではスキップしてよい（その場合は 12-d もスキップする）。

**移動する前に行う。** このファイルはメインチェックアウト側にあり、移動後は編集が弾かれる。

リポジトリルートの `*.code-workspace` の `folders` に、`name` にブランチ名をそのまま、
`path` に worktree パスを入れた要素を **Edit で**追記する（JSONC なので全体を書き直さない）。
無ければ `<リポジトリ名>.code-workspace` を新規作成する。

```json
{
  "folders": [
    { "name": "main", "path": "." },
    {
      "name": "feature/123-add-login-form",
      "path": ".claude/worktrees/feature-123-add-login-form"
    }
  ]
}
```

同じ `path` が既にあれば何もしない。細かい分岐は
[reference/troubleshooting.md](reference/troubleshooting.md) の「`*.code-workspace` の編集」。

### 5. worktree へ移動する

`EnterWorktree` があれば `path: "<絶対パス>"` を渡してセッションを移す。
`.claude/worktrees/` 配下なら通常は承認プロンプトなしで入れる。移動できたことを `pwd` で確かめる。

`EnterWorktree` が無い Codex では移動を装わず、worktree の絶対パスをユーザーに示す。以降の
Git・テスト・ファイル操作はすべてその絶対パスを `workdir` に指定し、各操作前の preflight を行う。
具体的な検査と停止条件は [reference/runtime-boundaries.md](reference/runtime-boundaries.md)。

### 6. issue を解決する

手順 1 で読んだ内容をもとに、この worktree の中で実装する。
**着手前に方針を 2〜3 行で示す。** 既存の worktree を使うときは、そのことも 1 行で伝える。
issue の記述が曖昧で方針が複数に割れるなら、そこでユーザーに聞く。

外部ツールの仕様（コマンドのフラグ、API の引数、設定項目など）は、**公式の文書か `--help` で
確かめてから書く。** 記憶や推測で書かない。確かめられなければ、そのことをユーザーに伝える。

### 7. リンター・型チェック・テストを通す

mise を使う前に [親の設定の除外](reference/troubleshooting.md#mise-が親の設定も読む) を確認する。
互いに依存しない検査は同時に実行する。検査の数や回数は減らさず、各結果を確認する。

実行コマンドはプロジェクトから判断する。当てはまる行はすべて見る。

| 見る場所 | 例 |
| --- | --- |
| `.mise.toml` | `mise run lint` / `mise run typecheck` |
| `package.json` の `scripts` | `npm run typecheck`（`packageManager` の指定に従う） |
| `.pre-commit-config.yaml` | `pre-commit run --all-files` |
| Go | `staticcheck ./...` |
| Markdown を触った | `markdownlint-cli2 "**/*.md"` |
| `.github/workflows/` | PR で走るジョブの `run:` のうち、手元で動く検査 |

CI の定義から実行するのは、**リンター・型チェック・テスト・検証だけ。** デプロイや公開、
シークレットが要るもの、外部に書き込むものは実行しない。

手元で動かせなかった検査（別の OS が要る、ツールが無いなど）は、理由と一緒に控えておき、
手順 9 で PR 本文に書く。

失敗したら直す。**通らないままコミットへ進まない。**

### 8. コミットする

次の順に、1 つずつ進める。**前の段が終わる前に次を始めない**（編集や検査と同時にスキルを起動しない）。

1. 手順 7 の検査を通す
2. コミットする変更をステージし、`git diff --staged` で読み直す。出力が途中で切れたら、
   `git diff --staged -- <パス>` でファイルごとに分け、**最後まで読む**
3. コミットメッセージを扱うスキルを起動する（起動済みなら省く）
4. 読み直した差分からメッセージ案を書き、チャットに出す
5. コミットする

コミットメッセージの書き方は、**リポジトリとユーザーの指示に従う**（CLAUDE.md などの規約、
有効なスキル）。スキルと CLAUDE.md などの規約が食い違うときは、**用途が具体的なスキルを優先する。**

最初のコミットの前に、使えるスキルの一覧を見る。コミットメッセージを扱うものがあれば、
**一覧にあるスキルをそのツールの方法で起動し、手順に従って**メッセージを書く。
一覧に無いリポジトリ内の同名ファイルは、有効な版と違うことがあるため使わない。
起動は 1 つの issue の作業につき 1 回でよい。2 回目以降のコミットも同じ指示に従う。

マージ時に squash で 1 つにまとまるので、作業の区切りごとに分けて構わない。

**この手順では承認を待たない。** スキルが案の提示を求めるときも、メッセージ案と振り分けの候補を
チャットに出して、そのままコミットする。push 前なら直せるうえ、最後は squash でまとまるため。

- PR 本文や issue に回す候補 … 手順 9 で PR 本文と一緒に見せる
- コミット分割の候補 … 分け方は `main` に残らないので、返事を待たずに自分で決める

### 9. PR の内容をチャットに書き出す 🛑

PR テンプレートを決めて、見出しを埋めた本文を PR タイトルと一緒にチャットへ全文書き出す。`resolves: #<番号>` を忘れない。
Codex では先に [reference/runtime-boundaries.md](reference/runtime-boundaries.md) の helper を 1 回だけ
実行し、返された `.codex/tmp/<ID>/` の下へ PR 本文と以降の一時ファイルを保存する。

| リポジトリ側 | 使うテンプレート |
| --- | --- |
| `.github/pull_request_template.md` がある | それ |
| 無い | 同梱の既定 [templates/pull_request.md](templates/pull_request.md) |

どちらを使ったかを本文と一緒に 1 行で伝える。

手順 7 で**手元で動かせなかった検査**があれば、理由と一緒に本文へ書く（テンプレートに懸念事項の
欄があればそこ）。CI に任せる前に、ワークフローが有効で、イベント、対象ブランチ、変更パス、
ジョブの条件が今回の PR に合うかを調べる。動く検査は「この PR の CI で確かめる」と書く。
動かない、または判断できない検査は未確認の範囲と理由を明記する。

PR タイトルは**手順 8 と同じ規約で書く**。squash 後に `main` へ残るコミットの件名になるため。
末尾の `(#<PR番号>)` はまだ付けない（マージ時に手順 12 で付ける）。

**この手順では push も `gh pr create` も実行しない。** 承認されるまで待つ。

引き渡しモードでは、チャットへの書き出しと承認待ちの代わりに、本文を指定されたファイルに書いて
調整役へ報告し、ここで終える（[reference/handoff.md](reference/handoff.md)）。

### 10. 承認されたら PR を作る

やること: ブランチを push し、承認されたタイトルと本文で PR を作る。

```bash
git push -u origin <ブランチ名>
gh pr create --title "<承認されたタイトル>" --body-file <本文ファイル>
```

MCP 経路は `create_branch` → `push_files` → `create_pull_request`（`git push` の認証が
無い環境向け）。**`push_files` の各 `files[].content` と `create_pull_request` の `body` は
`@@FILE:<相対パス>@@` で渡す**（フックがファイル実体を注入する）。
❗ **push したら `git fetch origin` + `git diff HEAD origin/<ブランチ名>` が空であることを
必ず確認する。** 1 コミットに畳まれる注意と照合手順は
[reference/github-mcp.md](reference/github-mcp.md)。

PR のタイトルと本文は手順 9 で承認されたものをそのまま使う。作成後、PR の URL を伝える。

### 11. CI を待ち、振り返り、マージの確認を取る 🛑

まず現状を見る（既に完了していることがある）。見るのは CI チェックの結果全件とマージ可否。

```bash
gh pr checks <PR番号> --json name,bucket --jq '.[] | "\(.name): \(.bucket)"'
gh pr view <PR番号> --json headRefOid,mergeable,mergeStateStatus
```

MCP 経路は `pull_request_read`（method: `get_check_runs` と `get`）。

`pending` が残っていれば、同梱スクリプトを `Monitor` ツールの `command` に渡して待つ。

```bash
sh "${PLUGIN_ROOT:-${CLAUDE_PLUGIN_ROOT}}/scripts/python.sh" \
  "${PLUGIN_ROOT:-${CLAUDE_PLUGIN_ROOT}}/scripts/watch_pr.py" <PR番号>
```

Windows（PowerShell）では同じ Python 本体を Windows ランチャーから呼ぶ。

```powershell
& "${PLUGIN_ROOT:-${CLAUDE_PLUGIN_ROOT}}\scripts\python.cmd" `
  "${PLUGIN_ROOT:-${CLAUDE_PLUGIN_ROOT}}\scripts\watch_pr.py" <PR番号>
```

🔴 `gh pr checks --watch` は使わない。監視ループを Monitor に直接書かない
（worktree 滞在中はハーネスに弾かれる）。理由とスクリプトが担う判断は
[reference/ci-watch.md](reference/ci-watch.md)。
`gh` が無い環境ではスクリプトも動かないので、ポーリングせず都度確認に倒す
（同ファイルの「`gh` が無い環境では都度確認に倒す」）。
今回直す CI の失敗があれば修正してコミットし直し、push 後に再確認する。
直さないと決めた CI の失敗が残るときは、確かめ方を扱うスキルに従って
デフォルトブランチの失敗と比べる。同じ失敗と確認できなければ止まって相談する。
同じなら、下の承認時に比較結果と失敗で止まって確かめられなかった範囲も示し、
失敗が残ったままマージしてよいかを聞く。
**失敗が残る場合、比較とユーザーの承認の両方が揃うまでマージへ進まない。**

CI の結果を確認したら、マージの確認を取る前に、この作業を**振り返る。**

- 残課題 … 「この PR で直す」「別の issue にする」「対応しない」に分ける
- フローの改善 … 次の作業でも役立つものだけを、直す場所（スキル、CLAUDE.md、CI など）と一緒に
  挙げる

どちらも、無ければ「なし」と書く。**挙げるだけで、まだ何も変えない。** コードやスキルの変更と
issue の作成は、ユーザーが選んだものだけ行う。「この PR で直す」が選ばれたら、手順 7・8 を通して
push し、この手順を最初からやり直す。

続けて、次の 5 点をチャットに出してユーザーの承認を待つ。

- 振り返りの結果
- マージするコミット … CI を確認した時点の PR の HEAD（`headRefOid`。MCP 経路は `get` の `head.sha`）
- CI の結果と、マージ可能かどうか（`mergeStateStatus`）
- squash merge 後のコミットタイトル … 手順 9 で承認された PR タイトル＋**末尾に半角スペース＋`(#<PR番号>)`**
  （例 `fix(scope): drop the stale flag (#34)`。GitHub の既定と揃え、`main` の履歴から
  PR を引けるようにする）
- squash merge 後のコミット本文 … PR 本文の「なにをやったか」を土台に、手順 8 と同じ規約で書く

**「マージしておいて」と明示的に言われたときだけ手順 12 へ進む。** CI が通っただけでは進めない。
承認は**見せたコミットに結びつける。** そのあと PR の HEAD が変わったら、この手順をやり直して
承認を取り直す。

### 12. squash merge して片付ける

手順 1-b で**既存の worktree** を使うと決めたときは、12-a・12-c・12-d の動きが変わる。
**作っていない worktree とローカルブランチは消さない**（自分のいる worktree を消すことにもなる）。

- **12-a** worktree を出る

  `ExitWorktree` があれば `action: "keep"` を渡す（`remove` は使わない。実際に消すのは 12-c）。
  Codex では移動操作をせず、以降のコマンドにメイン checkout の絶対パスを `workdir` として指定する。

  既存の worktree では `EnterWorktree` で入っていないので、`ExitWorktree` では出られない。
  呼ばずに 12-b へ進み、マージのコマンドだけメイン側をカレントにして実行する。

  🔴 **マージより先に出る。** worktree の中から `gh pr merge` を実行すると、マージは
  成功するのに `gh` のローカル後処理が失敗して非ゼロ終了する。

- **12-b** マージする

  ```bash
  gh pr merge <PR番号> --squash \
    --match-head-commit <承認されたコミット> \
    --subject "<承認されたタイトル> (#<PR番号>)" \
    --body-file <本文ファイル>
  ```

  既存の worktree では、サブシェルでメイン側へ移って実行する。`--body-file` は**絶対パス**で渡す。
  メインのパスは `git worktree list --porcelain` の先頭の `worktree` 行で分かる。

  ```bash
  (cd "<メインのパス>" && gh pr merge <PR番号> --squash \
    --match-head-commit <承認されたコミット> \
    --subject "<承認されたタイトル> (#<PR番号>)" \
    --body-file "<本文ファイルの絶対パス>")
  ```

  `--match-head-commit` には、手順 11 で承認されたコミットの SHA を省略せずに渡す。PR の HEAD が
  違えばマージは拒まれる。外して再実行せず、手順 11 に戻って承認を取り直す。

  ❗ **`--subject` の末尾に半角スペース＋`(#<PR番号>)` を付ける。** `--subject` を渡すと GitHub が
  既定で付ける番号が消えるので、自分で書かないと `main` の履歴から PR を引けなくなる。

  MCP 経路は `merge_pull_request`（`merge_method: squash`、`expectedHeadSha` に承認された
  コミットの SHA）。承認されたタイトルは
  `commit_title` に文字列で（**ここでも末尾に半角スペース＋`(#<PR番号>)` を付ける**）、
  **本文は手順 9 で確保した一時ディレクトリへ保存して、`commit_message` に
  `@@FILE:<相対パス>@@`** を渡す。

  `--subject` と `--body-file`（MCP なら `commit_title` / `commit_message`）は必ず渡す
  （省くと GitHub が各コミットのメッセージを連結した本文を既定にする）。
  🔴 **`--delete-branch` は付けない**（ローカル側が worktree に
  checkout されたままなので失敗する。削除は 12-c）。

  失敗したときは、再実行の前に `gh pr view <PR番号> --json state,mergedAt` でマージ済みか確かめる。

- **12-c** worktree とローカルブランチを片付ける

  既存の worktree では、次の 2 つだけを行う。

  ```bash
  git push origin --delete <ブランチ名>
  git fetch --prune
  ```

  そのうえで worktree のパスとブランチ名を示し、作成元のツールで片付けるよう伝える。
  worktree を消してもローカルブランチが残ることがあるので、
  [reference/existing-worktree.md](reference/existing-worktree.md) の消し方も添える。

  手順 3 で作った worktree では、以下を行う。

  先に worktree と main の両方で `git status --short` を確認する。未コミット変更やユーザー所有の
  未追跡ファイルがあれば削除せず止まる。Codex では全コマンドを main checkout の `workdir` で行う。

  ```bash
  git worktree remove <パス>
  git branch -D <ブランチ名>
  git push origin --delete <ブランチ名>
  git fetch --prune
  ```

  この順序で行う（worktree を先に消さないとブランチは checkout 中の扱いで消せない）。
  `git worktree remove` が未コミットの変更を理由に拒んだら、**`--force` を付けずに止まり**
  ユーザーに伝える。`git push origin --delete` が「remote ref does not exist」で失敗するのは
  自動削除の設定によるもので正常。MCP 経路にリモートブランチの削除ツールは無い
  （自動削除設定に任せ、残ったら伝える）。

- **12-d** `*.code-workspace` から worktree の記載を消す

  手順 4 をスキップしたとき（既存の worktree、Cowork など）はここもスキップする。
  手順 4 で追記した `folders` の要素だけを **Edit で**取り除く。メイン自身の要素・
  他の worktree の要素・`settings` などは残し、新規作成していた場合もファイルごとは消さない。
  メインチェックアウト側への書き込みなので **12-a で出た後に**行う。

- **12-e** マージ済みであることを確認して報告する

  ```bash
  git log --oneline -1 origin/<デフォルトブランチ>
  ```

## 例外時の参照先

| ファイル | 内容 |
| --- | --- |
| [reference/troubleshooting.md](reference/troubleshooting.md) | 落ちる原因（既知）、中断時の扱い、`*.code-workspace` 編集の分岐 |
| [reference/handoff.md](reference/handoff.md) | 調整役から引き渡しを指示されたときの担当範囲と報告の形 |
| [reference/existing-worktree.md](reference/existing-worktree.md) | 既存の worktree を使ったときの、マージ後のローカルブランチの消し方 |
| [reference/rename-branch.md](reference/rename-branch.md) | 作業途中でブランチ名を変える手順 |
| [reference/ci-watch.md](reference/ci-watch.md) | CI 監視の制約と `watch_pr.py` が担う判断、`gh` が無い環境での都度確認 |
| [reference/github-mcp.md](reference/github-mcp.md) | 経路の判定と、gh ↔ GitHub MCP の対応表 |
| [reference/runtime-boundaries.md](reference/runtime-boundaries.md) | Codex の workdir 境界、plugin cache、hook・sandbox 検証 |
| [templates/pull_request.md](templates/pull_request.md) | リポジトリに PR テンプレートが無いときの既定 |
