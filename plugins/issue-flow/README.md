# issue-flow

Skills covering the life of an issue: `issue-draft` writes one, `issue-work` works it through to a squash merge, `issue-coordinate` hands several to worker sessions and keeps the approvals, and `release-merge` integrates the PRs that cannot land one at a time.

## Problem

`git worktree add` creates a directory — it does not move the session.
Editing right after it lands the changes in the main checkout while the new branch stays empty,
and that only becomes visible when the PR turns out to have no diff.

`cd` is not a fix either: the working directory moves, but write access, `CLAUDE.md`, and settings stay with the main checkout.

`issue-work` makes the move explicit with the built-in `EnterWorktree` tool, so the isolation is enforced by the harness — edits against the main checkout are blocked for the rest of the session.

Writing the issue has its own recurring decisions: which of the repository's actual labels applies, English title and Japanese body, and leaving the *reasoning* behind each item so picking the work up later does not mean re-deciding it. `issue-draft` fixes those, and holds the body for review before anything is created.

Working several issues in parallel raises the question of who may act on an approval. A worker session cannot tell an approval relayed by its coordinator from the coordinator's own judgment, and rightly refuses to open a PR on it. `issue-coordinate` does not relay approvals: everything that needs one happens in the session the user is talking to.

Merging has a blind spot of its own. GitHub judges each PR against the default branch alone, so two PRs that break each other are both reported `MERGEABLE` — the collision only surfaces once one of them has landed. `release-merge` checks for it up front with `git merge-tree`, and integrates the pair on a release branch instead of discovering the conflict on main.

## What it does

### `issue-draft` — writing the issue

Given a free-form topic:

1. `gh repo view` and `gh issue list` — checks for an existing issue on the same topic before adding another
2. Looks for `.github/ISSUE_TEMPLATE/` and prefers the repository's own headings; otherwise uses the bundled default [skills/issue-draft/templates/issue.md](skills/issue-draft/templates/issue.md) (背景 / やること / 影響範囲 / 補足) and says which one it used
3. `gh label list` — picks from labels that actually exist, because `--label` on a missing one fails the whole create
4. Titles it in English as `<target>: <english>`, bodies it in Japanese, and records the reasoning behind each item
5. **Writes the full title, labels, and body into the chat for review — it does not call `gh issue create`**
6. Creates the issue once you approve, passing the body via `--body-file`
7. Reports the URL and hands you `/issue-flow:issue-work <number>` — it does not start the work itself

Issue and PR numbers are assigned at creation, so the body is written without them; a cross-reference is added afterwards with `gh issue edit`.

### `issue-work` — working it

Given an issue number:

1. `gh issue view` — reads the issue in full (the content is what the implementation step works from). Then checks, from git state alone, whether the session already sits in a dedicated worktree: a linked worktree on a non-default branch, with a clean tree and no commits unrelated to the issue. If so it works there and skips steps 2–5; if it is in a worktree that fails any of those, it stops and asks
2. Derives a [Conventional Branch](https://conventionalbranch.org/) name `<prefix>/<number>-<english-slug>` — the prefix (`feature` / `bugfix` / `hotfix` / `release` / `chore`) is chosen from the issue's labels — and a worktree path `.claude/worktrees/<branch-slug>`
3. `git worktree add`
4. Registers the worktree in `folders` of the repo's `*.code-workspace` — named after the branch, so VSCode shows which worktree is which — creating `<repo>.code-workspace` if none exists
5. Uses **`EnterWorktree`** when available; in Codex it fixes the absolute `workdir` and runs a root/branch preflight before every operation
6. Implements the fix inside the worktree, checking the behavior of external tools against official documentation or `--help` before writing it down
7. Runs the project's linters, type checks, and tests (`.mise.toml` / `package.json` / `.pre-commit-config.yaml` / `markdownlint-cli2`), plus the checks in `.github/workflows/` that can run locally — never deploys, publishes, or anything that needs secrets or writes to an external service. Checks that could not run locally are noted for the PR body
8. Commits (freely, in as many commits as the work needs) in a fixed order — checks, stage and reread the whole diff (file by file if the output is cut off), commit-message skill, message in the chat, commit — taking the message conventions from the repository and user instructions — an enabled commit-message skill first, then `CLAUDE.md` and the like — rather than defining its own. Selects a commit-message skill from the list of available skills, invokes it once per issue using the tool’s own method, and follows its instructions. Skips any unlisted copy with the same name in the repository because its version may differ from the enabled one. Commits without waiting for approval, since the commits are squashed in the end
9. Creates a thread-scoped `.codex/tmp/<id>/` in Codex, then **writes the PR title and body into the chat for review — it does not call `gh pr create`**. The title follows the same conventions as the commits, because it becomes the squash commit subject; the body is filled from `.github/pull_request_template.md`, or from the bundled default [skills/issue-work/templates/pull_request.md](skills/issue-work/templates/pull_request.md) when the repository has none
10. Pushes and opens the PR once you approve
11. Waits for CI via `scripts/watch_pr.py` under the Monitor tool, reports a retrospective —
    leftover work and improvements to the workflow, acting only on what you pick — and asks for
    merge approval of a specific commit, with the squash commit message it intends to use
12. Squash-merges with `--match-head-commit`/`--subject`/`--body-file` from the main checkout, so a commit added after the approval blocks the merge, verifies both trees are safe to clean, removes the worktree, and drops its `folders` entry. A worktree it did not create is left alone, along with its local branch: only the remote branch is deleted, and you are told what to clean up with the tool that made it

Step 12 passes an explicit subject and body because GitHub otherwise defaults the squash commit
body to every branch commit message concatenated, which then has to be edited in the web UI.

The `*.code-workspace` edits sit on either side of the worktree phase on purpose: that file lives in
the main checkout. With session-move tools the entry is added before `EnterWorktree` and removed after
`ExitWorktree`; Codex instead targets the main checkout explicitly with `workdir` for cleanup.

When a coordinator asks for a handoff, `issue-work` ends at step 9 instead: it writes the PR body to a file outside the repository, reports the branch, commit, title, checks, and concerns, and never pushes or merges, even if told the work is approved. See [skills/issue-work/reference/handoff.md](skills/issue-work/reference/handoff.md).

### `issue-coordinate` — running several at once

Given one or more issue numbers, the session becomes a coordinator and implements nothing itself:

1. Reads every issue, so it can answer workers' questions from them and take the rest to you
2. Creates a worktree and starts a supervised worker per issue, following whichever available skill covers the tool that provides them. Each worker is told to invoke `issue-work` in handoff mode; the procedure is not copied into the request
3. Checks each report against the actual branch, reads the whole diff against each requirement in the issue, checks that the PR body follows the required format (the template, any required attribution line), then **shows you the full PR title and body**. An approval covers one issue, one commit, and the text shown — if any of them changes, it asks again
4. Pushes and opens the PR, after confirming that the branch is still at the approved commit
5. Waits for CI. Every fix takes the same path, whether it comes from CI, a review, a conflict, or the retrospective: the worker fixes it and reports what changed since the last report, the coordinator checks that report, and the new commit needs a new approval before it is pushed, with the same check that the branch is still at the approved commit. Conflicts are resolved by merging the default branch rather than rebasing, so no force push is needed and the approved commits stay
6. Shows the worker's retrospective along with the merge confirmation, then squash-merges with `--match-head-commit`
7. Removes the worktree with the tool that made it, then the local and remote branches, without asking, but only when they are at the merged commit

It stops and points you to `issue-work` when no tool can supervise workers. Permission prompts in a worker are yours to answer in its own screen; the coordinator never answers them.

### `release-merge` — integrating the ones that collide

Given the numbers of PRs that cannot land one at a time:

1. `gh pr view` on each — and `git merge-tree` between them, because `mergeable` answers "this PR vs the default branch", never "this PR vs that PR". If no pair conflicts, it says so and stops rather than manufacturing a release branch
2. Names the branch by asking whether the change splits along plugin boundaries — not whether the plugins depend on each other. A change that stays inside one plugin gets `release/<plugin>-<version>`, where the plugin name is mandatory in a monorepo of independently versioned plugins and the version's dots are kept so the branch matches the tag. A change that crosses boundaries gets one `release/merge-<date>` instead: enumerating plugins and versions passes 80 characters at three plugins, drags the worktree path toward Windows' 260-character `MAX_PATH`, and goes stale the moment a version is revised — so the inventory lives in the PR body, which has room for it
3. `git worktree add` from `origin/<default>` at `.claude/worktrees/<branch-slug>` — the same placement `issue-work` uses — registers it in `*.code-workspace`, and **`EnterWorktree`**; in Codex it fixes the absolute `workdir` and runs the same root/branch preflight. Conflict resolution belongs in its own tree, not in the main checkout it would otherwise hold hostage
4. Merges each PR in with `git merge --no-ff`, recording what was resolved and why for the PR body. When a PR renames a directory it goes first, and `git status` is checked after each merge for new files that landed under the old path — git cannot track a rename for files absent from the merge base, so they are not reported as conflicts
5. Runs the project's checks against the *integrated* tree, then checks the versions, READMEs, directory layout, and leftover old names for the inconsistencies a clean merge still leaves behind
6. **Writes the release PR body into the chat for review** — filled from `.github/PULL_REQUEST_TEMPLATE/release.md`, or from the bundled default [skills/release-merge/templates/release.md](skills/release-merge/templates/release.md) when the repository has none. It reads and fills the template itself, since `gh pr create --template` only seeds the interactive editor
7. Opens the PR once you approve, waits for CI via the same `scripts/watch_pr.py`, and asks before merging
8. `gh pr merge --merge` — never `--squash`, which would rewrite the head SHAs and leave every included PR to be closed by hand
9. Verifies the auto-closes landed, closes by hand whatever did not, and cleans up

The bases of the included PRs are left pointing at the default branch throughout. Retargeting them to
the release branch marks them Merged the moment they land there — while the default branch still has
nothing — and `Merged` cannot be reopened. With `deleteBranchOnMerge` on, their branches are then
deleted too, leaving the release branch as the only copy of those commits.

### PreToolUse hook — `scripts/github_write_guard.py`

On the MCP path, bodies and file contents are *transcribed by the model* into tool arguments,
which loses the one property `--body-file` had on the `gh` path: the bytes never pass through the
model's output. In PR #28 that cost three of ten pushed files a silent rewording — 「続けて**進めて**よい」
became 「続けて**進んで**よい」 — the kind of plausible "correction" a review reads straight past.

So write `@@FILE:<path relative to the base directory>@@` as the whole argument, and the hook
substitutes the file's contents before the call leaves the machine. It covers `push_files`
(`files[].content`, per element), `create_or_update_file` (`content`), `issue_write` /
`create_pull_request` / `add_issue_comment` (`body`), and `merge_pull_request` (`commit_message`).
The base directory is `CLAUDE_PROJECT_DIR`, then the hook payload's `cwd`, then the current
directory — the repository root under Claude Code, the session's `cwd` under Cowork.

If the file is missing, unreadable, or outside the base directory, the hook **denies the call**
rather than injecting nothing: a literal `@@FILE:...@@` reaching a commit is the worst outcome.
Writing no sentinel keeps the old behavior, so this is backward compatible. The hook is scoped to
GitHub MCP tools specifically — `issue_write` and `create_pull_request` are not GitHub-only names,
and a fail-closed hook must not interrupt some other server's calls.

Regardless of the hook, verify after `push_files`: `git fetch origin` then
`git diff HEAD origin/<branch>` must be empty. That check is what caught #28, and it still works
where the hook does not run.

## Prerequisites

- A way to read and write GitHub — either `gh` on `PATH` and authenticated (`gh auth status`), or a GitHub MCP server whose tools are visible to the session. The skills check in that order, once per run, and stop if neither is available — none of them authenticates for you. Every `gh` operation has its MCP counterpart in [skills/issue-work/reference/github-mcp.md](skills/issue-work/reference/github-mcp.md)
- For `issue-coordinate`: `gh`, `git push` credentials, and a tool that can start supervised worker sessions in worktrees, such as Orca. The MCP path is not enough, because `push_files` creates new commits instead of sending the approved one, and `@@FILE:` cannot read a PR body kept outside the repository
- A git repository with a remote (`issue-work`, `issue-coordinate`, `release-merge`)
- Both worktree skills place their tree under `.claude/worktrees/`, which is Claude Code's own default location, so `EnterWorktree` normally needs no approval prompt (`issue-work`, `release-merge`)
- Python 3 on `PATH` — any of `python3`, `python`, or `py`. Unix-like systems use
  `scripts/python.sh`; Windows uses `scripts/python.cmd`. The MCP hook and CI watcher go through
  these launchers. If none is found, the launcher exits 2 instead of allowing an unexpanded
  `@@FILE:...@@` to reach GitHub
- A POSIX shell on macOS / Linux for `scripts/python.sh`; PowerShell uses `scripts/python.cmd`

### Windows

Windows is supported through `scripts/python.cmd`, which has the same interpreter search order and
exit-code contract as `scripts/python.sh`. The PreToolUse hook selects it with `commandWindows`, and
the skills use it to run the shared `scripts/watch_pr.py` CI watcher from PowerShell. Both hook
commands resolve Codex's `PLUGIN_ROOT` first and fall back to Claude Code's
`CLAUDE_PLUGIN_ROOT`.

Codex users must trust the plugin hook in `/hooks` and confirm that its matcher covers the actual
GitHub MCP tool name shown by the runtime. The post-`push_files` fetch and diff remains mandatory;
it verifies the remote bytes even when a hook was not loaded or its matcher did not fire.

### Scripts

- `python.sh` — selects `python3`, `python`, or `py -3` on macOS / Linux
- `python.cmd` — Windows launcher with the same selection and exit-code behavior
- `github_write_guard.py` — expands `@@FILE:` sentinels for GitHub MCP writes
- `session_tmp.py` — creates a thread-scoped directory for reviewed bodies
- `watch_pr.py` — polls CI once for both Unix-like systems and Windows

### Cowork

Cowork tasks run in a cloud VM that has no `gh` and no `gh` credentials, so the MCP path is the
only one available: set up a GitHub MCP server on the desktop side so its tools are proxied into
the session. Two more Cowork-specific notes:

- `release-merge` additionally needs working `git push` credentials for its release branch. The
  MCP `push_files` cannot substitute there — an API push creates new commits, the merged PR head
  SHAs never reach the remote, and none of the included PRs auto-close. Without push credentials
  the skill stops before pushing
- The `*.code-workspace` registration steps exist for VSCode and are skipped in Cowork; the
  worktree steps themselves (`git worktree add` + `EnterWorktree`) work as-is

## Usage

```text
/issue-flow:issue-draft add a skill for creating issues
/issue-flow:issue-work 123
/issue-flow:issue-coordinate 123 124
/issue-flow:release-merge 11 12
```

See [skills/issue-draft/SKILL.md](skills/issue-draft/SKILL.md),
[skills/issue-work/SKILL.md](skills/issue-work/SKILL.md),
[skills/issue-coordinate/SKILL.md](skills/issue-coordinate/SKILL.md), and
[skills/release-merge/SKILL.md](skills/release-merge/SKILL.md) for the full procedures (Japanese).

## Notes

- Each `SKILL.md` is the happy path only. Failure modes, recovery steps, and the reasoning behind each prohibition live in the skill's `reference/` directory and are linked from the step they apply to
- The step-by-step procedures are written with `gh` commands, which stay the shorter path where `gh` works; the shared mapping table ([skills/issue-work/reference/github-mcp.md](skills/issue-work/reference/github-mcp.md)) translates each operation to GitHub MCP tools. The approval gates (🛑) sit in the same places on both paths — MCP tools may execute without a harness-side confirmation, so the skill-side gate is what stands in for it
- Templates are resolved project-first: the repository's own `.github/` template wins, and the bundled default under the skill's `templates/` is used only when there is none. The skill states which one it used when it presents the body
- The skills are deliberately separate invocations. `issue-draft` stops at the URL rather than starting the work, because filing an issue and picking it up are different decisions. `release-merge` starts from PR numbers, not an issue, so it carries its own worktree steps rather than calling `issue-work`. `issue-coordinate` has its workers invoke `issue-work`, and refers to its steps for the push, PR, and merge instead of repeating them
- Creating an issue is gated on an explicit go-ahead, since the only undo is closing it
- Merging is gated on an explicit go-ahead every time. CI passing is not treated as approval, and neither is the review of the PR content (step 9 in `issue-work`, step 5 in `issue-coordinate`, step 9 in `release-merge`)
- `release-merge` gates once more, before anything is created: the PR list, merge order, branch name, and version go to review at step 2, because a release branch named wrong is only cheap to fix before it is pushed
- The worktree is removed only as part of a completed merge (step 12). If the run stops earlier, it is kept so the work can be resumed by entering the same path again. A worktree that already existed when `issue-work` started is never removed by it; [skills/issue-work/reference/existing-worktree.md](skills/issue-work/reference/existing-worktree.md) covers the local branch that can be left behind
- The worktree is created manually under `.claude/worktrees/`, so cleanup remains an explicit `git worktree remove`; Claude Code's sweeper leaves manually created worktrees alone. Both skills use that one placement: a sibling path outside the repository falls outside Codex's writable root, so even a temporary directory next to the tree then needs an extra approval
- The merge method is not interchangeable and neither skill falls back. `issue-work` squashes; `release-merge` uses a merge commit in **both** directions, because a squash rewrites the head SHA and the included PRs then never register as merged. If the repository has the required method disabled, the skill reports it and stops
- Renaming a branch mid-run is a rename, not a re-cut: `git branch -m`, then `git worktree move` after leaving the worktree, then the matching `folders` entry. `mv` would leave the worktree's git metadata pointing at the old path
